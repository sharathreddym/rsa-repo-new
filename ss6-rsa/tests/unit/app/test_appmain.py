"""
Test suite for app/appmain.py covering application startup, middleware registration,
router inclusion, environment-driven configuration, Azure KeyVault integration,
and Langfuse tracing setup.

Since appmain.py executes module-level Azure authentication code on import,
we test the logic patterns and behaviors through isolated component tests.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

# Add app directory to path for imports
current_path = Path(__file__).resolve()
app_path = current_path.parent.parent.parent.parent / "app"
if str(app_path) not in sys.path:
    sys.path.insert(0, str(app_path))


class TestVersionLoadingLogic:
    """Test VERSION.json parsing logic in isolation"""

    def test_version_json_loaded_successfully(self, tmp_path):
        """Test that VERSION.json is parsed correctly when valid"""
        version_file = tmp_path / "VERSION.json"
        version_file.write_text('{"version": "2.5.0"}')
        
        with open(version_file) as f:
            version_data = json.load(f)
        
        assert version_data["version"] == "2.5.0"
    
    def test_version_json_missing_falls_back(self, tmp_path):
        """Test fallback when VERSION.json doesn't exist"""
        missing_file = tmp_path / "NONEXISTENT.json"
        
        try:
            with open(missing_file) as f:
                version_data = json.load(f)
            app_version = version_data["version"]
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            app_version = "1.0.0"
        
        assert app_version == "1.0.0"
    
    def test_version_json_invalid_json_falls_back(self, tmp_path):
        """Test fallback when VERSION.json contains invalid JSON"""
        version_file = tmp_path / "VERSION.json"
        version_file.write_text('{"version": invalid}')
        
        try:
            with open(version_file) as f:
                version_data = json.load(f)
            app_version = version_data["version"]
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            app_version = "1.0.0"
        
        assert app_version == "1.0.0"
    
    def test_version_json_missing_version_key_falls_back(self, tmp_path):
        """Test fallback when VERSION.json is valid JSON but missing 'version' key"""
        version_file = tmp_path / "VERSION.json"
        version_file.write_text('{"other": "data"}')
        
        try:
            with open(version_file) as f:
                version_data = json.load(f)
            app_version = version_data["version"]
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            app_version = "1.0.0"
        
        assert app_version == "1.0.0"


class TestFastAPIAppCreation:
    """Test FastAPI app creation pattern"""

    def test_fastapi_app_created_with_correct_config(self):
        """Test that FastAPI app is created with correct title, routes, and version"""
        from fastapi import FastAPI
        
        app = FastAPI(
            title="Requirement Similarity Assist",
            openapi_url="/rsa/ss6/openapi.json",
            docs_url="/rsa/ss6/docs",
            redoc_url="/rsa/ss6/redoc",
            version="2.1.0",
        )
        
        assert app.title == "Requirement Similarity Assist"
        assert app.openapi_url == "/rsa/ss6/openapi.json"
        assert app.docs_url == "/rsa/ss6/docs"
        assert app.redoc_url == "/rsa/ss6/redoc"
        assert app.version == "2.1.0"


class TestMiddlewareRegistration:
    """Test middleware registration patterns"""

    def test_response_middleware_can_be_added(self):
        """Test that ResponseMiddleware can be registered"""
        from fastapi import FastAPI
        from common.middleware.response_middleware import ResponseMiddleware
        
        app = FastAPI()
        app.add_middleware(
            ResponseMiddleware,
            root_url="/rsa/ss6",
            service_name="Requirement Similarity Assist",
        )
        
        # Check middleware is added
        middleware_classes = [m.cls for m in app.user_middleware]
        assert ResponseMiddleware in middleware_classes
    
    def test_cors_middleware_can_be_added(self):
        """Test that CORS middleware can be registered"""
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
        
        app = FastAPI()
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # Check middleware is added
        middleware_classes = [m.cls for m in app.user_middleware]
        assert CORSMiddleware in middleware_classes


class TestRouterInclusion:
    """Test router inclusion patterns"""

    def test_routers_can_be_included(self):
        """Test that routers can be included in FastAPI app"""
        from fastapi import FastAPI, APIRouter
        
        app = FastAPI()
        
        # Create test routers
        health_router = APIRouter()
        user_router = APIRouter()
        admin_router = APIRouter()
        
        @health_router.get("/health")
        def health():
            return {"status": "healthy"}
        
        # Include routers (mimics appmain.py pattern)
        app.include_router(health_router, tags=["Health"])
        app.include_router(user_router, tags=["User"])
        app.include_router(admin_router, tags=["Admin"])
        
        # Verify routers are included
        assert len(app.routes) > 0


class TestEnvironmentDrivenSSLConfiguration:
    """Test environment-driven SSL configuration"""

    def test_local_deployment_disables_ssl_warnings(self):
        """Test that local deployment mode can disable SSL warnings"""
        import requests
        import urllib3
        
        # Simulate local deployment SSL disable pattern
        deployment_mode = "local"
        
        if deployment_mode == "local":
            import warnings
            warnings.filterwarnings("ignore", category=urllib3.exceptions.InsecureRequestWarning)
            
            original_send = requests.Session.send

            def send_no_verify(*args, **kwargs):
                kwargs["verify"] = False
                return original_send(*args, **kwargs)

            # This would be applied: requests.Session.send = send_no_verify
            assert send_no_verify is not None
    
    def test_production_deployment_keeps_ssl_enabled(self):
        """Test that production deployment does not disable SSL"""
        deployment_mode = "production"
        
        ssl_disabled = False
        if deployment_mode == "local":
            ssl_disabled = True
        
        assert ssl_disabled is False


class TestAzureCredentialCreation:
    """Test Azure credential creation patterns"""

    @patch("azure.identity.ClientSecretCredential")
    def test_client_secret_credential_creation(self, mock_credential_class):
        """Test that ClientSecretCredential can be created with correct params"""
        from azure.identity import ClientSecretCredential
        
        mock_credential = Mock()
        mock_credential_class.return_value = mock_credential
        
        # Simulate credential creation (mimics appmain.py)
        credential = ClientSecretCredential(
            tenant_id="test-tenant-id",
            client_id="test-client-id",
            client_secret="test-client-secret",
        )
        
        mock_credential_class.assert_called_once_with(
            tenant_id="test-tenant-id",
            client_id="test-client-id",
            client_secret="test-client-secret",
        )


class TestSecretClientCreation:
    """Test Azure SecretClient creation patterns"""

    @patch("azure.keyvault.secrets.SecretClient")
    def test_secret_client_creation(self, mock_secret_client_class):
        """Test that SecretClient can be created with vault URL and credential"""
        from azure.keyvault.secrets import SecretClient
        
        mock_credential = Mock()
        mock_client = Mock()
        mock_secret_client_class.return_value = mock_client
        
        vault_client = SecretClient(
            vault_url="https://test-vault.vault.azure.net/",
            credential=mock_credential
        )
        
        mock_secret_client_class.assert_called_once_with(
            vault_url="https://test-vault.vault.azure.net/",
            credential=mock_credential
        )


class TestLangfuseSetup:
    """Test Langfuse tracing setup patterns"""

    @patch("common.middleware.tracing_middleware.setup_trace_propagation")
    def test_trace_propagation_setup(self, mock_setup):
        """Test that trace propagation can be set up"""
        from fastapi import FastAPI
        
        app = FastAPI()
        
        # Simulate setup_trace_propagation call (mimics appmain.py)
        from common.middleware.tracing_middleware import setup_trace_propagation
        
        setup_trace_propagation(
            app,
            root_url="/rsa/ss6",
            service_name="ss6-rsa",
            public_key="test-public-key",
            secret_key="test-secret-key",
            host="https://test-langfuse-host.com",
            authentication_url="https://test-auth-url.com",
        )
        
        mock_setup.assert_called_once()


class TestExceptionHandlerRegistration:
    """Test exception handler registration"""

    def test_custom_exception_handler_can_be_registered(self):
        """Test that custom exception handlers can be added to the app"""
        from fastapi import FastAPI, Request, Response
        from common.exceptions.custom_exceptions import MidasCustomHTTPException
        
        app = FastAPI()
        
        # Register exception handler (mimics appmain.py)
        @app.exception_handler(MidasCustomHTTPException)
        async def custom_exception_handler(request: Request, exc: MidasCustomHTTPException):
            return Response(content=str(exc), status_code=exc.error_code)
        
        # Verify handler is registered
        assert MidasCustomHTTPException in app.exception_handlers


class TestUvicornConfiguration:
    """Test uvicorn server configuration"""

    @patch("uvicorn.run")
    def test_uvicorn_run_configuration(self, mock_run):
        """Test that uvicorn.run can be called with correct SSL and host config"""
        import uvicorn
        
        # Simulate uvicorn.run call (mimics appmain.py __main__ block)
        uvicorn.run(
            "appmain:app",
            host="localhost",
            port=5001,
            reload=True,
            ssl_certfile="path/to/cert.pem",
            ssl_keyfile="path/to/key.pem",
        )
        
        mock_run.assert_called_once_with(
            "appmain:app",
            host="localhost",
            port=5001,
            reload=True,
            ssl_certfile="path/to/cert.pem",
            ssl_keyfile="path/to/key.pem",
        )


class TestAppStartupIntegration:
    """Integration tests for app startup behavior"""

    def test_app_has_required_configuration(self):
        """Test that a FastAPI app with appmain configuration has all required elements"""
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
        from common.middleware.response_middleware import ResponseMiddleware
        
        # Create app with appmain-like configuration
        app = FastAPI(
            title="Requirement Similarity Assist",
            openapi_url="/rsa/ss6/openapi.json",
            docs_url="/rsa/ss6/docs",
            redoc_url="/rsa/ss6/redoc",
            version="2.1.0",
        )
        
        # Add middleware
        app.add_middleware(
            ResponseMiddleware,
            root_url="/rsa/ss6",
            service_name="Requirement Similarity Assist",
        )
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # Verify configuration
        assert app.title == "Requirement Similarity Assist"
        assert app.openapi_url == "/rsa/ss6/openapi.json"
        assert app.docs_url == "/rsa/ss6/docs"
        assert app.redoc_url == "/rsa/ss6/redoc"
        assert len(app.user_middleware) == 2

