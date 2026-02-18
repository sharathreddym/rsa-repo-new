import json
from uuid import UUID

from fastapi.responses import JSONResponse
from loguru import logger

from api.v2.gb_admin.gb_admin_datamodels import (
    RSASaveConfigRequest,
    RSASaveConfigResponse,
    RSAUpdateConfigRequest,
    RSAUpdateConfigResponse,
    SessionLogin,
)
from common.utils.common_utils import (
    execute_crud_operations,
    get_metadata_lookup,
    map_users2projects,
)
from core.config.environment import env
from services.authentication.auth_datamodels import TokenData
from services.gb_admin_flow.gb_admin_service import GBAdminService


class GBAdminHandler:
    def __init__(self):
        logger.info("GBAdminHandler started")

    async def save_config(
        self, data: RSASaveConfigRequest, current_user: TokenData
    ) -> JSONResponse:
        """
        Save RSA configuration.

        Args:
            data (RSASaveConfigRequest): The RSA save configuration request data.
            current_user (TokenData): The current authenticated user.

        Returns:
            JSONResponse: The response indicating the success or failure of the operation.

        Raises:
            Exception: If there is an error during the save configuration process.
        """
        try:
            project_id = data.project_id
            req_fields = data.req_fields
            base_projects = data.base_projects
            system_type = data.system_type
            project_languages = [
                pl.model_dump() for pl in data.project_languages
            ]  # Get project languages using model_dump

            logger.info(f"system_type: {system_type}")
            logger.info(f"Project languages: {project_languages}")

            req_fields_obj = json.loads(req_fields)
            base_projects_obj = json.loads(base_projects)

            phase_name = env.SYS1_REQ_PHASE
            phase_rank = env.SYS_1_RANK
            logger.info(f"phase_name: {phase_name}")
            logger.info(f"phase_rank: {phase_rank}")

            if system_type == env.SOFTWARE_SYSTEM_TYPE:
                _user_id = await get_metadata_lookup(
                    table_name=env.USER_TABLE,
                    filter_condition=f"email_address='{current_user.user_email}'",
                    return_column="id",
                    token=current_user.token,
                )

                session_login = SessionLogin(
                    user_email=current_user.user_email,
                    user_name=current_user.user_name,
                    user_id=_user_id,
                )

                json_data = {
                    "project_id": project_id,
                    phase_name: req_fields_obj,
                    "base_projects": base_projects_obj,
                    "modified_by": session_login.user_id,
                }

                logger.info(f"rsa json_data: {json_data}")

                gb_admin_object = GBAdminService()

                rsa_json_format = await gb_admin_object.convert_space_rsa_json_format(
                    json_data,
                    system_type,
                    phase_name,
                    project_languages,  # Pass project languages to the service
                    current_user.token,  # Pass bearer token for API calls
                )

                logger.info(f"rsa_json_format payload: {rsa_json_format}")

                status, message = await execute_crud_operations(
                    env.USECASE_CONFIG_API,
                    rsa_json_format.model_dump(),
                    "POST",
                    current_user.token,
                )

                logger.info(f"RSA save config status: {status}")

                if not status:
                    content = RSASaveConfigResponse(message=message)
                    return JSONResponse(status_code=400, content=content.model_dump())

                map_flag = await map_users2projects(
                    node_id=project_id, user_ids=[session_login.user_id], token=current_user.token
                )
                logger.info(f"User mapping status: {map_flag}")

                content = RSASaveConfigResponse(
                    status="success", message="RSA Configuration Saved Successfully"
                )
                return JSONResponse(status_code=200, content=content.model_dump())
            else:
                content = RSASaveConfigResponse(
                    message="RSA Configuration is applicable only to the Software Engineering system type.",
                )
                return JSONResponse(status_code=400, content=content.model_dump())

        except Exception as e:
            logger.exception(f"RSA save configuration: {str(e)}")
            content = RSASaveConfigResponse(status="failure", message=str(e))
            return JSONResponse(status_code=500, content=content.model_dump())

    async def get_rsa_attributes(
        self,
        org_unit_id: str,
        base_project_ids: str,
        system_type: str,
        current_user: TokenData,
        phase_name: str,
    ) -> JSONResponse:
        """
        Get RSA attributes/fields for given base projects.

        Args:
            org_unit_id (str): The ID of the organizational unit.
            base_project_ids (str): Comma-separated list of base project IDs or JSON array string.
            system_type (str): The type of system.
            current_user (TokenData): The current authenticated user.
            phase_name (str): The phase name (SYS.2 or SYS.1).

        Returns:
            JSONResponse: The response containing RSA attributes information with fields.

        Raises:
            Exception: If there is an error during the attributes fetch process.
        """
        try:
            logger.info(
                f"node_id: {org_unit_id}, baseProjectIds: {base_project_ids}, systemType: {system_type}"
            )
            logger.info(f"Current User: {current_user.user_name}")

            # Parse base project IDs - handle both JSON array string and comma-separated format
            base_project_id_list = []
            try:
                # Try parsing as JSON array first
                base_project_id_list = json.loads(base_project_ids)
                if not isinstance(base_project_id_list, list):
                    base_project_id_list = [str(base_project_id_list)]
            except (json.JSONDecodeError, ValueError):
                # Fall back to comma-separated parsing
                base_project_id_list = [
                    pid.strip() for pid in base_project_ids.split(",") if pid.strip()
                ]

            logger.info(f"Parsed base project IDs: {base_project_id_list}")
            logger.info(f"phase_name: {phase_name}")

            gb_admin_obj = GBAdminService()
            status, data = await gb_admin_obj.fetch_rsa_attributes(
                base_project_ids=base_project_id_list,
                phase_name=phase_name,
                node_id=UUID(org_unit_id),
                system_type=system_type,
                token=current_user.token,
            )

            if status:
                content = {"rsa_info": data}
                return JSONResponse(status_code=200, content=content)
            else:
                return JSONResponse(
                    status_code=400,
                    content={"message": "Failed to fetch RSA attributes"},
                )

        except Exception:
            logger.exception("Error in get_rsa_attributes: Internal server error")
            return JSONResponse(
                status_code=500,
                content={"status": "failure", "message": "Internal server error"},
            )

    async def update_config(
        self, data: RSAUpdateConfigRequest, current_user: TokenData
    ) -> JSONResponse:
        """
        Update RSA configuration.

        Args:
            data (RSAUpdateConfigRequest): The RSA update configuration request data.
            current_user (TokenData): The current authenticated user.

        Returns:
            JSONResponse: The response indicating the success or failure of the operation.

        Raises:
            Exception: If there is an error during the update configuration process.
        """
        try:
            project_id = data.project_id
            req_fields = data.req_fields
            base_projects = data.base_projects
            system_type = data.system_type
            project_languages = [
                pl.model_dump() for pl in data.project_languages
            ]  # Get project languages using model_dump

            logger.info(f"Update config for project_id: {project_id}")
            logger.info(f"system_type: {system_type}")
            logger.info(f"req_fields provided: {req_fields is not None}")
            logger.info(f"Project languages: {project_languages}")

            phase_name = env.SYS1_REQ_PHASE
            phase_rank = env.SYS_1_RANK
            logger.info(f"phase_name: {phase_name}")
            logger.info(f"phase_rank: {phase_rank}")

            # Handle optional req_fields
            req_fields_obj = {}
            if req_fields is not None and req_fields.strip():
                try:
                    req_fields_obj = json.loads(req_fields)
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse req_fields JSON: {e}")
                    req_fields_obj = {}

            base_projects_obj = json.loads(base_projects)

            if system_type == env.SOFTWARE_SYSTEM_TYPE:
                _user_id = await get_metadata_lookup(
                    table_name=env.USER_TABLE,
                    filter_condition=f"email_address='{current_user.user_email}'",
                    return_column="id",
                    token=current_user.token,
                )

                session_login = SessionLogin(
                    user_email=current_user.user_email,
                    user_name=current_user.user_name,
                    user_id=_user_id,
                )

                json_data = {
                    "project_id": project_id,
                    phase_name: req_fields_obj,
                    "base_projects": base_projects_obj,
                    "user_email": current_user.user_email,  # Used for modified_by lookup
                    "modified_by": session_login.user_id,  # Include for consistency
                }

                logger.info(f"rsa update json_data: {json_data}")

                gb_admin_object = GBAdminService()

                # Build the update payload using the service method
                update_payload = await gb_admin_object.build_update_payload(
                    node_id=project_id,
                    json_data=json_data,
                    system_type=system_type,
                    phase_name=phase_name,
                    project_languages=project_languages,
                    bearer_token=current_user.token,
                )

                logger.info(f"Update payload: {update_payload}")

                # Call the PUT API to update the configuration
                status, message = await execute_crud_operations(
                    env.USECASE_CONFIG_API,
                    update_payload,
                    "PUT",
                    current_user.token,
                )

                logger.info(f"RSA update config status: {status}")

                if not status:
                    content = RSAUpdateConfigResponse(message=message)
                    return JSONResponse(status_code=400, content=content.model_dump())

                content = RSAUpdateConfigResponse(
                    status="success", message="RSA Configuration Updated Successfully"
                )
                return JSONResponse(status_code=200, content=content.model_dump())
            else:
                content = RSAUpdateConfigResponse(
                    message="RSA Configuration is applicable only to the Software Engineering system type.",
                )
                return JSONResponse(status_code=400, content=content.model_dump())

        except Exception as e:
            logger.exception(f"RSA update configuration: {str(e)}")
            content = RSAUpdateConfigResponse(status="failure", message=str(e))
            return JSONResponse(status_code=500, content=content.model_dump())

