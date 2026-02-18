import math
import json
import re
import ast
from pathlib import Path
from typing import Optional, Union, Any, overload

import pandas as pd
import yaml
from fastapi import HTTPException
from loguru import logger
from core.config.environment import env
from azure.mgmt.datafactory import DataFactoryManagementClient
from azure.storage.blob import BlobServiceClient


from common.utils.common_utils import (
    get_vs_query,
    timeit,
    get_metadata_lookup,
    get_space_config_info,
    save_to_blob_storage,
    get_from_blob_storage,
)


# List of functional attributes that should NOT be prefixed (update as needed)
FUNCTIONAL_ATTRIBUTES = [
    "requirement_id_new", "requirement_id_old", "requirement_new", "requirement_base",
    "requirement_new_tags", "requirement_base_tags", "in_context_similarity_score", "category",
    "topK", "Heading", "Linked_Internal_Requirement_Path", "Linked_Internal_Requirement_URL",
    "Linked_Internal_Requirement_DoorsUUID", "Stakeholder_Requirement_Path", "Stakeholder_Requirement_URL",
    "Stakeholder_Requirement_DoorsUUID"
]


# Utility to add 'RSA_' prefix to non-functional columns
def add_rsa_prefix_to_columns(df):
    new_columns = []
    for col in df.columns:
        if col not in FUNCTIONAL_ATTRIBUTES and not col.startswith("RSA_"):
            new_columns.append(f"RSA_{col}")
        else:
            new_columns.append(col)
    df.columns = new_columns
    return df

  
  # Utility to recursively replace NaN/None with 'N/A' in API responses
def clean_nan_none(obj):
    """
    Recursively replace all NaN and None values in dicts/lists with 'N/A'.
    Args:
        obj: The object to clean (dict, list, or primitive)
    Returns:
        The cleaned object with all NaN/None replaced by 'N/A'.
    """
    if isinstance(obj, dict):
        return {k: clean_nan_none(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_nan_none(v) for v in obj]
    elif obj is None:
        return "N/A"
    elif isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return "N/A"
    else:
        return obj


def filter_invalid_requirements(
    requirements: list[dict], requirement_column: str
) -> tuple[list[dict], int, int]:
    """
    Filter out invalid requirement rows from the list.

    Removes rows where the requirement column contains:
    - Blank/empty values
    - NaN, None, null values
    - 'not applicable', 'n/a', 'na' (case insensitive)
    - Only whitespace or gibberish characters (non-alphanumeric except basic punctuation)

    Args:
        requirements (list[dict]): List of requirement dictionaries
        requirement_column (str): The column name containing requirement text

    Returns:
        tuple[list[dict], int, int]:
            - Filtered list of valid requirements
            - Count of original requirements
            - Count of filtered (removed) requirements
    """
    import math

    original_count = len(requirements)
    filtered_reqs = []

    # Define invalid patterns (case insensitive)
    invalid_patterns = [
        "not applicable",
        "n/a",
        "na",
        "null",
        "none",
        "nan",
    ]

    for req in requirements:
        if requirement_column not in req:
            # Skip if column doesn't exist
            continue

        value = req[requirement_column]

        # Check for None, NaN, or empty
        if (
            value is None
            or value == ""
            or (isinstance(value, float) and math.isnan(value))
        ):
            continue

        # Convert to string and strip whitespace
        value_str = str(value).strip().lower()

        # Check for empty after stripping
        if not value_str:
            continue

        # Check for invalid patterns
        if value_str in invalid_patterns:
            continue

        # Check if only gibberish (less than 3 alphanumeric characters)
        alphanumeric_count = sum(c.isalnum() for c in value_str)
        if alphanumeric_count < 3:
            continue

        # Valid requirement, keep it
        filtered_reqs.append(req)

    filtered_count = original_count - len(filtered_reqs)
    logger.info(
        f"Filtered {filtered_count} invalid requirements out of {original_count} total rows. "
        f"Remaining: {len(filtered_reqs)} valid requirements."
    )

    return filtered_reqs, original_count, filtered_count


def highlight_differences(
    words1: list[str], words2: list[str], color1: str = "red", color2: str = "blue"
) -> tuple[str, str]:
    """
    Highlights the differences between two lists of words by wrapping the
    differing words in HTML span tags with specified colors.

    Args:
        words1 (list): The first list of words to compare.
        words2 (list): The second list of words to compare.
        color1 (str, optional): The color to use for highlighting words in
                                words1 that are not in words2. Defaults to "red".
        color2 (str, optional): The color to use for highlighting words in
                                words2 that are not in words1. Defaults to "blue".

    Returns:
        tuple: A tuple containing two strings. The first string is the words
               from words1 with differences highlighted, and the second string is
               the words from words2 with differences highlighted.
    """
    # Initialize lists to store highlighted words
    words1_highlighted = []
    words2_highlighted = []

    # Ensure all elements in both lists are strings for comparison
    words1 = [str(i) for i in words1]
    words2 = [str(i) for i in words2]

    # Highlight words in words1 that are not in words2
    for word1 in words1:
        if word1.lower() not in [
            w.lower() for w in words2
        ]:  # Case-insensitive comparison
            # Wrap the word in an HTML span tag with the specified color
            words1_highlighted.append(f'<span style="color: {color1};">{word1}</span>')
        else:
            # Add the word without highlighting if it exists in both lists
            words1_highlighted.append(word1)

    # Highlight words in words2 that are not in words1
    for word2 in words2:
        if word2.lower() not in [
            w.lower() for w in words1
        ]:  # Case-insensitive comparison
            # Wrap the word in an HTML span tag with the specified color
            words2_highlighted.append(f'<span style="color: {color2};">{word2}</span>')
        else:
            # Add the word without highlighting if it exists in both lists
            words2_highlighted.append(word2)

    # Join the highlighted words into strings and return as a tuple
    return " ".join(words1_highlighted), " ".join(words2_highlighted)


def highlight_string_differences(
    string1: str, string2: str, color1: str = "red", color2: str = "blue"
) -> tuple[str, str]:
    """
    Highlights the differences between two strings by wrapping the differing
    words in HTML tags with specified colors.
    Args:
        string1 (str): The first string to compare.
        string2 (str): The second string to compare.
        color1 (str, optional): The color to use for highlighting differences
                                in the first string. Defaults to "red".
        color2 (str, optional): The color to use for highlighting differences
                                in the second string. Defaults to "blue".
    Returns:
        tuple: A tuple containing two HTML strings with highlighted differences.
               Each string is wrapped in a <div> tag.
    """
    # Split both strings into words using a simple split based on spaces
    words1 = string1.split()
    words2 = string2.split()

    # Use the highlight_differences function to get highlighted
    # versions of the strings
    highlighted_string1, highlighted_string2 = highlight_differences(
        words1, words2, color1, color2
    )

    # No need for `id` attributes, just wrap in a generic <div> or <p> tag
    html_output_1 = f"<div>{highlighted_string1}</div>"
    html_output_2 = f"<div>{highlighted_string2}</div>"

    return html_output_1, html_output_2


def extract_relationship_score(
    raw_output: str, fallback_vector_score: float = 0.5
) -> tuple[list, bool]:
    """
    Extracts the relationship score from the LLM output with robust error handling.

    Args:
        raw_output (str): The raw string output from the LLM containing the relationship score JSON.
        fallback_vector_score (float): The vector similarity score to use as fallback.

    Returns:
        tuple[list, bool]: A tuple containing:
            - A list with a single dict containing relationship and score
            - A boolean indicating if extraction was successful (True) or fallback was used (False)
    """
    # Default fallback response
    fallback_response = [{"relationship": "Related", "score": fallback_vector_score}]

    # Handle None or empty output
    if not raw_output or raw_output is None:
        logger.warning("Relationship LLM output is None or empty, using fallback")
        return fallback_response, False

    try:
        # Clean the output
        cleaned_output = str(raw_output).strip()

        # Try direct JSON parsing first
        try:
            parsed = json.loads(cleaned_output)
            # Validate structure
            if isinstance(parsed, list) and len(parsed) > 0:
                item = parsed[0]
                if (
                    isinstance(item, dict)
                    and "relationship" in item
                    and "score" in item
                ):
                    # Validate relationship type
                    valid_relationships = ["Equivalent", "Contradictory", "Related"]
                    if item["relationship"] not in valid_relationships:
                        logger.warning(
                            f"Invalid relationship type: {item['relationship']}, defaulting to 'Related'"
                        )
                        item["relationship"] = "Related"
                    # Validate and normalize score
                    score = float(item["score"])
                    item["score"] = min(max(score, 0.0), 1.0)
                    logger.debug(f"Successfully parsed relationship score: {parsed}")
                    return parsed, True
        except json.JSONDecodeError:
            pass

        # Try to extract JSON from the output using regex
        json_patterns = [
            r'\[.*?\{.*?"relationship".*?"score".*?\}.*?\]',  # Full JSON array
            r'\{.*?"relationship".*?"score".*?\}',  # Just the object
        ]

        for pattern in json_patterns:
            match = re.search(pattern, cleaned_output, re.DOTALL)
            if match:
                try:
                    json_str = match.group(0)
                    # Wrap in array if needed
                    if not json_str.startswith("["):
                        json_str = f"[{json_str}]"
                    parsed = json.loads(json_str)

                    # Validate and fix structure
                    if isinstance(parsed, list) and len(parsed) > 0:
                        item = parsed[0]
                        if (
                            isinstance(item, dict)
                            and "relationship" in item
                            and "score" in item
                        ):
                            # Validate relationship type
                            valid_relationships = [
                                "Equivalent",
                                "Contradictory",
                                "Related",
                            ]
                            if item["relationship"] not in valid_relationships:
                                item["relationship"] = "Related"
                            # Normalize score
                            item["score"] = min(max(float(item["score"]), 0.0), 1.0)
                            logger.debug(
                                f"Extracted and validated relationship score: {parsed}"
                            )
                            return parsed, True
                except (json.JSONDecodeError, ValueError, KeyError) as e:
                    logger.warning(f"Failed to parse extracted JSON: {e}")
                    continue

        # Try to extract relationship and score separately using regex
        relationship_match = re.search(r'"relationship"\s*:\s*"(\w+)"', cleaned_output)
        score_match = re.search(r'"score"\s*:\s*(\d+\.?\d*)', cleaned_output)

        if relationship_match and score_match:
            relationship = relationship_match.group(1)
            score = min(max(float(score_match.group(1)), 0.0), 1.0)

            # Validate relationship
            valid_relationships = ["Equivalent", "Contradictory", "Related"]
            if relationship not in valid_relationships:
                relationship = "Related"

            result = [{"relationship": relationship, "score": score}]
            logger.debug(f"Reconstructed relationship score from parts: {result}")
            return result, True

        # Log detailed warning if all parsing attempts failed
        logger.warning(
            f"Could not parse relationship score from LLM output: {cleaned_output[:500]}"
        )

    except Exception as e:
        logger.error(f"Unexpected error parsing relationship score: {e}")

    # Return fallback if all attempts failed
    logger.info(f"Using fallback relationship score: {fallback_response}")
    return fallback_response, False


# Custom function to categorize similarity scores
def categorize_similarity(
    similarity_score: float, threshold: float, low_threshold: float
) -> str:
    """
    Categorizes the similarity score into pre-defined categories.

    Args:
        similarity_score (float): The similarity score to categorize.
        threshold (float): The upper threshold for categorization.
        low_threshold (float): The lower threshold for categorization (default: 0.10).

    Returns:
        str: A string representing the category of the similarity score.
            - "Exact Match" for scores >= 1.0
            - "Match" for scores between the threshold (inclusive) and 1.0 (exclusive)
            - "Partial Match" for scores >= low_threshold and < threshold
            - "Different" for scores < low_threshold
    """
    if similarity_score >= 1.0:
        return "Exact Match"
    if threshold <= similarity_score:
        return "Match"
    if similarity_score < low_threshold:
        return "Different"
    return "Partial Match"


def build_prompt(prompt_template_name: str) -> str:
    """
    Builds a prompt string based on the specified template name.

    Args:
        prompt_template_name (str): The name of the prompt template to fetch.

    Returns:
        str: The prompt template string.

    Raises:
        FileNotFoundError: If the prompts.yaml file is not found.
        KeyError: If the specified prompt template name does not exist in the YAML file.
    """
    # Define the path to the prompts.yaml file relative to the current script
    root_pth = Path(__file__).resolve().parent.parent.parent
    prompts_path = root_pth / "prompts.yaml"

    # Check if the prompts.yaml file exists
    if not prompts_path.exists():
        raise FileNotFoundError(f"prompts.yaml not found at {prompts_path}")

    # Open and load the YAML file
    with open(prompts_path, encoding="utf8") as prompts_yaml:
        prompts = yaml.safe_load(prompts_yaml)  # Parse the YAML file into a dictionary

    # Retrieve the specified prompt template from the "PROMPTS" section
    prompt_template = prompts["PROMPTS"][prompt_template_name]

    return prompt_template


def extract_values(
    vs_query_response, tbq_query_response, req_id_column, req_desc_column, threshold
):
    """
    Extracts and processes values from the given query responses.
    Args:
        vs_query_response (dict): The response dictionary containing the context list
            and other relevant data for vector similarity (VS) queries.
        tbq_query_response (dict): The response dictionary containing the table query
            (TBQ) data.
        req_id_column (str): The column name used to extract the requirement ID from
            the TBQ query response.
        req_desc_column (str): The column name used to extract the requirement
            description from the VS query response.
        threshold (float): The minimum cosine similarity score required to process
            inlinks.
    Returns:
        tuple: A tuple containing:
            - tbq_object_id (str): The first object ID extracted from the TBQ query
              response.
            - vs_text (str): The requirement description text extracted from the VS
              query response.
            - cosine_score (float): The cosine similarity score of the VS query
              response.
            - inlinks_dict (dict): A dictionary containing filtered inlinks data. If
              no inlinks are found or the cosine score is below the threshold, the
              dictionary will contain empty values for the specified keys.
    Raises:
        ValueError: If the `context_list` is empty or not found in the
            `vs_query_response`.
    Notes:
        - The `inlinks_dict` is filtered to include only specific keys:
            "Linked_Internal_Requirement_Path", "Linked_Internal_Requirement_URL",
            "Linked_Internal_Requirement_DoorsUUID", "Stakeholder_Requirement_Path",
            "Stakeholder_Requirement_URL", "Stakeholder_Requirement_DoorsUUID".
        - If no inlinks are found or the cosine score is below the threshold, the
          `inlinks_dict` will contain empty strings for these keys.
    """
    # Extract values from vs_query_response
    context_list = vs_query_response.get(env.CONTEXT_LIST, [])
    if not context_list:
        raise ValueError("context_list is empty or not found in vs_query_response")

    vs_item = context_list[0]  # Access the first item in context_list
    vs_text = vs_item[req_desc_column]
    cosine_score = vs_item[env.VS_COSINE_SCORE]
    # Extract values from tbq_query_response
    tbq_object_id = list(tbq_query_response[req_id_column].values())[
        0
    ]  # Extract first Object ID
    # Check if vs_item has inlinks and extract them if present
    inlinks = vs_item.get(env.CONSTANTS_INLINKS, [])
    inlink_keys = env.INLINK_COLUMNS
    if inlinks and cosine_score >= threshold:
        logger.info(f"Inlinks found: {inlinks} for {tbq_object_id}")
        inlinks_dict = {}
        for inlink in inlinks:
            for key, value in inlink.items():
                if key in inlinks_dict:
                    inlinks_dict[key] += f" , \n \n {value}"
                else:
                    inlinks_dict[key] = str(value)
        # Filter the inlinks_dict to include only the specified keys
        inlinks_dict = {
            key: inlinks_dict[key] for key in inlink_keys if key in inlinks_dict
        }
    else:
        inlinks_dict = {key: "" for key in inlink_keys}

    # Return the desired list
    return tbq_object_id, vs_text, cosine_score, inlinks_dict


def extract_similarity_score(
    raw_output: str, fallback_score: float = None
) -> tuple[float, bool]:
    """
    Extracts the similarity score from the LLM output with robust error handling.

    Args:
        raw_output (str): The raw string output from the LLM containing the similarity score.
        fallback_score (float, optional): A fallback score to use if extraction fails.

    Returns:
        tuple[float, bool]: A tuple containing:
            - The similarity score between 0.0 and 1.0 (or fallback if extraction fails)
            - A boolean indicating if extraction was successful (True) or fallback was used (False)
    """
    # Handle None or empty output
    if not raw_output or raw_output is None:
        logger.warning("LLM output is None or empty")
        if fallback_score is not None:
            logger.info(f"Using fallback score: {fallback_score}")
            return fallback_score, False
        return 0.0, False

    try:
        # Clean the output and extract the numerical value
        cleaned_output = str(raw_output).strip()

        # Enhanced regex pattern to match various float formats
        # Matches: 0.95, 1.00, 1.0, 1, 0, 0.5, etc.
        patterns = [
            r"\b(1\.0{1,2}|0\.\d{1,2}|1|0)\b",  # Original pattern
            r"(\d+\.\d+)",  # Any decimal number
            r"Score:\s*(\d+\.?\d*)",  # "Score: 0.95" format
            r"similarity.*?(\d+\.?\d*)",  # "similarity: 0.95" format
        ]

        for pattern in patterns:
            match = re.search(pattern, cleaned_output, re.IGNORECASE)
            if match:
                score = float(match.group(1))
                # Ensure score is within valid range
                normalized_score = min(max(score, 0.0), 1.0)

                # Warn if score was out of range
                if score != normalized_score:
                    logger.warning(
                        f"Score {score} was normalized to {normalized_score}"
                    )

                logger.debug(
                    f"Successfully extracted score: {normalized_score} from output: {cleaned_output[:100]}"
                )
                return normalized_score, True

        # If no pattern matched, log detailed warning
        logger.warning(
            f"Could not extract similarity score from LLM output: {cleaned_output[:200]}"
        )

        # Check if output might be JSON (legacy format)
        if "{" in cleaned_output and "difference" in cleaned_output.lower():
            logger.info(
                "Detected possible JSON format in LLM output - prompt may need updating"
            )

        # Use fallback if provided
        if fallback_score is not None:
            logger.info(f"Using fallback score: {fallback_score}")
            return fallback_score, False

        return 0.0, False

    except Exception as e:
        logger.error(
            f"Error extracting similarity score: {e}, Output: {str(raw_output)[:100]}"
        )
        if fallback_score is not None:
            logger.info(f"Using fallback score due to error: {fallback_score}")
            return fallback_score, False
        return 0.0, False


def build_metadata_filter(
    module_column: str,
    selected_modules: list[str],
    req_id_column: str,
    compare_id: bool,
    requirement_id: str = None,
) -> str:
    """
    Builds a metadata filter string for the vector store query.

    Args:
        module_column (str): The column name for module.
        selected_modules (list[str]): List of selected modules.
        req_id_column (str): The column name for the requirement ID.
        compare_id (bool): When True, adds the requirement ID to the filter.
        requirement_id (str, optional): The ID of the requirement to compare with.

    Returns:
        str: A metadata filter string.
    """

    # Helper function to escape column names that contain quotes
    def escape_column_name(column_name: str) -> str:
        """
        Escapes double quotes in column names by replacing them with escaped quotes.
        Also handles other special characters if needed.
        """
        # Replace double quotes with escaped double quotes
        return column_name.replace('"', '\\"')

    # Escape column names to handle quotes properly
    escaped_module_column = escape_column_name(module_column)
    escaped_req_id_column = escape_column_name(req_id_column)

    # Build the module filter part
    if len(selected_modules) > 1:
        # Escape module values as well
        escaped_modules = [m.replace("'", "\\'") for m in selected_modules]
        module_filter = f"{escaped_module_column}={str(escaped_modules)}"  # converting with str , for a list of modules to induce single quotes
    else:
        # Escape single quotes in module value
        escaped_module = selected_modules[0].replace("'", "\\'")
        module_filter = f"{escaped_module_column}='{escaped_module}'"

    # Add requirement ID filter if requested
    if compare_id and requirement_id:
        # Check if requirement_id is a numeric value (integer)
        # If it's numeric, don't add quotes; if it's a string, add single quotes
        if requirement_id.isdigit():
            req_filter = f" & {escaped_req_id_column}={requirement_id}"
        else:
            # Escape single quotes in requirement_id
            escaped_req_id = requirement_id.replace("'", "\\'")
            req_filter = f" & {escaped_req_id_column}='{escaped_req_id}'"
        return module_filter + req_filter

    return module_filter


def _determine_effective_space_config(
    req_vs_ids: list[str], space_config: dict
) -> tuple[list[str], str, str]:
    """
    Determines the effective space configuration based on req_vs_ids length and model consistency.

    Logic:
    - If len(req_vs_ids) == 1: Use single req_vs_id, proceed normally
    - If len(req_vs_ids) > 1 and all model_ids are same: Use all req_vs_ids, proceed normally
    - If len(req_vs_ids) > 1 and model_ids differ: Use only first req_vs_id to avoid conflicts

    Args:
        req_vs_ids (list[str]): List of requirement vector store IDs
        space_config (dict): Space configuration mapping from get_space_config_info

    Returns:
        tuple[list[str], str, str]: (effective_req_vs_ids, model_id, vs_col)
    """
    if not req_vs_ids:
        logger.warning("No req_vs_ids provided, using defaults")
        return [], env.RSA_EMB_MODEL, "text"

    if not space_config:
        logger.warning("No space configuration available, using defaults")
        return req_vs_ids, env.RSA_EMB_MODEL, "text"

    # Get all model_ids from space_config (these are project-based, not req_vs_ids-based)
    all_configs = list(space_config.values())
    if not all_configs:
        logger.warning("No configurations found in space_config, using defaults")
        return req_vs_ids, env.RSA_EMB_MODEL, "text"

    # Extract all unique model_ids from the space configuration
    model_ids = [config["model_id"] for config in all_configs]
    unique_models = set(model_ids)

    # Use the first configuration for model_id and vs_col
    first_config = all_configs[0]

    # Case 1: Single req_vs_id - use it directly
    if len(req_vs_ids) == 1:
        logger.info(
            f"Single req_vs_id {req_vs_ids[0]}: using model_id={first_config['model_id']}, vs_col={first_config['vs_col']}"
        )
        return req_vs_ids, first_config["model_id"], first_config["vs_col"]

    # Case 2: Multiple req_vs_ids and all project model_ids are the same - use all req_vs_ids
    if len(unique_models) == 1:
        logger.info(
            f"Multiple req_vs_ids with consistent project model_id={first_config['model_id']}: using all {len(req_vs_ids)} req_vs_ids"
        )
        return req_vs_ids, first_config["model_id"], first_config["vs_col"]

    # Case 3: Multiple req_vs_ids and project model_ids differ - use only first req_vs_id to avoid conflicts
    logger.warning(
        f"Multiple req_vs_ids with different project model_ids {list(unique_models)}: using only first req_vs_id {req_vs_ids[0]} with model_id={first_config['model_id']}"
    )
    return [req_vs_ids[0]], first_config["model_id"], first_config["vs_col"]


@timeit
async def get_fewshots(
    req: str,
    req_vs_ids: list[str],
    selected_modules: list[str],
    module_column: str,
    uc_id: str,
    top_k: int,
    req_id_column: str,
    token: str,
    compare_id: bool = False,
    requirement_id: str = None,
    additional_text: Optional[str] = "",
) -> dict:
    """
    Fetches few-shot examples from a requirement vector store.

    Args:
        req (str): The requirement query.
        req_vs_ids (list[str]): The requirement vector store IDs.
        selected_modules (list[str]): List of selected modules.
        module_column (str): The column name for module.
        uc_id (str): The use case ID.
        top_k (int): The number of top results to fetch.
        req_id_column (str): The column name for the requirement ID in the vector store.
        compare_id (bool, optional): When True, adds the requirement ID to the metadata filter. Defaults to False.
        requirement_id (str, optional): The ID of the requirement to compare with. Required if compare_id is True.

    Returns:
        dict: A dict containing the vector store query response.

    Raises:
        HTTPException: If there is an error fetching the vector store query or table query.
    """
    logger.info("Fetching fewshots")

    # Get space configuration for modelId and vsCol (available for all branches)
    space_config = await get_space_config_info(uc_id, token)

    # Determine model_id, vs_col, and effective_req_vs_ids based on the logic
    effective_req_vs_ids, model_id, vs_col = _determine_effective_space_config(
        req_vs_ids, space_config
    )

    if effective_req_vs_ids:
        # Log the vector store IDs (original and effective)
        logger.info(f"Original req_vs_ids -->{req_vs_ids}")
        logger.info(f"Effective req_vs_ids (after logic) -->{effective_req_vs_ids}")
        vs_query_response = None
        try:

            # Extract module names from full paths (take part after last '/')
            module_names = []
            for module in selected_modules:
                if isinstance(module, str) and "/" in module:
                    module_name = module.split("/")[-1]  # Get the part after last '/'
                    module_names.append(module_name)
                else:
                    module_names.append(module)  # Keep as-is if no '/' found

            metadata_filter = build_metadata_filter(
                module_column,
                module_names,
                req_id_column,
                compare_id,
                requirement_id,
            )

            vs_query_response = await get_vs_query(
                uc_id=uc_id,
                question=req + "\n" + additional_text,
                top_k=top_k,
                space_ids=effective_req_vs_ids,
                bm25_flag=False,
                fetch_k=top_k,
                metadata_filter=metadata_filter,
                model_id=model_id,
                vs_col=vs_col,
                token=token,
            )
        except HTTPException as e:
            # Log and raise an HTTPException if fetching the vector store query fails
            logger.exception(f"No requirements with same id found , with error \n: {e}")

        if not vs_query_response:
            logger.warning(
                f"No similar requirements with same requirement ID({requirement_id}) found in vector store"
            )
            try:
                # Extract module names from full selected_modules for fallback case
                fallback_module_names = []
                for module in selected_modules:
                    if isinstance(module, str) and "/" in module:
                        module_name = module.split("/")[
                            -1
                        ]  # Get the part after last '/'
                        fallback_module_names.append(module_name)
                    else:
                        fallback_module_names.append(
                            module
                        )  # Keep as-is if no '/' found

                # Fetch similar requirements chunks from requirement vector store without ID mapping.
                vs_query_response = await get_vs_query(
                    uc_id=uc_id,
                    question=req + "\n" + additional_text,
                    top_k=top_k,
                    space_ids=effective_req_vs_ids,
                    bm25_flag=False,
                    fetch_k=top_k,
                    metadata_filter=build_metadata_filter(
                        module_column,
                        fallback_module_names,
                        req_id_column,
                        False,
                        requirement_id,
                    ),
                    model_id=model_id,
                    vs_col=vs_col,
                    token=token,
                )
            except HTTPException as e:
                # Log and raise an HTTPException if fetching the vector store query fails
                logger.exception(f"Error fetching vector store query: {e}")
                raise HTTPException(
                    status_code=e.status_code,
                    detail=str(e),
                ) from e

        logger.info(
            f"Retrieved top-{top_k} similar requirements from requirement vector store"
        )

        # Return the responses from the vector store
        return vs_query_response

    # Log and raise an HTTPException if no vector store IDs are provided
    error_msg = "requirement/Req vector stores not present"
    logger.exception(error_msg)
    raise HTTPException(
        status_code=500,
        detail=error_msg,
    )


async def get_dynamic_rank_by_uc_id(uc_id: str, token: str) -> int:
    """
    Get the dynamic rank based on use case ID.

    Steps:
    1. Look up use_case_config table with filter id={uc_id} and return use_case_name_id
    2. Look up use_case_metadata table with filter id={use_case_name_id} and return name
    3. If name is "RSA SYS.1" then return SYS_1_RANK, else return SYS_2_RANK

    Args:
        uc_id (str): The use case ID.
        token (str): Bearer token for authentication (REQUIRED).

    Returns:
        int: The dynamic rank (SYS_1_RANK or SYS_2_RANK).

    Raises:
        HTTPException: If there is an error fetching metadata or if the use case is not found.
    """
    try:
        # Step 1: Get use_case_name_id from use_case_config table
        use_case_name_id = await get_metadata_lookup(
            table_name=env.USECASE_CONFIG_TABLE,
            filter_condition=f"id='{uc_id}'",
            return_column="use_case_name_id",
            token=token,
        )

        if not use_case_name_id:
            logger.error(f"use_case_name_id not found for uc_id: {uc_id}")
            raise HTTPException(
                status_code=404, detail=f"Use case name ID not found for uc_id: {uc_id}"
            )

        # Step 2: Get name from use_case_metadata table
        use_case_name = await get_metadata_lookup(
            table_name=env.USECASE_METADATA_TABLE,
            filter_condition=f"id='{use_case_name_id}'",
            return_column="name",
            token=token,
        )

        if not use_case_name:
            logger.error(
                f"Use case name not found for use_case_name_id: {use_case_name_id}"
            )
            raise HTTPException(
                status_code=404,
                detail=f"Use case name not found for use_case_name_id: {use_case_name_id}",
            )

        # Step 3: Determine rank based on use case name
        if use_case_name == env.USECASE_RSA_SYS_1:
            logger.info(
                f"Use case '{use_case_name}' mapped to SYS_1_RANK: {env.SYS_1_RANK}"
            )
            return env.SYS_1_RANK
        else:
            logger.info(
                f"Use case '{use_case_name}' mapped to SYS_2_RANK (default): {env.SYS_2_RANK}"
            )
            return env.SYS_2_RANK

    except HTTPException as e:
        logger.exception(
            f"HTTPException in get_dynamic_rank_by_uc_id for uc_id {uc_id}: {e}"
        )
        raise e
    except Exception as e:
        logger.exception(
            f"Unexpected error in get_dynamic_rank_by_uc_id for uc_id {uc_id}: {e}"
        )
        raise HTTPException(
            status_code=500, detail=f"Error retrieving dynamic rank for uc_id: {uc_id}"
        ) from e


async def convert_project_name_to_space_id(
    uc_id: str, project_name: str, token: str
) -> dict:
    """
    Convert a project name to a space ID.

    This asynchronous function retrieves the space ID associated with a given project name
    and use case ID. It performs several metadata lookups to achieve this.

    Args:
        uc_id (str): The use case ID.
        project_name (str): The name of the project.
        token (str): Bearer token for authentication (REQUIRED).

    Returns:
        space_idS: A dictionary containing the space ID.

    Raises:
        HTTPException: If there is an error fetching metadata or if the project name is not found.
    """
    try:
        # Get dynamic rank based on use case ID
        dynamic_rank = await get_dynamic_rank_by_uc_id(uc_id, token)

        # Fetch the phase ID using the dynamic rank
        phase_id = await get_metadata_lookup(
            env.PHASES_TABLE_NAME,
            filter_condition=f"rank={dynamic_rank}",
            return_column="id",
            token=token,
        )
    except HTTPException as e:
        # Log and raise an HTTPException if fetching the phase ID fails
        logger.exception(f"Error fetching metadata for project {project_name}: {e}")
        raise HTTPException(
            status_code=e.status_code,
            detail=f"Error fetching metadata for project {project_name}",
        ) from e

    try:
        # Fetch the configuration constants for the given use case ID
        config_constants = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.CONSTANTS,
            token=token,
        )
        base_project = config_constants.get(env.BASE_PROJECT, "")
        base_project_node_id = None

        # Find the node ID for the given project name
        for project in base_project:
            if project.get(env.BASE_PROJECT_NAME) == project_name:
                base_project_node_id = project.get(env.ID)
                break

        if not base_project_node_id:
            # Raise an HTTPException if the project name is not found
            raise HTTPException(
                status_code=404,
                detail=f"Project name {project_name} not found in base projects.",
            )
    except HTTPException as e:
        # Log and raise an HTTPException if fetching the configuration constants fails
        logger.error(f"Error: {e} in get_modules function")
        # If this is specifically about project not found, preserve that message
        if "not found in base projects" in str(e.detail):
            raise e
        raise HTTPException(
            status_code=e.status_code,
            detail=f"Error fetching metadata for project {project_name}",
        ) from e

    try:
        # Fetch the space ID for the given node ID and phase ID
        space_id = await get_metadata_lookup(
            env.CC_SPACE_METADATA_TABLE_NAME,
            filter_condition=f"{env.CC_SPACE_METADATA_NODE_ID}='{base_project_node_id}'&{env.CC_SPACE_METADATA_PHASE_ID}='{phase_id}'",
            return_column=env.ID,
            token=token,
        )
        return space_id
    except HTTPException as e:
        # Log and raise an HTTPException if fetching the space ID fails
        logger.exception(f"Error fetching metadata for project {project_name}: {e}")
        raise HTTPException(
            status_code=e.status_code,
            detail=f"Error fetching metadata for project {project_name}",
        ) from e


def generate_html_table(df: pd.DataFrame) -> str:
    """
    Generate an HTML table from a DataFrame with Bosch styling.

    This function creates an HTML table with Bosch-specific styling from a pandas DataFrame.
    It handles highlighting differences in text, formats special columns, and applies
    Bosch's design standards.

    Args:
        df (pd.DataFrame): The DataFrame containing the data to display in the HTML table.

    Returns:
        str: A string containing the complete HTML document with the styled table.
    """
    logger.info("Creating styled HTML report")

    # Replace NaN with 'N/A' and add 'RSA_' prefix to non-functional columns before rendering
    df = df.fillna("N/A")
    df = add_rsa_prefix_to_columns(df)

    # HTML template with Bosch styling
    html_str = """<html>
    <head>
      <style>        table {
          font-family: boschsans, Helvetica Neue, Helvetica, Arial, sans-serif;
          font-size: 13px;
          width: 100%;
          border-collapse: separate;
          border-spacing: 0;
        }
        th, td {
          padding: 10px;
          border-bottom: 1px solid #e5e7eb;
          text-align: left;
        }
        th {
          background-color: #f9fafb;
        }
        tr {
          margin-bottom: 5px;  /* Add space between rows */
        }
        tr td {
          vertical-align: baseline;
        }
        /* Add additional space between rows */
        tbody tr:not(:last-child) {
          border-bottom: 5px solid white;
        }
        span.highlight-red {
          color: red;
        }
        span.highlight-blue {
          color: blue;
        }
      </style>
    </head>
    <body>
      <table id="tableToDownload" role="table" class="p-datatable-table">
        <thead role="rowgroup" class="p-datatable-thead">
          <tr>
"""

    # Add column headers
    for col in df.columns:
        html_str += f'            <th style="width: 20%;">{col}</th>'

    html_str += """          </tr>
        </thead>
        <tbody role="rowgroup" class="p-datatable-tbody">
"""
    # Add rows with data
    for idx, (_, row) in enumerate(df.iterrows()):  # Add class for row spacing
        html_str += '          <tr style="height: 46px;" class="data-row">'
        for col in df.columns:
            cell_value = row[col]
            # Check if cell contains HTML (for highlighted text)
            if isinstance(cell_value, str) and ("<span" in cell_value):
                # If the cell already has HTML formatting, use it directly
                html_str += f"            <td>{cell_value}</td>"
            elif isinstance(cell_value, str) and (
                "requirement_new_tags" in col or "requirement_base_tags" in col
            ):
                # For tag columns, wrap content in div
                html_str += f"            <td><div>{cell_value}</div></td>"
            else:
                # Regular cell content
                html_str += f"            <td>{cell_value}</td>"
        html_str += "          </tr>"

    html_str += """        </tbody>
      </table>
    </body>
</html>"""

    # Remove newlines for consistent formatting
    html_str = html_str.replace("\n", "")

    return html_str


@timeit
async def read_and_filter_blob_requirements(
    uc_id: str, user_name: str, column_mapping: dict
) -> tuple[str, dict]:
    """
    Read requirements from blob storage, filter invalid entries, and save filtered data back.

    This function encapsulates the complete workflow of:
    1. Reading current requirements file from blob storage
    2. Filtering out invalid/empty requirements
    3. Saving filtered data back to blob storage

    Args:
        uc_id (str): The use case ID
        user_name (str): The authenticated user name
        column_mapping (dict): Mapping of requirement columns to file columns

    Returns:
        tuple[str, dict]: (current_file_path, filtering_stats)
            - current_file_path: Path to the file to use for processing (filtered if needed)
            - filtering_stats: Dictionary with filtering statistics

    Raises:
        HTTPException: If there is an error reading from or writing to blob storage
    """
    try:
        # Fetch the current file path from blob storage
        current_file_path = await fetch_current_file_path(uc_id, user_name)
        logger.info(f"Current file path from blob storage: {current_file_path}")

        # Read requirements data using centralized blob reader
        requirements_data = await get_from_blob_storage(
            uc_id, user_name, current_file_path
        )
        logger.info(f"Downloaded file with {len(requirements_data)} requirements")

        # Get the requirement column name from column_mapping
        requirement_column = column_mapping.get(env.REQUIREMENT)

        if not requirement_column:
            logger.warning(
                "No 'requirement_description' found in column_mapping. Skipping filtering."
            )
            return current_file_path, {
                "original_count": len(requirements_data),
                "filtered_count": 0,
                "valid_count": len(requirements_data),
                "filtering_applied": False,
            }

        # Filter invalid requirements
        filtered_data, original_count, filtered_count = filter_invalid_requirements(
            requirements_data, requirement_column
        )

        # Save filtered data back to blob storage if any filtering occurred
        if filtered_count > 0:

            await save_to_blob_storage(filtered_data, current_file_path)
            logger.info(
                f"Filtered file saved to blob storage: {current_file_path}. "
                f"Removed {filtered_count} invalid rows, kept {len(filtered_data)} valid rows."
            )
            current_file_path = current_file_path

        return current_file_path, {
            "original_count": original_count,
            "filtered_count": filtered_count,
            "valid_count": len(filtered_data),
            "filtering_applied": filtered_count > 0,
        }

    except Exception as e:
        logger.error(f"Error in read_and_filter_blob_requirements: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error processing requirements file: {str(e)}"
        ) from e


async def trigger_adf_requirements_pipeline(
    uc_id: str,
    modules: str,
    threshold: float,
    base_projects: str,
    attributes: str,
    lower_threshold: float,
    compare_id: bool,
    user_name: str,
    user_id: str,
    gb_bu_list: list[dict],
    top_k: int,
    adf_client: DataFactoryManagementClient,
    column_mapping: dict,
    override_import_tags: dict,
    token: str,
    attribute_values: Optional[str] = None,
    project_name: Optional[str] = None,
):
    """
    Triggers an Azure Data Factory pipeline for requirements processing.

    This function performs the following steps:
    1. Reads and filters requirements file from Azure Blob Storage
    2. Prepares the parameters required for the Data Factory pipeline
    3. Triggers the Azure Data Factory pipeline using the provided DataFactoryManagementClient
    4. Returns the pipeline run ID for tracking the execution status.

    Args:
        uc_id (str): The use case ID.
        modules (str): JSON string of module names.
        threshold (float): Similarity threshold value.
        base_projects (str): JSON string of base project names.
        attributes (str): JSON string of attributes.
        lower_threshold (float): Lower threshold value.
        compare_id (bool): Boolean flag for ID comparison.
        user_name (str): The authenticated user name.
        top_k (int): Number of top results to return.
        adf_client (DataFactoryManagementClient): The Azure Data Factory client.
        column_mapping (dict): Mapping of requirement columns to file columns (required).
        token (str): Bearer token for authentication (REQUIRED).
        attribute_values (Optional[str]): JSON string of attribute values.
        project_name (Optional[str]): Project name.

    Returns:
        str: The pipeline run ID.

    Raises:
        Exception: If pipeline trigger fails.
    """
    try:
        # Read, filter, and get statistics for requirements data
        # try:
        #     current_file_path, filtering_stats = (
        #         await read_and_filter_blob_requirements(
        #             uc_id, user_name, column_mapping
        #         )
        #     )
        # except HTTPException:
        #     logger.warning(
        #         "Error reading/filtering requirements file. Proceeding with original file."
        #     )
        current_file_path = await fetch_current_file_path(uc_id, user_name)
        # filtering_stats = {
        #     "original_count": 0,
        #     "filtered_count": 0,
        #     "valid_count": 0,
        #     "filtering_applied": False,
        # }

        # Convert the parameters to pipeline parameters format
        # Following the same pattern as the equations pipeline but with our parameters
        parameters = {
            "ucId": uc_id,
            "modules": modules,  # Already JSON string
            "baseProjects": base_projects,  # Already JSON string
            "threshold": threshold,
            "lowerThreshold": lower_threshold,
            "topK": top_k,
            "attributes": attributes,  # Already JSON string
            "attributeValues": attribute_values if attribute_values else "null",
            "compareId": 1 if compare_id else 0,
            "projectName": project_name if project_name else "null",
            "current_file_path": current_file_path,
            "column_mapping": column_mapping,
            "userId": user_id,
            "gbBuList": (gb_bu_list),
            "override_import_tags": override_import_tags,
            "token": token,
        }

        logger.info(f"Pipeline parameters: {parameters}")

        # Get the pipeline name from environment variables

        # Run pipeline with parameters
        run_response = adf_client.pipelines.create_run(
            env.AZURE_RESOURCE_GROUP,
            env.AZURE_DATA_FACTORY_NAME,
            env.PIPELINE_NAME,
            parameters=parameters,
        )

        # Get the pipeline run ID
        pipeline_run_id = run_response.run_id

        logger.info(
            f"Requirements Pipeline triggered successfully for uc_id: {uc_id}, user: {user_name}, run_id: {pipeline_run_id}"
        )
        return pipeline_run_id

    except HTTPException:
        # Re-raise HTTPExceptions as-is (like validation errors)
        raise
    except Exception as e:
        logger.error(f"Error triggering requirements pipeline: {str(e)}")
        raise Exception(f"Failed to trigger requirements pipeline: {str(e)}") from e


@timeit
async def fetch_current_file_path(ucid: str, user: str) -> str:
    """
    Retrieve the 'current file' for the given UCID and user from Azure Blob Storage.
    Priority rule in a single loop:
    - Prefer files that are NOT DOORS uploads (filename does not end with '_doors')
    - If only DOORS upload exists, use it
    Args:
        ucid (str): Use case ID
        user (str): User identifier
    Returns:
        dict: The selected blob name
    """
    try:
        # Initialize Blob Service Client
        blob_service_client = BlobServiceClient.from_connection_string(
            env.AZURE_BLOB_CONNECTION_STRING
        )
        container_client = blob_service_client.get_container_client(
            env.AZURE_BLOB_CONTAINER_NAME
        )

        prefix = f"{ucid}_{user}_current_file"
        blobs = list(container_client.list_blobs(name_starts_with=prefix))

        chosen_blob_name = None
        doors_blob_name = None

        # Single loop to select blob
        for blob in blobs:
            if blob.name.endswith("_doors.json") or "_doors" in blob.name:
                doors_blob_name = blob.name  # Keep DOORS as fallback
            else:
                chosen_blob_name = blob.name  # Prefer non-DOORS
                break  # stop at first valid UI upload

        # If no UI upload found, fallback to DOORS upload
        if not chosen_blob_name and doors_blob_name:
            chosen_blob_name = doors_blob_name

        if not chosen_blob_name:
            raise HTTPException(
                status_code=404,
                detail=f"No 'current file' found for ucid {ucid} and user {user}",
            )

        logger.info(f"Selected 'current file' blob: {chosen_blob_name}")
        return chosen_blob_name

    except Exception as e:
        logger.error(f"Error fetching blob name: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error fetching blob name: {str(e)}"
        )


async def check_valid_ucid(uc_id: str, token: str) -> bool:
    """
    Validate if a given UCID exists in the system by checking the UC_CONFIG_TABLE.

    Args:
        uc_id (str): The use case ID to validate.
        token (str): The bearer token for authentication.

    Returns:
        bool: True if UCID exists, False otherwise.

    Raises:
        HTTPException: If there is an error while validating the UCID.
    """
    try:
        logger.info(f"Validating UCID: {uc_id}")

        # Check if UCID exists by querying UC_CONFIG_TABLE
        node_id = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.ID,
            token=token,
        )

        if node_id:
            logger.info(f"UCID {uc_id} is valid.")
            return True
        else:
            logger.warning(f"UCID {uc_id} is not valid.")
            return False

    except ValueError as e:
        logger.warning(f"UCID {uc_id} is not valid: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Error validating UCID {uc_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error validating UCID: {str(e)}",
        )


def attribute_values_mapping(
    similar_requirement_output: dict, attribute_values: list[dict]
) -> dict:
    """
    Replace old values with new values in the output JSON.

    Args:
        similar_requirement_output (dict): Original output JSON.
        attribute_values (list[dict]): List of attribute value replacements.

    Returns:
        dict: Modified output JSON with values replaced.
    """
    for attr_value_group in attribute_values:
        attribute = attr_value_group.get("attribute", "")

        # Check if the attribute exists
        if attribute in similar_requirement_output:
            current_value = str(similar_requirement_output[attribute])

            # Extract and replace the value only if the attribute exists
            values = attr_value_group.get("values", [])
            for value_pair in values:
                original_value = str(value_pair.get("originalValue", ""))

                # Check if the current value matches the original value
                if current_value == original_value:
                    # Extract the new value only when needed
                    new_value = str(value_pair.get("newValue", ""))
                    similar_requirement_output[attribute] = new_value
                    break

    return similar_requirement_output


@overload
def validate_and_parse_param(
    param: Optional[str],
    param_name: str,
    allow_csv: bool = True,
    return_as_string: bool = True,
) -> Optional[str]: ...


@overload
def validate_and_parse_param(
    param: Optional[str],
    param_name: str,
    allow_csv: bool = True,
    returSn_as_string: bool = True,
) -> Optional[str]: ...


@overload
def validate_and_parse_param(
    param: Optional[str],
    param_name: str,
    allow_csv: bool = True,
    return_as_string: bool = False,
) -> Union[Any, list, str, None]: ...


def validate_and_parse_param(
    param: Optional[str],
    param_name: str,
    allow_csv: bool = True,
    return_as_string: bool = True,
) -> Union[str, Any, list, None]:
    """
    Validates, parses, and optionally converts a string parameter as JSON, Python literal, or comma-separated values.
    Returns the parsed object as a string (if return_as_string=True) or original type, or raises HTTPException on failure.
    """

    logger = globals().get("logger")
    if param and isinstance(param, str) and param.strip():
        try:
            parsed = json.loads(param)
            return (
                json.dumps(parsed)
                if return_as_string and isinstance(parsed, list)
                else (str(parsed) if return_as_string else parsed)
            )
        except json.JSONDecodeError as e:
            if logger:
                logger.warning(
                    f"{param_name}: JSON parsing failed: {e}, trying ast.literal_eval"
                )
            try:
                parsed = ast.literal_eval(param)
                return (
                    json.dumps(parsed)
                    if return_as_string and isinstance(parsed, list)
                    else (str(parsed) if return_as_string else parsed)
                )
            except (ValueError, SyntaxError) as e:
                if allow_csv:
                    if logger:
                        logger.warning(
                            f"{param_name}: Both JSON and literal_eval parsing failed: {e}, trying comma-separated parsing"
                        )
                    try:
                        parsed_list = [
                            item.strip() for item in param.split(",") if item.strip()
                        ]
                        if parsed_list:
                            if logger:
                                logger.info(
                                    f"{param_name}: Successfully parsed as comma-separated list: {parsed_list}"
                                )
                            return (
                                json.dumps(parsed_list)
                                if return_as_string
                                else parsed_list
                            )
                        else:
                            raise ValueError(
                                "Empty list after parsing comma-separated values"
                            )
                    except Exception as csv_error:
                        if logger:
                            logger.error(
                                f"{param_name}: All parsing methods failed. CSV error: {csv_error}"
                            )
                        raise HTTPException(
                            status_code=400,
                            detail=f"Invalid format for {param_name} parameter. Expected JSON array or comma-separated string. Input was: {param[:100]}...",
                        )
                else:
                    if logger:
                        logger.error(
                            f"{param_name}: Both JSON and literal_eval parsing failed: {e}"
                        )
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid format for {param_name} parameter: {str(e)}. Input was: {param[:100]}...",
                    )
    return (
        param
        if not return_as_string or param is None
        else (str(param) if param else None)
    )

