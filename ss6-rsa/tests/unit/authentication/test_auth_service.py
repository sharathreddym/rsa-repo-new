"""
Comprehensive test suite for services/authentication/auth_service.py covering:
- Token extraction from Authorization header
- JWT token validation via MiDAS API
- Role-based authorization
- Network error handling (4xx, 5xx, timeouts)
- Response parsing and error conversion
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import aiohttp
import sys
from pathlib import Path

# Add app directory to path
current_path = Path(__file__).resolve()
app_path = current_path.parent.parent.parent.parent / "app"
if str(app_path) not in sys.path:
    sys.path.insert(0, str(app_path))

from services.authentication.auth_service import get_token_from_header, TokenValidator
from services.authentication.auth_datamodels import TokenData
from common.exceptions.custom_exceptions import MidasCustomHTTPException


def create_mock_response(status=200, json_data=None, raise_for_status_side_effect=None):
    """
    Helper function to create properly mocked aiohttp response objects.

    Args:
        status (int): HTTP status code
        json_data (dict): JSON data to return
        raise_for_status_side_effect: Side effect for raise_for_status

    Returns:
        AsyncMock: Properly configured mock response
    """
    mock_response = AsyncMock()
    mock_response.status = status
    
    if json_data:
        mock_response.json = AsyncMock(return_value=json_data)

    if raise_for_status_side_effect:
        mock_response.raise_for_status = MagicMock(side_effect=raise_for_status_side_effect)
    else:
        mock_response.raise_for_status = MagicMock()

    return mock_response


def create_mock_context(mock_response):
    """
    Helper function to create aiohttp context manager mock.

    Args:
        mock_response: The mock response object

    Returns:
        AsyncMock: Properly configured context manager mock
    """
    mock_context = AsyncMock()
    mock_context.__aenter__.return_value = mock_response
    mock_context.__aexit__.return_value = None
    return mock_context


class TestGetTokenFromHeader:
    """Test suite for get_token_from_header function."""

    def test_get_token_from_header_success(self):
        """Test successful token extraction from valid credentials."""
        # Create mock credentials
        mock_credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        mock_credentials.credentials = "valid_jwt_token_12345"
        
        # Call function
        result = get_token_from_header(credentials=mock_credentials)
        
        # Verify
        assert result == "valid_jwt_token_12345"

    def test_get_token_from_header_missing_credentials(self):
        """Test that missing credentials raises HTTPException with 401."""
        # Create mock credentials with no token
        mock_credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        mock_credentials.credentials = None
        
        # Verify raises HTTPException
        with pytest.raises(HTTPException) as exc_info:
            get_token_from_header(credentials=mock_credentials)
        
        assert exc_info.value.status_code == 401
        assert "Missing Authorization token" in str(exc_info.value.detail)

    def test_get_token_from_header_empty_token(self):
        """Test that empty string token raises HTTPException with 401."""
        # Create mock credentials with empty string
        mock_credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        mock_credentials.credentials = ""
        
        # Verify raises HTTPException
        with pytest.raises(HTTPException) as exc_info:
            get_token_from_header(credentials=mock_credentials)
        
        assert exc_info.value.status_code == 401
        assert "Missing Authorization token" in str(exc_info.value.detail)


class TestTokenValidator:
    """Test suite for TokenValidator class."""

    def test_init_with_single_role(self):
        """Test TokenValidator initialization with single role."""
        validator = TokenValidator(required_roles=["USER_role"])
        assert validator.required_roles == ["USER_role"]

    def test_init_with_multiple_roles(self):
        """Test TokenValidator initialization with multiple roles."""
        roles = ["USER_role", "ADMIN_role", "SUPERUSER_role"]
        validator = TokenValidator(required_roles=roles)
        assert validator.required_roles == roles

    def test_init_with_empty_roles(self):
        """Test TokenValidator initialization with empty roles list."""
        validator = TokenValidator(required_roles=[])
        assert validator.required_roles == []

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_success_valid_token(self, mock_session_class, mock_env):
        """Test successful token validation with valid response."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock response
        mock_response_data = {
            "status": {"success": True},
            "data": {
                "user_email": "test.user@example.com",
                "user_name": "Test User",
                "roles": ["USER_role", "ADMIN_role"]
            }
        }
        mock_response = create_mock_response(status=200, json_data=mock_response_data)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock - properly mock the nested context managers
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        result = await validator(token=token)
        
        # Verify result
        assert isinstance(result, TokenData)
        assert result.user_email == "test.user@example.com"
        assert result.user_name == "Test User"
        assert result.roles == ["USER_role", "ADMIN_role"]
        assert result.token == "valid_jwt_token"
        
        # Verify API call was made correctly
        mock_session.post.assert_called_once_with(
            url="https://midas-api.test.com/validate",
            json=["USER_role"],
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer valid_jwt_token"
            },
            timeout=aiohttp.ClientTimeout(total=600)
        )

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_authorization_failure_403(self, mock_session_class, mock_env):
        """Test authorization failure when user doesn't have required roles."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock response with authorization failure
        mock_response_data = {
            "status": {"success": False},
            "error": {
                "message": "User does not have required roles",
                "severity": "error",
                "details": {"required": ["ADMIN_role"], "user_has": ["USER_role"]}
            }
        }
        mock_response = create_mock_response(status=200, json_data=mock_response_data)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["ADMIN_role"])
        token = "valid_jwt_token"
        
        # Verify raises MidasCustomHTTPException
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await validator(token=token)
        
        assert exc_info.value.status_code == 403
        assert "User does not have required roles" in exc_info.value.detail

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_http_error_401(self, mock_session_class, mock_env):
        """Test handling of 401 HTTP error (invalid token)."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock to raise ClientResponseError
        error = aiohttp.ClientResponseError(
            request_info=MagicMock(),
            history=(),
            status=401,
            message="Unauthorized"
        )
        mock_response = create_mock_response(status=401, raise_for_status_side_effect=error)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "invalid_jwt_token"
        
        # Verify raises ClientResponseError
        with pytest.raises(aiohttp.ClientResponseError) as exc_info:
            await validator(token=token)
        
        assert exc_info.value.status == 401

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_http_error_404(self, mock_session_class, mock_env):
        """Test handling of 404 HTTP error (endpoint not found)."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock to raise ClientResponseError
        error = aiohttp.ClientResponseError(
            request_info=MagicMock(),
            history=(),
            status=404,
            message="Not Found"
        )
        mock_response = create_mock_response(status=404, raise_for_status_side_effect=error)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises ClientResponseError
        with pytest.raises(aiohttp.ClientResponseError) as exc_info:
            await validator(token=token)
        
        assert exc_info.value.status == 404

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_http_error_500(self, mock_session_class, mock_env):
        """Test handling of 500 HTTP error (server error)."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock to raise ClientResponseError
        error = aiohttp.ClientResponseError(
            request_info=MagicMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(status=500, raise_for_status_side_effect=error)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises ClientResponseError
        with pytest.raises(aiohttp.ClientResponseError) as exc_info:
            await validator(token=token)
        
        assert exc_info.value.status == 500

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_timeout_error(self, mock_session_class, mock_env):
        """Test handling of timeout during API call."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup session mock to raise timeout
        mock_session = AsyncMock()
        mock_session.post = MagicMock(side_effect=asyncio.TimeoutError("Request timed out"))
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises TimeoutError
        with pytest.raises(asyncio.TimeoutError):
            await validator(token=token)

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_connection_error(self, mock_session_class, mock_env):
        """Test handling of connection error during API call."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup session mock to raise connection error
        mock_session = AsyncMock()
        mock_session.post = MagicMock(side_effect=aiohttp.ClientConnectionError("Connection failed"))
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises ClientConnectionError
        with pytest.raises(aiohttp.ClientConnectionError):
            await validator(token=token)

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_malformed_json_response(self, mock_session_class, mock_env):
        """Test handling of malformed JSON response."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock response with invalid JSON
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(side_effect=ValueError("Invalid JSON"))
        mock_response.raise_for_status = MagicMock()
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises ValueError
        with pytest.raises(ValueError):
            await validator(token=token)

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_missing_status_field(self, mock_session_class, mock_env):
        """Test handling of response missing required 'status' field."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock response missing 'status' field
        mock_response_data = {
            "data": {
                "user_email": "test@example.com",
                "user_name": "Test User",
                "roles": ["USER_role"]
            }
        }
        mock_response = create_mock_response(status=200, json_data=mock_response_data)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises KeyError
        with pytest.raises(KeyError):
            await validator(token=token)

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_missing_data_fields(self, mock_session_class, mock_env):
        """Test handling of response missing required 'data' fields."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock response with incomplete data
        mock_response_data = {
            "status": {"success": True},
            "data": {
                "user_email": "test@example.com"
                # Missing user_name and roles
            }
        }
        mock_response = create_mock_response(status=200, json_data=mock_response_data)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator and call
        validator = TokenValidator(required_roles=["USER_role"])
        token = "valid_jwt_token"
        
        # Verify raises KeyError
        with pytest.raises(KeyError):
            await validator(token=token)

    @pytest.mark.asyncio
    @patch("services.authentication.auth_service.env")
    @patch("services.authentication.auth_service.aiohttp.ClientSession")
    async def test_call_with_different_roles(self, mock_session_class, mock_env):
        """Test validation with different role configurations."""
        # Setup environment
        mock_env.AUTHORIZATION_URL = "https://midas-api.test.com/validate"
        
        # Setup mock response
        mock_response_data = {
            "status": {"success": True},
            "data": {
                "user_email": "admin@example.com",
                "user_name": "Admin User",
                "roles": ["PLATFORM_ADMIN_role", "GB_ADMIN_role", "SUPERUSER_role"]
            }
        }
        mock_response = create_mock_response(status=200, json_data=mock_response_data)
        mock_context = create_mock_context(mock_response)
        
        # Setup session mock
        mock_session = AsyncMock()
        mock_session.post = MagicMock(return_value=mock_context)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session_class.return_value = mock_session
        
        # Create validator with multiple roles and call
        validator = TokenValidator(required_roles=["PLATFORM_ADMIN_role", "GB_ADMIN_role"])
        token = "admin_jwt_token"
        
        result = await validator(token=token)
        
        # Verify result
        assert isinstance(result, TokenData)
        assert result.user_email == "admin@example.com"
        assert result.user_name == "Admin User"
        assert len(result.roles) == 3
        assert "PLATFORM_ADMIN_role" in result.roles
        
        # Verify API call was made with correct roles
        mock_session.post.assert_called_once()
        call_args = mock_session.post.call_args
        assert call_args[1]["json"] == ["PLATFORM_ADMIN_role", "GB_ADMIN_role"]

