from typing import Dict, List, Any, Tuple
import uuid
import copy
import pandas as pd
import io
import aiohttp
import requests
from loguru import logger

from core.config.environment import env
from common.utils.common_utils import (
    execute_crud_operations,
    fetch_columns,
    fetch_saved_config_values,
    get_metadata_lookup,
    get_space_type_id,
    get_orgunit_id_from_project_name,
    get_embedding_model_by_language,
)
from services.gb_admin_flow.gb_admin_servicemodels import (
    BaseProject,
    RSAConstants,
    RSAConfig,
)

rsa_fields_map = {
    env.SYS2_REQ_PHASE: [
        env.RSA_REQ_ID,
        env.RSA_MODULE,
        env.RSA_TEXT,
        env.RSA_ADDITIONAL_TEXT,
    ],
    env.SYS1_REQ_PHASE: [
        env.RSA_REQ_ID,
        env.RSA_MODULE,
        env.RSA_TEXT,
        env.RSA_ADDITIONAL_TEXT,
    ],  # add correct fields for RSA SYS1
}

rsa_keys_mapping = {
    env.RSA_REQ_ID: env.REQ_ID,
    env.RSA_MODULE: env.REQ_MODULE,
    env.RSA_TEXT: env.REQ_TEXT,
    env.RSA_ADDITIONAL_TEXT: env.REQ_ADDITIONAL_TEXT,
    env.RSA_BASE_PROJECTS: env.BASE_PROJECT,
}


class GBAdminService:
    def __init__(self):
        logger.info("RSA Service initiated")

    async def get_phase_id_by_name(self, phase_name: str, token: str) -> uuid.UUID:
        """
        Fetch the phase id by phase name from the PHASES_TABLE.

        Args:
            phase_name (str): The phase name.
            token (str): The bearer token for authentication.

        Returns:
            phase_id (uuid.UUID): The id of the phase.

        Raises:
            Exception: If an error occurs while fetching the phase id.
        """
        try:
            logger.info("Getting the phase id using phase name")

            params = {
                env.TABLE_NAME: env.PHASES_TABLE,
                env.TABLE_FILTER_CONDITIONS: f"name='{phase_name}'",
            }

            _, response = await execute_crud_operations(
                env.ORCHESTRATOR_LOOKUP_API, params, token=token
            )

            phase_id = response[0]["id"]
            return phase_id
        except Exception as e:
            logger.exception(f"Error in get_phase_id_by_name: {str(e)}")
            raise

    async def get_phase_id_by_rank(self, phase_rank: str, token: str) -> uuid.UUID:
        """
        Fetch the phase id by phase ranks from the PHASES_TABLE.

        Args:
            phase_rank (str): The phase rank.
            token (str): The bearer token for authentication.

        Returns:
            phase_id (UUID): The id of the phase.

        Raises:
            Exception: If an error occurs while fetching the phase id.
        """
        try:
            logger.info("Getting the phase id using phase rank")

            params = {
                env.TABLE_NAME: env.PHASES_TABLE,
                env.TABLE_FILTER_CONDITIONS: f"rank='{phase_rank}'",
            }

            _, response = await execute_crud_operations(
                env.ORCHESTRATOR_LOOKUP_API, params, token=token
            )

            phase_id = response[0]["id"]
            return phase_id
        except Exception as e:
            logger.exception(f"Error in get_phase_id_by_rank: {str(e)}")
            raise

    async def fetch_rsa_columns(
        self, node_id: uuid.UUID, phase_name: str, token: str
    ) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Fetch RSA columns based on node_id and input type.

        Args:
            node_id (uuid.UUID): The ID of the node.
            phase_name (str): Phase name.
            token (str): The bearer token for authentication.

        Returns:
            status (bool): Status flag indicating success or failure.
            columns (List[Dict[str, Any]]): A list of columns.

        Raises:
            Exception: If an error occurs while fetching the RSA columns.
        """
        status = True
        out = []
        try:
            node_name = await get_metadata_lookup(
                table_name=env.ORG_HIERARCHY_TABLE,
                filter_condition=f"id='{node_id}'",
                return_column="name",
                token=token,
            )

            space_name = (
                node_name.replace(" ", "_")
                + "_"
                + phase_name.translate(str.maketrans({" ": "_", ".": "_"}))
            )

            _, columns = await fetch_columns(space_name=space_name, node_id=node_id, token=token)

            # Filter out unwanted columns (row_id and artifact_name)
            filtered_columns = [
                column
                for column in columns
                if column not in [env.TABLE_ROW_ID, env.TABLE_ARTIFACT_NAME]
            ]

            out = [
                {env.NAME: column, env.SELECTED: False} for column in filtered_columns
            ]

        except Exception as e:
            logger.exception(f"Error in fetch_rsa_columns: {str(e)}")
            status = False

        return status, out

    async def add_phases(
        self,
        project_mapping: Dict[str, Any],
        key: str,
        phase_name: str,
        token: str,
    ) -> Dict[str, Any]:
        """
        Add phase information to the output dictionary.

        Args:
            project_mapping (Dict[str, Any]): The output dictionary.
            key (str): The key for the phase.
            phase_name (str): The phase name.
            token (str): The bearer token for authentication.

        Returns:
            Dict[str, Any]: Updated output dictionary with phase info.

        Raises:
            Exception: If an error occurs while adding phases.
        """
        try:
            phase_id = await self.get_phase_id_by_name(phase_name, token)
            project_mapping[key].update(
                {
                    env.PHASE_ID: phase_id,
                    env.PHASE_NAME: phase_name,
                }
            )
            return project_mapping
        except Exception as e:
            logger.exception(f"Error in add_phases: {str(e)}")
            raise

    async def add_columns(
        self,
        project_mapping: Dict[str, Any],
        key: str,
        phase_name: str,
        node_id: uuid.UUID,
        token: str,
    ) -> Dict[str, Any]:
        """
        Add columns (fields) to the output dictionary.

        Args:
            project_mapping (Dict[str, Any]): The output dictionary.
            key (str): The key for the phase.
            phase_name (str): The phase name.
            node_id (uuid.UUID): The ID of the node.
            token (str): The bearer token for authentication.

        Returns:
            Dict[str, Any]: Updated output dictionary with column info.

        Raises:
            Exception: If an error occurs while adding columns.
        """
        try:
            project_mapping[key][env.FIELDS] = {}
            _, columns = await self.fetch_rsa_columns(node_id, phase_name, token)

            for field in rsa_fields_map[phase_name]:
                project_mapping[key][env.FIELDS][field] = columns
            return project_mapping
        except Exception as e:
            logger.exception(f"Error in add_columns: {str(e)}")
            raise

    async def add_base_projects(
        self, node_id: uuid.UUID, phase_rank: int, token: str
    ) -> List[BaseProject]:
        """
        Add base projects to the output dictionary based on node hierarchy.

        This function handles two paths based on the parent node's type:
        1. If parent node has rank 4 (sub_domain), it gets the parent of that node (rank 3 - domain),
           then finds all sub_domains under that domain, and finally gets all projects under those sub_domains.
        2. If parent node has rank 3 (domain), it gets all sub_domains under that domain,
           and then all projects under those sub_domains.

        Args:
            node_id (uuid.UUID): The ID of the node.
            phase_rank (int): The phase rank.
            token (str): The bearer token for authentication.

        Returns:
            base_projects (List[dict]): A list of base projects, each with "id", "name", and "selected" attributes.

        Raises:
            Exception: If an error occurs while adding base projects.
        """
        try:
            base_projects = []
            # phase_id = await self.get_phase_id_by_rank(env.SYS_2_RANK)
            phase_id = await self.get_phase_id_by_rank(phase_rank, token)

            # Get the parent ID and details of the current node
            node_parent_info = await get_metadata_lookup(
                table_name=env.ORG_HIERARCHY_TABLE,
                filter_condition=f"id='{node_id}'",
                return_column="",
                token=token,
            )

            node_parent_response = node_parent_info.get(env.RESPONSE, [])
            if not node_parent_response:
                logger.info(f"No parent info found for node ID: {node_id}")
                return base_projects

            parent_id = node_parent_response[0].get("parent_id")
            if not parent_id:
                logger.info(f"No parent ID found for node ID: {node_id}")
                return base_projects

            logger.info(f"Parent Node Id: {parent_id}")

            # Get parent node details to determine its type
            parent_node_info = await get_metadata_lookup(
                table_name=env.ORG_HIERARCHY_TABLE,
                filter_condition=f"id='{parent_id}'",
                return_column="",
                token=token,
            )

            parent_node_response = parent_node_info.get(env.RESPONSE, [])
            if not parent_node_response:
                logger.info(f"No info found for parent node ID: {parent_id}")
                return base_projects

            parent_node_type_id = parent_node_response[0].get("node_type_id")

            # Get node type info to determine the rank
            node_types = await get_metadata_lookup(
                table_name=env.NODE_TYPE_TABLE_NAME,
                filter_condition="",
                return_column="",
                token=token,
            )

            node_types_list = node_types.get(env.RESPONSE, [])

            # Create a mapping of node_type_id to rank for quick lookup
            node_type_rank_map = {nt["id"]: nt["rank"] for nt in node_types_list}
            parent_rank = node_type_rank_map.get(parent_node_type_id)

            # Target nodes to process based on rank logic
            target_nodes = []

            if parent_rank == 4:  # Parent is sub_domain (rank 4)
                # Get super parent (domain, rank 3)
                super_parent_id = parent_node_response[0].get("parent_id")
                if not super_parent_id:
                    logger.info(f"No super parent found for parent ID: {parent_id}")
                    return base_projects

                # Get all sub_domains under the domain
                sub_domains = await get_metadata_lookup(
                    table_name=env.ORG_HIERARCHY_TABLE,
                    filter_condition=f"parent_id='{super_parent_id}'",
                    return_column="",
                    token=token,
                )

                sub_domain_list = sub_domains.get(env.RESPONSE, [])

                # For each sub_domain, get all projects
                for sub_domain in sub_domain_list:
                    sub_domain_id = sub_domain.get("id")
                    sub_type_id = sub_domain.get("node_type_id")

                    # Verify this is a rank 4 node (sub_domain)
                    if node_type_rank_map.get(sub_type_id) == 4:
                        # Get projects under this sub_domain
                        projects_response = await get_metadata_lookup(
                            table_name=env.ORG_HIERARCHY_TABLE,
                            filter_condition=f"parent_id='{sub_domain_id}'",
                            return_column="",
                            token=token,
                        )
                        projects_list = projects_response.get(env.RESPONSE, [])
                        target_nodes.extend(projects_list)

            elif parent_rank == 3:  # Parent is domain (rank 3)
                # Get all sub_domains under this domain
                sub_domains = await get_metadata_lookup(
                    table_name=env.ORG_HIERARCHY_TABLE,
                    filter_condition=f"parent_id='{parent_id}'",
                    return_column="",
                    token=token,
                )

                sub_domain_list = sub_domains.get(env.RESPONSE, [])

                # For each node, if it's rank 4 (sub_domain), get its projects
                # If it's rank 5 (project), add it directly
                for node in sub_domain_list:
                    bu_node_id = node.get("id")
                    node_type_id = node.get("node_type_id")
                    node_rank = node_type_rank_map.get(node_type_id)

                    if node_rank == 5 and bu_node_id != node_id:  # It's a project
                        target_nodes.append(node)
                    elif node_rank == 4:  # It's a sub_domain
                        # Get projects under this sub_domain
                        projects_response = await get_metadata_lookup(
                            table_name=env.ORG_HIERARCHY_TABLE,
                            filter_condition=f"parent_id='{bu_node_id}'",
                            return_column="",
                            token=token,
                        )
                        projects_list = projects_response.get(env.RESPONSE, [])
                        target_nodes.extend(projects_list)

            else:
                logger.info(
                    f"Unsupported parent rank: {parent_rank} for node ID: {node_id}"
                )
                return base_projects
            # Process the target nodes (projects) to build the base_projects list
            processed_project_ids = set()  # To keep track of already processed projects
            for project in target_nodes:
                # Check if it's a project, hasn't been processed yet, and is not the current node
                if (
                    project.get(env.IS_PROJECT, False)
                    and project[env.ID] not in processed_project_ids
                    and project[env.ID] != str(node_id)
                ):
                    processed_project_ids.add(project[env.ID])
                    # Fetch space_id for each base project using phase_id and node_id
                    _response = await get_metadata_lookup(
                        table_name=env.CC_SPACE_METADATA_TABLE,
                        filter_condition=(
                            f"{env.CC_SPACE_METADATA_PHASE_ID}='{phase_id}' & "
                            f"{env.CC_SPACE_METADATA_NODE_ID}='{project[env.ID]}'"
                        ),
                        return_column="",
                        token=token,
                    )

                    # Handle case when space_id_response is empty
                    space_id_response = _response.get(env.RESPONSE, [])

                    if not space_id_response:
                        logger.info(
                            f"No space metadata found for phase_id: {phase_id}, node_id: {project[env.ID]}"
                        )
                        continue

                    space_data = space_id_response[0]
                    space_id = space_data.get(env.ID)
                    metadata_exists = bool(space_data.get(env.METADATA)["plain_table"])

                    # Check if project exists as SYS.2 requirement
                    if metadata_exists:
                        logger.info(
                            f"Metadata exists for space Id: {space_id} -  node Id: {project[env.ID]} , name: {project[env.PROJECT_PATH]}"
                        )
                        path_parts = project[env.PROJECT_PATH].split("/")
                        if len(path_parts) == 6:
                            project_name = f"{path_parts[-2]}/{path_parts[-1]}"
                        else:
                            project_name = path_parts[-1]
                        base_projects.append(
                            BaseProject(
                                id=project[env.ID],
                                name=project_name,
                                selected=False,
                            )
                        )
                    else:
                        logger.info(
                            f"No metadata found for space Id: {space_id} -  node Id: {project['id']}"
                        )

            logger.info(f"Base Projects: {base_projects}")
            print("Length of target nodes:", len(base_projects))

            return base_projects

        except Exception as e:
            logger.exception(f"Error in add_base_projects: {str(e)}")
            raise

    async def read_and_modify_space_data(
        self,
        space_id: str,
        combined_text_column: str,
        additional_text_column: str,
        project_name: str,
        bearer_token: str = None,
    ) -> str:
        """
        Read data from an existing space, modify it by appending additional text to combined text,
        and create a new space.

        Args:
            space_id (str): The ID of the existing space to read from
            combined_text_column (str): The name of the combined text column
            additional_text_column (str): The name of the additional text column
            project_name (str): The name of the project for the new space
            bearer_token (str, optional): Authorization token for API calls

        Returns:
            str: The new space ID created

        Raises:
            Exception: If an error occurs during space reading, modification, or creation
        """
        try:
            # Step 1: Read data from existing space using GET /spaces/{space_id}
            logger.info(f"Reading data from space: {space_id}")

            space_api_url = env.SPACE_READ_API.format(space_id=space_id)

            # Prepare headers for space reading
            headers = {}
            if bearer_token and bearer_token.strip():
                if bearer_token.startswith("Bearer "):
                    headers["Authorization"] = bearer_token
                else:
                    headers["Authorization"] = f"Bearer {bearer_token}"
                logger.info(
                    f"Using authorization header for space reading: {headers['Authorization'][:20]}..."
                )
            else:
                logger.info("No bearer token provided for space reading")

            async with aiohttp.ClientSession() as session:
                async with session.get(space_api_url, headers=headers) as response:
                    if response.status != 200:
                        raise Exception(
                            f"Failed to read space data. Status: {response.status}"
                        )

                    space_data = await response.json()
                    logger.info(
                        f"Successfully retrieved space data with {len(space_data)} records"
                    )

            # Step 2: Convert to DataFrame
            df = pd.DataFrame(space_data)
            logger.info(f"Converted to DataFrame with shape: {df.shape}")

            # Step 3: Append additional text column to combined text column
            if (
                additional_text_column in df.columns
                and combined_text_column in df.columns
            ):
                # Handle NaN values by converting to empty strings
                df[additional_text_column] = df[additional_text_column].fillna("")
                df[combined_text_column] = df[combined_text_column].fillna("")

                # Append additional text to combined text with a space separator
                df[combined_text_column] = (
                    df[combined_text_column].astype(str)
                    + " \n"  # Use newline for better readability
                    + df[additional_text_column].astype(str)
                ).astype(str)

                # Clean up any double spaces or trailing spaces
                df[combined_text_column] = (
                    df[combined_text_column]
                    .str.strip()
                    .str.replace(r"\s+", " ", regex=True)
                )

                logger.info(
                    f"Successfully appended {additional_text_column} to {combined_text_column}"
                )
            else:
                logger.warning(
                    f"Columns not found: {additional_text_column} or {combined_text_column}"
                )

            # Step 4: Convert DataFrame to JSON format
            json_data = df.to_json(orient="records", indent=2)
            json_buffer = io.BytesIO(json_data.encode("utf-8", errors="ignore"))
            json_buffer.seek(0)

            # Step 5: Create new space using POST /spaces
            logger.info("Creating new space with modified data")

            new_space_name = (
                f"{project_name.replace('/', '_').replace(' ', '_')}_modified"
            )

            # Use the direct URL following the upload_doors_requirements_file pattern
            upload_url = env.SPACE_CREATE_API
            logger.info(f"Using upload URL: {upload_url}")

            # Get required IDs for space creation
            # Get space type ID for product artifacts (or standards based on your requirement)
            space_type_id = await get_space_type_id(env.SW_PRODUCT_ARTIFACT_TYPE, bearer_token)
            logger.info(f"Retrieved space_type_id: {space_type_id}")

            # Get org unit ID from project name - need to get the domain level (node_type_id = 3)
            current_org_unit_id = await get_orgunit_id_from_project_name(project_name, bearer_token)
            logger.info(f"Current org_unit_id: {current_org_unit_id}")

            # Get the node type of the current org unit to determine navigation path
            current_node_info = await get_metadata_lookup(
                table_name=env.ORG_HIERARCHY_TABLE,
                filter_condition=f"id='{current_org_unit_id}'",
                return_column="",
                token=bearer_token,
            )

            current_node_response = current_node_info.get("response", [])
            if not current_node_response:
                logger.error(
                    f"No node info found for org_unit_id: {current_org_unit_id}"
                )
                raise Exception(
                    f"No node info found for org_unit_id: {current_org_unit_id}"
                )

            current_node_type_id = current_node_response[0].get("node_type_id")
            current_parent_id = current_node_response[0].get("parent_id")

            # Get node type rank mapping
            node_types = await get_metadata_lookup(
                table_name=env.NODE_TYPE_TABLE_NAME,
                filter_condition="",
                return_column="",
                token=bearer_token,
            )
            node_types_list = node_types.get("response", [])
            node_type_rank_map = {nt["id"]: nt["rank"] for nt in node_types_list}
            current_rank = node_type_rank_map.get(current_node_type_id)

            # Navigate to find the domain level (rank 3) org_unit_id
            domain_org_unit_id = None

            if current_rank == 5:  # Current is project (rank 5)
                # Need to go: project (5) → sub_domain (4) → domain (3)
                logger.info(
                    "Current node is project (rank 5), navigating to domain (rank 3)"
                )

                # Get parent (should be sub_domain, rank 4)
                if current_parent_id:
                    parent_node_info = await get_metadata_lookup(
                        table_name=env.ORG_HIERARCHY_TABLE,
                        filter_condition=f"id='{current_parent_id}'",
                        return_column="",
                        token=bearer_token,
                    )
                    parent_node_response = parent_node_info.get("response", [])

                    if parent_node_response:
                        parent_node_type_id = parent_node_response[0].get(
                            "node_type_id"
                        )
                        parent_rank = node_type_rank_map.get(parent_node_type_id)
                        grandparent_id = parent_node_response[0].get("parent_id")

                        if parent_rank == 4 and grandparent_id:
                            # Parent is sub_domain (rank 4), get its parent (domain, rank 3)
                            domain_org_unit_id = grandparent_id
                            logger.info(
                                f"Found domain org_unit_id via project→sub_domain→domain: {domain_org_unit_id}"
                            )
                        else:
                            logger.warning(
                                f"Unexpected parent rank: {parent_rank} for project node"
                            )

            elif current_rank == 4:  # Current is sub_domain (rank 4)
                # Need to go: sub_domain (4) → domain (3)
                logger.info(
                    "Current node is sub_domain (rank 4), navigating to domain (rank 3)"
                )

                if current_parent_id:
                    # Parent should be domain (rank 3)
                    parent_node_info = await get_metadata_lookup(
                        table_name=env.ORG_HIERARCHY_TABLE,
                        filter_condition=f"id='{current_parent_id}'",
                        return_column="",
                        token=bearer_token,
                    )
                    parent_node_response = parent_node_info.get("response", [])

                    if parent_node_response:
                        parent_node_type_id = parent_node_response[0].get(
                            "node_type_id"
                        )
                        parent_rank = node_type_rank_map.get(parent_node_type_id)

                        if parent_rank == 3:
                            # Parent is domain (rank 3)
                            domain_org_unit_id = current_parent_id
                            logger.info(
                                f"Found domain org_unit_id via sub_domain→domain: {domain_org_unit_id}"
                            )
                        else:
                            logger.warning(
                                f"Unexpected parent rank: {parent_rank} for sub_domain node"
                            )

            elif current_rank == 3:  # Current is already domain (rank 3)
                logger.info("Current node is already domain (rank 3)")
                domain_org_unit_id = current_org_unit_id

            else:
                logger.warning(f"Unexpected current node rank: {current_rank}")

            # Use the domain org_unit_id or fallback to current if not found
            if domain_org_unit_id:
                org_unit_id = domain_org_unit_id
                logger.info(f"Using domain-level org_unit_id: {org_unit_id}")
            else:
                org_unit_id = current_org_unit_id
                logger.warning(
                    f"Could not find domain-level org_unit_id, using current: {org_unit_id}"
                )

            # Prepare data as form fields exactly like in the upload_doors_requirements_file function
            data = {
                "orgUnitId": org_unit_id,
                "spaceName": new_space_name,
                "spaceTypeId": space_type_id,
                "description": f"Modified space for {project_name} with combined text columns",
                "overrideArtifact": "true",  # String instead of boolean
                "rawFile": "false",  # String instead of boolean
                "isConfluence": "false",  # Additional parameter from the pattern
            }

            # Prepare headers following the same pattern
            headers = {"accept": "application/json"}

            # Add authorization header if bearer token is provided
            if bearer_token and bearer_token.strip():
                if bearer_token.startswith("Bearer "):
                    headers["Authorization"] = bearer_token
                else:
                    headers["Authorization"] = f"Bearer {bearer_token}"
                logger.info(
                    f"Using authorization header for space creation: {headers['Authorization'][:20]}..."
                )
            else:
                logger.info("No bearer token provided for space creation")

            # Prepare files for upload - following the same format as upload_doors_requirements_file
            files = None
            if json_buffer:
                logger.info(f"File name: {new_space_name}.json")
                logger.info("File content type: application/json")

                # Reset file position to beginning
                json_buffer.seek(0)

                # Create files dict for multipart/form-data upload
                files = {
                    "file": (
                        f"{new_space_name}.json",
                        json_buffer.read(),
                        "application/json",
                    )
                }

            logger.info(f"Upload payload: {data}")
            # Step 4.5: Check if all attributes in the JSON have the same data type
            if isinstance(space_data, list) and space_data:
                # Get all keys in the first record
                keys = space_data[0].keys()
                for key in keys:
                    types_found = set(
                        type(record.get(key)).__name__ for record in space_data
                    )
                    if len(types_found) > 1:
                        logger.warning(
                            f"Column '{key}' has inconsistent types: {types_found}. Converting all to string."
                        )
                        # Convert all values in this column to string
                        df[key] = df[key].astype(str)
            # Execute the upload request using the same format as upload_doors_requirements_file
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

            if status_code not in [200, 201]:
                logger.error(
                    f"Space creation failed. Status: {status_code}, Error: {response_dict}"
                )
                raise Exception(
                    f"Failed to create new space. Status: {status_code}, Error: {response_dict}"
                )

            new_space_id = response_dict.get("space_id") or response_dict.get("id")

            if not new_space_id:
                logger.error(f"New space ID not found in response: {response_dict}")
                raise Exception("New space ID not returned from create space API")

            logger.info(f"Successfully created new space with ID: {new_space_id}")
            return new_space_id

        except Exception as e:
            logger.exception(f"Error in read_and_modify_space_data: {str(e)}")
            raise

    async def fetch_rsa_saved_config_values(
        self, node_id: uuid.UUID, usecase_name: str, token: str
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Fetch saved RSA configuration values for a given node.

        Args:
            node_id (uuid.UUID): The ID of the node.
            usecase_name (str): The use case name.
            token (str): The bearer token for authentication.

        Returns:
            status (bool): Status flag indicating success or failure.
            rsa_json_format (Dict[str, Any]): The RSA JSON format containing saved configuration values.

        Raises:
            Exception: If an error occurs while fetching the saved configuration values.
        """
        status = False
        rsa_json_format = {}
        try:
            _, saved_config = await fetch_saved_config_values(node_id, usecase_name, token)

            if saved_config:
                rsa_json_format[env.CONSTANTS] = saved_config[env.CONSTANTS]
                status = True

        except Exception as e:
            logger.exception(f"Error in fetch_rsa_saved_config_values: {str(e)}")

        return status, rsa_json_format

    def _process_fields_with_config(
        self, fields: Dict[str, Any], rsa_constants: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Helper method to process fields and mark selected ones based on saved configuration.
        This eliminates code duplication between match_rsa_config and match_rsa_attributes_config.

        Args:
            fields (Dict[str, Any]): The fields dictionary to process.
            rsa_constants (Dict[str, Any]): The RSA constants containing saved configuration.

        Returns:
            Dict[str, Any]: Updated fields dictionary with selected flags set.
        """
        updated_fields = {}
        for key, value_list in fields.items():
            mapping_key = rsa_keys_mapping.get(key)
            if mapping_key and mapping_key in rsa_constants:
                target_name = rsa_constants[mapping_key]
                updated_list = []
                for field in value_list:
                    updated_field = dict(field)
                    if updated_field[env.NAME] == target_name:
                        updated_field[env.SELECTED] = True
                    updated_list.append(updated_field)
                updated_list.sort(key=lambda x: not x[env.SELECTED])
                updated_fields[key] = updated_list
            else:
                # Skip the "language" key since it will be handled separately
                if key != "language":
                    updated_fields[key] = value_list

        return updated_fields

    async def match_rsa_config(
        self, out: Dict[str, Any], rsa_json_format: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Match the RSA configuration with the existing configuration.

        Args:
            out (Dict[str, Any]): The output dictionary.
            rsa_json_format (Dict[str, Any]): The RSA JSON format.

        Returns:
            updated_out (Dict[str, Any]): The updated output dictionary.

        Raises:
            Exception: If an error occurs while matching the RSA configuration.
        """
        try:
            rsa_constants = rsa_json_format.get(env.CONSTANTS, {})

            def process_base_projects(
                base_projects: List[Dict[str, Any]],
            ) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
                updated_projects = []
                project_languages = {}

                # Extract the list of project IDs from rsa_constants['base_projects']
                base_project_ids = {
                    project[env.ID]
                    for project in rsa_constants.get(env.BASE_PROJECT, [])
                }

                # Get project languages from constants
                project_langs_map = rsa_constants.get("project_languages", {})

                for project in base_projects:
                    # Create a copy without modifying the original
                    updated_project = dict(project)
                    project_id = updated_project[env.ID]
                    project_name = updated_project[env.NAME]

                    # Check if the project ID is in the set of base project IDs
                    if project_id in base_project_ids:
                        updated_project[env.SELECTED] = True

                    # Get language for this project (default to EN if not found)
                    project_lang = project_langs_map.get(project_name, "EN")

                    # Instead of adding language to project, add to separate dictionary as a string
                    project_languages[project_name] = project_lang

                    # Remove language and languageOptions from the project object if present
                    updated_project.pop("language", None)
                    updated_project.pop("languageOptions", None)

                    updated_projects.append(updated_project)

                return updated_projects, project_languages

            updated_out = copy.deepcopy(out)

            if env.REQUIREMENT in updated_out:
                # Process fields if they exist (when saved config exists)
                if env.FIELDS in updated_out[env.REQUIREMENT]:
                    updated_out[env.REQUIREMENT][env.FIELDS] = (
                        self._process_fields_with_config(
                            updated_out[env.REQUIREMENT][env.FIELDS], rsa_constants
                        )
                    )

                if env.RSA_BASE_PROJECTS not in updated_out[env.REQUIREMENT]:
                    updated_out[env.REQUIREMENT][env.RSA_BASE_PROJECTS] = []

                # Process base projects and get project_languages separately
                updated_base_projects, project_languages = process_base_projects(
                    updated_out[env.REQUIREMENT][env.RSA_BASE_PROJECTS]
                )

                # Update base projects without language information
                updated_out[env.REQUIREMENT][
                    env.RSA_BASE_PROJECTS
                ] = updated_base_projects  # Only add project_languages at the top level for selected base projects
                # This will be a dict: { project_name: [{name: 'EN', selected: bool}, {name: 'DE', selected: bool}] }
                top_level_project_languages = {}

                # Create a set of selected project names
                selected_projects = {
                    project["name"]
                    for project in updated_out[env.REQUIREMENT][env.RSA_BASE_PROJECTS]
                    if project.get(env.SELECTED, False)
                }

                # Only add language options for selected projects
                for project_name, lang in project_languages.items():
                    if project_name in selected_projects:
                        top_level_project_languages[project_name] = [
                            {"name": "EN", "selected": lang == "EN"},
                            {"name": "DE", "selected": lang == "DE"},
                        ]
                updated_out["project_languages"] = top_level_project_languages

                # Remove the old "Language" field if it exists
                if "Language" in updated_out[env.REQUIREMENT]:
                    del updated_out[env.REQUIREMENT]["Language"]

            updated_out[env.RSA_CONFIG_EXISTS] = True

            return updated_out

        except Exception as e:
            logger.exception(f"Error in match_rsa_config: {str(e)}")
            raise

    async def fetch_rsa_attributes(
        self,
        base_project_ids: List[str],
        phase_name: str,
        node_id: uuid.UUID = None,
        system_type: str = None,
        token: str = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Fetch RSA attributes/fields based on selected base projects.

        Args:
            base_project_ids (List[str]): List of selected base project IDs.
            phase_name (str): The phase name (e.g., 'SYS.2 Requirements Analysis').
            node_id (uuid.UUID, optional): The ID of the node for fetching saved config.
            system_type (str, optional): The system type.
            token (str): The bearer token for authentication.

        Returns:
            status (bool): Status flag indicating success or failure.
            out (Dict[str, Any]): A dictionary with RSA attributes information including fields.

        Raises:
            Exception: If an error occurs while fetching the RSA attributes.
        """
        status = True
        out = {}
        try:
            if not base_project_ids or len(base_project_ids) == 0:
                logger.warning("No base project IDs provided for attributes fetch")
                # Return empty fields structure
                out[env.REQUIREMENT] = {
                    env.PHASE_ID: await self.get_phase_id_by_name(phase_name, token),
                    env.PHASE_NAME: phase_name,
                    env.FIELDS: {
                        env.RSA_REQ_ID: [],
                        env.RSA_MODULE: [],
                        env.RSA_TEXT: [],
                        env.RSA_ADDITIONAL_TEXT: [],
                    },
                }
                out[env.RSA_CONFIG_EXISTS] = False
                out[env.PROJECT_LANGUAGES] = {}
                return status, out

            # Fetch columns for all base projects and find common attributes
            logger.info(
                f"Fetching common attributes for {len(base_project_ids)} base projects"
            )

            all_project_columns = []
            for project_id in base_project_ids:
                _, columns = await self.fetch_rsa_columns(
                    uuid.UUID(project_id), phase_name, token
                )
                # Extract just the column names for comparison
                column_names = {col[env.NAME] for col in columns}
                all_project_columns.append(column_names)
                logger.info(f"Project {project_id} has {len(column_names)} columns")

            # Find intersection (common columns) across all projects
            if all_project_columns:
                common_column_names = set.intersection(*all_project_columns)
                logger.info(
                    f"Found {len(common_column_names)} common columns across all projects"
                )

                # Build the common columns list with the expected structure
                common_columns = [
                    {env.NAME: col_name, env.SELECTED: False}
                    for col_name in sorted(common_column_names)
                ]
            else:
                common_columns = []

            # Build the output structure with common fields
            out[env.REQUIREMENT] = {}
            out = await self.add_phases(out, env.REQUIREMENT, phase_name, token)

            # Manually set fields with common columns instead of using add_columns
            out[env.REQUIREMENT][env.FIELDS] = {}
            for field in rsa_fields_map[phase_name]:
                out[env.REQUIREMENT][env.FIELDS][field] = common_columns

            out[env.RSA_CONFIG_EXISTS] = False
            out[env.PROJECT_LANGUAGES] = {}

            # If node_id is provided, try to fetch and match saved config
            if node_id:
                useCaseName = ""
                if phase_name == env.SYS1_REQ_PHASE:
                    useCaseName = env.USECASE_RSA_SYS_1
                else:
                    useCaseName = env.USECASE_RSA
                logger.info(f"Using useCaseName: {useCaseName}")

                already_saved, rsa_json_format = (
                    await self.fetch_rsa_saved_config_values(node_id, useCaseName, token)
                )
                logger.info(f"RSA Existing config flag: {already_saved}")

                if already_saved:
                    try:
                        out = await self.match_rsa_attributes_config(
                            out, rsa_json_format
                        )
                    except Exception as e:
                        logger.exception(
                            f"Error in match_rsa_attributes_config: {str(e)}"
                        )

        except Exception as e:
            logger.exception(f"Error in fetch_rsa_attributes: {str(e)}")
            status = False

        return status, out

    async def match_rsa_attributes_config(
        self, out: Dict[str, Any], rsa_json_format: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Match the RSA attributes configuration with the existing saved configuration.
        This only processes fields, not base projects.

        Args:
            out (Dict[str, Any]): The output dictionary containing fields.
            rsa_json_format (Dict[str, Any]): The RSA JSON format with saved config.

        Returns:
            updated_out (Dict[str, Any]): The updated output dictionary with matched fields.

        Raises:
            Exception: If an error occurs while matching the RSA attributes configuration.
        """
        try:
            rsa_constants = rsa_json_format.get(env.CONSTANTS, {})

            updated_out = copy.deepcopy(out)

            if (
                env.REQUIREMENT in updated_out
                and env.FIELDS in updated_out[env.REQUIREMENT]
            ):
                updated_out[env.REQUIREMENT][env.FIELDS] = (
                    self._process_fields_with_config(
                        updated_out[env.REQUIREMENT][env.FIELDS], rsa_constants
                    )
                )

            updated_out[env.RSA_CONFIG_EXISTS] = True

            # Get project languages from constants
            project_langs_map = rsa_constants.get("project_languages", {})
            if project_langs_map:
                top_level_project_languages = {}
                for project_name, lang in project_langs_map.items():
                    top_level_project_languages[project_name] = [
                        {"name": "EN", "selected": lang == "EN"},
                        {"name": "DE", "selected": lang == "DE"},
                    ]
                updated_out["project_languages"] = top_level_project_languages

            return updated_out

        except Exception as e:
            logger.exception(f"Error in match_rsa_attributes_config: {str(e)}")
            raise

    async def fetch_rsa_space_info(
        self, node_id: uuid.UUID, system_type: str, phase_name: str, phase_rank: int, token: str
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Fetch RSA space information based on node_id and system_type.

        Args:
            node_id (uuid.UUID): The ID of the node.
            system_type (str): The system type.
            phase_name (str): The phase name.
            phase_rank (int): The phase rank.
            token (str): The bearer token for authentication.

        Returns:
            status (bool): Status flag indicating success or failure.
            out (Dict[str, Any]): A dictionary with RSA space information.

        Raises:
            Exception: If an error occurs while fetching the RSA space
            information.
        """
        status = True
        out = {}
        try:
            if system_type == env.SOFTWARE_SYSTEM_TYPE:

                base_projects = await self.add_base_projects(node_id, phase_rank, token)
                out[env.REQUIREMENT] = {
                    env.RSA_BASE_PROJECTS: [
                        project.model_dump() for project in base_projects
                    ]
                }

                out = await self.add_phases(out, env.REQUIREMENT, phase_name, token)

                out[env.RSA_CONFIG_EXISTS] = False
                out[env.PROJECT_LANGUAGES] = {}

                useCaseName = ""
                if phase_name == env.SYS1_REQ_PHASE:
                    useCaseName = env.USECASE_RSA_SYS_1
                else:
                    useCaseName = env.USECASE_RSA
                logger.info(f"Using useCaseName: {useCaseName}")

                already_saved, rsa_json_format = (
                    await self.fetch_rsa_saved_config_values(node_id, useCaseName, token)
                )
                logger.info(f"RSA Existing config flag: {already_saved}")
                logger.info(f"RSA Existing config: {rsa_json_format}")

                if already_saved:
                    # If config exists, add fields so they can be returned with selected values
                    if base_projects:
                        first_base_project_id = base_projects[0].id
                        out = await self.add_columns(
                            out,
                            env.REQUIREMENT,
                            phase_name,
                            uuid.UUID(first_base_project_id),
                            token,
                        )
                    else:
                        # Ensure empty fields structure if no base projects exist
                        out[env.REQUIREMENT][env.FIELDS] = {
                            env.RSA_REQ_ID: [],
                            env.RSA_MODULE: [],
                            env.RSA_TEXT: [],
                            env.RSA_ADDITIONAL_TEXT: [],
                        }

                    try:
                        out = await self.match_rsa_config(out, rsa_json_format)
                    except Exception as e:
                        logger.exception(f"Error in match_rsa_config: {str(e)}")
                else:
                    # No saved config - don't include fields in response
                    logger.info("No saved config found, returning info without fields")
            else:
                logger.info(
                    "RSA Configuration is applicable only to the Software Engineering system type."
                )

        except Exception as e:
            logger.exception(f"Error in fetch_rsa_space_info: {str(e)}")
            status = False
        return status, out

    async def get_space_obj(
        self,
        space_id: uuid.UUID,
        node_id: uuid.UUID,
        space_name: str,
        key: str,
        vectorstore_col: str,
        language: str,
        payload: Dict[str, Any],
        token: str,
    ) -> Dict[str, Any]:
        """
        Retrieve and validate space metadata based on space ID or node_id/name combination.

        Args:
            space_id (uuid.UUID): The unique identifier of the space. Used as the primary lookup if provided.
            node_id (uuid.UUID): The id of the node.
            space_name (str): The name of the space. Used with `space_path` for lookup if `space_id` is not provided.
            key (str): The key under which the space information will be stored in the `payload` dictionary.
            vectorstore_col (str): The vector store collection name to include in the payload if provided.
            language (str): The language for which to get the embedding model.
            payload (Dict[str, Any]): The dictionary to update with the space information if valid data is found.
            token (str): The bearer token for authentication.

        Returns:
            payload (Dict[str, Any]): The updated payload dictionary containing space metadata if a valid space is found.

        Raises:
            Exception: If an error occurs while retrieving or processing space metadata.
        """
        try:
            if space_id:
                filter_condition = f"id='{space_id}'"
            else:
                filter_condition = f"node_id='{node_id}'&space_name='{space_name}'"

            params = {
                env.TABLE_NAME: env.CC_SPACE_METADATA_TABLE,
                env.TABLE_FILTER_CONDITIONS: filter_condition,
            }

            status, data = await execute_crud_operations(
                env.ORCHESTRATOR_LOOKUP_API, params, token=token
            )

            space_id, space_name = None, None
            valid_space = False
            if status and data:
                space_id = data[0]["id"]
                space_name = data[0]["space_name"]

                filter_condition = f"space_id='{space_id}'"

                params = {
                    env.TABLE_NAME: env.RAW_ARTIFACTS_TABLE,
                    env.TABLE_FILTER_CONDITIONS: filter_condition,
                }

                _, data = await execute_crud_operations(
                    env.ORCHESTRATOR_LOOKUP_API, params, token=token
                )

                if _ and data:
                    valid_space = True

            model_id = await get_embedding_model_by_language(language, token)
            if not model_id:
                logger.warning(f"No model found for language: {language}")
            if valid_space and space_id and space_name:
                payload[key] = {
                    env.MODEL_ID: model_id,
                    env.SPACE_ID: space_id,
                    env.TASK_ADAPTOR_TYPE: "",
                }
                if vectorstore_col:
                    payload[key][env.VECTOR_STORE_COL] = vectorstore_col
            return payload
        except Exception as e:
            logger.exception(f"Error in get_space_obj: {str(e)}")
            raise

    async def convert_space_rsa_json_format(
        self,
        json_data: Dict[str, Any],
        system_type: str,
        phase_name: str,
        project_languages: List[Dict[str, str]] = None,
        bearer_token: str = None,
    ) -> RSAConfig:
        """
        Convert space metadata and project information to RSA JSON format.

        Args:
            json_data (Dict[str, Any]): The input data containing project details.
            system_type (str): The system type.
            project_languages (List[Dict[str, str]], optional): Language settings for each base project.
            bearer_token (str, optional): Authorization token for API calls.

        Returns:
            RSAConfig: A dictionary formatted for RSA JSON.

        Raises:
            Exception: If an error occurs during data retrieval or processing.
        """
        final_payload: RSAConfig = None
        try:
            node_id = json_data["project_id"]

            # Create a dictionary for quick lookup of project languages
            project_lang_map = {}
            if project_languages:
                for proj_lang in project_languages:
                    project_lang_map[proj_lang["project_name"]] = proj_lang["language"]

            if system_type == env.SOFTWARE_SYSTEM_TYPE:
                # Calculate space_id, vectorstore_col, and model_id for each base project
                base_projects_with_space_info = []
                project_language_info = {}  # To store in constants

                for project in json_data[env.BASE_PROJECT]:
                    project_id = project[env.ID]
                    project_name = project[env.NAME]

                    # Get language for this project or default to EN
                    project_language = project_lang_map.get(project_name, "EN")
                    project_language_info[project_name] = project_language

                    logger.info(
                        f"Using language {project_language} for project {project_name} ({project_id})"
                    )

                    # Get space info for the base project
                    project_space_name = (
                        project_name.split("/")[-1].replace(" ", "_")
                        + "_"
                        + phase_name.translate(str.maketrans({" ": "_", ".": "_"}))
                    )

                    # Concatenate RSA_TEXT with RSA_ADDITIONAL_TEXT for vectorization
                    combined_text_column = json_data[phase_name][env.RSA_TEXT]
                    # additional_text_column = json_data[env.SYS2_REQ_PHASE].get(
                    #     env.RSA_ADDITIONAL_TEXT, ""
                    # )

                    project_payload = await self.get_space_obj(
                        None,
                        project_id,
                        project_space_name,
                        env.REQUIREMENT_SPACE,
                        combined_text_column,
                        project_language,  # Use project-specific language
                        {},
                        bearer_token,
                    )

                    # No additional text column, use original space
                    base_projects_with_space_info.append(
                        {
                            env.SPACE_ID: project_payload[env.REQUIREMENT_SPACE][
                                env.SPACE_ID
                            ],
                            env.VECTOR_STORE_COL: project_payload[
                                env.REQUIREMENT_SPACE
                            ].get(env.VECTOR_STORE_COL, ""),
                            env.MODEL_ID: project_payload[env.REQUIREMENT_SPACE][
                                env.MODEL_ID
                            ],
                            env.TASK_ADAPTOR_TYPE: project_payload[
                                env.REQUIREMENT_SPACE
                            ][env.TASK_ADAPTOR_TYPE],
                        }
                    )

                guid = str(uuid.uuid4())

                constants = RSAConstants(
                    req_id=json_data[phase_name][env.RSA_REQ_ID],
                    req_module=json_data[phase_name][env.RSA_MODULE],
                    req_text=json_data[phase_name][env.RSA_TEXT],
                    req_additional_text=json_data[phase_name].get(
                        env.RSA_ADDITIONAL_TEXT, ""
                    ),
                    base_projects=json_data[env.BASE_PROJECT],
                    project_languages=project_language_info,
                )

                useCaseName = ""
                if phase_name == env.SYS1_REQ_PHASE:
                    useCaseName = env.USECASE_RSA_SYS_1
                else:
                    useCaseName = env.USECASE_RSA
                logger.info(f"Using useCaseName: {useCaseName}")

                final_payload = RSAConfig(
                    useCaseName=useCaseName,
                    nodeId=node_id,
                    inputDict={
                        env.BASE_PROJECT: base_projects_with_space_info,
                    },
                    constants=constants.model_dump(),
                    modifiedBy=json_data["modified_by"],
                    configDescription="",
                    useCaseConfigId=guid,
                )
            else:
                logger.info(
                    "RSA Configuration is applicable only to the Software Engineering system type."
                )

            return final_payload
        except Exception as e:
            logger.exception(f"Error in convert_space_rsa_json_format: {str(e)}")
            raise

    async def build_update_payload(
        self,
        node_id: str,
        json_data: Dict[str, Any],
        system_type: str,
        phase_name: str,
        project_languages: List[Dict[str, str]] = None,
        bearer_token: str = None,
    ) -> Dict[str, Any]:
        """
        Builds the payload for updating RSA configuration.

        Args:
            node_id (str): The node ID.
            json_data (Dict[str, Any]): The JSON data containing update information.
            system_type (str): The system type.
            project_languages (List[Dict[str, str]], optional): Project language mappings.
            bearer_token (str, optional): Bearer token for API calls.

        Returns:
            Dict[str, Any]: The payload for the update API call.

        Raises:
            Exception: If an error occurs while building the payload.
        """
        try:
            from common.utils.common_utils import (
                get_usecase_name_id,
                get_usecase_config_id,
                get_user_id_by_email,
            )

            logger.info(f"Building update payload for node_id: {node_id}")

            useCaseName = ""
            if phase_name == env.SYS1_REQ_PHASE:
                useCaseName = env.USECASE_RSA_SYS_1
            else:
                useCaseName = env.USECASE_RSA
            logger.info(f"Using useCaseName: {useCaseName}")

            # Get use case name ID
            usecase_name_id = await get_usecase_name_id(useCaseName, bearer_token)
            logger.info(f"Retrieved usecase_name_id: {usecase_name_id}")

            # Get use case config ID
            usecase_config_id = await get_usecase_config_id(node_id, usecase_name_id, bearer_token)
            logger.info(f"Retrieved usecase_config_id: {usecase_config_id}")

            # Get modified_by user ID
            current_user_email = json_data.get("user_email")
            if not current_user_email:
                raise ValueError("User email not found in json_data")

            modified_by = await get_user_id_by_email(current_user_email, bearer_token)
            logger.info(f"Retrieved modified_by user_id: {modified_by}")

            useCaseName = ""
            if phase_name == env.SYS1_REQ_PHASE:
                useCaseName = env.USECASE_RSA_SYS_1
            else:
                useCaseName = env.USECASE_RSA
            logger.info(f"Using useCaseName: {useCaseName}")

            # Get existing configuration to merge project languages
            status, existing_config = await self.fetch_rsa_saved_config_values(
                uuid.UUID(node_id), useCaseName, bearer_token
            )

            # Merge project languages
            base_projects_from_json = json_data.get("base_projects", [])
            merged_constants = await self.merge_project_languages(
                existing_config, project_languages, base_projects_from_json
            )

            # Build config description
            config_description = self.build_config_description(
                json_data, phase_name, project_languages
            )

            # Only create RSA format if req_fields are provided and not empty
            input_dict = {}
            req_column_map = json_data.get(phase_name)

            # If SYS2_REQ_PHASE is empty or None, extract from existing config constants
            if not req_column_map or not any(
                req_column_map.values() if isinstance(req_column_map, dict) else []
            ):
                logger.info(
                    "SYS2_REQ_PHASE is empty, extracting column mappings from existing config"
                )
                existing_constants = existing_config.get(env.CONSTANTS, {})

                if existing_constants:
                    # Extract column mappings from existing constants
                    req_column_map = {
                        env.RSA_REQ_ID: existing_constants.get("req_id", ""),
                        env.RSA_TEXT: existing_constants.get("req_text", ""),
                        env.RSA_MODULE: existing_constants.get("req_module", ""),
                        env.RSA_ADDITIONAL_TEXT: existing_constants.get(
                            "req_additional_text", ""
                        ),
                    }

                    # Update json_data with the extracted mappings for convert_space_rsa_json_format
                    json_data[phase_name] = req_column_map
                    logger.info(
                        f"Extracted column mappings from existing config: {req_column_map}"
                    )

            if req_column_map and any(
                req_column_map.values() if isinstance(req_column_map, dict) else []
            ):
                # Create input_dict similar to convert_space_rsa_json_format
                rsa_json_format = await self.convert_space_rsa_json_format(
                    json_data, system_type, phase_name, project_languages, bearer_token
                )
                input_dict = rsa_json_format.model_dump().get("inputDict", {})

            # Build the final payload
            payload = {
                "nodeId": node_id,
                "useCaseConfigId": usecase_config_id,
                "useCaseName": useCaseName,
                "inputDict": input_dict,
                "constants": merged_constants,
                "modifiedBy": modified_by,
                "configDescription": config_description,
            }

            logger.info(f"Built update payload: {payload}")
            return payload

        except Exception as e:
            logger.exception(f"Error building update payload: {str(e)}")
            raise

    async def merge_project_languages(
        self,
        existing_config: Dict[str, Any],
        new_project_languages: List[Dict[str, str]] = None,
        new_base_projects: List[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Merges existing project languages and base projects with new project language mappings and base projects,
        while preserving all other existing constants.

        Args:
            existing_config (Dict[str, Any]): The existing configuration.
            new_project_languages (List[Dict[str, str]], optional): New project language mappings.
            new_base_projects (List[Dict[str, Any]], optional): New base projects to merge.

        Returns:
            Dict[str, Any]: The merged constants with updated project languages and base projects,
                           preserving all other existing constants (req_id, req_module, req_text, etc.).

        Raises:
            Exception: If an error occurs during merging.
        """
        try:
            # Start with all existing constants to preserve everything
            existing_constants = existing_config.get(env.CONSTANTS, {})
            constants = existing_constants.copy()  # Preserve all existing constants

            # Get existing base projects and project languages
            existing_base_projects = existing_constants.get(env.BASE_PROJECT, [])
            existing_project_languages = existing_constants.get(
                env.PROJECT_LANGUAGES, {}
            )

            logger.info(f"Existing base projects: {existing_base_projects}")
            logger.info(f"Existing project languages: {existing_project_languages}")
            logger.info(f"Existing constants keys: {list(existing_constants.keys())}")

            # Merge base projects - start with existing and append new ones
            merged_base_projects = existing_base_projects.copy()

            if new_base_projects:
                # Create a set of existing project IDs to avoid duplicates
                existing_project_ids = {
                    project.get("id") for project in existing_base_projects
                }

                for new_project in new_base_projects:
                    project_id = new_project.get("id")
                    if project_id and project_id not in existing_project_ids:
                        merged_base_projects.append(new_project)
                        logger.info(f"Added new base project: {new_project}")

            # Merge project languages - start with existing and update with new ones
            merged_project_languages = existing_project_languages.copy()

            if new_project_languages:
                for lang_mapping in new_project_languages:
                    project_name = lang_mapping.get("project_name")
                    language = lang_mapping.get("language")
                    if project_name and language:
                        merged_project_languages[project_name] = language
                        logger.info(
                            f"Updated language for project {project_name}: {language}"
                        )

            # Update the constants with merged base_projects and project_languages
            # while preserving all other existing constants
            constants[env.BASE_PROJECT] = merged_base_projects
            constants[env.PROJECT_LANGUAGES] = merged_project_languages

            logger.info(
                f"Final merged constants with all preserved keys: {list(constants.keys())}"
            )
            logger.info(f"Final merged constants: {constants}")
            return constants

        except Exception as e:
            logger.exception(
                f"Error merging project languages and base projects: {str(e)}"
            )
            raise

    def build_config_description(
        self,
        json_data: Dict[str, Any],
        phase_name: str,
        project_languages: List[Dict[str, str]] = None,
    ) -> str:
        """
        Builds a detailed configuration description for the update.

        Args:
            json_data (Dict[str, Any]): The JSON data containing update information.
            project_languages (List[Dict[str, str]], optional): Project language mappings.

        Returns:
            str: A detailed description of what was modified.
        """
        try:
            description_parts = []

            # Add project information
            project_id = json_data.get("project_id")
            if project_id:
                description_parts.append(
                    f"Updated configuration for project: {project_id}"
                )

            # Add requirements fields information
            req_fields = json_data.get(phase_name)
            if req_fields and any(req_fields.values()):
                field_count = (
                    len([v for v in req_fields.values() if v])
                    if isinstance(req_fields, dict)
                    else 0
                )
                if field_count > 0:
                    description_parts.append(
                        f"Modified {field_count} requirement fields"
                    )

            # Add base projects information
            base_projects = json_data.get("base_projects")
            if base_projects:
                project_count = (
                    len(base_projects) if isinstance(base_projects, list) else 0
                )
                description_parts.append(f"Updated {project_count} base projects")

            # Add project languages information
            if project_languages:
                lang_count = len(project_languages)
                language_summary = ", ".join(
                    [
                        f"{lang.get('project_name', 'Unknown')}:{lang.get('language', 'Unknown')}"
                        for lang in project_languages
                    ]
                )
                description_parts.append(
                    f"Updated {lang_count} project language mappings: {language_summary}"
                )

            # Add timestamp
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            description_parts.append(f"Last updated: {timestamp}")

            description = "; ".join(description_parts)

            # Ensure description is not too long (API might have limits)
            if len(description) > 500:
                description = description[:497] + "..."

            logger.info(f"Built config description: {description}")
            return description

        except Exception as e:
            logger.exception(f"Error building config description: {str(e)}")
            from datetime import datetime

            return f"Configuration update performed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

