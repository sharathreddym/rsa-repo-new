import json
import pytest
import asyncio
from unittest.mock import AsyncMock, Mock, MagicMock, patch, call
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from requests.exceptions import ReadTimeout
from jwt import PyJWTError
import sys
from pathlib import Path

# Add app directory to path
current_path = Path(__file__).resolve()
parent_path = current_path.parent.parent.parent.parent / "app"
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

from common.exceptions.custom_exceptions import MidasCustomHTTPException
from common.exceptions.handlers import get_severity, custom_http_exception_handler
from common.exceptions.decorators import exception_decorator, handle_exception


class TestMidasCustomHTTPException:
    """Test suite for MidasCustomHTTPException custom exception class."""

    def test_initialization_with_all_parameters(self):
        """Test MidasCustomHTTPException initialization with all parameters."""
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Invalid request",
            severity="warning",
            details=[{"field": "email", "message": "Invalid format"}]
        )
        
        assert exc.status_code == 400
        assert exc.detail == "Invalid request"
        assert exc.severity == "warning"
        assert exc.error_code == "BAD_REQUEST"
        assert len(exc.details) == 1
        assert exc.details[0]["field"] == "email"

    def test_initialization_with_default_severity(self):
        """Test MidasCustomHTTPException with default severity."""
        exc = MidasCustomHTTPException(
            status_code=404,
            message="Resource not found"
        )
        
        assert exc.status_code == 404
        assert exc.detail == "Resource not found"
        assert exc.severity == "warning"
        assert exc.error_code == "NOT_FOUND"
        assert exc.details == []

    def test_initialization_with_no_details(self):
        """Test MidasCustomHTTPException with None details."""
        exc = MidasCustomHTTPException(
            status_code=500,
            message="Internal server error",
            severity="critical",
            details=None
        )
        
        assert exc.status_code == 500
        assert exc.detail == "Internal server error"
        assert exc.severity == "critical"
        assert exc.error_code == "INTERNAL_SERVER_ERROR"
        assert exc.details == []

    def test_error_code_generation(self):
        """Test that error codes are generated correctly from status codes."""
        test_cases = [
            (200, "OK"),
            (201, "CREATED"),
            (400, "BAD_REQUEST"),
            (401, "UNAUTHORIZED"),
            (403, "FORBIDDEN"),
            (404, "NOT_FOUND"),
            (500, "INTERNAL_SERVER_ERROR"),
            (502, "BAD_GATEWAY"),
            (503, "SERVICE_UNAVAILABLE"),
            (504, "GATEWAY_TIMEOUT"),
        ]
        
        for status_code, expected_code in test_cases:
            exc = MidasCustomHTTPException(
                status_code=status_code,
                message=f"Test {status_code}"
            )
            assert exc.error_code == expected_code

    def test_multiple_details(self):
        """Test MidasCustomHTTPException with multiple detail entries."""
        details = [
            {"field": "email", "message": "Invalid format"},
            {"field": "password", "message": "Too short"},
            {"field": "username", "message": "Already exists"}
        ]
        
        exc = MidasCustomHTTPException(
            status_code=422,
            message="Validation failed",
            severity="info",
            details=details
        )
        
        assert len(exc.details) == 3
        assert exc.details[0]["field"] == "email"
        assert exc.details[1]["field"] == "password"
        assert exc.details[2]["field"] == "username"

    def test_inherits_from_http_exception(self):
        """Test that MidasCustomHTTPException inherits from HTTPException."""
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Test"
        )
        
        assert isinstance(exc, HTTPException)
        assert hasattr(exc, 'status_code')
        assert hasattr(exc, 'detail')


class TestGetSeverity:
    """Test suite for get_severity function."""

    def test_value_error_severity(self):
        """Test severity for ValueError."""
        exc = ValueError("Invalid value")
        severity = get_severity(exc)
        assert severity == "warning"

    def test_key_error_severity(self):
        """Test severity for KeyError."""
        exc = KeyError("missing_key")
        severity = get_severity(exc)
        assert severity == "info"

    def test_index_error_severity(self):
        """Test severity for IndexError."""
        exc = IndexError("list index out of range")
        severity = get_severity(exc)
        assert severity == "info"

    def test_type_error_severity(self):
        """Test severity for TypeError."""
        exc = TypeError("wrong type")
        severity = get_severity(exc)
        assert severity == "warning"

    def test_attribute_error_severity(self):
        """Test severity for AttributeError."""
        exc = AttributeError("no such attribute")
        severity = get_severity(exc)
        assert severity == "warning"

    def test_file_not_found_error_severity(self):
        """Test severity for FileNotFoundError."""
        exc = FileNotFoundError("file.txt not found")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_arithmetic_error_severity(self):
        """Test severity for ArithmeticError."""
        exc = ArithmeticError("division error")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_memory_error_severity(self):
        """Test severity for MemoryError."""
        exc = MemoryError("out of memory")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_name_error_severity(self):
        """Test severity for NameError."""
        exc = NameError("name not defined")
        severity = get_severity(exc)
        assert severity == "warning"

    def test_os_error_severity(self):
        """Test severity for OSError."""
        exc = OSError("OS error")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_timeout_error_severity(self):
        """Test severity for TimeoutError."""
        exc = TimeoutError("operation timed out")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_http_exception_severity(self):
        """Test severity for HTTPException."""
        exc = HTTPException(status_code=400, detail="Bad request")
        severity = get_severity(exc)
        assert severity == "warning"

    def test_midas_custom_http_exception_with_severity(self):
        """Test severity for MidasCustomHTTPException with custom severity.
        
        Note: Since MidasCustomHTTPException inherits from HTTPException,
        and HTTPException is checked first in the severity_map, it will
        return 'warning' which is the HTTPException's severity.
        """
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Test",
            severity="info"
        )
        severity = get_severity(exc)
        # MidasCustomHTTPException inherits from HTTPException, so HTTPException match comes first
        assert severity == "warning"

    def test_midas_custom_http_exception_with_critical_severity(self):
        """Test severity for MidasCustomHTTPException with critical severity.
        
        Note: Since MidasCustomHTTPException inherits from HTTPException,
        and HTTPException is checked first in the severity_map, it will
        return 'warning' which is the HTTPException's severity.
        """
        exc = MidasCustomHTTPException(
            status_code=500,
            message="Test",
            severity="critical"
        )
        severity = get_severity(exc)
        # MidasCustomHTTPException inherits from HTTPException, so HTTPException match comes first
        assert severity == "warning"

    def test_generic_exception_severity(self):
        """Test severity for generic Exception."""
        exc = Exception("unknown error")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_custom_exception_severity(self):
        """Test severity for custom exception class."""
        class CustomException(Exception):
            pass
        
        exc = CustomException("custom error")
        severity = get_severity(exc)
        assert severity == "critical"

    def test_nested_exception_severity(self):
        """Test severity for nested exception (subclass of ValueError)."""
        class CustomValueError(ValueError):
            pass
        
        exc = CustomValueError("custom value error")
        severity = get_severity(exc)
        assert severity == "warning"

    @patch('common.exceptions.handlers.logger')
    def test_exception_during_severity_determination(self, mock_logger):
        """Test that errors during severity determination are handled."""
        # Create an exception that might cause issues
        exc = Exception("test")
        
        # Should not raise an exception, should return "critical"
        severity = get_severity(exc)
        assert severity == "critical"


class TestCustomHttpExceptionHandler:
    """Test suite for custom_http_exception_handler function."""

    @pytest.mark.asyncio
    async def test_handler_with_basic_exception(self):
        """Test handler with basic MidasCustomHTTPException."""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api/test")
        
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Bad request",
            severity="warning",
            details=[{"code": "INVALID", "message": "Invalid input"}]
        )
        
        with patch('common.exceptions.handlers.logger') as mock_logger:
            response = await custom_http_exception_handler(mock_request, exc)
        
        assert isinstance(response, JSONResponse)
        assert response.status_code == 400
        
        # Check response body
        response_body = json.loads(response.body.decode())
        assert response_body["message"] == "Bad request"
        assert response_body["error_code"] == "BAD_REQUEST"
        assert response_body["severity"] == "warning"
        assert len(response_body["details"]) == 1
        assert response_body["details"][0]["code"] == "INVALID"
        
        # Verify logging
        mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_handler_with_404_exception(self):
        """Test handler with 404 exception."""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api/resource/123")
        
        exc = MidasCustomHTTPException(
            status_code=404,
            message="Resource not found",
            severity="info",
            details=[]
        )
        
        with patch('common.exceptions.handlers.logger'):
            response = await custom_http_exception_handler(mock_request, exc)
        
        assert response.status_code == 404
        response_body = json.loads(response.body.decode())
        assert response_body["message"] == "Resource not found"
        assert response_body["error_code"] == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_handler_with_500_exception(self):
        """Test handler with 500 internal server error."""
        mock_request = Mock(spec=Request)
        mock_request.method = "POST"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api/process")
        
        exc = MidasCustomHTTPException(
            status_code=500,
            message="Internal server error",
            severity="critical",
            details=[{"code": "DATABASE_ERROR", "message": "Connection failed"}]
        )
        
        with patch('common.exceptions.handlers.logger'):
            response = await custom_http_exception_handler(mock_request, exc)
        
        assert response.status_code == 500
        response_body = json.loads(response.body.decode())
        assert response_body["severity"] == "critical"

    @pytest.mark.asyncio
    async def test_handler_with_multiple_details(self):
        """Test handler with multiple validation errors."""
        mock_request = Mock(spec=Request)
        mock_request.method = "POST"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api/validate")
        
        details = [
            {"field": "email", "code": "INVALID_FORMAT", "message": "Invalid email"},
            {"field": "age", "code": "OUT_OF_RANGE", "message": "Age must be positive"},
            {"field": "name", "code": "REQUIRED", "message": "Name is required"}
        ]
        
        exc = MidasCustomHTTPException(
            status_code=422,
            message="Validation failed",
            severity="info",
            details=details
        )
        
        with patch('common.exceptions.handlers.logger'):
            response = await custom_http_exception_handler(mock_request, exc)
        
        response_body = json.loads(response.body.decode())
        assert len(response_body["details"]) == 3
        assert response_body["details"][0]["field"] == "email"
        assert response_body["details"][1]["field"] == "age"
        assert response_body["details"][2]["field"] == "name"

    @pytest.mark.asyncio
    async def test_handler_logs_request_info(self):
        """Test that handler logs request method and URL."""
        mock_request = Mock(spec=Request)
        mock_request.method = "DELETE"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api/delete/456")
        
        exc = MidasCustomHTTPException(
            status_code=403,
            message="Forbidden",
            severity="warning",
            details=[]
        )
        
        with patch('common.exceptions.handlers.logger') as mock_logger:
            await custom_http_exception_handler(mock_request, exc)
            
            # Verify log contains method and URL
            log_call = mock_logger.error.call_args[0][0]
            assert "DELETE" in log_call
            assert "Forbidden" in log_call

    @pytest.mark.asyncio
    async def test_handler_returns_json_response(self):
        """Test that handler returns JSONResponse instance."""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api/test")
        
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Test",
            severity="info",
            details=[]
        )
        
        with patch('common.exceptions.handlers.logger'):
            response = await custom_http_exception_handler(mock_request, exc)
        
        assert isinstance(response, JSONResponse)
        assert hasattr(response, 'status_code')
        assert hasattr(response, 'body')


class TestHandleException:
    """Test suite for handle_exception function."""

    @patch('common.exceptions.decorators.logger')
    def test_handle_key_error(self, mock_logger):
        """Test handling KeyError with field information."""
        exc = KeyError("missing_field")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.error_code == "BAD_REQUEST"
        assert len(result.details) == 1
        assert result.details[0]["code"] == "MISSING_KEY"
        assert result.details[0]["field"] == "missing_field"
        mock_logger.exception.assert_called_once()

    @patch('common.exceptions.decorators.logger')
    def test_handle_key_error_without_args(self, mock_logger):
        """Test handling KeyError without args."""
        exc = KeyError()
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert "field" not in result.details[0]

    @patch('common.exceptions.decorators.logger')
    def test_handle_index_error(self, mock_logger):
        """Test handling IndexError."""
        exc = IndexError("list index out of range")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.details[0]["code"] == "OUT_OF_BOUNDS"

    @patch('common.exceptions.decorators.logger')
    def test_handle_type_error(self, mock_logger):
        """Test handling TypeError."""
        exc = TypeError("expected str, got int")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.details[0]["code"] == "INVALID_TYPE"

    @patch('common.exceptions.decorators.logger')
    def test_handle_value_error(self, mock_logger):
        """Test handling ValueError."""
        exc = ValueError("invalid literal for int()")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.details[0]["code"] == "INVALID_VALUE"

    @patch('common.exceptions.decorators.logger')
    def test_handle_attribute_error(self, mock_logger):
        """Test handling AttributeError."""
        exc = AttributeError("'NoneType' object has no attribute 'value'")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.details[0]["code"] == "INVALID_ATTRIBUTE"

    @patch('common.exceptions.decorators.logger')
    def test_handle_file_not_found_error(self, mock_logger):
        """Test handling FileNotFoundError."""
        exc = FileNotFoundError("config.json not found")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 404
        assert result.details[0]["code"] == "FILE_NOT_FOUND"

    @patch('common.exceptions.decorators.logger')
    def test_handle_arithmetic_error(self, mock_logger):
        """Test handling ArithmeticError."""
        exc = ArithmeticError("division by zero")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.details[0]["code"] == "ARITHMETIC_ERROR"

    @patch('common.exceptions.decorators.logger')
    def test_handle_memory_error(self, mock_logger):
        """Test handling MemoryError."""
        exc = MemoryError("out of memory")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 500
        assert result.details[0]["code"] == "MEMORY_ERROR"

    @patch('common.exceptions.decorators.logger')
    def test_handle_name_error(self, mock_logger):
        """Test handling NameError."""
        exc = NameError("name 'undefined_var' is not defined")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400
        assert result.details[0]["code"] == "UNDEFINED_NAME"

    @patch('common.exceptions.decorators.logger')
    def test_handle_timeout_error(self, mock_logger):
        """Test handling TimeoutError."""
        exc = TimeoutError("operation timed out")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 504
        assert result.details[0]["code"] == "TIMEOUT"

    @patch('common.exceptions.decorators.logger')
    def test_handle_read_timeout(self, mock_logger):
        """Test handling ReadTimeout from requests library."""
        exc = ReadTimeout("connection timeout")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 504
        assert result.details[0]["code"] == "TIMEOUT"

    @patch('common.exceptions.decorators.logger')
    def test_handle_http_exception(self, mock_logger):
        """Test handling HTTPException preserves status code."""
        exc = HTTPException(status_code=403, detail="Access denied")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 403
        assert result.details[0]["code"] == "HTTP_ERROR"

    @patch('common.exceptions.decorators.logger')
    def test_handle_pyjwt_error(self, mock_logger):
        """Test handling PyJWTError."""
        exc = PyJWTError("Invalid token signature")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 403
        assert result.details[0]["code"] == "INVALID_TOKEN"

    @patch('common.exceptions.decorators.logger')
    def test_handle_os_error(self, mock_logger):
        """Test handling OSError."""
        exc = OSError("permission denied")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 500
        assert result.details[0]["code"] == "OS_ERROR"

    @patch('common.exceptions.decorators.logger')
    def test_handle_unexpected_exception(self, mock_logger):
        """Test handling unexpected exception types."""
        class CustomException(Exception):
            pass
        
        exc = CustomException("something went wrong")
        
        # Should raise MidasCustomHTTPException
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            handle_exception(exc)
        
        raised_exc = exc_info.value
        assert raised_exc.status_code == 500
        assert "unexpected error" in raised_exc.detail.lower()
        assert raised_exc.details[0]["code"] == "UNKNOWN_ERROR"
        mock_logger.exception.assert_called()

    @patch('common.exceptions.decorators.logger')
    def test_handle_exception_with_severity(self, mock_logger):
        """Test that handle_exception sets correct severity."""
        exc = ValueError("test")
        
        result = handle_exception(exc)
        
        assert result.severity == "warning"

    @patch('common.exceptions.decorators.logger')
    def test_handle_exception_logging(self, mock_logger):
        """Test that exceptions are logged."""
        exc = ValueError("test error")
        
        handle_exception(exc)
        
        mock_logger.exception.assert_called_once()
        log_message = mock_logger.exception.call_args[0][0]
        assert "ValueError" in log_message


class TestExceptionDecorator:
    """Test suite for exception_decorator."""

    @pytest.mark.asyncio
    async def test_decorator_with_async_success(self):
        """Test decorator with successful async function."""
        @exception_decorator
        async def async_func(x, y):
            return x + y
        
        result = await async_func(2, 3)
        assert result == 5

    def test_decorator_with_sync_success(self):
        """Test decorator with successful sync function."""
        @exception_decorator
        def sync_func(x, y):
            return x * y
        
        result = sync_func(4, 5)
        assert result == 20

    @pytest.mark.asyncio
    async def test_decorator_with_async_key_error(self):
        """Test decorator catches KeyError in async function."""
        @exception_decorator
        async def async_func():
            data = {}
            return data["missing_key"]
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        assert exc_info.value.status_code == 400
        assert exc_info.value.details[0]["code"] == "MISSING_KEY"

    def test_decorator_with_sync_value_error(self):
        """Test decorator catches ValueError in sync function."""
        @exception_decorator
        def sync_func():
            raise ValueError("Invalid value")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            sync_func()
        
        assert exc_info.value.status_code == 400
        assert exc_info.value.details[0]["code"] == "INVALID_VALUE"

    @pytest.mark.asyncio
    async def test_decorator_with_async_http_exception(self):
        """Test decorator handles HTTPException in async function."""
        @exception_decorator
        async def async_func():
            raise HTTPException(status_code=404, detail="Not found")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        assert exc_info.value.status_code == 404

    def test_decorator_with_sync_index_error(self):
        """Test decorator catches IndexError in sync function."""
        @exception_decorator
        def sync_func():
            lst = [1, 2, 3]
            return lst[10]
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            sync_func()
        
        assert exc_info.value.status_code == 400
        assert exc_info.value.details[0]["code"] == "OUT_OF_BOUNDS"

    @pytest.mark.asyncio
    async def test_decorator_with_async_type_error(self):
        """Test decorator catches TypeError in async function."""
        @exception_decorator
        async def async_func():
            return "string" + 123
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        assert exc_info.value.status_code == 400
        assert exc_info.value.details[0]["code"] == "INVALID_TYPE"

    @pytest.mark.asyncio
    async def test_decorator_with_async_timeout(self):
        """Test decorator catches TimeoutError in async function."""
        @exception_decorator
        async def async_func():
            raise TimeoutError("Operation timed out")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        assert exc_info.value.status_code == 504
        assert exc_info.value.details[0]["code"] == "TIMEOUT"

    def test_decorator_with_sync_file_not_found(self):
        """Test decorator catches FileNotFoundError in sync function."""
        @exception_decorator
        def sync_func():
            raise FileNotFoundError("File not found")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            sync_func()
        
        assert exc_info.value.status_code == 404
        assert exc_info.value.details[0]["code"] == "FILE_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_decorator_preserves_function_metadata(self):
        """Test that decorator preserves function name and docstring."""
        @exception_decorator
        async def test_function():
            """Test docstring."""
            pass
        
        assert test_function.__name__ == "test_function"
        assert test_function.__doc__ == "Test docstring."

    def test_decorator_with_sync_preserves_metadata(self):
        """Test that decorator preserves sync function metadata."""
        @exception_decorator
        def test_sync_function():
            """Sync docstring."""
            pass
        
        assert test_sync_function.__name__ == "test_sync_function"
        assert test_sync_function.__doc__ == "Sync docstring."

    @pytest.mark.asyncio
    async def test_decorator_with_args_and_kwargs(self):
        """Test decorator works with args and kwargs."""
        @exception_decorator
        async def async_func(a, b, c=10, d=20):
            return a + b + c + d
        
        result = await async_func(1, 2, c=3, d=4)
        assert result == 10

    def test_decorator_with_sync_args_and_kwargs(self):
        """Test decorator works with sync function args and kwargs."""
        @exception_decorator
        def sync_func(x, y=5):
            return x * y
        
        result1 = sync_func(3)
        assert result1 == 15
        
        result2 = sync_func(3, y=10)
        assert result2 == 30

    @pytest.mark.asyncio
    async def test_decorator_with_unexpected_exception(self):
        """Test decorator handles unexpected exceptions."""
        class CustomException(Exception):
            pass
        
        @exception_decorator
        async def async_func():
            raise CustomException("Custom error")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        assert exc_info.value.status_code == 500
        assert exc_info.value.details[0]["code"] == "UNKNOWN_ERROR"

    def test_decorator_with_sync_unexpected_exception(self):
        """Test decorator handles unexpected exceptions in sync functions."""
        class CustomException(Exception):
            pass
        
        @exception_decorator
        def sync_func():
            raise CustomException("Custom error")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            sync_func()
        
        assert exc_info.value.status_code == 500
        assert exc_info.value.details[0]["code"] == "UNKNOWN_ERROR"

    @pytest.mark.asyncio
    async def test_decorator_chains_exception(self):
        """Test that decorator chains exceptions properly."""
        @exception_decorator
        async def async_func():
            raise ValueError("Original error")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        # Check that the original exception is chained
        assert exc_info.value.__cause__ is not None
        assert isinstance(exc_info.value.__cause__, ValueError)

    @pytest.mark.asyncio
    async def test_decorator_with_multiple_calls(self):
        """Test decorator works correctly with multiple function calls."""
        call_count = 0
        
        @exception_decorator
        async def async_func():
            nonlocal call_count
            call_count += 1
            return call_count
        
        result1 = await async_func()
        result2 = await async_func()
        result3 = await async_func()
        
        assert result1 == 1
        assert result2 == 2
        assert result3 == 3

    @pytest.mark.asyncio
    async def test_decorator_with_jwt_error(self):
        """Test decorator handles JWT errors correctly."""
        @exception_decorator
        async def async_func():
            raise PyJWTError("Token expired")
        
        with pytest.raises(MidasCustomHTTPException) as exc_info:
            await async_func()
        
        assert exc_info.value.status_code == 403
        assert exc_info.value.details[0]["code"] == "INVALID_TOKEN"

    def test_decorator_identifies_async_function(self):
        """Test that decorator correctly identifies async functions."""
        @exception_decorator
        async def async_func():
            return "async"
        
        assert asyncio.iscoroutinefunction(async_func)

    def test_decorator_identifies_sync_function(self):
        """Test that decorator correctly identifies sync functions."""
        @exception_decorator
        def sync_func():
            return "sync"
        
        assert not asyncio.iscoroutinefunction(sync_func)


class TestEdgeCases:
    """Test suite for edge cases and integration scenarios."""

    @pytest.mark.asyncio
    async def test_exception_handler_with_empty_details(self):
        """Test exception handler with empty details list."""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url = Mock()
        mock_request.url.__str__ = Mock(return_value="http://test.com/api")
        
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Error",
            details=[]
        )
        
        with patch('common.exceptions.handlers.logger'):
            response = await custom_http_exception_handler(mock_request, exc)
        
        response_body = json.loads(response.body.decode())
        assert response_body["details"] == []

    @patch('common.exceptions.decorators.logger')
    def test_handle_exception_with_empty_exception_message(self, mock_logger):
        """Test handling exception with empty message."""
        exc = ValueError("")
        
        result = handle_exception(exc)
        
        assert isinstance(result, MidasCustomHTTPException)
        assert result.status_code == 400

    @pytest.mark.asyncio
    async def test_decorated_async_function_returns_none(self):
        """Test decorated async function that returns None."""
        @exception_decorator
        async def async_func():
            return None
        
        result = await async_func()
        assert result is None

    def test_decorated_sync_function_returns_none(self):
        """Test decorated sync function that returns None."""
        @exception_decorator
        def sync_func():
            return None
        
        result = sync_func()
        assert result is None

    @pytest.mark.asyncio
    async def test_decorated_function_with_complex_return_type(self):
        """Test decorated function with complex return type."""
        @exception_decorator
        async def async_func():
            return {
                "data": [1, 2, 3],
                "metadata": {"count": 3},
                "status": "success"
            }
        
        result = await async_func()
        assert isinstance(result, dict)
        assert result["data"] == [1, 2, 3]
        assert result["metadata"]["count"] == 3

    def test_midas_exception_with_numeric_detail_values(self):
        """Test MidasCustomHTTPException with numeric values in details."""
        exc = MidasCustomHTTPException(
            status_code=400,
            message="Validation error",
            details=[
                {"field": "age", "value": 150, "max": 120},
                {"field": "count", "value": -5, "min": 0}
            ]
        )
        
        assert exc.details[0]["value"] == 150
        assert exc.details[1]["value"] == -5

    @patch('common.exceptions.decorators.logger')
    def test_handle_exception_all_error_codes(self, mock_logger):
        """Test that all exception types map to correct error codes."""
        exception_tests = [
            (KeyError("key"), "MISSING_KEY"),
            (IndexError("index"), "OUT_OF_BOUNDS"),
            (TypeError("type"), "INVALID_TYPE"),
            (ValueError("value"), "INVALID_VALUE"),
            (AttributeError("attr"), "INVALID_ATTRIBUTE"),
            (FileNotFoundError("file"), "FILE_NOT_FOUND"),
            (ArithmeticError("math"), "ARITHMETIC_ERROR"),
            (MemoryError("memory"), "MEMORY_ERROR"),
            (NameError("name"), "UNDEFINED_NAME"),
            (TimeoutError("timeout"), "TIMEOUT"),
            (ReadTimeout("read"), "TIMEOUT"),
            (HTTPException(status_code=400, detail="http"), "HTTP_ERROR"),
            (PyJWTError("jwt"), "INVALID_TOKEN"),
            (OSError("os"), "OS_ERROR"),
        ]
        
        for exc, expected_code in exception_tests:
            result = handle_exception(exc)
            assert result.details[0]["code"] == expected_code

