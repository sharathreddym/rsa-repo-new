from typing import List, Optional
from fastapi import (
    APIRouter,
    Body,
    Query,
    UploadFile,
    Form,
    File,
    Depends,
    HTTPException,
)
from common.exceptions.decorators import exception_decorator
from fastapi.responses import JSONResponse

# Import necessary handlers and data models
from api.v1.user_flow.user_flow_handler import (
    check_doors_file_exists_in_blob,
    handle_current_requirements_doors_upload,
    handle_get_attribute_values,
    handle_get_base_projects,
    handle_get_modules,
    handle_get_attributes,
    handle_get_requirements_columns,
    handle_get_requirement_columns,
    handle_get_final_similarity,
    handle_import_tags,
    handle_current_requirements_upload,
    handle_get_requirements_file,
    handle_download_similar_requirements_file,
    handle_trigger_pipeline,
    handle_get_pipeline_progress,
)
from api.v1.user_flow.user_flow_datamodels import (
    AttributeValueRequest,
    RequirementGroup,
    Attribute,
)

from services.authentication.auth_datamodels import TokenData
from services.authentication.auth_service import TokenValidator
from core.config.environment import env
import requests

# Initialize the API router
router = APIRouter()


# Endpoint to get base projects for a given use case ID
@router.get("/rsa/ss6/v1/base-projects/{ucId}", tags=["USER-FLOW"])
@exception_decorator
async def get_base_projects(
    ucId: str,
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
):
    """
    Retrieve base projects for a given use case ID.

    Args:
        ucId (str): The user configuration ID.

    Returns:
        dict: A dictionary containing the base projects.

    Example input:
        ucId: "b42f2fe0-0213-45ca-a195-e9e85e0a25b6"

    Example output:
        {
            "base_projects": [
                "RSA_Test_3",
                "Sample_4"
            ]
        }
    """
    return await handle_get_base_projects(ucId, current_user.token)


# Endpoint to get modules for a given use case ID and base project
@router.get("/rsa/ss6/v1/modules/{ucId}", tags=["USER-FLOW"])
@exception_decorator
async def get_modules(
    ucId: str,
    baseProject: List[str] = Query(...),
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
):
    """
    Retrieve modules for a given use case ID and base projects.

    Args:
        ucId (str): The user configuration ID.
        baseProject (List[str]): The list of base project names.

    Returns:
        dict: A dictionary containing the modules with project prefixes.

    Example input:
        ucId: "b42f2fe0-0213-45ca-a195-e9e85e0a25b6"
        baseProject: ["RSA_Test_3", "Sample_4"]

    Example output:
        {
            "modules": [
                "RSA_Test_3/Service 10 DiagnosticSessionControl Preconditions",
                "RSA_Test_3/Service 11 Diagnostic Reset Preconditions",
                "Sample_4/Routine 205D SVC Camera Calibration (Service)",
                "Sample_4/Diag Session Change Request",
                "RSA_Test_3/Cal Diagnostic Vehicle Speed Limit",
                "RSA_Test_3/DID 0xDE00 Hardware Capabilities"
            ]
        }
    """
    return await handle_get_modules(ucId, baseProject, current_user.token)


# Endpoint to get attributes for a given use case ID and base project
@router.get("/rsa/ss6/v1/attributes/{ucId}", tags=["USER-FLOW"])
@exception_decorator
async def get_attributes(
    ucId: str,
    baseProject: List[str] = Query(...),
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
):
    """
    Retrieve attributes for a given use case ID and base projects.

    Args:
        ucId (str): The user configuration ID.
        baseProject (List[str]): The list of base project names.

    Returns:
        dict: A dictionary containing the attributes with project prefixes.

    Example input:
        ucId: "b42f2fe0-0213-45ca-a195-e9e85e0a25b6"
        baseProject: ["RSA_Test_3", "Sample_4"]

    Example output:
        {
            "attributes": [
                "RSA_Test_3/object id",
                "RSA_Test_3/fd3_docupdateresult",
                "Sample_4/current object heading",
                "Sample_4/typ",
                "RSA_Test_3/reqs",
                "Sample_4/compare with bl"
            ]
        }
    """
    return await handle_get_attributes(
        uc_id=ucId, base_project=baseProject, token=current_user.token
    )


# Endpoint to get values of the attribute for a given use case ID and base project
@router.post("/rsa/ss6/v1/attribute/values", tags=["USER-FLOW"])
@exception_decorator
async def get_attribute_values(
    request: AttributeValueRequest = Body(...),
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
):
    """
    Retrieve values of the specified attributes for a given use case ID and base projects.

    Args:
        ucId (str): The user configuration ID.
        baseProject (List[str]): The list of base project names.
        attributes (List[str]): A list of prefixed attributes (e.g., "ProjectName/attribute_name") for which values are to be retrieved.

    Returns:
        dict: A dictionary containing the attribute values with project prefixes.

    Example input:
        ucId: "b42f2fe0-0213-45ca-a195-e9e85e0a25b6"
        baseProject: ["RSA_Test_3", "Sample_4"]
        attributes: ["RSA_Test_3/object id", "Sample_4/typ", "RSA_Test_3/status"]

    Example output:
        {
            "attributeValues": {
                "RSA_Test_3/object id": ["FORD_DAT3_211", "FORD_DAT3_212"],
                "Sample_4/typ": ["Requirement", "Specification"],
                "RSA_Test_3/status": ["Active", "Draft"]
            }
        }
    """
    return await handle_get_attribute_values(
        uc_id=request.ucId,
        base_project=request.baseProject,
        attributes=request.attributes,
        token=current_user.token,
    )


# Endpoint to get column names from uploaded file for mapping
@router.post("/rsa/ss6/v1/requirements-columns", deprecated=True, tags=["USER-FLOW"])
@exception_decorator
async def get_requirements_columns(file: UploadFile):
    """
    Get column names from uploaded file for UI column mapping.

    This endpoint allows users to upload a file and receive information about
    available columns, enabling them to map their file's columns to standard
    requirement attributes.

    Args:
        file (UploadFile): The uploaded Excel or JSON file.

    Returns:
        dict: Column information including names, file type, row count, and required fields.

    Example input:
        file: <UploadFile>

    Example output:
        {
            "columns": ["ID", "Description", "Additional Text", "Module", "Type"],
            "file_type": "excel",
            "row_count": 150,
            "mapping_required_for": ["ID", "Description", "Additional Description"]
        }
    """
    return await handle_get_requirements_columns(file)


# Endpoint to get the final similarity between a new requirement and existing
# requirements
@router.post("/rsa/ss6/v1/similar-requirements", tags=["USER-FLOW"])
@exception_decorator
async def get_final_similarity(
    requirement_group: RequirementGroup = Body(..., alias="requirementGroup"),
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
):
    """
    Find the final similarity between a new requirement and existing requirements.

    Args:
        requirement_group (RequirementGroup): The group of requirements containing the new requirement and associated metadata.
                                             Includes a 'compareId' boolean parameter that when set to true, will filter results
                                             to match the specified requirement ID.

    Returns:
        dict: A dictionary containing the similarity results, including the new and old requirements, their tags, similarity score, and category.

    Example input:
    {
        "requirementId": "requirement_id",
        "requirement": "requirement",
        "additionalText": "Additional description or context for the requirement",
        "ucId": "b42f2fe0-0213-45ca-a195-e9e85e0a25b6",
        "modules": [
            "Service 11 Diagnostic Reset Preconditions",
            "Diag Session Change Request"
        ],
        "baseProjects": ["RSA_Test_3"],
        "threshold": 0.93,
        "lowThreshold": 0.10,
        "topK": 1,
        "compareId": false,
        "attributes": [
            {"typ": "typ"},
            {"current object heading": "Heading"}
        ],
        "attributeValues": [
            {
                "attribute": "typ",
                "values": [
                    {"originalValue": "Requirement", "newValue": "requirement"}
                ]
            },
            {
                "attribute": "current object heading",
                "values": [
                    {
                        "originalValue": "Service 11 Diagnostic Reset Preconditions",
                        "newValue": "Service 11"
                    }
                ]
            }
        ]
    }

    Example output:
        {
            "similar-requirement": [
                {
                    "requirement_id_new": "strfsafasing",
                    "requirement_new": "adasffas",
                    "requirement_new_tags": "<highlighted text>",
                    "requirement_id_old": "old_id",
                    "requirement_base": "old requirement text",
                    "requirement_base_tags": "<highlighted text>",
                    "in_context_similarity_score": 0.95,
                    "topK": 1
                    "category": "High"
                    "typ": "requirement",
                    "Heading": "Service 11",
                    "Linked_Internal_Requirement_Path": "",
                    "Linked_Internal_Requirement_URL": "",
                    "Linked_Internal_Requirement_DoorsUUID": "",
                    "Stakeholder_Requirement_Path": "",
                    "Stakeholder_Requirement_URL": "",
                    "Stakeholder_Requirement_DoorsUUID": ""
                }
            ]
        }
    """
    return await handle_get_final_similarity(
        requirement_id=requirement_group.requirementId,
        requirement=requirement_group.requirement,
        uc_id=requirement_group.ucId,
        modules=requirement_group.modules,
        threshold=requirement_group.threshold,
        top_k=requirement_group.topK,
        attributes=requirement_group.attributes,
        attribute_values=requirement_group.attributeValues,
        base_projects=requirement_group.baseProjects,
        token=current_user.token,
        additional_text=requirement_group.additionalText,
        low_threshold=requirement_group.lowThreshold,
        compare_id=requirement_group.compareId,
    )


# Endpoint to import tags based on provided attributes
@router.post("/rsa/ss6/v1/import-tags", tags=["USER-FLOW"])
@exception_decorator
async def import_tags(
    attributes: Attribute = Body(..., alias="attributes"),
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
):
    """
    Import tags based on provided attributes.

    Args:
        attributes (list[str]): A list of attribute names in dict format.

    Returns:
        dict: A dictionary containing the corresponding tags.

    Example input:
        {
             "attributes":
                [
                    {"abc":"First one"},
                    {"a":"a"}
                ]
        }

    Example output:
        {
        "tags": {
            "Requirement ID - Current Project": "ref",
            "Requirement ID - Reference Project": "info",
            "Requirement Description - Current Project": "info",
            "Requirement Description - Reference Project": "info",
            "Similarity Score": "create",
            "Category": "create",
            "First one": "create",
            "a": "info"
        }
        }
    """
    # Simulate tag generation for the given attributes
    return await handle_import_tags(attributes.attributes)


# Endpoint to upload requirements via the UI
@router.post("/rsa/ss6/v1/requirements", tags=["USER-FLOW"])
@exception_decorator
async def upload_current_requirements(
    file: UploadFile = File(...),
    uc_id: str = Form(...),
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
):
    """
    Upload requirements from an Excel or JSON file and store them in blob storage for the specified use case.

    This endpoint validates the uploaded file type, extracts requirements data, checks for required columns, and saves the data to blob storage under a user-specific path. Returns a status message with use case ID, username, and timestamp.

    Args:
        file (UploadFile): The uploaded requirements file (Excel or JSON).
        uc_id (str): The use case ID.

    Returns:
        dict: Response containing the use case ID, status, username, and timestamp.

    Example input:
        file: requirements.xlsx or requirements.json
        uc_id: "c6b31bd9-8d3d-4504-9f82-8ef2e264924e"

    Example output:
        {
            "uc_id": "c6b31bd9-8d3d-4504-9f82-8ef2e264924e",
            "status": "Requirements file processed and saved to blob storage",
            "username": "john_doe",
            "timestamp": "2025-08-13T10:30:00Z"
        }
    """
    return await handle_current_requirements_upload(
        upload_file=file,
        usecase_config_id=uc_id,
        user_email=current_user.user_email,
        current_user=current_user.user_name,
        token=current_user.token,
    )


# check req files is uploaded or not
@router.get("/rsa/ss6/v1/doors-requirements/{ucid}", tags=["USER-FLOW"])
@exception_decorator
async def get_requirements_file(
    ucid: str,
    project_name: str,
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
):
    """
    Check if a DOORS 'current file' has been uploaded for the specified use case and user.

    This endpoint validates the user's authentication and required roles, then checks blob storage for the existence of a requirements file uploaded through DOORS for the given use case ID and user email. Returns a status message indicating whether the file exists, or an error message if not found or if an exception occurs.

    Args:
        ucid (str): The use case ID.
        current_user (TokenData): The authenticated user information.

    Returns:
        JSONResponse: 200 if the file exists, 404 if not found, 500 if an error occurs.

    Example input:
        ucid: "c6b31bd9-8d3d-4504-9f82-8ef2e264924e"
        current_user: <TokenData(user_email="john_doe@example.com")>

    Example output (file exists):
        {
            "File uploaded_through_doors": True
        }

    Example output (file not found):
        {
            "message": "Current File is not uploaded through DOORS. Continue with uploading data",
            "error_code": 404,
            "severity": "warning",
            "details": ""
        }

    Example output (error):
        {
            "detail": "Error checking DOORS file: <error message>"
        }
    """
    try:
        file_bytes = await handle_get_requirements_file(
            ucid=ucid,
            project_name=project_name,
            token=current_user.token,  # Pass token from authenticated user
        )
    except FileNotFoundError:
        # If the file is not found, return a 404 error
        return JSONResponse(
            status_code=404,
            content={
                "message": "Current File is not uploaded through doors. Continue with Uploading data",
                "error_code": 404,
                "severity": "warning",
                "details": "",
            },
        )

    return file_bytes


# Endpoint to get columns from uploaded current file
@router.get("/rsa/ss6/v1/requirements/{ucid}/columns", tags=["USER-FLOW"])
@exception_decorator
async def get_requirement_columns(
    ucid: str,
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
):
    """
    Get column names from the previously uploaded current requirement file.

    This endpoint retrieves the column names from a file that was already uploaded
    and stored in blob storage. It allows the UI to dynamically populate dropdowns
    for column mapping without requiring the file to be uploaded again.

    Args:
        ucid (str): The use case ID.
        current_user (TokenData): The authenticated user information.

    Returns:
        dict: A dictionary containing the available columns from the uploaded file.

    Example input:
        ucid: "c6b31bd9-8d3d-4504-9f82-8ef2e264924e"

    Example output:
        {
            "columns": ["ID", "Description", "Additional Text", "Module", "Type", "Priority"],
            "file_type": "json",
            "row_count": 150,
            "file_found": true
        }

    Example output (file not found):
        {
            "detail": "No uploaded file found for the given use case ID"
        }
    """
    return await handle_get_requirement_columns(
        ucid=ucid,
        user_email=current_user.user_email,
    )


@router.post("/rsa/ss6/v1/pipeline", tags=["USER-FLOW"])
@exception_decorator
async def trigger_pipeline(
    uc_id: str = Body(...),
    modules: str = Body(...),
    threshold: float = Body(...),
    base_projects: str = Body(...),
    attributes: str = Body(...),
    lower_threshold: Optional[float] = Body(0.1),
    compareId: Optional[bool] = Body(False),
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ],
        )
    ),
    top_k: Optional[int] = Body(1),
    attribute_values: Optional[str] = Body(None),
    project_name: Optional[str] = Form(None),
    column_mapping: str = Body(...),
    override_import_tags: str = Body(None),
):
    """
    Trigger an Azure Data Factory pipeline to process requirements for the specified use case and parameters.

    This endpoint validates user authentication and required roles, parses and validates all input parameters (including modules, base projects, attributes, thresholds, and attribute values), and triggers an Azure Data Factory pipeline to process requirements. The endpoint does not accept file uploads; requirements must be uploaded separately using the doors-upload endpoint. Returns a status message with pipeline run ID, use case ID, status, and timestamp.

    Args:
        uc_id (str): The use case ID.
        modules (str): JSON string of module names.
        threshold (float): Similarity threshold value.
        base_projects (str): JSON string of base project names.
        attributes (str): JSON string of attributes.
        lower_threshold (Optional[float]): Lower threshold value (default: 0.1).
        compareId (Optional[bool]): Boolean flag for ID comparison (default: False).
        current_user (TokenData): The authenticated user information.
        top_k (Optional[int]): Number of top results to return (default: 1).
        attribute_values (Optional[str]): JSON string of attribute values.
        project_name (Optional[str]): Project name.
        column_mapping (str): JSON string containing mapping of requirement columns to file columns (required).

    Returns:
        dict: Response containing the pipeline run ID, use case ID, status, and timestamp.

    Example input:
        file: requirements.xlsx
        uc_id: "c6b31bd9-8d3d-4504-9f82-8ef2e264924e"
        modules: '["module1", "module2"]'
        threshold: 0.95
        base_projects: '["project1", "project2"]'
        attributes: '[{"attr1": "value1"}]'
        compareId: false
        top_k: 5
        attribute_values: '[{"attribute": "attr1", "values": [{"originalValue": "old", "newValue": "new"}]}]'
        column_mapping: '{"requirement_id": "ID", "requirement": "Description", "additional_text": "Additional Info"}'

    Example output:
        {
            "pipeline_run_id": "12345678-1234-1234-1234-123456789012",
            "uc_id": "c6b31bd9-8d3d-4504-9f82-8ef2e264924e",
            "status": "Requirements Pipeline triggered successfully",
            "timestamp": "2025-07-18T10:30:00Z"
        }
    """
    token = current_user.token
    USER_ID_STR = "{user_email} : {department}"
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        authentication_url = env.AUTHENTICATION_DECODE

        response = requests.get(authentication_url, headers=headers, timeout=600)
        response_data = response.json()

        if not response_data["status"].get("success", False):
            error_message = response_data.get("message", "Unknown error")
            print(f"Authentication failed. Response data: {response_data}")
            raise Exception(
                f"Authentication failed: {error_message}. HTTP Status: {response.status_code}"
            )

        departments, gb_bu_list = (
            response_data["data"]["departments"],
            response_data["data"]["gb_bu"],
        )
        user_id = USER_ID_STR.format(
            user_email=response_data["data"]["user_email"], department=departments
        )

    except Exception as e:
        print(f"Error extracting user ID in the trigger_pipeline api: {str(e)}")
        raise

    return await handle_trigger_pipeline(
        uc_id=uc_id,
        modules=modules,
        threshold=threshold,
        base_projects=base_projects,
        attributes=attributes,
        lower_threshold=lower_threshold,
        compare_id=compareId,
        user_name=current_user.user_email,
        user_id=user_id,
        gb_bu_list=gb_bu_list,
        top_k=top_k,
        attribute_values=attribute_values,
        project_name=project_name,
        current_user_name=current_user.user_name,
        column_mapping=column_mapping,
        override_import_tags=override_import_tags,
        token=token,
    )


# Endpoint to upload requirements via DOORS
@router.post("/rsa/ss6/v1/doors-upload", tags=["USER-FLOW"])
@exception_decorator
async def upload_current_requirements_doors(
    file: UploadFile = File(...),
    uc_id: str = Body(...),
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ],
        )
    ),
):
    """
    Upload requirements from an Excel or JSON file via DOORS and store them in blob storage for the specified use case.

    This endpoint validates the uploaded file type, extracts requirements data, checks for required columns, and saves the data to blob storage under a user-specific path. Returns a status message with use case ID, username, and timestamp.

    Args:
        file (UploadFile): The uploaded requirements file (Excel or JSON).
        uc_id (str): The use case ID.

    Returns:
        dict: Response containing the use case ID, username, status, and timestamp.

    Example input:
        file: requirements.xlsx or requirements.json
        uc_id: "c6b31bd9-8d3d-4504-9f82-8ef2e264924e"

    Example output:
        {
            "uc_id": "c6b31bd9-8d3d-4504-9f82-8ef2e264924e",
            "username": "john_doe",
            "status": "Requirements file processed and saved to blob storage",
            "timestamp": "2025-08-13T10:30:00Z"
        }
    """
    return await handle_current_requirements_doors_upload(
        upload_file=file,
        usecase_config_id=uc_id,
        user_email=current_user.user_email,
        current_user=current_user.user_name,
        token=current_user.token,
    )


@router.get("/rsa/ss6/v1/doors-requirements/{ucid}/check", tags=["USER-FLOW"])
async def check_doors_file_exists(
    ucid: str,
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ],
        )
    ),
):
    """
    Check if a DOORS 'current file' exists for a given UCID and user.

    This endpoint validates the user's authentication and required roles, then checks blob storage for the existence of a requirements file uploaded through DOORS for the given use case ID and user email. Returns a JSON response indicating whether the file exists or not.

    Args:
        ucid (str): The use case ID.
        current_user (TokenData): The authenticated user information.

    Returns:
        JSONResponse: 200 if the file exists, 404 if not found, 500 if an error occurs.

    Example input:
        ucid: "c6b31bd9-8d3d-4504-9f82-8ef2e264924e"
        current_user: <TokenData(user_email="john_doe@example.com")>

    Example output (file exists):
        {
            "File uploaded_through_doors": True
        }

    Example output (file not found):
        {
            "message": "Current File is not uploaded through DOORS. Continue with uploading data",
            "error_code": 404,
            "severity": "warning",
            "details": ""
        }

    Example output (error):
        {
            "detail": "Error checking DOORS file: <error message>"
        }
    """
    try:
        exists = await check_doors_file_exists_in_blob(ucid, current_user.user_email)
        if not exists:
            return JSONResponse(
                status_code=404,
                content={
                    "message": "Current File is not uploaded through DOORS. Continue with uploading data",
                    "error_code": 404,
                    "severity": "warning",
                    "details": "",
                },
            )

        return JSONResponse(
            status_code=200,
            content={"File uploaded_through_doors": True},
        )

    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error checking DOORS file: {str(e)}"
        )


@router.post(
    "/rsa/ss6/v1/download/{ucid}",
    tags=["USER-FLOW"],
)
@exception_decorator
async def similar_requirements_download(
    ucid: str,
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
):
    """
    Download similar requirements results for a given use case ID.
    Provides the results as a zip file containing Excel and HTML formats.

    Args:
        ucid (str): The use case ID.
        current_user (Optional[TokenData]): The authenticated user information, or None if unauthenticated.

    Example:
        Input:
            ucid = "c8762505-dd24-4e48-9b0c-348e38068b88"
            current_user = <TokenData(user_email="user@example.com")>
        Output:
            StreamingResponse(
                content=<zip file stream>,
                media_type="application/x-zip-compressed",
                headers={
                    "Content-Disposition": "attachment; filename=similar_requirements_c8762505-dd24-4e48-9b0c-348e38068b88.zip"
                }
            # The zip file contains:
            #   - similar_requirements.xlsx
            #   - similar_requirements.html
        Error Output Example:
            JSONResponse(
                status_code=404,
                content={"detail": "Use case not found"}
    Returns:
        StreamingResponse or JSONResponse: The zip file containing Excel and HTML files or an error message.
    """

    return await handle_download_similar_requirements_file(
        uc_id=ucid,
        user_email=current_user.user_email,
        token=current_user.token,
    )


# Endpoint to get pipeline progress for a given run ID
@router.get("/rsa/ss6/v1/pipeline/{run_id}", tags=["USER-FLOW"])
@exception_decorator
async def get_pipeline_progress(
    run_id: str,
    current_user: Optional[TokenData] = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ],
            optional=True,
        )
    ),
):
    """
    Retrieve the progress of an Azure Data Factory pipeline execution.

    This endpoint allows you to track the progress of a running or completed
    Azure Data Factory pipeline by providing the pipeline run ID.

    Args:
        run_id (str): The unique identifier of the pipeline run

    Returns:
        dict: Pipeline progress information containing:
            - run_id: The pipeline run ID
            - status: Current pipeline status (InProgress, Succeeded, Failed, Cancelled)
            - progress_percent: Progress percentage (0-100)
            - start_time: Pipeline start timestamp
            - end_time: Pipeline end timestamp (if completed)
            - activity_details: Detailed information about each pipeline activity
            - message: Human-readable progress message

    Raises:
        HTTPException:
            - 404: If the pipeline run ID is not found
            - 500: If there's an error accessing Azure Data Factory or retrieving progress

    Example:
        Input:
            run_id = "5c94e874-7c8f-4b85-9f12-3a4b5c6d7e8f"

        Output (In Progress):
            {
                "run_id": "5c94e874-7c8f-4b85-9f12-3a4b5c6d7e8f",
                "status": "InProgress",
                "progress_percent": 45.0,
                "start_time": "2025-07-18T10:30:00Z",
                "activity_details": {
                    "DataCopyActivity": {
                        "status": "Succeeded",
                        "type": "Copy",
                        "start": "2025-07-18 10:30:15",
                        "end": "2025-07-18 10:32:30",
                        "duration_seconds": 135
                    },
                    "ProcessingActivity": {
                        "status": "InProgress",
                        "type": "AzureFunction",
                        "start": "2025-07-18 10:32:35",
                        "end": null,
                        "duration_seconds": null
                    }
                },
                "message": "Pipeline in progress: 45% complete"
            }

        Output (Completed):
            {
                "run_id": "5c94e874-7c8f-4b85-9f12-3a4b5c6d7e8f",
                "status": "Succeeded",
                "progress_percent": 100,
                "start_time": "2025-07-18T10:30:00Z",
                "end_time": "2025-07-18T10:45:00Z",
                "message": "Pipeline succeeded"
            }

        Error Output Example:
            HTTPException(
                status_code=404,
                detail="Pipeline run not found"
            )

    Usage:
        GET /rsa/ss6/v1/pipeline-progress/5c94e874-7c8f-4b85-9f12-3a4b5c6d7e8f
    """

    return await handle_get_pipeline_progress(run_id=run_id)

