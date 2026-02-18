import json
from typing import List, Optional, cast
import pandas as pd
from datetime import datetime
from fastapi import HTTPException, UploadFile
from fastapi.responses import StreamingResponse, JSONResponse
from loguru import logger
from core.config.environment import env
import re
import asyncio
from azure.storage.blob import BlobServiceClient

from common.utils.common_utils import (
    get_space_file,
    timeit,
    get_table_query,
    get_llm_query,
    get_metadata_lookup,
    get_from_blob_storage,
    setup_adf_client,
    get_pipeline_progress,
    log_user_data,
    save_to_blob_storage,
)
from services.user_flow.user_flow_services import (
    get_fewshots,
    extract_values,
    build_prompt,
    extract_similarity_score,
    extract_relationship_score,
    categorize_similarity,
    highlight_string_differences,
    convert_project_name_to_space_id,
    trigger_adf_requirements_pipeline,
    check_valid_ucid,
    attribute_values_mapping,
    validate_and_parse_param,
    filter_invalid_requirements,
    clean_nan_none,
)


@timeit
async def handle_get_base_projects(uc_id: str, token: str):
    """
    Handle the retrieval of base projects for a given user configuration ID.

    Args:
        uc_id (str): The user configuration ID.
        token (str): Bearer token for authentication (REQUIRED).

    Returns:
        dict: A dictionary containing the base projects if successful.

    Raises:
        HTTPException: If there is an error while fetching the user configuration.
    """
    try:
        # Fetch metadata constants for the given user configuration ID
        config_constants = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.CONSTANTS,
            token=token,
        )
    except HTTPException as e:
        # Log and raise an error if metadata lookup fails
        logger.error(f"Error: {e} in get_base_projects function")
        raise HTTPException(
            status_code=e.status_code,
            detail="Error while fetching metadata.",
        ) from e

    # Extract base projects from the configuration constants
    base_projects = config_constants.get(env.BASE_PROJECT, [])
    if not base_projects:
        # Log and raise an error if no base projects are found
        logger.exception("Base projects list is empty")
        raise HTTPException(
            status_code=400,
            detail="No base projects.",
        )

    # Extract project names from the base projects list
    base_projects = [project["name"] for project in base_projects]
    return clean_nan_none({"base_projects": base_projects})


@timeit
async def handle_get_modules(uc_id: str, base_project: List[str], token: str):
    """
    Handles the retrieval of modules for a given use case and base projects.

    Args:
        uc_id (str): The use case ID.
        base_project (List[str]): The list of base project names.
        token (str): Bearer token for authentication (REQUIRED).

    Returns:
        dict: A dictionary containing a list of unique modules if successful.

    Raises:
        HTTPException: If there is an error during the retrieval of project space ID,
                       metadata lookup, or table query.
    """
    all_modules = []

    # Fetch metadata constants for the given use case ID (once for all projects)
    try:
        config_constants = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.CONSTANTS,
            token=token,
        )
    except HTTPException as e:
        logger.error(f"Error: {e} in get_modules function")
        raise HTTPException(
            status_code=e.status_code,
            detail="Error while fetching metadata.",
        )

    # Extract the column name for modules from the configuration constants
    module_column = config_constants.get(env.CONSTANTS_MODULE_COLUMN, "")

    # Process each base project
    for project in base_project:
        try:
            # Convert the base project name to its corresponding project space ID
            project_space_id = await convert_project_name_to_space_id(
                uc_id=uc_id, project_name=project, token=token
            )
        except HTTPException as e:
            # Log and continue with next project if one fails
            logger.error(f"Error: {e} in get_modules function for project {project}")
            continue

        try:
            # Query the table to retrieve data for the given project space ID
            modules_data_json = await get_table_query(
                space_id=project_space_id,
                token=token,
                return_columns=[module_column],
            )
        except HTTPException as e:
            # Log and continue with next project if query fails
            logger.error(f"Error: {e} in get_modules function for project {project}")
            continue

        # Process the retrieved data to extract unique module names with project prefix
        project_modules = (
            pd.DataFrame(modules_data_json)
            .dropna(subset=[module_column])[module_column]
            .unique()
            .tolist()
        )

        # Add project prefix to each module
        prefixed_modules = [f"{project}/{module}" for module in project_modules]
        all_modules.extend(prefixed_modules)

    # Return unique modules (remove duplicates while preserving order)
    return clean_nan_none({"modules": list(dict.fromkeys(all_modules))})


@timeit
async def handle_get_attributes(uc_id: str, base_project: List[str], token: str):
    """
    Handle the retrieval of attributes for a given use case ID and base projects.

    This function fetches the configuration for the specified use case ID and then retrieves
    the table data based on the requirement space from the configuration. It returns the
    attributes (columns) of the table data with project prefixes.

    Args:
        uc_id (str): The use case ID for which attributes are to be retrieved.
        base_project (List[str]): The list of base project names.
        token (str): The bearer token for authentication.

    Returns:
        dict: A dictionary containing the attributes (columns) of the table data.

    Raises:
        HTTPException: If there is an error in fetching the use case configuration or the table data.
    """
    all_attributes = []

    # Fetch metadata constants for the given use case ID (once for all projects)
    try:
        config_constants = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.CONSTANTS,
            token=token,
        )
    except HTTPException as e:
        logger.error(f"Error: {e} in handle_get_attributes function")
        raise HTTPException(
            status_code=e.status_code,
            detail="Error while fetching metadata.",
        )

    # Process each base project
    for project in base_project:
        try:
            # Convert the base project name to its corresponding project space ID
            project_space_id = await convert_project_name_to_space_id(
                uc_id=uc_id, project_name=project, token=token
            )
        except HTTPException as e:
            # Log and continue with next project if one fails
            logger.error(f"Error: {e} in get_attributes function for project {project}")
            continue

        try:
            # Query the table to retrieve data for the given project space ID
            table_data_json = await get_table_query(
                space_id=project_space_id,
                token=token,
                filter_conditions="row_id='random_id'",
            )
        except HTTPException as e:
            # Log and continue with next project if query fails
            logger.error(f"Error: {e} in get_attributes function for project {project}")
            continue

        # Extract and collect the list of attributes (columns) excluding specific ones
        project_attributes = [
            col
            for col in pd.DataFrame(table_data_json).columns
            if col
            not in [
                env.TABLE_ROW_ID,
                env.TABLE_ARTIFACT_NAME,
                config_constants[env.CONSTANTS_REQ_ID_COLUMN],
                config_constants[env.CONSTANTS_REQ_COLUMN],
                env.CONSTANTS_INLINKS,
            ]
        ]

        # Add project prefix to each attribute
        prefixed_attributes = [f"{project}/{attr}" for attr in project_attributes]
        all_attributes.extend(prefixed_attributes)

    # Return unique attributes (remove duplicates while preserving order)
    return clean_nan_none({"attributes": list(dict.fromkeys(all_attributes))})


@timeit
async def handle_get_attribute_values(
    uc_id: str, base_project: List[str], attributes: List[str], token: str
):
    """
    Handle the retrieval of attribute values for a given use case ID and base projects.

    This function fetches the configuration for the specified use case ID and retrieves
    the table data based on the project space ID. It processes the table data to extract
    unique values for the specified attributes across multiple projects.

    Args:
        uc_id (str): The use case ID for which attribute values are to be retrieved.
        base_project (List[str]): The list of base project names.
        attributes (List[str]): A list of prefixed attributes (e.g., "ProjectName/attribute_name")
                                for which values are to be retrieved.
        token (str): The bearer token for authentication.

    Returns:
        dict: A dictionary containing the unique values for each specified prefixed attribute.

    Raises:
        HTTPException: If there is an error in fetching the use case configuration, table data,
                       or project space ID.
    """
    all_attribute_values = {}

    # Initialize the result dictionary with empty lists for each prefixed attribute
    for prefixed_attribute in attributes:
        all_attribute_values[prefixed_attribute] = []

    # Group attributes by project to optimize queries
    project_attributes = {}
    for prefixed_attribute in attributes:
        if "/" in prefixed_attribute:
            # Split on the last slash: everything before is project name, last segment is attribute name
            project_name, attribute_name = prefixed_attribute.rsplit("/", 1)
            if project_name not in project_attributes:
                project_attributes[project_name] = []
            project_attributes[project_name].append(
                (prefixed_attribute, attribute_name)
            )
        else:
            # Handle non-prefixed attributes by trying them on all base projects
            logger.warning(
                f"Non-prefixed attribute '{prefixed_attribute}' will be tried on all base projects"
            )
            for project in base_project:
                prefixed_key = f"{project}/{prefixed_attribute}"
                if project not in project_attributes:
                    project_attributes[project] = []
                project_attributes[project].append((prefixed_key, prefixed_attribute))
                all_attribute_values[prefixed_key] = []

    # Process each project and its specific attributes
    for project_name, attr_list in project_attributes.items():
        try:
            # Convert the base project name to its corresponding project space ID
            project_space_id = await convert_project_name_to_space_id(
                uc_id=uc_id, project_name=project_name, token=token
            )
        except HTTPException as e:
            # Log and continue with next project if one fails
            logger.error(
                f"Error: {e} while fetching space_id for project {project_name}"
            )
            continue

        # Extract just the attribute names (without prefixes) for the query
        query_attributes = [attr_name for _, attr_name in attr_list]

        try:
            # Query the table to retrieve data for the given project space ID
            table_data_json = await get_table_query(
                space_id=project_space_id, token=token, return_columns=query_attributes
            )
        except HTTPException as e:
            # Log and continue with next project if query fails
            logger.error(
                f"Error: {e} in get_attribute_values function for project {project_name}"
            )
            continue

        # Process and collect the attribute values for this project
        for prefixed_attribute, attribute_name in attr_list:
            if attribute_name in table_data_json:
                # Collect unique values for each attribute from this project
                project_values = list(
                    {
                        value
                        for key, values in table_data_json.items()
                        if key == attribute_name  # Ensure the key matches the attribute
                        for value in values.values()
                    }
                )

                # Add values without project prefix (clean values)
                all_attribute_values[prefixed_attribute].extend(project_values)

    # Remove duplicates while preserving order for each attribute and drop None/NaN values
    for prefixed_attribute in all_attribute_values:
        values = all_attribute_values[prefixed_attribute]
        # Filter out None and NaN-like values
        filtered = [v for v in values if v is not None and not pd.isna(v)]
        # Dedupe while preserving order
        all_attribute_values[prefixed_attribute] = list(dict.fromkeys(filtered))

    return clean_nan_none({"attributeValues": all_attribute_values})


@timeit
async def handle_get_requirements_columns(file: UploadFile):
    """
    Handle file upload and extract column names for UI mapping.

    This function reads the uploaded file and returns all available columns
    so the UI can display dropdowns for users to map their columns to
    standard attributes (ID, Description, Additional Description).

    Args:
        file (UploadFile): The uploaded Excel or JSON file.

    Returns:
        dict: A dictionary containing:
            - columns: List of all column names in the file
            - file_type: Type of file (excel or json)
            - row_count: Number of data rows (for validation)
            - mapping_required_for: List of required standard columns

    Raises:
        HTTPException: If an error occurs while processing the file.
    """
    if file.content_type not in [
        "application/json",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ]:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Please upload a JSON or Excel file.",
        )

    columns = []
    file_type = ""
    row_count = 0

    try:
        if (
            file.content_type
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ):
            file_type = "excel"
            # Read Excel file to get column names
            df = pd.read_excel(file.file)
            columns = df.columns.tolist()
            row_count = len(df)

        elif file.content_type == "application/json":
            file_type = "json"
            # Read JSON file to get keys
            file_content = await file.read()
            requirements_json = json.loads(file_content)

            # If it's a list of objects, get keys from first object
            if isinstance(requirements_json, list) and len(requirements_json) > 0:
                columns = list(requirements_json[0].keys())
                row_count = len(requirements_json)
            # If it's a dict of requirements
            elif isinstance(requirements_json, dict):
                # Get keys from first requirement
                if len(requirements_json) > 0:
                    first_key = list(requirements_json.keys())[0]
                    if isinstance(requirements_json[first_key], dict):
                        columns = list(requirements_json[first_key].keys())
                    else:
                        # If values are strings, we'll use the keys as IDs
                        columns = ["ID", "Description"]
                    row_count = len(requirements_json)

    except Exception as e:
        logger.error(f"Error processing file: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")

    # Return column information for UI mapping
    return clean_nan_none({
        "columns": columns,
        "file_type": file_type,
        "row_count": row_count,
        "mapping_required_for": ["ID", "Description", "Additional Description"],
    })


@timeit
async def handle_get_final_similarity(
    requirement_id: str,
    requirement: str,
    uc_id: str,
    modules: list[str],
    threshold: float,
    top_k: int,
    attributes: list[dict],
    attribute_values: Optional[list[dict]],
    base_projects: list[str],
    token: str,
    additional_text: str = "",
    low_threshold: float = 0.1,
    compare_id: bool = False,
):
    """
    Handle the computation of final similarity between a new requirement and existing requirements.
    This asynchronous function processes a request to compute the similarity score between a given
    requirement and existing requirements in the system. It fetches metadata, converts project names
    to space IDs, retrieves few-shot examples, and computes similarity scores using a language model.
    The function now also handles hierarchical numeric prefixes (like "1.4.3.2.7.2") at the start
    of requirements. These prefixes are considered useless for comparison and are stripped
    before evaluating similarity. Only the meaningful part of the requirement is compared.
    - If the meaningful part of the new and old requirement is exactly the same, a similarity score of 1.0 is assigned.
    - Otherwise, the similarity score is computed using the existing LLM/vector similarity logic.
    The function also applies penalties based on differences, categorizes the similarity score, and
    returns a detailed JSON response with similarity details.
    Args:
        requirement_id (str): The unique identifier for the new requirement.
        requirement (str): The text of the new requirement.
        uc_id (str): The use case ID.
        modules (list[str]): List of module names.
        threshold (float): The threshold for categorizing similarity.
        top_k (int): The number of top similar requirements to retrieve.
        attributes (list[dict]): List of attribute mappings.
        attribute_values (Optional[list[dict]]): List of attribute value replacements.
        base_projects (list[str]): List of base project names.
        compare_id (bool, optional): When True, adds the requirement ID to the metadata filter to match exactly that requirement. Defaults to False.
    Returns:
        dict: A JSON response containing similarity details, including:
            - New and old requirement IDs and texts.
            - Similarity score and its category.
            - Highlighted differences between the new and old requirements.
            - Additional attributes and inlinks.
    Raises:
        HTTPException: If any of the following operations fail:
            - Fetching metadata constants.
            - Converting project names to space IDs.
            - Fetching few-shot examples.
            - Querying the language model.
    """
    logger.info(f"Received request for configuration id:{uc_id}")
    try:
        # Fetch metadata constants for the given use case ID
        config_constants = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.CONSTANTS,
            token=token,
        )
    except KeyError as e:
        logger.error(f"KeyError: {e} in handle_get_final_similarity function")
        raise KeyError("The required key for metadata lookup is missing.") from e
    except ValueError as e:
        logger.error(f"ValueError: {e} in handle_get_final_similarity function")
        raise ValueError("Invalid value provided for metadata lookup.") from e

    project_space_ids = []
    for base_project in base_projects:
        try:
            # Convert each base project name to its corresponding project space ID
            project_space_id = await convert_project_name_to_space_id(
                uc_id=uc_id, project_name=base_project, token=token
            )
            project_space_ids.append(project_space_id)
        except AttributeError as e:
            logger.error(
                f"AttributeError: {e} in convert_project_name_to_space_id function for project {base_project}"
            )
            raise AttributeError(
                f"Invalid attribute encountered while processing base project: {base_project}."
            ) from e
        except ValueError as e:
            logger.error(
                f"ValueError: {e} in convert_project_name_to_space_id function for project {base_project}"
            )
            raise ValueError(f"Invalid base project name: {base_project}.") from e
        except HTTPException as e:
            logger.error(
                f"Error: {e} in convert_project_name_to_space_id function for project {base_project}"
            )
            raise HTTPException(
                status_code=400,
                detail=f"Invalid base project name: {base_project}.",
            ) from e
    try:
        # Create a mapping of project names to their attributes
        # This ensures that only project-specific attributes are queried for each project
        project_attribute_mapping = {}
        for attribute in attributes:
            for key in attribute.keys():
                if "/" in key:
                    # Extract project name from the prefixed attribute (e.g., "ProjectA/attribute" -> "ProjectA")
                    project_name, attr_name = key.rsplit("/", 1)
                    if project_name not in project_attribute_mapping:
                        project_attribute_mapping[project_name] = []
                    project_attribute_mapping[project_name].append(key)
                else:
                    # If no project prefix, add to all projects (backward compatibility)
                    for base_project in base_projects:
                        if base_project not in project_attribute_mapping:
                            project_attribute_mapping[base_project] = []
                        project_attribute_mapping[base_project].append(key)

        # Extract extra keys from the attributes list (for backward compatibility)
        extra_keys = [key for attribute in attributes for key in attribute.keys()]
        # Fetch few-shot examples for similarity computation
        vector_store_result = await get_fewshots(
            requirement,
            project_space_ids,
            modules,
            config_constants[env.CONSTANTS_MODULE_COLUMN],
            uc_id,
            top_k,
            config_constants[env.CONSTANTS_REQ_ID_COLUMN],
            token,
            compare_id,
            requirement_id,
            additional_text,
        )
    except IndexError as e:
        logger.error(f"IndexError: {e} in get_fewshots function")
        raise IndexError(
            "Invalid index access while fetching few-shot examples."
        ) from e
    except HTTPException as e:
        logger.error(f"HTTPException: {e} in get_fewshots function")
        raise e

    # Extract context list from the vector store query response
    context_list = vector_store_result.get(env.CONTEXT_LIST, [])
    if not context_list:
        raise ValueError("context_list is empty or not found in vector_store_result")

    # Sort context_list by cosine_score in descending order and get top_k
    sorted_context_list = sorted(
        context_list, key=lambda x: x.get(env.VS_COSINE_SCORE, 0), reverse=True
    )[:top_k]

    # Create a mapping of space_id to project_name for quick lookup
    space_id_to_project = {}
    for i, space_id in enumerate(project_space_ids):
        space_id_to_project[space_id] = base_projects[i]

    # Create all possible attribute columns for sparse matrix
    # Use clean attribute names (without project prefixes)
    all_attribute_columns = set()
    for attribute in attributes:
        for key in attribute.keys():
            # Extract clean attribute name (without project prefix)
            clean_key = key.split("/")[-1] if "/" in key else key
            all_attribute_columns.add(clean_key)

    # Also add clean versions of extra_keys for backward compatibility
    clean_extra_keys = set()
    for key in extra_keys:
        clean_key = key.split("/")[-1] if "/" in key else key
        clean_extra_keys.add(clean_key)
    all_attribute_columns.update(clean_extra_keys)

    # Process each context item to build the output
    results = []

    def extract_req_part(req: str) -> str:
        match = re.match(r"^(\d+(\.\d+)*(\-\d+(\.\d+)*)*)\s+(.*)", req.strip())
        return match.group(5) if match else req.strip()

    for idx, context_item in enumerate(sorted_context_list):
        try:
            # Extract table row ID and space_id for the current context item
            cc_table_row_id = context_item[env.TABLE_ROW_ID]
            context_space_id = context_item.get("space_id")

            # Get the project name for this context item
            context_project_name = space_id_to_project.get(context_space_id, "Unknown")

            similarity_scores = [context_item[env.VS_COSINE_SCORE]]
            reqs = [context_item[config_constants[env.CONSTANTS_REQ_COLUMN]]]

            for matched_requirement, score in zip(reqs, similarity_scores):
                logger.info(
                    f"The similarity score for requirement '{matched_requirement}' from project '{context_project_name}' is {score}"
                )
        except KeyError as e:
            logger.error(f"KeyError: {e} while processing context item {idx}")
            raise KeyError(f"Missing key in context item {idx}.") from e
        except TypeError as e:
            logger.error(f"TypeError: {e} while processing context item {idx}")
            raise TypeError(f"Type mismatch in context item {idx}.") from e

        # Fetch table query response for the current context item using the correct space_id
        try:
            # Get project-specific attributes for this context
            project_specific_prefixed_keys = project_attribute_mapping.get(
                context_project_name, []
            )

            # Extract clean attribute names (without project prefix) for database query
            # Database columns don't have project prefixes, so we need clean names
            project_specific_keys = []
            for key in project_specific_prefixed_keys:
                clean_key = key.split("/")[-1] if "/" in key else key
                project_specific_keys.append(clean_key)

            tbq_query_response = await get_table_query(
                space_id=context_space_id,
                token=token,
                filter_conditions=f'{env.TABLE_ROW_ID}="{cc_table_row_id}"',
                return_columns=[
                    config_constants[env.CONSTANTS_REQ_ID_COLUMN],
                    config_constants[env.CONSTANTS_REQ_COLUMN],
                ]
                + project_specific_keys,
            )
        except HTTPException as e:
            logger.error(f"Error fetching table query for context {idx}: {e}")
            raise HTTPException(
                status_code=e.status_code,
                detail="Error occurred while fetching table query response for the given context.",
            ) from e

        # Extract values for old requirement
        old_req_id, old_req_text, old_req_sim, old_inlinks = extract_values(
            {"context_list": [context_item]},
            tbq_query_response,
            config_constants[env.CONSTANTS_REQ_ID_COLUMN],
            config_constants[env.CONSTANTS_REQ_COLUMN],
            threshold,
        )

        # Exact match check after extracting meaningful part
        new_req_extracted = extract_req_part(requirement)
        old_req_extracted = extract_req_part(old_req_text)

        if new_req_extracted == old_req_extracted:
            llm_similarity_score = 1.0
            extraction_success = True
            logger.info(
                f"Exact requirement match found between '{new_req_extracted}' and '{old_req_extracted}'. Setting score=1.0"
            )

        else:
            try:
                # Generate a prompt for the LLM and fetch its output
                llm_op = await get_llm_query(
                    build_prompt("INSTRUCTION_PROMPT").format(
                        sample1=requirement, sample2=old_req_text
                    ),
                    token=token,
                )
            except HTTPException as e:
                logger.error(f"Error in get_llm_query for context {idx}: {e}")
                continue  # Skip this context item if LLM query fails

            # Process the LLM output to extract similarity score directly
            # Use the vector similarity score (old_req_sim) as fallback if LLM extraction fails
            llm_similarity_score, extraction_success = extract_similarity_score(
                llm_op, fallback_score=old_req_sim
            )

        # Log if we had to use fallback
        if not extraction_success:
            logger.warning(
                f"Used vector similarity score {old_req_sim:.2f} as fallback for requirement {requirement_id}"
            )

        # Categorize the similarity score based on the threshold
        similarity_category = categorize_similarity(
            round(llm_similarity_score, 2), threshold, low_threshold=low_threshold
        )

        # Apply relationship score prompt if vector cosine similarity score is above threshold
        relationship_score = None
        if old_req_sim >= threshold:
            try:
                # Generate relationship score using the new prompt
                relationship_llm_op = await get_llm_query(
                    build_prompt("RELATIONSHIP_SCORE_PROMPT").format(
                        sample1=requirement, sample2=old_req_text
                    ),
                    token=token,
                )
                # Parse the relationship score with robust error handling
                relationship_score, extraction_success = extract_relationship_score(
                    relationship_llm_op, fallback_vector_score=old_req_sim
                )

                if extraction_success:
                    logger.info(
                        f"Successfully extracted relationship score for requirement {requirement_id} (vector sim: {old_req_sim:.3f}): {relationship_score}"
                    )
                else:
                    logger.warning(
                        f"Used fallback for relationship score for requirement {requirement_id} (vector sim: {old_req_sim:.3f})"
                    )

            except HTTPException as e:
                logger.error(
                    f"Error getting relationship score LLM query for requirement {requirement_id}: {e}"
                )
                # Use fallback if LLM query fails
                relationship_score = [{"relationship": "Related", "score": old_req_sim}]

        # Highlight string differences in the new and old requirements
        requirement_with_tags, old_req_text_with_tags = highlight_string_differences(
            requirement, old_req_text
        )

        # Build the output JSON with similarity details
        output_json = {
            "requirement_id_new": str(requirement_id),
            "requirement_new": requirement,
            "requirement_new_tags": requirement_with_tags,
            "requirement_id_old": str(old_req_id),
            "requirement_base": old_req_text,
            "requirement_base_tags": old_req_text_with_tags,
            "in_context_similarity_score": llm_similarity_score,
            "category": similarity_category,
            env.BASE_PROJECT_NAME_OUTPUT: context_project_name,
        }

        # Add relationship_score if it was calculated
        if relationship_score:
            output_json["relationship_score"] = relationship_score

        # Initialize all attribute columns with empty values (sparse matrix approach)
        for attr_col in all_attribute_columns:
            output_json[attr_col] = ""

        # Add additional attributes to the output JSON using clean attribute names
        # Use only project-specific attributes for this context
        for clean_key in project_specific_keys:
            if clean_key in tbq_query_response:
                # Set the clean attribute name in the output
                output_json[clean_key] = str(
                    tbq_query_response[clean_key]["0"]
                )  # Replace attribute values for attribute values mapping
        if attribute_values:
            output_json = attribute_values_mapping(output_json, attribute_values)

        # Map old attribute keys to new keys as specified in the attributes list
        for attribute in attributes:
            for old_key, new_key in attribute.items():
                if old_key in output_json:
                    output_json[new_key] = output_json.pop(old_key)

        # Add inlinks to the output JSON
        if old_inlinks:
            for key, value in old_inlinks.items():
                output_json[key] = value

        results.append(output_json)

    # Wrap the output JSON list in a final response structure
    final_new = {"similar-requirement": results}
    return final_new


@timeit
async def handle_import_tags(attributes: list[dict]):
    """
    Handles the import of tags by combining constant and variable tags.

    This function merges a predefined set of constant tags with dynamically
    generated variable tags based on the provided attributes. The resulting
    dictionary of tags is returned.

    Args:
        attributes (list[dict]): A list of dictionaries where each dictionary
            represents attributes with key-value pairs.

    Returns:
        dict: A dictionary containing the combined constant and variable tags
            with their respective environment settings.
    """
    constant_tags = {
        "requirement_id": env.REFERENCE,
        "requirement_id_reference": env.INFO,
        "Object_Text": env.INFO,
        "Object_Text_reference": env.INFO,
        "RSA_Similarity Score": env.CREATE,
        "RSA_Category": env.CREATE,
        "requirement_new": env.CREATE,
        "requirement_base": env.CREATE,
    }
    variable_tags = {
        value: env.INFO if key == value else env.CREATE
        for attribute in attributes
        for key, value in attribute.items()
    }

    inlinks_tags = {key: env.CREATE for key in env.INLINK_COLUMNS}
    tags = {**constant_tags, **variable_tags, **inlinks_tags}
    return {"tags": tags}


@timeit
async def handle_current_requirements_upload(
    upload_file: UploadFile,
    usecase_config_id: str,
    user_email: str,
    current_user: str,
    token: str,
):
    """
    Handles the upload of requirements from an Excel or JSON file and stores them in blob storage.

    - Validates the uploaded file type (must be Excel or JSON).
    - Extracts requirements data from Excel or parses JSON content.
    - Checks for required columns in the extracted data.
    - Saves the requirements to blob storage under a user-specific path.
    - Returns a status message with use case ID, username, and timestamp.
    """
    try:
        # --- Validate UCID ---
        logger.info(f"Validating UCID: {usecase_config_id}")
        is_valid_ucid = await check_valid_ucid(usecase_config_id, token)
        if not is_valid_ucid:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid UCID: {usecase_config_id}. Please provide a valid UCID.",
            )
        logger.info(f"UCID {usecase_config_id} validation successful")

        # --- Validate file type ---
        if upload_file.content_type not in [
            "application/json",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ]:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Please upload a JSON or Excel file.",
            )

        username_extracted = user_email.split("@")[0] if user_email else "unknown_user"
        blob_path = f"{usecase_config_id}_{username_extracted}_current_file.json"
        extracted_reqs = []

        # --- Handle Excel ---
        if (
            upload_file.content_type
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ):
            df = pd.read_excel(upload_file.file)
            # Converts entire DataFrame to list of dicts
            extracted_reqs = df.to_dict(orient="records")

        # --- Handle JSON ---
        elif upload_file.content_type == "application/json":
            try:
                extracted_reqs = json.loads(await upload_file.read())
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid JSON format. Please provide a valid JSON file.",
                )
        # --- Save to Blob Storage ---
        await save_to_blob_storage(data=extracted_reqs, blob_name=blob_path)

        # --- Success response ---
        return {
            "status": "Requirements file processed and saved to blob storage",
            "uc_id": usecase_config_id,
            "username": username_extracted,
            "timestamp": datetime.now().isoformat() + "Z",
        }
    except Exception as e:
        # Log and raise other exceptions
        logger.exception(f"Error handling DOORS requirements upload: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing DOORS requirements file: {str(e)}",
        )


@timeit
async def handle_get_requirements_file(ucid: str, project_name: str, token: str = None):
    """
    Determines whether a DOORS 'current file' has been uploaded for the specified use case and user.

    Args:
        ucid (str): The use case ID.
        user_email (str): The user's email address.

    Returns:
        bool: True if the DOORS file exists in blob storage, False otherwise.
    """
    try:
        logger.info(
            f"Retrieving requirements file for ucid: {ucid}, project_name: {project_name}"
        )

        # Use the common utility to get the file
        file_bytes = await get_space_file(ucid, project_name, token)

        if not file_bytes:
            raise FileNotFoundError()

        # Reset position to beginning
        file_bytes.seek(0)  # Parse JSON to validate and extract requirements
        try:
            file_content = file_bytes.read()
            json_data = json.loads(file_content)

            # Format the requirements similar to handle_get_requirements
            requirements = []

            # Process based on expected JSON structure
            # This assumes the JSON structure has requirement IDs and texts
            # Adjust this part based on your actual JSON structure
            if isinstance(json_data, list):
                for item in json_data:
                    if (
                        env.REQ_ID_COLUMN_CURRENT in item
                        and env.REQ_COLUMN_CURRENT in item
                    ):
                        requirements.append(
                            {
                                env.REQ_ID_COLUMN_CURRENT: item[
                                    env.REQ_ID_COLUMN_CURRENT
                                ],
                                env.REQ_COLUMN_CURRENT: item[env.REQ_COLUMN_CURRENT],
                            }
                        )
            elif isinstance(json_data, dict):
                # Handle if JSON is a dictionary instead of list
                if "requirements" in json_data:
                    # Check if requirements is already in the correct format (list of dicts)
                    if isinstance(json_data["requirements"], list):
                        requirements = json_data["requirements"]
                    elif isinstance(json_data["requirements"], dict):
                        # Convert dictionary to list of dictionaries
                        for req_id, req_text in json_data["requirements"].items():
                            requirements.append(
                                {
                                    env.REQ_ID_COLUMN_CURRENT: req_id,
                                    env.REQ_COLUMN_CURRENT: req_text,
                                }
                            )
                else:
                    # Try to parse as a flat dictionary of requirement_id -> requirement_text
                    for req_id, req_text in json_data.items():
                        requirements.append(
                            {
                                env.REQ_ID_COLUMN_CURRENT: req_id,
                                env.REQ_COLUMN_CURRENT: req_text,
                            }
                        )

            logger.info(f"Processed {len(requirements)} requirements from file")

            # Return in the same format as handle_get_requirements
            return {"requirements": requirements}

        except json.JSONDecodeError:
            logger.error("Retrieved file is not valid JSON")
            raise HTTPException(
                status_code=500, detail="Retrieved file is not valid JSON"
            )

    except FileNotFoundError as fnf:
        logger.error(f"FileNotFoundError: in {ucid} for project {project_name}")
        raise FileNotFoundError() from fnf

    except HTTPException as he:
        logger.error(f"HTTP Exception in handle_get_requirements_file: {str(he)}")
        raise

    except Exception as e:
        logger.exception(f"Error retrieving requirements file: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error retrieving requirements file: {str(e)}"
        )


@timeit
async def handle_download_similar_requirements_file(
    uc_id: str,
    user_email: str,
    token: str,
):
    """
    Downloads similar requirements data from blob storage,
    converts it to Excel and HTML formats, zips them together,
    and returns the zip file as a response.

    Args:
        uc_id (str): The user configuration id.
        user_email (str): The email of the user.
        token (str): The bearer token for authentication.
        project_name (Optional[str]): The name of the project to use in the file names.
        import_tags_override (Optional[dict]): Override for import tags.

    Returns:
        StreamingResponse: a streaming response containing the zipped excel and html files.

    Raises:
        FileNotFoundError: if the blob storage data does not exist.
        HTTPException: if any error occurs during processing.
    """
    try:

        logger.info(
            f"fetching data from blob storage for uc_id: {uc_id}, user: {user_email}"
        )
        user_email = user_email.split("@")[0] if user_email else "unknown_user"
        blob_data = ""

        # Step 1: Get node_id from use_case_config table using uc_id
        try:
            node_id = await get_metadata_lookup(
                table_name=env.UC_CONFIG_TABLE_NAME,
                filter_condition=f"{env.ID}='{uc_id}'",
                return_column=env.CC_SPACE_METADATA_NODE_ID,
                token=token,
            )
            logger.info(f"Retrieved node_id: {node_id} for uc_id: {uc_id}")
        except Exception as e:
            logger.error(f"Error retrieving node_id for uc_id {uc_id}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail=f"Error retrieving node_id for use case: {str(e)}",
            )

        # Step 2: Get project name from org_hierarchy table using node_id
        try:
            current_project_name = await get_metadata_lookup(
                table_name=env.ORG_HIERARCHY_TABLE,
                filter_condition=f"{env.ID}='{node_id}'",
                return_column=env.NAME,
                token=token,
            )
            logger.info(
                f"Retrieved project name: {current_project_name} for node_id: {node_id}"
            )
        except Exception as e:
            logger.error(
                f"Error retrieving project name for node_id {node_id}: {str(e)}"
            )
            raise HTTPException(
                status_code=500, detail=f"Error retrieving project name: {str(e)}"
            )

        try:
            blob_data = await get_from_blob_storage(
                ucid=uc_id,
                user=user_email.split("@")[0],
                file_path=f"RSA_{current_project_name}_{user_email}.zip",
            )
        except HTTPException as e:
            logger.error(f"Error fetching from blob storage: {str(e)}")
            return JSONResponse(
                status_code=500,
                content={
                    "message": "File not found for download. Check if process is complete.",
                    "error_code": 404,
                    "severity": "error",
                },
            )

        file_name = f"RSA_{current_project_name}_{user_email}"

        return StreamingResponse(
            blob_data,
            media_type="application/octet-stream",
            headers={
                "content-disposition": f"attachment; filename={file_name}.zip",
            },
        )

    except Exception as e:
        logger.error(f"error in handle_download_similar_requirements_file: {str(e)}")
        return JSONResponse(
            status_code=500,
            content={
                "message": f"Error in handle_download_similar_requirements_file: {str(e)}",
                "error_code": 500,
                "severity": "error",
            },
        )


@timeit
async def handle_trigger_pipeline(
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
    current_user_name: str,
    column_mapping: str,
    override_import_tags: str,
    token: str,
    attribute_values: Optional[str] = None,
    project_name: Optional[str] = None,
):
    """
    Triggers an Azure Data Factory pipeline to process requirements using provided parameters.

    Args:
        uc_id (str): The use case ID.
        modules (str): JSON string of module names.
        threshold (float): Similarity threshold value.
        base_projects (str): JSON string of base project names.
        attributes (str): JSON string of attributes.
        lower_threshold (float): Lower threshold value.
        compare_id (bool): Whether to compare by ID.
        user_name (str): The authenticated user name.
        top_k (int): Number of top results to return.
        current_user_name (str): Current user's name for logging.
        column_mapping (str): JSON string containing mapping of requirement columns to file columns (required).
        token (str): Bearer token for authentication (REQUIRED).
        attribute_values (Optional[str]): JSON string of attribute values.
        project_name (Optional[str]): Project name.

    Returns:
        dict: Contains pipeline run ID, use case ID, status, and timestamp.

    Raises:
        HTTPException: If pipeline triggering or authentication fails.
    """
    try:
        # Log the input parameters for debugging
        logger.info(f"Input parameters - uc_id: {uc_id}")
        logger.info(f"Input parameters - modules: {modules}")
        logger.info(f"Input parameters - threshold: {threshold}")
        logger.info(f"Input parameters - base_projects: {base_projects}")
        logger.info(f"Input parameters - attributes: {attributes}")
        logger.info(f"Input parameters - lower_threshold: {lower_threshold}")
        logger.info(f"Input parameters - compare_id: {compare_id}")
        logger.info(f"Input parameters - user_name: {user_name}")
        logger.info(f"Input parameters - user_id: {user_id}")
        logger.info(f"Input parameters - gb_bu_list: {gb_bu_list}")
        logger.info(f"Input parameters - top_k: {top_k}")
        logger.info(f"Input parameters - current_user_name: {current_user_name}")
        logger.info(f"Input parameters - column_mapping: {column_mapping}")
        logger.info(f"Input parameters - override_import_tags: {override_import_tags}")
        logger.info(f"Input parameters - attribute_values: {attribute_values}")
        logger.info(f"Input parameters - project_name: {project_name}")

        # Parse and validate column mapping (always required)
        try:
            # Parse the JSON string
            parsed_column_mapping = json.loads(column_mapping)

            # Validate it's a dictionary
            if not isinstance(parsed_column_mapping, dict):
                raise ValueError("column_mapping must be a JSON object")

            # Check for required mappings
            required_mappings = env.REQUIRED_COLUMN_MAPPINGS
            missing_mappings = [
                key for key in required_mappings if key not in parsed_column_mapping
            ]
            if missing_mappings:
                raise HTTPException(
                    status_code=400,
                    detail=f"Missing required column mappings: {missing_mappings}. All three mappings are required.",
                )
        except json.JSONDecodeError as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid JSON format for column_mapping: {str(e)}",
            )
        try:
            parsed_override_import_tags = json.loads(override_import_tags)
            if not isinstance(parsed_override_import_tags, dict):
                raise ValueError("override_import_tags must be a JSON object")
        except json.JSONDecodeError as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid JSON format for override_import_tags: {str(e)}",
            )
        # Validate, parse, and convert parameters to strings in one step
        modules = cast(
            str,
            validate_and_parse_param(
                modules, "modules", allow_csv=True, return_as_string=True
            ),
        )
        base_projects = cast(
            str,
            validate_and_parse_param(
                base_projects, "base_projects", allow_csv=True, return_as_string=True
            ),
        )
        attributes = cast(
            str,
            validate_and_parse_param(
                attributes, "attributes", allow_csv=False, return_as_string=True
            ),
        )
        attribute_values = (
            validate_and_parse_param(
                attribute_values,
                "attribute_values",
                allow_csv=False,
                return_as_string=True,
            )
            if attribute_values
            else None
        )

        # Clean user name
        user_name_clean = user_name.split("@")[0] if user_name else "unknown_user"
        logger.info(
            f"Triggering pipeline for UC ID: {uc_id}, user: {user_name_clean}, project: {project_name}"
        )
        await log_user_data(
            username=current_user_name,
            ntid=user_name_clean,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        # Set up Azure Data Factory client
        adf_client = setup_adf_client()

        # Trigger ADF pipeline
        pipeline_run_id = await trigger_adf_requirements_pipeline(
            uc_id=uc_id,
            modules=modules,
            threshold=threshold,
            base_projects=base_projects,
            attributes=attributes,
            lower_threshold=lower_threshold,
            compare_id=compare_id,
            user_name=user_name_clean,
            user_id=user_id,
            gb_bu_list=gb_bu_list,
            top_k=top_k,
            attribute_values=attribute_values if attribute_values is not None else None,
            project_name=project_name,
            adf_client=adf_client,
            column_mapping=parsed_column_mapping,
            override_import_tags=parsed_override_import_tags,
            token=token,
        )

        return {
            "pipeline_run_id": pipeline_run_id,
            "uc_id": uc_id,
            "status": "Requirements Pipeline triggered successfully",
            "timestamp": datetime.now().isoformat() + "Z",
        }
    except HTTPException:
        # Re-raise HTTP exceptions as-is to preserve status codes
        raise
    except ValueError as e:
        # Convert ValueError to 400 status code for client errors
        logger.error(f"Error in handle_trigger_pipeline: {str(e)}")
        raise HTTPException(
            status_code=400, detail=f"Failed to trigger requirements pipeline: {str(e)}"
        ) from e
    except Exception as e:
        logger.error(f"Error in handle_trigger_pipeline: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to trigger requirements pipeline: {str(e)}"
        ) from e


@timeit
async def handle_get_pipeline_progress(run_id: str):
    """
    Handle the retrieval of pipeline progress for a given run ID.

    Args:
        run_id (str): The pipeline run ID

    Returns:
        dict: A dictionary containing pipeline progress information including:
            - run_id: The pipeline run ID
            - status: Current pipeline status
            - progress_percent: Progress percentage (0-100)
            - start_time: Pipeline start time
            - end_time: Pipeline end time (if completed)
            - activity_details: Detailed information about each activity
            - message: Human-readable progress message

    Raises:
        HTTPException: If there is an error retrieving pipeline progress or setting up ADF client
    """
    try:
        logger.info(f"Getting pipeline progress for run_id: {run_id}")

        # Set up Azure Data Factory client
        adf_client = setup_adf_client()

        # Get pipeline progress
        progress_info = get_pipeline_progress(run_id=run_id, adf_client=adf_client)

        logger.info(f"Pipeline progress retrieved successfully for run_id: {run_id}")
        return progress_info

    except Exception as e:
        logger.error(f"Error in handle_get_pipeline_progress: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to retrieve pipeline progress: {str(e)}"
        ) from e


@timeit
async def handle_current_requirements_doors_upload(
    upload_file: UploadFile,
    usecase_config_id: str,
    user_email: str,
    current_user: str,
    token: str,
):
    """
    Processes an uploaded requirements file (Excel or JSON) and saves its contents to blob storage.

    Workflow:
    - Validates the uploaded file type (must be JSON or Excel).
    - Extracts requirements data from Excel or parses JSON directly.
    - Ensures required columns are present in the data.
    - Logs user information and saves the requirements to blob storage.
    - Returns a status message including use case ID, username, and timestamp.
    """
    try:
        # --- Validate UCID ---
        logger.info(f"Validating UCID: {usecase_config_id}")
        is_valid_ucid = await check_valid_ucid(usecase_config_id, token)
        if not is_valid_ucid:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid UCID: {usecase_config_id}. Please provide a valid UCID.",
            )
        logger.info(f"UCID {usecase_config_id} validation successful")

        # --- Validate file type ---
        if upload_file.content_type not in [
            "application/json",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ]:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Please upload a JSON or Excel file.",
            )

        username_extracted = user_email.split("@")[0] if user_email else "unknown_user"
        blob_path = f"{usecase_config_id}_{username_extracted}_current_file_doors.json"

        extracted_reqs = []

        # --- Handle Excel ---
        if (
            upload_file.content_type
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ):
            df = pd.read_excel(upload_file.file)

            # Ensure required columns exist
            required_cols = [env.REQ_COLUMN_CURRENT, env.REQ_ID_COLUMN_CURRENT]
            if not all(col in df for col in required_cols):
                raise HTTPException(
                    status_code=400, detail=f"Missing required columns: {required_cols}"
                )

            extracted_reqs = [
                {
                    env.REQ_ID_COLUMN_CURRENT: row[env.REQ_ID_COLUMN_CURRENT],
                    env.REQ_COLUMN_CURRENT: str(row[env.REQ_COLUMN_CURRENT]),
                }
                for _, row in df.iterrows()
            ]

        # --- Handle JSON ---
        elif upload_file.content_type == "application/json":
            try:
                extracted_reqs = json.loads(await upload_file.read())
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid JSON format. Please provide a valid JSON file.",
                )
            # Check mandatory columns in JSON
            required_cols = [env.REQ_COLUMN_CURRENT, env.REQ_ID_COLUMN_CURRENT]
            if not all(
                isinstance(item, dict) and all(col in item for col in required_cols)
                for item in extracted_reqs
            ):
                raise HTTPException(
                    status_code=400,
                    detail=f"Missing required columns in JSON. Required: {required_cols}",
                )

        # --- Save to Blob Storage ---
        await save_to_blob_storage(data=extracted_reqs, blob_name=blob_path)

        # --- Success response ---
        return {
            "status": "Requirements file processed and saved to blob storage",
            "uc_id": usecase_config_id,
            "username": username_extracted,
            "timestamp": datetime.now().isoformat() + "Z",
        }

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to process requirements file: {str(e)}"
        )


@timeit
async def check_doors_file_exists_in_blob(ucid: str, user_email: str) -> bool:
    """
    Checks if a DOORS 'current file' exists for the given UCID and user.

    This function connects to Azure Blob Storage and searches for a requirements file
    that was uploaded through DOORS for the specified use case ID and user. It constructs
    a blob name prefix using the UCID and user email, then checks if any blob exists
    with that prefix in the configured container.

    Args:
        ucid (str): The use case ID to search for
        user_email (str): The email of the user who uploaded the file

    Returns:
        bool: True if a DOORS file exists in blob storage, False otherwise

    Raises:
        HTTPException: If there is an error connecting to blob storage or checking for the file

    Example usage:
        exists = await check_doors_file_exists_in_blob("uc123", "user@example.com")
        if exists:
            print("DOORS file found")
        else:
            print("No DOORS file found")
    """
    try:
        user_email_short = user_email.split("@")[0] if user_email else "unknown_user"
        # Initialize Blob Service Client
        blob_service_client = BlobServiceClient.from_connection_string(
            env.AZURE_BLOB_CONNECTION_STRING
        )
        container_client = blob_service_client.get_container_client(
            env.AZURE_BLOB_CONTAINER_NAME
        )
        # Only check for DOORS uploads
        prefix_doors = f"{ucid}_{user_email_short}_current_file_doors"
        # Stop at first blob found
        doors_blob = next(
            container_client.list_blobs(name_starts_with=prefix_doors), None
        )
        return doors_blob is not None
    except Exception as e:
        logger.error(f"Error checking DOORS requirements file: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Unexpected error checking DOORS file: {str(e)}"
        )


@timeit
async def handle_get_requirement_columns(ucid: str, user_email: str):
    """
    Retrieves column names from a previously uploaded requirements file stored in blob storage.

    This function reads a file that was already uploaded and stored in blob storage,
    extracts the column names, and returns them for UI column mapping purposes.
    It supports both JSON and Excel file formats.

    Args:
        ucid (str): The use case ID.
        user_email (str): The user's email address.

    Returns:
        dict: A dictionary containing:
            - columns: List of column names from the file
            - file_type: Type of the original file (json/excel)
            - row_count: Number of data rows in the file
            - file_found: Boolean indicating if file was found

    Raises:
        HTTPException: If the file is not found or there's an error reading it.
    """
    try:
        user_email_short = (
            user_email.split("@")[0].lower() if user_email else "unknown_user"
        )

        file_data = None
        file_found = False

        # Try regular upload first with retry mechanism
        max_retries = 3
        retry_delay = 2  # seconds

        for attempt in range(max_retries):
            try:
                logger.info(
                    f"Attempting to retrieve regular upload file (attempt {attempt + 1}/{max_retries})"
                )

                # Wait for 2 seconds before each attempt (including first attempt)
                await asyncio.sleep(retry_delay)

                blob_response = await get_from_blob_storage(
                    ucid=ucid,
                    user=user_email_short,
                    file_path=f"{ucid}_{user_email_short}_current_file.json",
                )
                if blob_response:
                    # Check if it's a BytesIO object and read the content
                    if hasattr(blob_response, "read"):
                        blob_response.seek(0)  # Reset position to beginning
                        file_content = blob_response.read()
                        if isinstance(file_content, bytes):
                            file_content = file_content.decode("utf-8")
                        file_data = json.loads(file_content)
                    else:
                        file_data = blob_response

                    file_found = True
                    logger.info(f"Found regular upload file for ucid: {ucid}")
                    logger.info(f"File data type after parsing: {type(file_data)}")
                    logger.info(f"File data preview: {str(file_data)[:500]}")
                    break  # Success, exit retry loop
            except Exception as e:
                logger.debug(
                    f"Regular upload file not found (attempt {attempt + 1}/{max_retries}): {e}"
                )
                if attempt == max_retries - 1:
                    logger.debug(
                        f"All {max_retries} attempts failed for regular upload file"
                    )

        # If not found, try DOORS upload
        if not file_found:
            try:
                blob_response = await get_from_blob_storage(
                    ucid=ucid,
                    user=user_email_short,
                    file_path=f"{ucid}_{user_email_short}_current_file_doors.json",
                )
                if blob_response:
                    # Check if it's a BytesIO object and read the content
                    if hasattr(blob_response, "read"):
                        blob_response.seek(0)  # Reset position to beginning
                        file_content = blob_response.read()
                        if isinstance(file_content, bytes):
                            file_content = file_content.decode("utf-8")
                        file_data = json.loads(file_content)
                    else:
                        file_data = blob_response

                    file_found = True
                    logger.info(f"Found DOORS upload file for ucid: {ucid}")
                    logger.info(f"File data type after parsing: {type(file_data)}")
                    logger.info(f"File data preview: {str(file_data)[:500]}")
            except Exception as e:
                logger.debug(f"DOORS upload file not found: {e}")

        if not file_found or not file_data:
            attempted_paths = [
                f"{ucid}_{user_email_short}_current_file.json",
                f"{ucid}_{user_email_short}_current_file_doors.json",
            ]
            raise HTTPException(
                status_code=404,
                detail=f"No uploaded file found for the given use case ID. Please upload a file first. Attempted paths: {', '.join(attempted_paths)}",
            )

        # Extract columns based on data structure
        columns = []
        row_count = 0
        file_type = "json"  # Since we store everything as JSON in blob

        logger.info(f"Processing file_data of type: {type(file_data)}")

        if isinstance(file_data, list) and len(file_data) > 0:
            logger.info("Processing as list format")
            # List of dictionaries
            if isinstance(file_data[0], dict):
                columns = list(file_data[0].keys())
                logger.info(f"Extracted columns from list[0]: {columns}")
            else:
                logger.warning(
                    f"First item in list is not a dict: {type(file_data[0])}"
                )
            row_count = len(file_data)
        elif isinstance(file_data, dict):
            logger.info("Processing as dict format")
            # Dictionary format - try to get first item's keys
            if len(file_data) > 0:
                first_key = list(file_data.keys())[0]
                logger.info(f"First key in dict: {first_key}")
                if isinstance(file_data[first_key], dict):
                    columns = list(file_data[first_key].keys())
                    logger.info(f"Extracted columns from dict[{first_key}]: {columns}")
                else:
                    # If values are not dicts, use the dict keys as columns
                    columns = list(file_data.keys())
                    logger.info(f"Using dict keys as columns: {columns}")
                row_count = len(file_data)
            else:
                logger.warning("Dictionary is empty")
        else:
            logger.error(f"Unexpected file_data type: {type(file_data)}")
            logger.error(f"File data content: {file_data}")

        logger.info(f"Final extracted columns: {columns}")
        logger.info(f"Row count: {row_count}")

        if not columns:
            raise HTTPException(
                status_code=500,
                detail=f"Could not extract columns from the stored file. File may be empty or corrupted. Data type: {type(file_data)}, Data: {str(file_data)[:200]}",
            )

        logger.info(
            f"Successfully extracted {len(columns)} columns from file for ucid: {ucid}"
        )

        return {
            "columns": columns,
            "file_type": file_type,
            "row_count": row_count,
            "file_found": file_found,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting requirement columns: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving columns from stored file: {str(e)}",
        )

