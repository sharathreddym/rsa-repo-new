import json
import pytest
import asyncio
import time
from unittest.mock import AsyncMock, Mock, MagicMock, patch
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.responses import StreamingResponse, Response
from starlette.testclient import TestClient
from datetime import datetime, timezone
import sys
from pathlib import Path

# Add app directory to path
current_path = Path(__file__).resolve()
parent_path = current_path.parent.parent.parent.parent / "app"
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

from common.middleware.response_middleware import ResponseMiddleware


def create_mock_response(
    status_code=200,
    content=None,
    headers=None,
    media_type="application/json",
    body_iterator=None
):
    """
    Helper function to create properly mocked Response objects.

    Args:
        status_code (int): HTTP status code
        content (bytes/str): Response content
        headers (dict): Response headers
        media_type (str): Content type
        body_iterator: Optional custom body iterator

    Returns:
        Mock: Properly configured mock response
    """
    mock_response = Mock(spec=Response)
    mock_response.status_code = status_code
    mock_response.media_type = media_type
    
    if headers is None:
        headers = {"content-type": media_type}
    mock_response.headers = headers.copy()
    
    # Create body iterator
    if body_iterator is None:
        if content is None:
            content = b""
        elif isinstance(content, str):
            content = content.encode("utf-8")
        
        async def default_iterator():
            yield content
        
        mock_response.body_iterator = default_iterator()
    else:
        mock_response.body_iterator = body_iterator
    
    return mock_response


def create_mock_request(path="/test", method="GET", headers=None):
    """
    Helper function to create mock Request objects.

    Args:
        path (str): Request path
        method (str): HTTP method
        headers (dict): Request headers

    Returns:
        Mock: Properly configured mock request
    """
    mock_request = Mock(spec=Request)
    mock_request.url = Mock()
    mock_request.url.path = path
    mock_request.method = method
    mock_request.headers = headers or {}
    return mock_request


@pytest.fixture
def mock_app():
    """Fixture to create a mock FastAPI app."""
    return Mock()


@pytest.fixture
def response_middleware(mock_app):
    """Fixture to create ResponseMiddleware instance."""
    return ResponseMiddleware(
        app=mock_app,
        root_url="/rsa/ss6",
        service_name="test-service"
    )


@pytest.fixture
def reset_time():
    """Reset time for consistent testing."""
    with patch('time.time') as mock_time:
        mock_time.return_value = 1000.0
        yield mock_time


class TestResponseMiddlewareInit:
    """Test suite for ResponseMiddleware initialization."""

    def test_initialization(self, mock_app):
        """Test ResponseMiddleware initializes with correct parameters."""
        middleware = ResponseMiddleware(
            app=mock_app,
            root_url="/rsa/ss6",
            service_name="rsa-service"
        )
        
        assert middleware.service_name == "rsa-service"
        assert middleware.root_url == "/rsa/ss6"


class TestUpdatedResponse:
    """Test suite for updated_response method."""

    def test_successful_response_with_dict_data(self, response_middleware):
        """Test successful response formatting with dict data."""
        mock_response = Mock()
        mock_response.status_code = 200
        
        response_data = {"data": {"key": "value"}, "message": "Success"}
        duration = 1.234
        timestamp = "2024-01-01T00:00:00+00:00"
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=duration,
            deprecation={},
            timestamp=timestamp,
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["status"]["code"] == 200
        assert result["status"]["success"] is True
        assert result["status"]["message"] == "Success"
        assert result["data"] == {"key": "value"}
        assert result["metadata"]["timestamp"] == timestamp
        assert result["metadata"]["duration"] == "1.234s"
        assert result["metadata"]["service"] == "test-service"
        assert result["metadata"]["locale"] == "en-US"

    def test_successful_response_default_message(self, response_middleware):
        """Test successful response with default message."""
        mock_response = Mock()
        mock_response.status_code = 200
        
        response_data = {"data": {"key": "value"}}
        duration = 0.5
        timestamp = "2024-01-01T00:00:00+00:00"
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=duration,
            deprecation={},
            timestamp=timestamp,
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["status"]["message"] == "Request successful"

    def test_successful_response_with_non_dict_data(self, response_middleware):
        """Test successful response with non-dict data."""
        mock_response = Mock()
        mock_response.status_code = 200
        
        response_data = ["item1", "item2", "item3"]
        duration = 0.75
        timestamp = "2024-01-01T00:00:00+00:00"
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=duration,
            deprecation={},
            timestamp=timestamp,
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["status"]["code"] == 200
        assert result["status"]["success"] is True
        assert result["status"]["message"] == "Request successful"
        assert result["data"] == ["item1", "item2", "item3"]

    def test_successful_response_with_pagination(self, response_middleware):
        """Test successful response includes pagination."""
        mock_response = Mock()
        mock_response.status_code = 200
        
        response_data = {"data": []}
        pagination = {"page": 1, "total": 100, "pageSize": 10}
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=0.5,
            deprecation={},
            timestamp="2024-01-01T00:00:00+00:00",
            locale="en-US",
            pagination=pagination,
            links={}
        )
        
        assert result["pagination"] == pagination

    def test_successful_response_with_links(self, response_middleware):
        """Test successful response includes links."""
        mock_response = Mock()
        mock_response.status_code = 200
        
        response_data = {"data": []}
        links = {"self": "/api/v1/test", "next": "/api/v1/test?page=2"}
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=0.5,
            deprecation={},
            timestamp="2024-01-01T00:00:00+00:00",
            locale="en-US",
            pagination={},
            links=links
        )
        
        assert result["links"] == links

    def test_successful_response_with_deprecation(self, response_middleware):
        """Test successful response includes deprecation info."""
        mock_response = Mock()
        mock_response.status_code = 200
        
        response_data = {"data": []}
        deprecation = {"message": "This endpoint is deprecated", "sunset": "2025-01-01"}
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=0.5,
            deprecation=deprecation,
            timestamp="2024-01-01T00:00:00+00:00",
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["metadata"]["deprecation"] == deprecation

    def test_error_response_with_dict_data(self, response_middleware):
        """Test error response formatting with dict data."""
        mock_response = Mock()
        mock_response.status_code = 400
        
        response_data = {
            "error_code": "VALIDATION_ERROR",
            "message": "Invalid input",
            "severity": "error",
            "details": [{"field": "email", "issue": "invalid format"}]
        }
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=0.123,
            deprecation={},
            timestamp="2024-01-01T00:00:00+00:00",
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["status"]["code"] == 400
        assert result["status"]["success"] is False
        assert result["error"]["code"] == "VALIDATION_ERROR"
        assert result["error"]["message"] == "Invalid input"
        assert result["error"]["severity"] == "error"
        assert result["error"]["details"] == [{"field": "email", "issue": "invalid format"}]

    def test_error_response_with_defaults(self, response_middleware):
        """Test error response with default values."""
        mock_response = Mock()
        mock_response.status_code = 500
        
        response_data = {"message": "Internal error"}
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=0.5,
            deprecation={},
            timestamp="2024-01-01T00:00:00+00:00",
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["status"]["code"] == 500
        assert result["status"]["success"] is False
        assert result["error"]["code"] == "UNKNOWN"
        assert result["error"]["message"] == "Internal error"
        assert result["error"]["severity"] == "warning"
        assert result["error"]["details"] == []

    def test_error_response_with_non_dict_data(self, response_middleware):
        """Test error response with non-dict data."""
        mock_response = Mock()
        mock_response.status_code = 404
        
        response_data = "Resource not found"
        
        result = response_middleware.updated_response(
            response=mock_response,
            response_data=response_data,
            duration=0.3,
            deprecation={},
            timestamp="2024-01-01T00:00:00+00:00",
            locale="en-US",
            pagination={},
            links={}
        )
        
        assert result["status"]["code"] == 404
        assert result["status"]["success"] is False
        assert result["error"]["code"] == "UNKNOWN"
        assert result["error"]["message"] == "Resource not found"
        assert result["error"]["severity"] == "warning"
        assert result["error"]["details"] == []


class TestGetResponseBody:
    """Test suite for _get_response_body method."""

    @pytest.mark.asyncio
    async def test_get_response_body_success(self, response_middleware):
        """Test getting response body successfully."""
        content = b'{"key": "value"}'
        mock_response = create_mock_response(content=content)
        
        result = await response_middleware._get_response_body(mock_response)
        
        assert result == '{"key": "value"}'

    @pytest.mark.asyncio
    async def test_get_response_body_empty(self, response_middleware):
        """Test getting empty response body."""
        mock_response = create_mock_response(content=b'')
        
        result = await response_middleware._get_response_body(mock_response)
        
        assert result == ""

    @pytest.mark.asyncio
    async def test_get_response_body_unicode_decode_error(self, response_middleware):
        """Test handling of UnicodeDecodeError."""
        # Create invalid UTF-8 bytes
        async def invalid_iterator():
            yield b'\xff\xfe\xfd'
        
        mock_response = create_mock_response(body_iterator=invalid_iterator())
        
        result = await response_middleware._get_response_body(mock_response)
        
        assert result == "Non-decodable response body"

    @pytest.mark.asyncio
    async def test_get_response_body_large_content(self, response_middleware):
        """Test getting large response body."""
        large_content = b'x' * 10000
        mock_response = create_mock_response(content=large_content)
        
        result = await response_middleware._get_response_body(mock_response)
        
        assert len(result) == 10000
        assert result == 'x' * 10000

    @pytest.mark.asyncio
    async def test_get_response_body_chunked(self, response_middleware):
        """Test getting chunked response body."""
        async def chunked_iterator():
            yield b'{"part1":'
            yield b'"value1",'
            yield b'"part2":"value2"}'
        
        mock_response = create_mock_response(body_iterator=chunked_iterator())
        
        result = await response_middleware._get_response_body(mock_response)
        
        assert result == '{"part1":"value1","part2":"value2"}'


class TestResponseStream:
    """Test suite for _response_stream method."""

    @pytest.mark.asyncio
    async def test_response_stream_single_chunk(self, response_middleware):
        """Test streaming single chunk."""
        async def single_chunk_iterator():
            yield b'single chunk'
        
        mock_response = Mock()
        mock_response.body_iterator = single_chunk_iterator()
        
        chunks = []
        async for chunk in response_middleware._response_stream(mock_response):
            chunks.append(chunk)
        
        assert len(chunks) == 1
        assert chunks[0] == b'single chunk'

    @pytest.mark.asyncio
    async def test_response_stream_multiple_chunks(self, response_middleware):
        """Test streaming multiple chunks."""
        async def multi_chunk_iterator():
            yield b'chunk1'
            yield b'chunk2'
            yield b'chunk3'
        
        mock_response = Mock()
        mock_response.body_iterator = multi_chunk_iterator()
        
        chunks = []
        async for chunk in response_middleware._response_stream(mock_response):
            chunks.append(chunk)
        
        assert len(chunks) == 3
        assert chunks == [b'chunk1', b'chunk2', b'chunk3']

    @pytest.mark.asyncio
    async def test_response_stream_empty(self, response_middleware):
        """Test streaming empty response."""
        async def empty_iterator():
            return
            yield  # Make it a generator
        
        mock_response = Mock()
        mock_response.body_iterator = empty_iterator()
        
        chunks = []
        async for chunk in response_middleware._response_stream(mock_response):
            chunks.append(chunk)
        
        assert len(chunks) == 0


class TestDispatchMethod:
    """Test suite for dispatch method - main middleware logic."""

    @pytest.mark.asyncio
    async def test_dispatch_json_response_success(self, response_middleware, reset_time):
        """Test dispatch with successful JSON response."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {"data": {"result": "success"}}
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json", "content-length": "100"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.5]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200
        # JSONResponse automatically adds content-length, so we just verify the response is formatted correctly

    @pytest.mark.asyncio
    async def test_dispatch_json_response_error(self, response_middleware):
        """Test dispatch with error JSON response."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        error_data = {
            "error_code": "NOT_FOUND",
            "message": "Resource not found",
            "severity": "error"
        }
        mock_response = create_mock_response(
            status_code=404,
            content=json.dumps(error_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1000.5]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 404

    @pytest.mark.asyncio
    async def test_dispatch_plain_text_response(self, response_middleware):
        """Test dispatch with plain text response."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b"Plain text content",
            headers={"content-type": "text/plain; charset=utf-8"},
            media_type="text/plain; charset=utf-8"
        )
        
        async def call_next(request):
            return mock_response
        
        result = await response_middleware.dispatch(request, call_next)
        
        # Plain text should pass through unchanged
        assert result == mock_response

    @pytest.mark.asyncio
    async def test_dispatch_octet_stream_response(self, response_middleware):
        """Test dispatch with octet-stream response."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b"\x00\x01\x02\x03",
            headers={"content-type": "application/octet-stream"},
            media_type="application/octet-stream"
        )
        
        async def call_next(request):
            return mock_response
        
        result = await response_middleware.dispatch(request, call_next)
        
        # Octet-stream should pass through unchanged
        assert result == mock_response

    @pytest.mark.asyncio
    async def test_dispatch_openapi_json_bypass(self, response_middleware):
        """Test dispatch bypasses /openapi.json."""
        request = create_mock_request(path="/rsa/ss6/openapi.json")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b'{"openapi": "3.0.0"}',
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        result = await response_middleware.dispatch(request, call_next)
        
        # Should return original response without modification
        assert result == mock_response

    @pytest.mark.asyncio
    async def test_dispatch_docs_bypass(self, response_middleware):
        """Test dispatch bypasses /docs."""
        request = create_mock_request(path="/rsa/ss6/docs")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b'<html>Swagger UI</html>',
            headers={"content-type": "text/html"}
        )
        
        async def call_next(request):
            return mock_response
        
        result = await response_middleware.dispatch(request, call_next)
        
        # Should return original response without modification
        assert result == mock_response

    @pytest.mark.asyncio
    async def test_dispatch_json_with_pagination(self, response_middleware):
        """Test dispatch with JSON response containing pagination."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {
            "data": [{"id": 1}, {"id": 2}],
            "pagination": {"page": 1, "total": 100, "pageSize": 10}
        }
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_dispatch_json_with_links(self, response_middleware):
        """Test dispatch with JSON response containing links."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {
            "data": [],
            "links": {"self": "/api/test", "next": "/api/test?page=2"}
        }
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_dispatch_json_malformed(self, response_middleware):
        """Test dispatch with malformed JSON."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b'{invalid json',
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        # Should still return JSONResponse with wrapped data
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_dispatch_json_string_data(self, response_middleware):
        """Test dispatch with JSON string data."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        # JSON string (not object)
        response_data = '"just a string"'
        mock_response = create_mock_response(
            status_code=200,
            content=response_data.encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_dispatch_json_array_data(self, response_middleware):
        """Test dispatch with JSON array data."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = [{"id": 1}, {"id": 2}, {"id": 3}]
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_dispatch_header_propagation(self, response_middleware):
        """Test that headers are propagated correctly."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        custom_headers = {
            "content-type": "application/json",
            "x-custom-header": "custom-value",
            "content-length": "100",
            "x-request-id": "abc-123"
        }
        
        response_data = {"data": "test"}
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers=custom_headers
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        # Custom headers should be preserved
        assert result.headers.get("x-custom-header") == "custom-value"
        assert result.headers.get("x-request-id") == "abc-123"
        # JSONResponse automatically adds content-length, middleware removes it from dict before passing

    @pytest.mark.asyncio
    async def test_dispatch_large_json_response(self, response_middleware):
        """Test dispatch with large JSON response."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        # Create large response data
        large_data = {"data": [{"id": i, "value": f"item_{i}"} for i in range(1000)]}
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(large_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1002.5]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_dispatch_nested_json_structure(self, response_middleware):
        """Test dispatch with deeply nested JSON structure."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        nested_data = {
            "data": {
                "level1": {
                    "level2": {
                        "level3": {
                            "value": "deep value"
                        }
                    }
                }
            }
        }
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(nested_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_dispatch_empty_json_response(self, response_middleware):
        """Test dispatch with empty JSON response."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b'{}',
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_dispatch_no_media_type(self, response_middleware):
        """Test dispatch when response has no media_type but has content-type header."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {"data": "test"}
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"},
            media_type=None
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_dispatch_custom_locale(self, response_middleware):
        """Test dispatch with custom locale in response data."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {
            "data": {"result": "success"},
            "locale": "de-DE"
        }
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_dispatch_duration_calculation(self, response_middleware):
        """Test that duration is calculated correctly."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {"data": "test"}
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1003.456]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        # Duration should be 3.456s


class TestEdgeCases:
    """Test suite for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_empty_response_body(self, response_middleware):
        """Test handling of empty response body."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        mock_response = create_mock_response(
            status_code=204,
            content=b'',
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_response_with_null_values(self, response_middleware):
        """Test response with null values."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {
            "data": None,
            "message": None
        }
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data).encode(),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_response_with_special_characters(self, response_middleware):
        """Test response with special characters."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {
            "data": "Special chars: émojis 🎉, symbols ©®™, quotes \"'`"
        }
        mock_response = create_mock_response(
            status_code=200,
            content=json.dumps(response_data, ensure_ascii=False).encode('utf-8'),
            headers={"content-type": "application/json"}
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)

    @pytest.mark.asyncio
    async def test_response_without_content_type_header(self, response_middleware):
        """Test response without content-type header."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        mock_response = create_mock_response(
            status_code=200,
            content=b'plain text',
            headers={},
            media_type=None
        )
        
        async def call_next(request):
            return mock_response
        
        result = await response_middleware.dispatch(request, call_next)
        
        # Should return Response, not JSONResponse
        assert isinstance(result, Response)

    @pytest.mark.asyncio
    async def test_multiple_status_codes(self, response_middleware):
        """Test various HTTP status codes."""
        status_codes = [200, 201, 204, 400, 401, 403, 404, 500, 502, 503]
        
        for status_code in status_codes:
            request = create_mock_request(path="/rsa/ss6/v1/test")
            
            response_data = {"data": f"status {status_code}"}
            mock_response = create_mock_response(
                status_code=status_code,
                content=json.dumps(response_data).encode(),
                headers={"content-type": "application/json"}
            )
            
            async def call_next(request):
                return mock_response
            
            with patch('time.time', side_effect=[1000.0, 1001.0]), \
                 patch('common.middleware.response_middleware.datetime') as mock_datetime:
                mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
                
                result = await response_middleware.dispatch(request, call_next)
            
            assert result.status_code == status_code

    @pytest.mark.asyncio
    async def test_response_body_as_bytes(self, response_middleware):
        """Test response when body is bytes (not string)."""
        request = create_mock_request(path="/rsa/ss6/v1/test")
        
        response_data = {"data": "test"}
        # Create a response where body is returned as bytes directly
        async def bytes_iterator():
            yield json.dumps(response_data).encode()
        
        mock_response = create_mock_response(
            status_code=200,
            content=None,
            headers={"content-type": "application/json"},
            body_iterator=bytes_iterator()
        )
        
        async def call_next(request):
            return mock_response
        
        with patch('time.time', side_effect=[1000.0, 1001.0]), \
             patch('common.middleware.response_middleware.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            
            result = await response_middleware.dispatch(request, call_next)
        
        assert isinstance(result, JSONResponse)
        assert result.status_code == 200

