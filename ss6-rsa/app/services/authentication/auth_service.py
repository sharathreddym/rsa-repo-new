from typing import Optional
from fastapi import HTTPException, Security, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from core.config.environment import env
from services.authentication.auth_datamodels import TokenData
import aiohttp
from common.exceptions.custom_exceptions import (
    MidasCustomHTTPException,
)

security = HTTPBearer()


def get_token_from_header(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> str:
    """
    Extracts the token from the Authorization header.

    Expected format: Authorization: Bearer <JWT_TOKEN>
    """
    if not credentials.credentials:
        raise HTTPException(status_code=401, detail="Missing Authorization token")
    return credentials.credentials


class TokenValidator:
    """
    TokenValidator is a callable class that validates a JWT token.
    Checks if the user has the required roles.
    """

    def __init__(self, required_roles: list[str], optional: bool = False):
        """
        Initializes the TokenValidator with the required roles.

        Args:
            required_roles (list[str]): A list of roles required to access the resource.
            optional (bool): If True, authentication is optional and returns None when no token is provided.
        """
        self.required_roles = required_roles
        self.optional = optional

    async def __call__(self, request: Request) -> Optional[TokenData]:
        """
        Validates the provided JWT token and checks if the user has the required roles.

        Args:
            request (Request): The FastAPI request object.

        Returns:
            TokenData: An object containing user information (email, name, roles, and token).
            None: If optional=True and no token is provided.

        Raises:
            MidasCustomHTTPException: If the token validation fails or the user does not have the required roles.
        """
        auth_header = request.headers.get("Authorization")

        if not auth_header or not auth_header.startswith("Bearer "):
            if self.optional:
                return None
            raise HTTPException(status_code=401, detail="Missing Authorization token")

        token = auth_header.replace("Bearer ", "")

        if not token:
            if self.optional:
                return None
            raise HTTPException(status_code=401, detail="Missing Authorization token")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url=env.AUTHORIZATION_URL,
                json=self.required_roles,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=600),
            ) as response:
                response.raise_for_status()
                authorization_response = await response.json()

        if authorization_response["status"]["success"] is False:
            raise MidasCustomHTTPException(
                status_code=403,
                message=authorization_response["error"]["message"],
                severity=authorization_response["error"]["severity"],
                details=authorization_response["error"]["details"],
            )

        token_data = TokenData(
            user_email=authorization_response["data"]["user_email"],
            user_name=authorization_response["data"]["user_name"],
            roles=authorization_response["data"]["roles"],
            token=token,
        )
        return token_data

