from pydantic import BaseModel, Field
from fastapi import Form
from core.config.environment import env
from typing import List, Optional
import json


class ProjectLanguage(BaseModel):
    """
    Data model for project language settings.

    Attributes:
        project_name (str): The name of the project.
        language (str): The language for this project (EN or DE).
    """

    project_name: str
    language: str


class RSASaveConfigRequest(BaseModel):
    """
    Data model for RSA Save Configuration Request.

    Attributes:
        project_id (str): The ID of the project.
        req_fields (str): The required fields.
        base_projects (str): The base projects.
        system_type (str): The system type.
    """

    project_id: str = Field(..., alias="projectId")
    req_fields: str = Field(..., alias="reqFields")
    base_projects: str = Field(..., alias="baseProjects")
    project_languages: List[ProjectLanguage] = Field(..., alias="projectLanguages")
    system_type: str = Field(default=env.SOFTWARE_SYSTEM_TYPE, alias="systemType")

    @classmethod
    def as_form(
        cls,
        projectId: str = Form(...),
        reqFields: str = Form(...),
        baseProjects: str = Form(...),
        projectLanguages: str = Form(
            ...
        ),  # New field for project languages as JSON string
        systemType: str = Form(env.SOFTWARE_SYSTEM_TYPE),
    ) -> "RSASaveConfigRequest":
        """
        Create an instance of RSASaveConfigRequest from form data.

        Args:
            projectId (str): The ID of the project.
            reqFields (str): The required fields.
            baseProjects (str): The base projects.
            systemType (str): The system type.
            language (str): The default language (EN or DE).
            projectLanguages (str): JSON string of project language settings.

        Returns:
            RSASaveConfigRequest: An instance of RSASaveConfigRequest.
        """

        # Parse projectLanguages from JSON string
        project_langs = []
        try:
            langs_data = json.loads(projectLanguages)
            for lang in langs_data:
                project_langs.append(
                    ProjectLanguage(
                        project_name=lang["project_name"], language=lang["language"]
                    )
                )
        except Exception as e:
            # Log error but continue with empty list
            print(f"Error parsing projectLanguages: {e}")

        return cls(
            projectId=projectId,
            reqFields=reqFields,
            baseProjects=baseProjects,
            systemType=systemType,
            projectLanguages=project_langs,
        )


class RSASaveConfigResponse(BaseModel):
    """
    Model representing the response for RSA save configuration.

    Attributes:
        message (str): The message describing the result of the operation.
    """

    message: str


class RSAUpdateConfigRequest(BaseModel):
    """
    Data model for RSA Update Configuration Request.

    Attributes:
        project_id (str): The ID of the project.
        req_fields (Optional[str]): The required fields (optional).
        base_projects (str): The base projects.
        system_type (str): The system type.
        project_languages (List[ProjectLanguage]): List of project language mappings.
    """

    project_id: str = Field(..., alias="projectId")
    req_fields: Optional[str] = Field(None, alias="reqFields")
    base_projects: str = Field(..., alias="baseProjects")
    project_languages: List[ProjectLanguage] = Field(..., alias="projectLanguages")
    system_type: str = Field(default=env.SOFTWARE_SYSTEM_TYPE, alias="systemType")

    @classmethod
    def as_form(
        cls,
        projectId: str = Form(...),
        reqFields: Optional[str] = Form(None),
        baseProjects: str = Form(...),
        projectLanguages: str = Form(
            ...
        ),  # New field for project languages as JSON string
        systemType: str = Form(env.SOFTWARE_SYSTEM_TYPE),
    ) -> "RSAUpdateConfigRequest":
        """
        Create an instance of RSAUpdateConfigRequest from form data.

        Args:
            projectId (str): The ID of the project.
            reqFields (Optional[str]): The required fields (optional).
            baseProjects (str): The base projects.
            systemType (str): The system type.
            projectLanguages (str): JSON string of project language settings.

        Returns:
            RSAUpdateConfigRequest: An instance of RSAUpdateConfigRequest.
        """

        # Parse projectLanguages from JSON string
        project_langs = []
        try:
            langs_data = json.loads(projectLanguages)
            for lang in langs_data:
                project_langs.append(
                    ProjectLanguage(
                        project_name=lang["project_name"], language=lang["language"]
                    )
                )
        except Exception as e:
            # Log error but continue with empty list
            print(f"Error parsing projectLanguages: {e}")

        return cls(
            projectId=projectId,
            reqFields=reqFields,
            baseProjects=baseProjects,
            systemType=systemType,
            projectLanguages=project_langs,
        )


class RSAUpdateConfigResponse(BaseModel):
    """
    Model representing the response for RSA update configuration.

    Attributes:
        status (str): The status of the operation.
        message (str): The message describing the result of the operation.
    """

    status: str = "success"
    message: str


class SessionLogin(BaseModel):
    """
    Model representing session login information.

    Attributes:
        user_email (str): The email of the user.
        user_name (str): The name of the user.
        user_id (str): The ID of the user.
    """

    user_email: str
    user_name: str
    user_id: str


class RSAAttributesRequest(BaseModel):
    """
    Data model for RSA Attributes Request.

    Attributes:
        base_project_ids (List[str]): List of selected base project IDs.
    """

    base_project_ids: List[str] = Field(..., alias="baseProjectIds")

    class Config:
        populate_by_name = True

