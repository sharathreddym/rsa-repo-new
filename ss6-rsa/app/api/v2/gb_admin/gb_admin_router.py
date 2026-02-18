from uuid import UUID
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from loguru import logger
from core.config.environment import env
from services.authentication.auth_datamodels import TokenData
from services.authentication.auth_service import TokenValidator
from services.gb_admin_flow.gb_admin_service import GBAdminService
from api.v2.gb_admin.gb_admin_datamodels import (
    RSASaveConfigRequest,
    RSAUpdateConfigRequest,
)
from api.v2.gb_admin.gb_admin_handler import GBAdminHandler
from common.exceptions.decorators import exception_decorator


router = APIRouter()


@router.get("/rsa/ss6/v2/gb-admin/org-units/{orgUnitId}/info", tags=["GB Admin Flow"])
@exception_decorator
async def get_rsa_info(
    orgUnitId: str,
    systemType: str = Query(env.SOFTWARE_SYSTEM_TYPE),
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ]
        )
    ),
) -> JSONResponse:
    """
    Retrieves RSA space information for a given organizational unit under SYS.1 Requirements Elicitation.

    Behavior:
    - If saved configuration exists: Returns base projects, phase info, AND fields with selected values
    - If no saved configuration: Returns base projects and phase info WITHOUT fields

    Use the /attributes endpoint to dynamically fetch fields for specific base projects.

    Args:
        orgUnitId (str): The ID of the organizational unit.
        systemType (str, optional): The type of system. Defaults to the value from environment config.
        current_user (TokenData): The current authenticated user.

    Returns:
        JSONResponse: A JSON response containing RSA space information for SYS.1 (with fields if config exists).
    """

    logger.info(f"node_id: {orgUnitId}, systemType: {systemType}")
    logger.info(f"Current User: {current_user.user_name}")

    phase_name = env.SYS1_REQ_PHASE
    phase_rank = env.SYS_1_RANK
    logger.info(f"phase_name: {phase_name}")
    logger.info(f"phase_rank: {phase_rank}")

    gb_admin_obj = GBAdminService()
    status, data = await gb_admin_obj.fetch_rsa_space_info(
        UUID(orgUnitId), systemType, phase_name, phase_rank, current_user.token
    )

    if status:
        content = {"rsa_info": data}
        return JSONResponse(status_code=200, content=content)


@router.get(
    "/rsa/ss6/v2/gb-admin/org-units/{orgUnitId}/attributes", tags=["GB Admin Flow"]
)
@exception_decorator
async def get_rsa_attributes(
    orgUnitId: str,
    baseProjectIds: str = Query(
        ..., description="Comma-separated list of base project IDs or JSON array string"
    ),
    systemType: str = Query(env.SOFTWARE_SYSTEM_TYPE),
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ]
        )
    ),
) -> JSONResponse:
    """
    Retrieves RSA attributes/fields for given base projects under SYS.1 Requirements Elicitation.
    This endpoint returns field information based on the selected base projects.

    Args:
        orgUnitId (str): The ID of the organizational unit.
        baseProjectIds (str): Comma-separated list of base project IDs or JSON array string (e.g., '["id1","id2"]').
        systemType (str, optional): The type of system. Defaults to the value from environment config.
        current_user (TokenData): The current authenticated user.

    Returns:
        JSONResponse: A JSON response containing RSA attributes information with fields for SYS.1.
    """

    handler_obj = GBAdminHandler()
    return await handler_obj.get_rsa_attributes(
        org_unit_id=orgUnitId,
        base_project_ids=baseProjectIds,
        system_type=systemType,
        current_user=current_user,
        phase_name=env.SYS1_REQ_PHASE,
    )


@router.post("/rsa/ss6/v2/gb-admin/config/", tags=["GB Admin Flow"])
@exception_decorator
async def rsa_save_config(
    data: RSASaveConfigRequest = Depends(RSASaveConfigRequest.as_form),
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ]
        )
    ),
) -> JSONResponse:
    """
    Saves new RSA configuration details for SYS.1 Requirements Elicitation.

    Args:
        token_data (Tuple[TokenData, str]): The authentication token data extracted from the request.
        data (RSASaveConfigRequest): The RSA configuration request data.
        current_user (TokenData): The current authenticated user.

    Returns:
        JSONResponse: A JSON response indicating whether the configuration was saved successfully.
    """
    handler_obj = GBAdminHandler()
    response = await handler_obj.save_config(data, current_user)
    return response


@router.put("/rsa/ss6/v2/gb-admin/config/", tags=["GB Admin Flow"])
@exception_decorator
async def rsa_update_config(
    data: RSAUpdateConfigRequest = Depends(RSAUpdateConfigRequest.as_form),
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ]
        )
    ),
) -> JSONResponse:
    """
    Updates existing RSA configuration details for SYS.1 Requirements Elicitation.

    Args:
        data (RSAUpdateConfigRequest): The RSA configuration update request data.
        current_user (TokenData): The current authenticated user.

    Returns:
        JSONResponse: A JSON response indicating whether the configuration was updated successfully.
    """
    handler_obj = GBAdminHandler()
    return await handler_obj.update_config(data, current_user)

