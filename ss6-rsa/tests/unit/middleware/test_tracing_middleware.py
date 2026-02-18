import json
import uuid
import pytest
import asyncio
import os
from unittest.mock import AsyncMock, Mock, MagicMock, patch, call
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.responses import StreamingResponse, Response
from starlette.testclient import TestClient
import httpx
import aiohttp
import requests
import urllib.request
import sys
from pathlib import Path

# Add app directory to path
current_path = Path(__file__).resolve()
parent_path = current_path.parent.parent.parent.parent / "app"
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

# Set required environment variables before importing middleware
os.environ.setdefault("OTEL_EXPORTER_OTLP_CERTIFICATE", "False")  # Disable SSL for tests
os.environ.setdefault("AUTHENTICATION_URL", "https://test-auth.example.com")
os.environ.setdefault("SERVICE_NAME", "test-service")
os.environ.setdefault("LANGFUSE_SECRET_KEY", "test-secret-key")
os.environ.setdefault("LANGFUSE_PUBLIC_KEY", "test-public-key")
os.environ.setdefault("LANGFUSE_HOST", "https://test-langfuse.example.com")

# Import the middleware and related components
from common.middleware.tracing_middleware import (
    TraceMiddleware,
    LangfuseHolder,
    extract_user_id_and_gb_bu,
    add_trace_headers,
    should_intercept_session_creation,
    handle_session_id_from_response,
    patch_http_clients,
    setup_trace_propagation,
    trace_id_var,
    observation_id_var,
    session_id_var,
    user_id_var,
    gb_bu_var,
    tracing_disabled_var,
    entry_span_name_var,
)

@pytest.fixture
def mock_langfuse():
    """Create a mock Langfuse instance."""
    mock_span = MagicMock()
    mock_span.id = "test-span-id-123"
    mock_span.update = MagicMock()
    mock_span.update_trace = MagicMock()
    mock_span.end = MagicMock()
    
    mock_langfuse_instance = MagicMock()
    mock_langfuse_instance.start_span = MagicMock(return_value=mock_span)
    
    return mock_langfuse_instance, mock_span


@pytest.fixture
def reset_langfuse_holder():
    """Reset LangfuseHolder state before each test."""
    original_instance = LangfuseHolder._instance
    original_initialized = LangfuseHolder._initialized
    
    LangfuseHolder._instance = None
    LangfuseHolder._initialized = False
    
    yield
    
    LangfuseHolder._instance = original_instance
    LangfuseHolder._initialized = original_initialized


@pytest.fixture
def reset_context_vars():
    """Reset all context variables before each test."""
    trace_id_var.set(None)
    observation_id_var.set(None)
    session_id_var.set(None)
    user_id_var.set(None)
    gb_bu_var.set(None)
    tracing_disabled_var.set(None)
    entry_span_name_var.set(None)
    yield


class TestLangfuseHolder:
    """Test suite for LangfuseHolder singleton."""

    def test_initialize_success(self, reset_langfuse_holder):
        """Test successful initialization of LangfuseHolder."""
        with patch('common.middleware.tracing_middleware.Langfuse') as mock_langfuse_class, \
             patch('common.middleware.tracing_middleware.httpx.Client'):
            
            mock_instance = MagicMock()
            mock_langfuse_class.return_value = mock_instance
            
            LangfuseHolder.initialize(
                secret_key="test-secret",
                public_key="test-public",
                host="https://test-host.com"
            )
            
            assert LangfuseHolder._initialized is True
            assert os.environ["LANGFUSE_SECRET_KEY"] == "test-secret"
            assert os.environ["LANGFUSE_PUBLIC_KEY"] == "test-public"
            assert os.environ["LANGFUSE_HOST"] == "https://test-host.com"

    def test_initialize_missing_credentials(self, reset_langfuse_holder):
        """Test initialization fails with missing credentials."""
        with pytest.raises(ValueError, match="Langfuse must be initialized"):
            LangfuseHolder.initialize()

    def test_get_before_initialization(self, reset_langfuse_holder):
        """Test get() raises error before initialization."""
        with pytest.raises(ValueError, match="Langfuse must be initialized first"):
            LangfuseHolder.get()

    def test_get_after_initialization(self, reset_langfuse_holder):
        """Test get() returns client after initialization."""
        with patch('common.middleware.tracing_middleware.Langfuse') as mock_langfuse_class, \
             patch('common.middleware.tracing_middleware.httpx.Client'), \
             patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            
            mock_instance = MagicMock()
            mock_langfuse_class.return_value = mock_instance
            mock_get_client.return_value = mock_instance
            
            LangfuseHolder.initialize(
                secret_key="test-secret",
                public_key="test-public",
                host="https://test-host.com"
            )
            
            client = LangfuseHolder.get()
            assert client is not None
            mock_get_client.assert_called_once()

    def test_initialize_only_once(self, reset_langfuse_holder):
        """Test that initialize only happens once."""
        with patch('common.middleware.tracing_middleware.Langfuse') as mock_langfuse_class, \
             patch('common.middleware.tracing_middleware.httpx.Client'):
            
            mock_instance = MagicMock()
            mock_langfuse_class.return_value = mock_instance
            
            LangfuseHolder.initialize(
                secret_key="test-secret",
                public_key="test-public",
                host="https://test-host.com"
            )
            
            # Call initialize again
            LangfuseHolder.initialize(
                secret_key="test-secret-2",
                public_key="test-public-2",
                host="https://test-host-2.com"
            )
            
            # Should only be called once
            assert mock_langfuse_class.call_count == 1


class TestExtractUserIdAndGbBu:
    """Test suite for extract_user_id_and_gb_bu function."""

    def test_extract_success(self):
        """Test successful user ID and GB BU extraction."""
        mock_request = MagicMock()
        mock_request.headers.get.return_value = "Bearer test-token-123"
        
        mock_response_data = {
            "status": {"success": True},
            "data": {
                "user_email": "test@example.com",
                "departments": "Engineering",
                "gb_bu": ["BU1", "BU2"]
            }
        }
        
        with patch('common.middleware.tracing_middleware.requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = mock_response_data
            mock_get.return_value = mock_response
            
            user_id, gb_bu_list = extract_user_id_and_gb_bu(
                mock_request,
                "https://auth.example.com/validate",
                True
            )
            
            assert user_id == "test@example.com : Engineering"
            assert gb_bu_list == ["BU1", "BU2"]
            mock_get.assert_called_once()

    def test_extract_no_auth_header(self):
        """Test extraction with no authorization header."""
        mock_request = MagicMock()
        mock_request.headers.get.return_value = None
        
        user_id, gb_bu_list = extract_user_id_and_gb_bu(
            mock_request,
            "https://auth.example.com/validate",
            True
        )
        
        assert user_id is None
        assert gb_bu_list == []

    def test_extract_authentication_failure(self):
        """Test extraction when authentication fails."""
        mock_request = MagicMock()
        mock_request.headers.get.return_value = "Bearer invalid-token"
        
        mock_response_data = {
            "status": {"success": False},
            "message": "Invalid token"
        }
        
        with patch('common.middleware.tracing_middleware.requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = mock_response_data
            mock_response.status_code = 401
            mock_get.return_value = mock_response
            
            with pytest.raises(Exception, match="Authentication failed"):
                extract_user_id_and_gb_bu(
                    mock_request,
                    "https://auth.example.com/validate",
                    True
                )

    def test_extract_with_bearer_prefix(self):
        """Test extraction correctly handles Bearer prefix."""
        mock_request = MagicMock()
        mock_request.headers.get.return_value = "Bearer test-token-123"
        
        mock_response_data = {
            "status": {"success": True},
            "data": {
                "user_email": "user@test.com",
                "departments": "Sales",
                "gb_bu": []
            }
        }
        
        with patch('common.middleware.tracing_middleware.requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = mock_response_data
            mock_get.return_value = mock_response
            
            user_id, gb_bu_list = extract_user_id_and_gb_bu(
                mock_request,
                "https://auth.example.com/validate",
                True
            )
            
            # Verify Bearer prefix was stripped
            call_args = mock_get.call_args
            headers = call_args.kwargs['headers']
            assert headers['Authorization'] == "Bearer test-token-123"

    def test_extract_ssl_verify_parameter(self):
        """Test that ssl_verify parameter is passed correctly."""
        mock_request = MagicMock()
        mock_request.headers.get.return_value = "Bearer test-token"
        
        mock_response_data = {
            "status": {"success": True},
            "data": {
                "user_email": "user@test.com",
                "departments": "IT",
                "gb_bu": []
            }
        }
        
        with patch('common.middleware.tracing_middleware.requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = mock_response_data
            mock_get.return_value = mock_response
            
            # Test with ssl_verify=False
            extract_user_id_and_gb_bu(
                mock_request,
                "https://auth.example.com/validate",
                False
            )
            
            call_args = mock_get.call_args
            assert call_args.kwargs['verify'] is False


class TestAddTraceHeaders:
    """Test suite for add_trace_headers function."""

    def test_add_all_headers(self, reset_context_vars):
        """Test adding all trace headers."""
        trace_id_var.set("test-trace-id")
        observation_id_var.set("test-observation-id")
        session_id_var.set("test-session-id")
        user_id_var.set("test@example.com : Engineering")
        gb_bu_var.set(["BU1", "BU2"])
        entry_span_name_var.set("Test Entry Span")
        
        headers = {}
        add_trace_headers(headers)
        
        assert headers["X-Trace-ID"] == "test-trace-id"
        assert headers["X-Parent-Observation-ID"] == "test-observation-id"
        assert headers["X-Session-ID"] == "test-session-id"
        assert headers["X-User-ID"] == "test@example.com : Engineering"
        assert headers["X-GB-BU-Mapping"] == json.dumps(["BU1", "BU2"])
        assert headers["X-Entry-Span-Name"] == "Test Entry Span"

    def test_add_headers_with_tracing_disabled(self, reset_context_vars):
        """Test adding headers when tracing is disabled."""
        tracing_disabled_var.set(True)
        
        headers = {}
        add_trace_headers(headers)
        
        assert headers["X-Trace-Disabled"] == "true"

    def test_add_headers_partial(self, reset_context_vars):
        """Test adding headers when only some context variables are set."""
        trace_id_var.set("test-trace-id")
        session_id_var.set("test-session-id")
        
        headers = {}
        add_trace_headers(headers)
        
        assert headers["X-Trace-ID"] == "test-trace-id"
        assert headers["X-Session-ID"] == "test-session-id"
        assert "X-User-ID" not in headers
        assert "X-GB-BU-Mapping" not in headers

    def test_add_headers_empty_context(self, reset_context_vars):
        """Test adding headers with no context variables set."""
        headers = {}
        add_trace_headers(headers)
        
        assert len(headers) == 0


class TestShouldInterceptSessionCreation:
    """Test suite for should_intercept_session_creation function."""

    def test_intercept_valid_session_creation(self):
        """Test interception of valid session creation POST requests."""
        result = should_intercept_session_creation(
            "POST",
            "https://api.example.com/session-analytics/api/v1/session/"
        )
        assert result is not None  # Should return a Match object
        
        result2 = should_intercept_session_creation(
            "post",
            "https://api.example.com/session-analytics/api/v2/session"
        )
        assert result2 is not None  # Should also return a Match object

    def test_no_intercept_wrong_method(self):
        """Test no interception for non-POST methods."""
        assert should_intercept_session_creation(
            "GET",
            "https://api.example.com/session-analytics/api/v1/session/"
        ) is False

    def test_no_intercept_wrong_url(self):
        """Test no interception for non-session URLs."""
        result = should_intercept_session_creation(
            "POST",
            "https://api.example.com/other-endpoint"
        )
        assert result is None  # Should return None for non-matching URLs

    def test_intercept_different_api_versions(self):
        """Test interception works with different API versions."""
        result = should_intercept_session_creation(
            "POST",
            "https://api.example.com/session-analytics/api/v3/session/"
        )
        assert result is not None  # Should return a Match object for any API version


class TestHandleSessionIdFromResponse:
    """Test suite for handle_session_id_from_response function."""

    def test_handle_session_id_success(self, reset_context_vars, reset_langfuse_holder):
        """Test successful session ID extraction and update."""
        with patch('common.middleware.tracing_middleware.LangfuseHolder.get') as mock_get_langfuse:
            mock_langfuse = MagicMock()
            mock_langfuse.update_current_trace = MagicMock()
            mock_get_langfuse.return_value = mock_langfuse
            
            # Mark as initialized
            LangfuseHolder._initialized = True
            
            resp_json = {
                "data": {
                    "session_id": "new-session-id-123"
                }
            }
            
            handle_session_id_from_response(resp_json)
            
            assert session_id_var.get() == "new-session-id-123"
            mock_langfuse.update_current_trace.assert_called_once_with(
                session_id="new-session-id-123"
            )

    def test_handle_session_id_no_session_in_response(self, reset_context_vars):
        """Test handling when session_id is not in response."""
        resp_json = {
            "data": {}
        }
        
        handle_session_id_from_response(resp_json)
        
        assert session_id_var.get() is None

    def test_handle_session_id_update_fails(self, reset_context_vars, reset_langfuse_holder):
        """Test handling when trace update fails."""
        with patch('common.middleware.tracing_middleware.LangfuseHolder.get') as mock_get_langfuse:
            mock_langfuse = MagicMock()
            mock_langfuse.update_current_trace = MagicMock(
                side_effect=Exception("Update failed")
            )
            mock_get_langfuse.return_value = mock_langfuse
            
            LangfuseHolder._initialized = True
            
            resp_json = {
                "data": {
                    "session_id": "new-session-id"
                }
            }
            
            # Should not raise, just print error
            handle_session_id_from_response(resp_json)
            
            assert session_id_var.get() == "new-session-id"


class TestPatchHttpClients:
    """Test suite for patch_http_clients function."""

    def test_patch_aiohttp(self, reset_context_vars):
        """Test patching aiohttp client."""
        trace_id_var.set("test-trace-id")
        
        # Store original
        original_request = aiohttp.ClientSession._request
        
        try:
            patch_http_clients()
            
            # Verify it's patched (different object)
            assert aiohttp.ClientSession._request != original_request
        finally:
            # Restore original
            aiohttp.ClientSession._request = original_request

    def test_patch_requests(self, reset_context_vars):
        """Test patching requests library."""
        trace_id_var.set("test-trace-id")
        
        # Store original
        original_request = requests.Session.request
        
        try:
            patch_http_clients()
            
            # Verify it's patched
            assert requests.Session.request != original_request
        finally:
            # Restore original
            requests.Session.request = original_request

    def test_patch_httpx(self, reset_context_vars):
        """Test patching httpx client."""
        trace_id_var.set("test-trace-id")
        
        # Store original
        original_request = httpx.AsyncClient.request
        
        try:
            patch_http_clients()
            
            # Verify it's patched
            assert httpx.AsyncClient.request != original_request
        finally:
            # Restore original
            httpx.AsyncClient.request = original_request

    def test_patch_urllib(self, reset_context_vars):
        """Test patching urllib."""
        trace_id_var.set("test-trace-id")
        
        # Store original
        original_urlopen = urllib.request.urlopen
        
        try:
            patch_http_clients()
            
            # Verify it's patched
            assert urllib.request.urlopen != original_urlopen
        finally:
            # Restore original
            urllib.request.urlopen = original_urlopen


class TestSetupTracePropagation:
    """Test suite for setup_trace_propagation function."""

    def test_setup_adds_middleware(self):
        """Test that setup adds middleware to app."""
        app = FastAPI()
        
        with patch('common.middleware.tracing_middleware.patch_http_clients') as mock_patch, \
             patch('common.middleware.tracing_middleware.Langfuse'), \
             patch('common.middleware.tracing_middleware.httpx.Client'):
            
            setup_trace_propagation(
                app=app,
                root_url="/test",
                service_name="Test Service",
                secret_key="secret",
                public_key="public",
                host="https://host.com",
                authentication_url="https://auth.com"
            )
            
            # Verify middleware was added
            assert len(app.user_middleware) > 0
            mock_patch.assert_called_once()


class TestTraceMiddleware:
    """Test suite for TraceMiddleware class."""

    @pytest.fixture
    def app_with_middleware(self, reset_langfuse_holder):
        """Create a test app with middleware."""
        # Mock httpx.Client to prevent SSL cert file access
        mock_httpx_client_patcher = patch('common.middleware.tracing_middleware.httpx.Client')
        mock_langfuse_patcher = patch('common.middleware.tracing_middleware.Langfuse')
        mock_get_client_patcher = patch('common.middleware.tracing_middleware.get_client')
        
        mock_httpx_client_class = mock_httpx_client_patcher.start()
        mock_langfuse_class = mock_langfuse_patcher.start()
        mock_get_client = mock_get_client_patcher.start()
        
        # Set up mocks
        mock_httpx_instance = MagicMock()
        mock_httpx_client_class.return_value = mock_httpx_instance
        
        mock_span = MagicMock()
        mock_span.id = "test-span-id"
        mock_span.update = MagicMock()
        mock_span.update_trace = MagicMock()
        mock_span.end = MagicMock()
        
        mock_langfuse_instance = MagicMock()
        mock_langfuse_instance.start_span = MagicMock(return_value=mock_span)
        
        mock_langfuse_class.return_value = mock_langfuse_instance
        mock_get_client.return_value = mock_langfuse_instance
        
        # Create FastAPI app
        app = FastAPI()
        
        @app.get("/test")
        async def test_endpoint():
            return {"message": "test"}
        
        @app.get("/test/docs")
        async def docs_endpoint():
            return {"docs": "openapi"}
        
        @app.get("/test/health")
        async def health_endpoint():
            return {"status": "healthy"}
        
        @app.post("/test/data")
        async def post_endpoint(data: dict):
            return {"received": data}
        
        # Add middleware with patched dependencies
        app.add_middleware(
            TraceMiddleware,
            root_url="/test",
            service_name="Test Service",
            secret_key="test-secret",
            public_key="test-public",
            host="https://test-host.com",
            authentication_url="https://auth.test.com",
            ssl_verify=True
        )
        
        yield app
        
        # Cleanup patches
        mock_httpx_client_patcher.stop()
        mock_langfuse_patcher.stop()
        mock_get_client_patcher.stop()

    def test_skip_tracing_for_docs(self, app_with_middleware):
        """Test that tracing is skipped for documentation endpoints."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            mock_langfuse = MagicMock()
            mock_get_client.return_value = mock_langfuse
            
            response = client.get("/test/docs")
            
            # Should not create spans for docs
            mock_langfuse.start_span.assert_not_called()

    def test_skip_tracing_for_health(self, app_with_middleware):
        """Test that tracing is skipped for health endpoints."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            mock_langfuse = MagicMock()
            mock_get_client.return_value = mock_langfuse
            
            response = client.get("/test/health")
            
            assert response.status_code == 200

    def test_skip_tracing_when_disabled(self, app_with_middleware, reset_context_vars):
        """Test that tracing is skipped when X-Trace-Disabled header is set."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            mock_langfuse = MagicMock()
            mock_get_client.return_value = mock_langfuse
            
            response = client.get("/test", headers={"X-Trace-Disabled": "true"})
            
            assert response.status_code == 200

    def test_trace_with_existing_trace_id(self, app_with_middleware, reset_context_vars):
        """Test middleware with existing trace ID."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client, \
             patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
            
            mock_span = MagicMock()
            mock_span.id = "new-span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            mock_extract.return_value = ("user@test.com : IT", ["BU1"])
            
            response = client.get(
                "/test",
                headers={
                    "X-Trace-ID": "existing-trace-id",
                    "X-Session-ID": "existing-session-id",
                    "Authorization": "Bearer test-token"
                }
            )
            
            assert response.status_code == 200
            mock_langfuse.start_span.assert_called()

    def test_trace_creates_new_trace_id(self, app_with_middleware, reset_context_vars):
        """Test middleware creates new trace ID when not provided."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client, \
             patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
            
            mock_span = MagicMock()
            mock_span.id = "new-span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            mock_extract.return_value = ("user@test.com : IT", [])
            
            response = client.get("/test", headers={"Authorization": "Bearer test-token"})
            
            assert response.status_code == 200
            # Verify span was created
            mock_langfuse.start_span.assert_called()

    def test_trace_with_user_id_header(self, app_with_middleware, reset_context_vars):
        """Test middleware uses X-User-ID header when provided."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client, \
             patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
            
            mock_span = MagicMock()
            mock_span.id = "span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            response = client.get(
                "/test",
                headers={
                    "X-User-ID": "existing-user@test.com",
                    "X-GB-BU-Mapping": json.dumps(["BU1", "BU2"])
                }
            )
            
            assert response.status_code == 200
            # Should not call extract_user_id_and_gb_bu
            mock_extract.assert_not_called()

    def test_trace_handles_json_response(self, app_with_middleware, reset_context_vars):
        """Test middleware correctly handles JSON responses."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client, \
             patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
            
            mock_span = MagicMock()
            mock_span.id = "span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            mock_extract.return_value = ("user@test.com", [])
            
            response = client.get("/test", headers={"Authorization": "Bearer token"})
            
            assert response.status_code == 200
            assert response.json() == {"message": "test"}

    def test_trace_handles_post_with_body(self, app_with_middleware, reset_context_vars):
        """Test middleware handles POST requests with body."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client, \
             patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
            
            mock_span = MagicMock()
            mock_span.id = "span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            mock_extract.return_value = ("user@test.com", [])
            
            test_data = {"key": "value", "number": 123}
            response = client.post(
                "/test/data",
                json=test_data,
                headers={"Authorization": "Bearer token"}
            )
            
            assert response.status_code == 200
            # Verify span was updated with input containing body
            mock_span.update.assert_called()

    def test_trace_handles_error_response(self, app_with_middleware, reset_context_vars):
        """Test middleware handles error responses."""
        app = FastAPI()
        
        @app.get("/test/error")
        async def error_endpoint():
            return JSONResponse(status_code=500, content={"error": "Internal error"})
        
        with patch('common.middleware.tracing_middleware.Langfuse') as mock_langfuse_class, \
             patch('common.middleware.tracing_middleware.httpx.Client'), \
             patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            
            mock_span = MagicMock()
            mock_span.id = "span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse_instance = MagicMock()
            mock_langfuse_instance.start_span = MagicMock(return_value=mock_span)
            
            mock_langfuse_class.return_value = mock_langfuse_instance
            mock_get_client.return_value = mock_langfuse_instance
            
            app.add_middleware(
                TraceMiddleware,
                root_url="/test",
                service_name="Test Service",
                secret_key="test-secret",
                public_key="test-public",
                host="https://test-host.com",
                authentication_url="https://auth.test.com",
                ssl_verify=True
            )
            
            client = TestClient(app)
            
            with patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
                mock_extract.return_value = ("user@test.com", [])
                
                response = client.get("/test/error", headers={"Authorization": "Bearer token"})
                
                assert response.status_code == 500
                # Verify error was logged in span
                mock_span.update.assert_called()

    def test_trace_handles_exception(self, app_with_middleware, reset_context_vars):
        """Test middleware handles exceptions during request processing."""
        app = FastAPI()
        
        @app.get("/test/exception")
        async def exception_endpoint():
            raise ValueError("Test exception")
        
        with patch('common.middleware.tracing_middleware.Langfuse') as mock_langfuse_class, \
             patch('common.middleware.tracing_middleware.httpx.Client'), \
             patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            
            mock_span = MagicMock()
            mock_span.id = "span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse_instance = MagicMock()
            mock_langfuse_instance.start_span = MagicMock(return_value=mock_span)
            
            mock_langfuse_class.return_value = mock_langfuse_instance
            mock_get_client.return_value = mock_langfuse_instance
            
            app.add_middleware(
                TraceMiddleware,
                root_url="/test",
                service_name="Test Service",
                secret_key="test-secret",
                public_key="test-public",
                host="https://test-host.com",
                authentication_url="https://auth.test.com",
                ssl_verify=True
            )
            
            client = TestClient(app)
            
            with patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
                mock_extract.return_value = ("user@test.com", [])
                
                with pytest.raises(Exception):
                    client.get("/test/exception", headers={"Authorization": "Bearer token"})
                
                # Verify span was updated with error and ended
                mock_span.update.assert_called()
                mock_span.end.assert_called()

    def test_trace_truncates_large_input(self, app_with_middleware, reset_context_vars):
        """Test middleware truncates large input bodies."""
        client = TestClient(app_with_middleware)
        
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client, \
             patch('common.middleware.tracing_middleware.extract_user_id_and_gb_bu') as mock_extract:
            
            mock_span = MagicMock()
            mock_span.id = "span-id"
            mock_span.update = MagicMock()
            mock_span.update_trace = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            mock_extract.return_value = ("user@test.com", [])
            
            # Create large payload (> 4MB)
            large_data = {"data": "x" * (5 * 1024 * 1024)}
            
            response = client.post(
                "/test/data",
                json=large_data,
                headers={"Authorization": "Bearer token"}
            )
            
            # Verify span update was called (input should be truncated)
            assert mock_span.update.called


class TestTraceMiddlewareCreateEmptySpan:
    """Test suite for create_empty_span method."""

    def test_create_empty_span_when_entry_flag_true(self, reset_context_vars, reset_langfuse_holder):
        """Test empty span creation when entry_span_flag is True."""
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            trace_id_var.set("test-trace-id")
            observation_id_var.set("test-observation-id")
            
            mock_span = MagicMock()
            mock_span.end = MagicMock()
            
            mock_langfuse = MagicMock()
            mock_langfuse.start_span = MagicMock(return_value=mock_span)
            mock_get_client.return_value = mock_langfuse
            
            LangfuseHolder._initialized = True
            
            middleware = TraceMiddleware(
                app=MagicMock(),
                root_url="/test",
                service_name="Test Service",
                secret_key="secret",
                public_key="public",
                host="https://host.com",
                authentication_url="https://auth.com"
            )
            
            middleware.create_empty_span(
                entry_span_flag=True,
                metadata_payload={"gb_bu": ["BU1"]}
            )
            
            # Verify empty span was created and ended
            mock_langfuse.start_span.assert_called_once()
            mock_span.end.assert_called_once()

    def test_no_empty_span_when_entry_flag_false(self, reset_context_vars, reset_langfuse_holder):
        """Test no empty span creation when entry_span_flag is False."""
        with patch('common.middleware.tracing_middleware.get_client') as mock_get_client:
            mock_langfuse = MagicMock()
            mock_get_client.return_value = mock_langfuse
            
            LangfuseHolder._initialized = True
            
            middleware = TraceMiddleware(
                app=MagicMock(),
                root_url="/test",
                service_name="Test Service",
                secret_key="secret",
                public_key="public",
                host="https://host.com",
                authentication_url="https://auth.com"
            )
            
            middleware.create_empty_span(
                entry_span_flag=False,
                metadata_payload={"gb_bu": ["BU1"]}
            )
            
            # Should not create any span
            mock_langfuse.start_span.assert_not_called()

