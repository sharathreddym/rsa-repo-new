from pydantic import BaseModel
from fastapi import Query


class TokenData(BaseModel):
    """
    TokenData is a Pydantic model that represents the data structure for authentication tokens.

    Attributes:
        user_email (str): The email of the user. This field is required.
        user_name (str): The name of the user. This field is required.
        roles (list[str]): A list of roles assigned to the user. This field is required.
    """

    user_email: str = Query(...)
    user_name: str = Query(...)
    roles: list[str] = Query(...)
    token: str = Query(...)

