from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class BaseProject(BaseModel):
    """
    Model representing a base project.

    Attributes:
        id (str): The ID of the base project.
        name (str): The name of the base project.
        selected (Optional[bool]): Flag indicating whether the base project is selected.
    """

    id: str
    name: str
    selected: Optional[bool] = None


class RSAConstants(BaseModel):
    """
    Model representing RSA constants.

    Attributes:
        req_id (str): The requirement ID.
        req_module (str): The requirement module.
        req_text (str): The requirement text.
        req_additional_text (str): The additional requirement text/description.
        base_projects (List[dict]): The list of base projects.
        project_languages (Dict[str, str]): Map project_id -> language code (EN/DE).
    """

    req_id: str
    req_module: str
    req_text: str
    req_additional_text: str
    base_projects: List[dict]
    project_languages: Dict[str, str] = {}  # Map project_id -> language code (EN/DE)


class RSAConfig(BaseModel):
    """
    Model representing RSA configuration.

    Attributes:
        useCaseName (str): The name of the use case.
        nodeId (str): The ID of the node.
        inputDict (Dict[str, Any]): The input dictionary containing base projects and other information.
        constants (Dict[str, Any]): The RSA constants.
        modifiedBy (str): The ID of the user who modified the configuration.
        configDescription (str): The description of the configuration.
        useCaseConfigId (str): The ID of the use case configuration.
    """

    useCaseName: str
    nodeId: str
    inputDict: Dict[str, Any]
    constants: Dict[str, Any]
    modifiedBy: str
    configDescription: str
    useCaseConfigId: str

