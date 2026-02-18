"""
Data Models for RSA SS6 Backend

This module defines the data models used in the RSA SS6 Backend application.

Classes:
    RequirementGroup: A data model representing a group of requirements.

Usage:
    from data_models import RequirementGroup

    requirement_group = RequirementGroup(
        requirement_id="req_123",
        requirement="This is a sample requirement.",
        uc_id="uc_456",
        modules=["module1", "module2"],
        threshold=0.95,
        attributes=["attr1", "attr2"]
    )
"""

from typing import Dict, List, Optional
from pydantic import BaseModel, field_validator, Field
from fastapi import Body, Query


class RequirementGroup(BaseModel):
    """
    RequirementGroup is a Pydantic model representing a group of requirements.
    Attributes:
        requirementId (str): The unique identifier for the requirement.
        requirement (str): The description or name of the requirement.
        ucId (str): The unique identifier for the use case.
        modules (list[str]): List of module names associated with requirement.
        baseProjects (list[str]): List of base projects associated with requirement.
        attributes (list[dict]): List of attributes associated with requirement, default is None.
        threshold (float): The threshold value for the requirement, default is 0.93.
        lowThreshold (float): The low threshold value for categorization, default is 0.10.
        compareId (bool): Flag to compare by requirement ID. Defaults to False.
        additionalText (Optional[str]): Additional text/description for the requirement.
        top_k (Optional[int]): The number of top results to consider. Defaults to 1.
        attributeValues (Optional[List[Dict]]): Optional list of attribute values. Defaults to None.
    """

    requirementId: str = Body(...)
    requirement: str = Body(...)
    ucId: str = Body(...)
    modules: List[str] = Body(...)
    baseProjects: List[str] = Body(...)
    attributes: List[Dict] = Body(...)
    threshold: float = Body(0.93)
    lowThreshold: float = Body(0.10)
    compareId: bool = Body(False)
    additionalText: Optional[str] = Body("")
    topK: Optional[int] = Body(1)
    attributeValues: Optional[List[Dict]] = Body(None)

    @field_validator("topK")
    def validate_top_k(cls, value: int) -> int:
        """
        Validates the top_k field to ensure it is between 1 and 10 if provided.
        """
        if not (1 <= value <= 10):
            raise ValueError("top_k must be between 1 and 10")
        return value


class Attribute(BaseModel):
    """
    Attribute is a Pydantic model representing an attribute associated with a requirement.
    Attributes:
        attributes (list[dict]): A mandatory list of dictionaries representing attribute names and the changed values.
    """

    attributes: list[dict] = Query(...)


class RequirementsColumnsResponse(BaseModel):
    """
    RequirementsColumnsResponse is a Pydantic model for the response of the requirements-columns endpoint.

    Attributes:
        columns (List[str]): List of column names available in the uploaded file.
        file_type (str): Type of file uploaded (excel or json).
        row_count (int): Number of data rows in the file.
        mapping_required_for (List[str]): List of required fields that need column mapping.
    """

    columns: List[str] = Field(
        ..., description="List of column names available in the uploaded file"
    )
    file_type: str = Field(..., description="Type of file uploaded (excel or json)")
    row_count: int = Field(..., description="Number of data rows in the file")
    mapping_required_for: List[str] = Field(
        ..., description="List of required fields that need column mapping"
    )


class AttributeValueRequest(BaseModel):
    """
    AttributeValueRequest is a Pydantic model for the request body of the attribute values endpoint.

    Attributes:
        ucId (str): The user configuration ID.
        baseProject (List[str]): The name of the base project.
        attributes (List[str]): A list of attributes for which values are to be retrieved.
    """

    ucId: str = Body(..., description="The user configuration ID")
    baseProject: List[str] = Body(..., description="The name of the base project")
    attributes: List[str] = Body(
        ..., description="A list of attributes for which values are to be retrieved"
    )

