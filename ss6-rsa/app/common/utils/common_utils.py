import json
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import UUID
from fastapi import HTTPException
import aiohttp
from loguru import logger
import time
from functools import wraps
import requests
import io
from io import BytesIO
from core.config.environment import env
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient
from azure.mgmt.datafactory import DataFactoryManagementClient


try:
    from azure.storage.blob import BlobServiceClient, ContentSettings
    from azure.core.exceptions import ResourceNotFoundError
except ImportError:
    logger.warning(
        "Azure Blob Storage packages not installed. To use blob storage functionality, install azure-storage-blob package."
    )

# Environment variables
USE_CASE_CONFIG = env.USE_CASE_CONFIG

RETRIEVE_TOP_CONTEXTS = env.RETRIEVE_TOP_CONTEXTS

SPACE_LOOKUP = env.SPACE_LOOKUP

LLM = env.LLM

METADATA_TABLE_LOOKUP = env.METADATA_TABLE_LOOKUP


def timeit(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        result = await func(*args, **kwargs)
        end_time = time.time()
        elapsed_time = end_time - start_time
        logger.info(
            f"Function {func.__name__} took {elapsed_time:.4f} seconds to complete"
        )
        return result

    return wrapper


@timeit
async def get_vs_query(
    uc_id: str,
    question: str,
    top_k: int,
    space_ids: list[str],
    bm25_flag: bool,
    fetch_k: int,
    metadata_filter: str,
    model_id: str,
    vs_col: str,
    token: str,
):
    """
    Fetches vector store query data from a specified URL using provided parameters.
    Args:
        uc_id (str): The use case ID.
        question (str): The question to query.
        top_k (int): The number of top results to fetch.
        space_ids (list[str]): The list of space IDs.
        bm25_flag (bool): The BM25 flag.
        fetch_k (int): The number of results to fetch.
        metadata_filter (str): The metadata filter.
        model_id (str): The model ID used for embedding.
        vs_col (str): The vectorized column name.
        token (str): Bearer token for authentication (REQUIRED).
    Returns:
        dict: The JSON response from the server.
    Raises:
        HTTPException: If there is a client response error or any unexpected error occurs.
    """
    # V2 API format with new required parameters and preserved metadata filter
    params = {
        env.VS_QUESTION: question,
        env.VS_TOPK: top_k,
        env.VS_SPACE_IDS: space_ids,
        env.VS_UC_ID: uc_id,
        env.VS_MODEL_ID: model_id,
        env.VS_VS_COL: vs_col,
        env.VS_BM25_FLAG: bm25_flag,
    }

    # Add metadata filter if provided (preserve existing filtering logic)
    if metadata_filter:
        params[env.VS_METADATA_FILTER] = metadata_filter

    # Prepare headers with token
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    logger.debug("Added Authorization header to vector store query request")

    logger.info(f"fetching vector store query data with params:\n{params}")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url=RETRIEVE_TOP_CONTEXTS, json=params, headers=headers) as response:
                response.raise_for_status()
                response_json = await response.json()
                return response_json["data"]
    except aiohttp.ClientResponseError as e:
        logger.exception(f"Client response error in get_vs_query: {e}")
        raise HTTPException(
            status_code=e.status,
            detail="Error contacting the database: Server Downtime. Contact admin",
        ) from e


@timeit
async def get_table_query(
    space_id: str, token: str, filter_conditions: str = None, return_columns: list = None
):
    """
    Fetches table query data from a specified URL using provided parameters.
    Args:
        space_id (str): The space ID.
        token (str): The bearer token for authentication.
        filter_conditions (str, optional): The filter conditions. Defaults to None.
        return_columns (list, optional): The columns to return. Defaults to None.
    Returns:
        dict: The JSON response from the server.
    Raises:
        HTTPException: If there is a client response error or any unexpected error occurs.
    """
    params = {}
    if filter_conditions:
        params[env.TABLE_FILTER_CONDITIONS] = filter_conditions
    if return_columns:
        params[env.TABLE_RETURN_COLUMN] = return_columns
    logger.info(f"fetching table query data with params:\n{params}")
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url=SPACE_LOOKUP.format(space_id=space_id), params=params, headers=headers
            ) as response:
                response.raise_for_status()
                response_json = await response.json()
                return json.loads((response_json)["data"])
    except aiohttp.ClientResponseError as e:
        logger.exception("Client response error in get_table_query")
        raise HTTPException(
            status_code=500,
            detail="Error contacting the database: Server Downtime. Contact admin",
        ) from e


@timeit
async def get_llm_query(prompt: str, token: str, deployment_name: str = env.LLM_VARIANT):
    """
    Generates textual differences and similarity scores using a language
    model based on the given requirements and additional information.
    Args:
        prompt (str): The prompt to query.
        token (str): The bearer token for authentication.
        deployment_name (str, optional): The deployment name. Defaults to "4o".
    Returns:
        str: Generated requirement similarity or raises an HTTPException on failure.
    """
    logger.info("preparing llm prompts and generation")
    headers = {"Authorization": f"Bearer {token}"}
    try:
        llm_request = {
            "messages": [
                {
                    "role": "system",
                    "content": [
                        {
                            "type": "text",
                            "text": "Act as an helpful assistant.",
                        }
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt,
                        }
                    ],
                },
            ],
            env.LLM_DEPLOYMENT_NAME: deployment_name,
            "stream": False,
            "temperature": (
                float(env.LLM_TEMPERATURE) if hasattr(env, "LLM_TEMPERATURE") else 0.0
            ),
            "top_p": float(env.LLM_TOP_P) if hasattr(env, "LLM_TOP_P") else 1.0,
        }
        logger.info(f"llm request -->{llm_request}")
        async with aiohttp.ClientSession() as session:
            async with session.post(url=LLM, json=llm_request, headers=headers) as response:
                response.raise_for_status()
                response_json = await response.json()
                # V2 API response format: data.choices[0].message.content
                return response_json["data"]["choices"][0]["message"]["content"]
    except aiohttp.ClientConnectorError as e:
        print("Connection Error", str(e))
        raise HTTPException(
            status_code=500,
            detail="Error contacting the database: Server Downtime. Contact admin",
        ) from e


@timeit
async def get_metadata_lookup(
    table_name: str, filter_condition: str, return_column: Optional[str], token: str
) -> str:
    """
    Get metadata from the lookup table.

    Args:
        table_name (str): The table name.
        filter_condition (str): The filter condition.
        return_column (str, optional): The column to return. Must be a string or None.
        token (str): The bearer token for authentication.

    Returns:
        str: The value of the specified column if found, or the entire response if return_column is None.

    Raises:
        ValueError: If the expected column is not present in the table.
        TypeError: If return_column is not a string or None.
        Exception: If there is an error while fetching the metadata.
    """
    try:
        logger.info("Running get_metadata_lookup function")

        params = {
            env.TABLE_NAME: table_name,
            env.TABLE_FILTER_CONDITIONS: filter_condition,
        }

        # Only add return_column to params if it's not None or empty
        if return_column:
            params[env.TABLE_RETURN_COLUMN] = return_column

        logger.info(f"params for metadata-lookup: {params}")

        # Prepare headers with authorization token
        headers = {"Authorization": f"Bearer {token}"}

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url=env.ORCHESTRATOR_LOOKUP_API, params=params, headers=headers
            ) as response:
                response.raise_for_status()  # Raise an exception for non-200 status codes
                response_json = await response.json()
                response_json = response_json["data"]
        logger.info(f"response_json: {response_json}")
        if not response_json:
            error_msg = f"No data found in the table '{table_name}' for the condition '{filter_condition}'"
            logger.error(error_msg)
            raise ValueError(error_msg)
        output = None
        try:
            if not return_column:
                # Return the entire response if return_column is not specified
                output = response_json
            elif isinstance(return_column, str):
                # Single column: Return the value directly
                output = response_json["response"][0][return_column]

        except (IndexError, KeyError) as e:
            error_msg = (
                f"The expected column(s) '{return_column}' are not present in the table '{table_name}' "
                f"for the condition '{filter_condition}'. Error: {str(e)}"
            )
            logger.error(error_msg)
            raise ValueError(error_msg) from e

        return output
    except aiohttp.ClientResponseError as e:
        logger.exception(
            f"Failed while fetching the metadata in get_metadata_lookup function - {str(e)}"
        )
        raise HTTPException(
            status_code=e.status,
            detail="Failed while fetching the metadata",
        ) from e


@timeit
async def get_space_config_info(uc_id: str, token: str) -> Dict[str, Any]:
    """
    Get the space configuration including modelId and vsCol for a given use case ID.
    The model ID is determined based on the project language using the get_embedding_model_by_language function.

    Args:
        uc_id (str): The use case ID.
        token (str): The bearer token for authentication.

    Returns:
        Dict[str, Any]: Dictionary containing space configurations with:
            - model_id: Language-specific embedding model ID
            - vs_col: Vector store column name
            - language: Project language (EN, DE, etc.)
            - project_name: Name of the project

    Raises:
        HTTPException: If there is an error fetching the space configuration.
    """
    try:
        # Get the constants from the use case config which contains space information
        constants = await get_metadata_lookup(
            table_name=env.UC_CONFIG_TABLE_NAME,
            filter_condition=f"{env.ID}='{uc_id}'",
            return_column=env.CONSTANTS,
            token=token,
        )

        # Parse the constants JSON string if it's a string
        if isinstance(constants, str):
            import json

            constants = json.loads(constants)

        # Extract base projects configuration and project languages
        base_projects = constants.get("base_projects", [])
        project_languages = constants.get("project_languages", {})

        logger.info(f"Found {len(base_projects)} base projects")
        logger.info(f"Project languages mapping: {project_languages}")

        # Create mapping of space_id to model info
        space_config = {}
        for project in base_projects:
            space_id = project.get(env.BASE_PROJECT_ID)
            project_name = project.get(env.BASE_PROJECT_NAME)

            # Skip project if required fields are missing
            if not space_id or not project_name:
                logger.warning(f"Skipping project with missing id or name: {project}")
                continue

            # Get language for this project, default to "EN" if not found
            language = project_languages.get(project_name, "EN")

            # vs_col remains constant as mentioned, but can be made configurable if needed
            vs_col = constants.get(env.CONSTANTS_REQ_COLUMN, "vectorstore_col")

            # Get model ID based on language using the dedicated function
            model_id = await get_embedding_model_by_language(language, token)

            space_config[space_id] = {
                "model_id": model_id,
                "vs_col": vs_col,
                "language": language,
                "project_name": project_name,
            }
            logger.info(
                f"Space {space_id} ({project_name}): model_id={model_id}, vs_col={vs_col}, language={language}"
            )

        return space_config

    except Exception as e:
        logger.exception(f"Error fetching space configuration: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching space configuration: {str(e)}",
        ) from e


@timeit
async def get_embedding_model_by_language(language: str, token: str) -> str:
    """
    Get the appropriate embedding model ID based on the language.

    Args:
        language (str): Language for which to get the embedding model ('EN' or 'DE')
        token (str): The bearer token for authentication.

    Returns:
        str: The ID of the embedding model

    Raises:
        HTTPException: If there is an error fetching the embedding model.
    """
    try:
        # Select model name based on language
        model_name = env.RSA_EMB_MODEL  # Default model for English

        # Normalize language to uppercase for comparison
        language_upper = language.upper()

        if language_upper == "DE" or language_upper == "GERMAN":
            model_name = "roberta_model"  # German model
            logger.info(f"Selected German roberta model for language: {language}")
        else:
            # Default to English model
            logger.info(
                f"Selected English model ({env.RSA_EMB_MODEL}) for language: {language}"
            )

        # Get the model ID
        model_id = await get_metadata_lookup(
            table_name=env.CC_EMB_MODEL_METADATA,
            filter_condition=f"model_name='{model_name}'",
            return_column="id",
            token=token,
        )

        return model_id
    except Exception as e:
        logger.exception(f"Error in get_embedding_model_by_language: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error getting embedding model by language: {str(e)}",
        ) from e


@timeit
async def execute_crud_operations(
    api: str, params: dict, method: str = "GET", token: str = None
) -> tuple:
    """
    Execute CRUD operations on the given API asynchronously.

    Args:
        api (str): API endpoint.
        params (dict): Parameters for the API request.
        method (str): HTTP method to use for the request. Default is 'GET'.
                     Possible values: ['GET', 'POST', 'PUT', 'DELETE']
        token (str): Optional authorization token.

    Returns:
        tuple: Status (bool) and response data (list).

    Raises:
        ValueError: If an unsupported HTTP method is provided.
        HTTPException: If there is an error during the HTTP request.
    """
    status = True
    out = []
    headers = {}

    try:
        logger.info(f"api params: {api}, {params}, method: {method.upper()}")

        if token:
            headers["Authorization"] = f"Bearer {token}"

        method = method.upper()

        async with aiohttp.ClientSession() as session:
            if method == "GET":
                async with session.get(
                    api,
                    params=params,
                    headers=headers if headers else None,
                    timeout=100,
                ) as response:
                    response.raise_for_status()
                    response_json = await response.json()
            elif method == "POST":
                async with session.post(
                    api,
                    json=params,
                    headers=headers if headers else None,
                    timeout=100,
                ) as response:
                    response.raise_for_status()
                    response_json = await response.json()
            elif method == "PUT":
                async with session.put(
                    api,
                    json=params,
                    headers=headers if headers else None,
                    timeout=100,
                ) as response:
                    response.raise_for_status()
                    response_json = await response.json()
            elif method == "DELETE":
                async with session.delete(
                    api,
                    params=params,
                    headers=headers if headers else None,
                    timeout=100,
                ) as response:
                    response.raise_for_status()
                    response_json = await response.json()
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

        if response.status != 200:
            status = False
            logger.error(f"Request failed with status code {response.status}")

        logger.info(f"response: {response_json}")

        if status:
            # Handle case where data can be either a string or a dictionary
            data = response_json.get("data", {})
            if isinstance(data, dict):
                out = data.get("response", [])
            else:
                # If data is a string (success message), return it as the message
                out = data
    except aiohttp.ClientResponseError as e:
        logger.exception(f"Client response error in execute_crud_operations: {str(e)}")
        status = False
        raise HTTPException(
            status_code=e.status,
            detail="Error during CRUD operation",
        ) from e
    except Exception as e:
        logger.exception(f"Unexpected error in execute_crud_operations: {str(e)}")
        status = False
        raise HTTPException(
            status_code=500,
            detail="Unexpected error during CRUD operation",
        ) from e

    return status, out


@timeit
async def fetch_columns(
    space_name: str, space_id: Optional[UUID] = None, node_id: Optional[UUID] = None, token: str = None
) -> Tuple[bool, List[str]]:
    """
    Fetch columns for a given space using Services API.

    Args:
        space_name (str): Space name.
        space_id (UUID, optional): Space ID.
        node_id (UUID, optional): Org Node ID.
        token (str): The bearer token for authentication.

    Returns:
        status (bool): Status of the operation.
        out (list): List of columns.

    Raises:
        Exception: If there is an error in fetching columns.
    """
    status = False
    out = []

    try:
        # If no space_id is provided, attempt to fetch it using space_name
        if not space_id and space_name:
            filter_condition = f"space_name='{space_name}' & node_id='{node_id}'"

            params = {
                "table_name": env.CC_SPACE_METADATA_TABLE,
                "filter_conditions": filter_condition,
            }

            lookup_status, data = await execute_crud_operations(
                env.ORCHESTRATOR_LOOKUP_API, params, token=token
            )

            if lookup_status and data:
                space_id = data[0]["id"]
                logger.info(f"space_id: {space_id}")
            else:
                logger.info(f"No space_id for space_name: {space_name}")
                return status, out

        # If space_id is available, proceed with column lookup
        if space_id:
            # Construct URL with space_id as path parameter
            space_api_url = f"{env.SPACE_LOOKUP_API}/{space_id}"
            # Use a filter condition that limits the response to 1 row, since we only want the column names
            params = {
                "filter_conditions": "row_id='random_id'",
            }

            try:
                headers = {}
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        space_api_url, params=params, headers=headers, timeout=100
                    ) as response:
                        response.raise_for_status()

                        response_json = await response.json()

                        logger.info(f"Services API response: {response_json}")

                        # Check if the request was successful
                        api_status = response_json.get("status", {})
                        if not api_status.get("success", False):
                            error_msg = api_status.get("message", "Unknown error")
                            logger.error(f"Services API returned error: {error_msg}")
                            raise ValueError(f"API error: {error_msg}")

                        # Extract data from Services API response format
                        # Response structure: {"status": {...}, "data": {"col1": {...}, "col2": {...}}}
                        data_field = response_json.get("data", {})

                        # Services API returns data nested under "Details"
                        if isinstance(data_field, dict):
                            details = data_field.get("data", data_field)
                            out = list(details.keys())
                            status = True
                        elif isinstance(data_field, str):
                            # Handle string response if any
                            data = json.loads(data_field)
                            details = data.get("data", data)
                            out = list(details.keys())
                            status = True
                        else:
                            raise ValueError(
                                f"Unexpected format for 'data' field: {type(data_field)}"
                            )
            except aiohttp.ClientResponseError as e:
                logger.exception(
                    f"Client response error while fetching columns: {str(e)}"
                )
            except ValueError as e:
                logger.error(f"Error parsing Services API response: {str(e)}")
            except Exception as e:
                logger.exception(f"Unexpected error in column lookup: {str(e)}")
        else:
            logger.error("No space_id available to fetch columns")

    except Exception as e:
        logger.exception(f"Unexpected error in fetch_columns: {str(e)}")

    return status, out


@timeit
async def fetch_saved_config_values(
    node_id: UUID, usecase_name: str, token: str
) -> Tuple[bool, Dict[str, Any]]:
    """
    Fetch the saved configuration values for a use case.

    Args:
    node_id (UUID): Node id.
    usecase_name (str): Name of the use case.
    token (str): The bearer token for authentication.

    Returns:
    tuple (Tuple[bool, Dict[str, Any]]): Tuple containing status and configuration values or error message.

    Raises:
    Exception: If there is an error while fetching configuration values.
    """
    config_values = {}
    try:
        use_case_id = await get_metadata_lookup(
            table_name=env.CC_USECASE_METADATA,
            filter_condition=f"name='{usecase_name}'",
            return_column="id",
            token=token,
        )

        params = {
            "table_name": env.USECASE_CONFIG_TABLE,
            "filter_conditions": f"use_case_name_id='{use_case_id}'&node_id='{node_id}'",
        }

        _, data = await execute_crud_operations(env.ORCHESTRATOR_LOOKUP_API, params, token=token)

        if _ and data:
            config_values["id"] = data[0]["id"]
            config_values["constants"] = data[0]["constants"]

        return True, config_values
    except Exception as e:
        logger.exception(f"Exception at fetch_saved_config_values: {str(e)}")
        raise


@timeit
async def map_users2projects(node_id: str, user_ids: list[str], token: str) -> bool:
    """
    Maps users to a project node.

    Args:
        node_id (str): The ID of the node.
        user_ids (list[str]): A list of user IDs to be mapped to the node.
        token (str): The bearer token for authentication.

    Returns:
        bool: True if the operation was successful, False otherwise.

    Raises:
        Exception: If an error occurs during the operation.
    """
    status = False
    try:
        logger.info("Mapping users to projects")

        for user_id in user_ids:
            user_data = {
                "node_id": node_id,
                "user_id": user_id,
            }

            params = {
                "table_name": env.USERS_PROJECTS_TABLE,
                "row_datas": [user_data],
            }

            status, _ = await execute_crud_operations(
                env.CC_INSERT_API, params, method="POST", token=token
            )

            if not status:
                break

        return status
    except aiohttp.ClientResponseError as e:
        logger.exception(f"Client response error in map_users2projects: {str(e)}")
        return status


@timeit
async def upload_doors_requirements_file(
    file: io.BytesIO,
    filename: str,
    content_type: str,
    ucId: str,
    project_name: str = None,
    bearer_token: str = None,
):
    """
    Upload DOORS requirements file using create space service API

    Args:
        file: file object containing requirements data
        filename: original filename
        content_type: content type of the file
        ucId: use case ID
        project_name: name of the project to determine org_unit_id
        bearer_token: authorization token (optional)

    Returns:
        Response from the upload service API
    """
    try:
        # Log bearer token only if provided
        if bearer_token:
            logger.info(
                f"Bearer token: {bearer_token[:10]}..."
                if len(bearer_token) > 10
                else f"Bearer token: {bearer_token}"
            )
        else:
            logger.info("No bearer token provided, proceeding with anonymous access")

        # Get file extension from the original filename
        file_extension = filename.split(".")[-1] if "." in filename else "json"

        # Use project_name as the base for the unique filename if provided, otherwise use original filename
        if project_name:
            # Create unique filename with project_name and ucId
            unique_filename = f"{project_name}_{ucId}.{file_extension}"
            logger.info(
                f"Using project_name '{project_name}' for filename: {unique_filename}"
            )
        else:
            # Fallback to using original filename if project_name is not provided
            base_name = filename.split(".")[0]
            unique_filename = f"{base_name}_{ucId}.{file_extension}"
            logger.info(
                f"Project name not provided, using original filename base: {unique_filename}"
            )

        # Get space type ID for requirements
        space_type_id = await get_space_type_id(env.SW_STANDARD_TYPE, bearer_token)
        logger.info(f"Retrieved space_type_id: {space_type_id}")

        # Get org_unit_id dynamically if project_name is provided
        if project_name:
            org_unit_id = await get_orgunit_id_from_project_name(project_name, bearer_token)
            logger.info(
                f"Using org_unit_id from project name '{project_name}': {org_unit_id}"
            )
        else:
            # Try to get from usecase ID first
            try:
                org_unit_id = await get_orgunit_id_from_usecase_id(ucId, bearer_token)
                logger.info(f"Using org_unit_id from usecase ID: {org_unit_id}")
            except Exception as e:
                # Fall back to hardcoded value if all else fails
                org_unit_id = "e0e90333-a92f-489a-93eb-88a889a66ed7"
                logger.warning(
                    f"Failed to get org_unit_id dynamically: {str(e)}, using hardcoded value: {org_unit_id}"
                )

        # Use the direct URL from your curl example
        upload_url = f"{env.SERVICES_API}/spaces"
        logger.info(f"Using upload URL: {upload_url}")

        # Prepare data as form fields exactly like in the curl example
        data = {
            "orgUnitId": org_unit_id,
            "spaceName": unique_filename,
            "spaceTypeId": space_type_id,
            "description": f"DOORS Requirements for {unique_filename}",
            "overrideArtifact": "true",  # String instead of boolean
            "rawFile": "true",  # String instead of boolean
            "isConfluence": "false",  # Additional parameter from curl
        }

        # Prepare headers - only add Authorization if bearer_token is provided
        headers = {"accept": "application/json"}
        if bearer_token and bearer_token.strip():
            # Make sure the format matches exactly (notice "Bearer Bearer" in your curl)
            if bearer_token.startswith("Bearer "):
                headers["Authorization"] = bearer_token
            else:
                headers["Authorization"] = f"Bearer {bearer_token}"

            logger.info(
                f"Using authorization header: {headers['Authorization'][:20]}..."
            )
        else:
            logger.info("Proceeding without Authorization header")

        # Prepare files for upload - make sure it's in the same format as curl
        files = None
        if file:
            logger.info(f"File name: {unique_filename}")
            logger.info(f"File content type: {content_type}")

            # Reset file position to beginning
            file.seek(0)

            # Create files dict for multipart/form-data upload
            files = {"file": (unique_filename, file.read(), content_type)}

        logger.info(f"Upload payload: {data}")

        # Execute the upload request using the same format as your curl command
        response = requests.post(
            upload_url,
            headers=headers,
            files=files,
            data=data,  # Use data not json
            timeout=3000,
        )

        response_dict = response.json()
        status_code = response.status_code

        logger.info(f"Status code: {status_code}")
        logger.info(f"Response: {response_dict}")

        # Return extended response with additional metadata
        return {
            "status_code": status_code,
            "response": response_dict,
            "filename": unique_filename,
            "ucId": ucId,
        }

    except Exception as e:
        logger.exception(f"Error in upload_doors_requirements_file: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error uploading DOORS requirements file: {str(e)}"
        )


async def get_orgunit_id_from_usecase_id(usecase_id: str, token: str):
    """
    Fetches the organization unit ID based on the provided use case ID.

    Args:
        usecase_id: The ID of the use case
        token: The bearer token for authentication

    Returns:
        The organization unit ID for the specified use case
    """
    try:
        table_name = env.UC_CONFIG_TABLE_NAME
        filter_condition = f"id='{usecase_id}'"
        return_column = "node_id"

        org_unit_id = await get_metadata_lookup(
            table_name=table_name,
            filter_condition=filter_condition,
            return_column=return_column,
            token=token,
        )

        return org_unit_id
    except Exception as e:
        logger.exception(f"Error in get_orgunit_id_from_usecase_id: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error retrieving org unit ID: {str(e)}"
        )


async def get_space_type_id(space_type_name: str, token: str):
    """
    Fetches the space type ID based on the provided space type name.

    Args:
        space_type_name: The name of the space type
        token: The bearer token for authentication

    Returns:
        The space type ID
    """
    try:
        table_name = (
            env.ARTIFACT_TYPE_TABLE
        )  # Using environment variable instead of hardcoded string
        filter_condition = f"name='{space_type_name}'"
        return_column = "id"

        space_type_id = await get_metadata_lookup(
            table_name=table_name,
            filter_condition=filter_condition,
            return_column=return_column,
            token=token,
        )

        return space_type_id
    except Exception as e:
        logger.exception(f"Error in get_space_type_id: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error retrieving space type ID: {str(e)}"
        )


async def get_orgunit_id_from_project_name(project_name: str, token: str):
    """
    Fetches the organization unit ID based on the provided project name
    using the metadata lookup API.

    Args:
        project_name: The name of the project
        token: The bearer token for authentication

    Returns:
        The organization unit ID for the specified project
    """
    try:
        table_name = env.ORG_HIERARCHY_TABLE
        filter_condition = f"name='{project_name}'"
        return_column = "parent_id"

        logger.info(f"Fetching org unit ID for project: {project_name}")

        org_unit_id = await get_metadata_lookup(
            table_name=table_name,
            filter_condition=filter_condition,
            return_column=return_column,
            token=token,
        )

        logger.info(f"Retrieved org_unit_id for project {project_name}: {org_unit_id}")
        return org_unit_id
    except Exception as e:
        logger.exception(f"Error in get_orgunit_id_from_project_name: {str(e)}")
        # Fall back to hardcoded ID if lookup fails
        fallback_id = "e0e90333-a92f-489a-93eb-88a889a66ed7"
        logger.warning(f"Falling back to hardcoded org_unit_id: {fallback_id}")
        return fallback_id


async def get_space_file(ucid: str, project_name: str, bearer_token: str = None):
    """
    Get file content from space by looking up the space ID using the project_name and ucid

    Args:
        ucid: Use case ID
        project_name: Base project name without extension
        bearer_token: Optional authorization token

    Returns:
        BytesIO object containing the file content, or None if retrieval fails
    """
    try:
        # Construct the full filename pattern as used in upload (project_name_ucid.json)
        file_base = project_name.split(".")[0] if "." in project_name else project_name
        full_filename = f"{file_base}_{ucid}.json"
        logger.info(f"Looking up space for file: {full_filename}")

        # Use the existing get_metadata_lookup function
        filter_condition = f"space_name='{full_filename}'"

        try:
            # Get metadata using the existing utility function
            metadata = await get_metadata_lookup(
                table_name=env.CC_SPACE_METADATA_TABLE,
                filter_condition=filter_condition,
                return_column=None,  # Get all columns
            )

            # Extract space ID
            if metadata and metadata.get("response") and len(metadata["response"]) > 0:
                space_id = metadata["response"][0].get("id")
                if not space_id:
                    logger.error(
                        f"Space ID not found in metadata response for {full_filename}"
                    )
                    return None

                logger.info(f"Found space ID: {space_id} for file {full_filename}")
            else:
                logger.error(f"No space found for filename {full_filename}")
                return None

        except Exception as e:
            logger.error(f"Error during metadata lookup: {str(e)}")
            return None

        # Prepare headers for download request - only add Authorization if bearer_token is provided
        headers = {"accept": "application/json"}
        if bearer_token and bearer_token.strip():
            # Make sure the format matches exactly
            if bearer_token.startswith("Bearer "):
                headers["Authorization"] = bearer_token
            else:
                headers["Authorization"] = f"Bearer {bearer_token}"

            logger.info(
                f"Using authorization header: {headers['Authorization'][:20]}..."
            )
        else:
            logger.info("Proceeding without Authorization header")

        # Now download the file using the space ID
        download_params = {
            "spaceId": space_id,
            "filename": full_filename,
        }

        logger.info(f"Downloading file with params: {download_params}")
        download_response = requests.post(
            url=env.RAW_FILES_API,
            json=download_params,
            headers=headers,  # Add headers with token
            timeout=3000,
        )

        if download_response.status_code != 200:
            logger.error(
                f"File download failed with status {download_response.status_code}: {download_response.text}"
            )
            return None

        logger.info(f"Successfully downloaded file {full_filename}")
        return io.BytesIO(download_response.content)

    except Exception as e:
        logger.exception(f"Error in get_space_file: {str(e)}")
        return None


@timeit
async def save_to_blob_storage(data: List[dict], blob_name: str) -> str:
    """
    Save data to Azure Blob Storage.

    Args:
        data (List[dict]): Data to save
        blob_name (str): Name of the blob file to save

    Returns:
        str: URL of the saved blob

    Raises:
        HTTPException: If there is an error saving to blob storage
    """
    try:
        # Initialize the Blob Service Client
        blob_service_client = BlobServiceClient.from_connection_string(
            env.AZURE_BLOB_CONNECTION_STRING
        )

        # Get or create the container
        container_client = blob_service_client.get_container_client(
            env.AZURE_BLOB_CONTAINER_NAME
        )
        if not container_client.exists():
            await container_client.create_container()

        # Check if blob exists, if so, read and append data
        blob_client = container_client.get_blob_client(blob_name)

        # Save to blob storage
        # Ensure data is saved under the "results" key as a list
        content_settings = ContentSettings(content_type="application/json")
        json_data = json.dumps(data).encode("utf-8")
        blob_client.upload_blob(
            json_data, content_settings=content_settings, overwrite=True
        )

        # Return the blob URL
        blob_url = blob_client.url
        logger.info(f"Data saved to blob storage: {blob_url}")
        return blob_url

    except Exception as e:
        logger.error("Error saving to blob storage")
        raise HTTPException(
            status_code=500, detail=f"Error saving to blob storage: {str(e)}"
        )


@timeit
async def get_from_blob_storage(
    ucid: str, user: str, file_path: Optional[str] = ""
) -> dict:
    """
    Retrieve data from Azure Blob Storage.

    Args:
        ucid (str): Use case ID
        request_id (str): Unique identifier for the request
        page (int): Page number, defaults to 1

    Returns:
        dict: Retrieved data

    Raises:
        HTTPException: If there is an error retrieving from blob storage
    """
    try:
        # Initialize the Blob Service Client
        blob_service_client = BlobServiceClient.from_connection_string(
            env.AZURE_BLOB_CONNECTION_STRING
        )

        # Get the container client
        container_client = blob_service_client.get_container_client(
            env.AZURE_BLOB_CONTAINER_NAME
        )

        # List blobs with the prefix to find the right files
        prefix = f"{ucid}_{user}_saved_response"
        blobs = container_client.list_blobs(name_starts_with=prefix)

        # Find the blob for the specified page
        target_blob_name = None
        if not target_blob_name and file_path:
            target_blob_name = file_path

        if not target_blob_name:
            for blob in blobs:
                if f"{prefix}.json" in blob.name:
                    target_blob_name = blob.name
                    break

        if not target_blob_name:
            raise HTTPException(
                status_code=404,
                detail=f"Data for ucid {ucid} not found for request {prefix}",
            )

        # Get the blob client and download the data
        blob_client = container_client.get_blob_client(target_blob_name)
        blob_data = blob_client.download_blob()
        blob_content = blob_data.readall()
        if file_path:
            zip_stream = BytesIO(blob_content)
            return zip_stream
        logger.info(f"Retrieved blob content for {target_blob_name}")
        # Parse and return the data
        data = json.loads(blob_content)
        return data

    except ResourceNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Data not found for request {prefix}, ucid {ucid}",
        )
    except Exception as e:
        logger.error("Error retrieving from blob storage")
        raise HTTPException(
            status_code=500, detail=f"Error retrieving from blob storage: {str(e)}"
        )


def setup_adf_client():
    """
    Set up the Azure Data Factory client using the DefaultAzureCredential.

    Returns:
        DataFactoryManagementClient: The initialized ADF client.
    Raises:
        HTTPException: If authentication or client setup fails.
    """
    try:
        logger.info("Setting up Azure Data Factory client.")

        original_send = requests.Session.send

        def send_with_verify(*args, **kwargs):
            kwargs["verify"] = False
            return original_send(*args, **kwargs)

        requests.Session.send = send_with_verify

        credential = ClientSecretCredential(
            tenant_id=env.USERLIST_TENANT_ID,
            client_id=env.ADF_CLIENT_ID,
            client_secret=env.ADF_CLIENT_SECRET,
        )
        client = SecretClient(vault_url=env.KEY_VAULT_URL, credential=credential)
        subscription_id = client.get_secret(env.AZURE_SUBSCRIPTION_ID).value
        adf_client = DataFactoryManagementClient(credential, subscription_id)
        logger.info("Azure Data Factory client setup successful.")
        return adf_client
    except Exception as e:
        logger.exception("Failed to set up Azure Data Factory client")
        raise HTTPException(
            status_code=500, detail="Failed to set up Azure Data Factory client"
        ) from e


def get_pipeline_progress(run_id, adf_client):
    """
    Gets the progress of a running pipeline.

    Args:
        run_id: The pipeline run ID
        usecase_id: The ID of the use case

    Returns:
        dict: Progress information including percentage and activity statuses
    """
    try:
        # Get pipeline run information
        pipeline_run = adf_client.pipeline_runs.get(
            resource_group_name=env.AZURE_RESOURCE_GROUP,
            factory_name=env.AZURE_DATA_FACTORY_NAME,
            run_id=run_id,
        )

        # Get all activities from the pipeline definition
        pipeline = adf_client.pipelines.get(
            resource_group_name=env.AZURE_RESOURCE_GROUP,
            factory_name=env.AZURE_DATA_FACTORY_NAME,
            pipeline_name=env.PIPELINE_NAME,
        )

        # Extract activity names from pipeline definition
        expected_activities = []
        if pipeline.activities:
            expected_activities = [activity.name for activity in pipeline.activities]
            logger.info(
                f"Dynamically retrieved activities from pipeline: {expected_activities}"
            )

        # If no activities found, log warning
        if not expected_activities:
            logger.warning(
                f"No activities found in pipeline definition for {env.PIPELINE_NAME}"
            )

        # If run is complete, return final status
        if pipeline_run.status in ["Succeeded", "Failed", "Cancelled"]:
            return {
                "run_id": run_id,
                "status": pipeline_run.status,
                "progress_percent": 100 if pipeline_run.status == "Succeeded" else 0,
                "start_time": pipeline_run.run_start,
                "end_time": pipeline_run.run_end,
                "message": f"Pipeline {pipeline_run.status.lower()}",
            }

        # Get activity status using simplified approach
        activity_runs = adf_client.activity_runs.query_by_pipeline_run(
            resource_group_name=env.AZURE_RESOURCE_GROUP,
            factory_name=env.AZURE_DATA_FACTORY_NAME,
            run_id=run_id,
            filter_parameters=None,  # No filter needed
        )

        completed = 0
        activity_details = {}

        # Track unique top-level activities to avoid double counting ForEach child activities
        top_level_activities = set()
        child_activities = set()

        # First pass: identify top-level activities vs child activities
        for activity in activity_runs.value:
            activity_name = activity.activity_name

            # If we have expected activities from pipeline definition, use those as top-level
            if expected_activities and activity_name in expected_activities:
                top_level_activities.add(activity_name)
            elif expected_activities:
                # If we have expected activities but this activity isn't in them, it's a child
                child_activities.add(activity_name)
                logger.debug(f"Identified child activity: {activity_name}")
            else:
                # If no expected activities, we need to infer based on activity characteristics
                # Child activities from ForEach typically have specific patterns or are duplicates
                # For now, add all to top-level and we'll deduplicate later
                top_level_activities.add(activity_name)

        # If no expected activities were found from pipeline definition,
        # filter out obvious child activities based on the pattern you mentioned
        if not expected_activities:
            # Build expected activities from top-level only, avoiding ForEach child duplicates
            activity_counts = {}
            for activity in activity_runs.value:
                activity_name = activity.activity_name
                activity_counts[activity_name] = (
                    activity_counts.get(activity_name, 0) + 1
                )

            # If an activity appears multiple times, keep only one instance for progress
            # This handles the ForEach child activities case
            for activity_name, count in activity_counts.items():
                if count == 1 or activity_name == "process requirements":
                    # Single occurrence or the ForEach parent - treat as top-level
                    expected_activities.append(activity_name)
                    if activity_name in child_activities:
                        child_activities.remove(activity_name)
                        top_level_activities.add(activity_name)
                else:
                    # Multiple occurrences - likely child activities from ForEach
                    logger.debug(
                        f"Activity '{activity_name}' appears {count} times - treating as child activity"
                    )
                    if activity_name in top_level_activities:
                        top_level_activities.remove(activity_name)
                    child_activities.add(activity_name)

        # Second pass: process only top-level activities for progress calculation
        for activity in activity_runs.value:
            activity_name = activity.activity_name

            # Store detailed activity information for all activities (for debugging)
            activity_details[activity_name] = {
                "status": activity.status,
                "type": activity.activity_type,
                "start": (
                    activity.activity_run_start.strftime("%Y-%m-%d %H:%M:%S")
                    if activity.activity_run_start
                    else None
                ),
                "end": (
                    activity.activity_run_end.strftime("%Y-%m-%d %H:%M:%S")
                    if activity.activity_run_end
                    else None
                ),
                "duration_seconds": (
                    activity.duration_in_ms / 1000 if activity.duration_in_ms else None
                ),
                "is_child_activity": activity_name in child_activities,
            }

            # Only count top-level activities for progress calculation
            # Use expected_activities list for definitive top-level check
            if activity_name in expected_activities:
                if activity.status in ("Succeeded", "Failed", "Cancelled"):
                    completed += 1
                    logger.debug(
                        f"Counting completed top-level activity: {activity_name}"
                    )

        total = len(expected_activities)
        progress_percent = (completed / total) * 100 if total > 0 else 0

        logger.info(
            f"Pipeline progress calculation - Total activities: {total}, Completed: {completed}"
        )
        logger.info(f"Expected activities for progress: {expected_activities}")
        logger.info(
            f"Child activities (excluded from progress): {list(child_activities)}"
        )
        logger.info(f"Pipeline progress for run_id {run_id}: {progress_percent:.0f}%")

        return {
            "run_id": run_id,
            "status": pipeline_run.status,
            "progress_percent": progress_percent,
            "start_time": pipeline_run.run_start,
            "activity_details": activity_details,
            "message": f"Pipeline in progress: {progress_percent:.0f}% complete",
        }
    except Exception as e:
        logger.error(f"Error getting pipeline progress: {str(e)}")
        raise


async def log_user_data(
    username: str,
    ntid: str,
    timestamp: str,
    usecase_name: str = "RSA",
) -> None:
    """
    Logs user data to MiDAS database using department information fetched from the departments API.

    Args:
        username (str): The username of the user.
        ntid (str): The NTID of the user.
        timestamp (str): The timestamp of the log entry.
        usecase_name (str): The use case name. Defaults to "RSA".

    Returns:
        None
    """
    logger.info(
        f"Logging user data to MiDAS database: {username}, {ntid}, {timestamp}, {usecase_name}"
    )

    try:
        # First, fetch department information from the departments API
        department_params = {"username": username}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    env.DEPARTMENTS_URL, params=department_params
                ) as response:
                    response.raise_for_status()
                    dept_response = await response.json()

                    # Extract department information from the response
                    if (
                        "data" in dept_response
                        and "gb_bu_list" in dept_response["data"]
                        and dept_response["data"]["gb_bu_list"]
                    ):
                        # Use the first department in the list
                        first_dept = dept_response["data"]["gb_bu_list"][0]
                        gb = first_dept.get("GB", env.PJ_MIDAS)
                        bu = first_dept.get("BU", env.PJ_MIDAS)
                        dept = first_dept.get("dept", "NA")
                        if dept == "NA":
                            dept = env.PJ_MIDAS
                        logger.info(
                            f"Using department information: GB={gb}, BU={bu}, Dept={dept}"
                        )
                    else:
                        logger.warning(
                            "No department information found in the API response"
                        )
                        gb = env.PJ_MIDAS
                        bu = env.PJ_MIDAS
                        dept = env.PJ_MIDAS
        except Exception as e:
            logger.error(f"Error fetching department information: {str(e)}")
            gb = env.PJ_MIDAS
            bu = env.PJ_MIDAS
            dept = env.PJ_MIDAS

        if gb == env.PJ_MIDAS or bu == env.PJ_MIDAS or dept == env.PJ_MIDAS:
            ntid = env.MIDAS_NTID
            gb = env.PJ_MIDAS
            bu = env.PJ_MIDAS
            dept = env.PJ_MIDAS

        # Prepare the payload for logging user data
        payload = {
            "table_name": "user_analytics",
            "row_datas": [
                {
                    "timestamp": timestamp,
                    "user_name": username,
                    "usecase_name": usecase_name,
                    "gb": gb,
                    "bu": bu,
                    "ntid": ntid,
                }
            ],
        }

        logger.info(f"Payload for user analytics: {payload}")

        # Use execute_crud_operations to send the data
        status, response = await execute_crud_operations(
            api=env.CC_INSERT_API, params=payload, method="POST"
        )

        if status:
            logger.info("Successfully logged user data to MiDAS database.")
        else:
            logger.error(f"Failed to log user data. Response: {response}")

    except Exception as e:
        logger.error(f"An error occurred while logging user data: {str(e)}")


@timeit
async def get_usecase_name_id(usecase_name: str = "RSA", token: str = None) -> str:
    """
    Retrieves the use case name ID for a given use case name.

    Args:
        usecase_name (str): The name of the use case. Defaults to "RSA".
        token (str): The bearer token for authentication.

    Returns:
        str: The use case name ID.

    Raises:
        Exception: If an error occurs while fetching the use case name ID.
    """
    try:
        usecase_name_id = await get_metadata_lookup(
            table_name=env.USECASE_METADATA_TABLE,
            filter_condition=f"name='{usecase_name}'",
            return_column="id",
            token=token,
        )
        logger.info(
            f"Retrieved use case name ID: {usecase_name_id} for use case: {usecase_name}"
        )
        return usecase_name_id
    except Exception as e:
        logger.exception(
            f"Error fetching use case name ID for {usecase_name}: {str(e)}"
        )
        raise


@timeit
async def get_usecase_config_id(node_id: str, usecase_name_id: str, token: str) -> str:
    """
    Retrieves the use case config ID for a given node ID and use case name ID.

    Args:
        node_id (str): The node ID.
        usecase_name_id (str): The use case name ID.
        token (str): The bearer token for authentication.

    Returns:
        str: The use case config ID.

    Raises:
        Exception: If an error occurs while fetching the use case config ID.
    """
    try:
        usecase_config_id = await get_metadata_lookup(
            table_name=env.USECASE_CONFIG_TABLE,
            filter_condition=f"node_id='{node_id}' & use_case_name_id='{usecase_name_id}'",
            return_column="id",
            token=token,
        )
        logger.info(
            f"Retrieved use case config ID: {usecase_config_id} for node: {node_id}"
        )
        return usecase_config_id
    except Exception as e:
        logger.exception(
            f"Error fetching use case config ID for node {node_id}: {str(e)}"
        )
        raise


@timeit
async def get_user_id_by_email(email_address: str, token: str) -> str:
    """
    Retrieves the user ID for a given email address.

    Args:
        email_address (str): The email address of the user.
        token (str): The bearer token for authentication.

    Returns:
        str: The user ID.

    Raises:
        Exception: If an error occurs while fetching the user ID.
    """
    try:
        user_id = await get_metadata_lookup(
            table_name=env.USER_TABLE,
            filter_condition=f"email_address='{email_address}'",
            return_column="id",
            token=token,
        )
        logger.info(f"Retrieved user ID: {user_id} for email: {email_address}")
        return user_id
    except Exception as e:
        logger.exception(f"Error fetching user ID for email {email_address}: {str(e)}")
        raise

