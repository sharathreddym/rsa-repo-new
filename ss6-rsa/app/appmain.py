"""
This module initializes and runs the FastAPI application for the Requirement Similarity Assist (RSA) backend.

Modules:
    sys: Provides access to some variables used or maintained by the interpreter.
    os: Interacts with the operating system for file paths.
    json: Loads versioning info from a JSON file.
    uvicorn: ASGI server for serving FastAPI applications.
    fastapi: FastAPI framework for building APIs.
    fastapi.middleware.cors: Middleware for handling Cross-Origin Resource Sharing (CORS).
    loguru: Logging library.
    api.v1.user_flow: Module containing user flow related routes.
    api.v1.gb_admin: Module containing admin related routes.
    api.v1.health: Module containing health check routes.
    api.v1.authentication: Module containing authentication related routes.
    core.config.environment: Module for environment configuration.

Usage:
    Run this module directly to start the FastAPI application.
"""

import os
import sys
import json
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from api.v1.user_flow import user_flow_router
from api.v1.gb_admin import gb_admin_router
from api.v1.health import health_router
from api.v1.notification import notification_router
from api.v2.gb_admin import gb_admin_router as gb_admin_v2_router
from core.config.environment import env
from common.middleware.response_middleware import ResponseMiddleware
from common.middleware.tracing_middleware import setup_trace_propagation
from common.exceptions.custom_exceptions import MidasCustomHTTPException
from common.exceptions.handlers import custom_http_exception_handler

import urllib3
from urllib3.exceptions import InsecureRequestWarning
import requests

# Logging setup
logger.remove()
logger.add(sys.stdout)
logger.add("/ss6-rsa/rsa.log")

# Load version from VERSION.json
version_file_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "VERSION.json"
)
try:
    with open(version_file_path, "r", encoding="utf-8") as version_file:
        version_data = json.load(version_file)
        app_version = version_data.get("version", "1.1.0")
except Exception as e:
    logger.warning(
        f"VERSION.json not found or invalid. Falling back to default version. Error: {e}"
    )
    app_version = "1.1.0"


if env.deployment_mode == "local":
    urllib3.disable_warnings(InsecureRequestWarning)

    original_send = requests.Session.send

    def send_no_verify(*args, **kwargs):
        kwargs["verify"] = False
        return original_send(*args, **kwargs)

    requests.Session.send = send_no_verify


# FastAPI app setup
app = FastAPI(
    title="Requirement Similarity Assist",
    openapi_url="/rsa/ss6/openapi.json",
    docs_url="/rsa/ss6/docs",
    redoc_url="/rsa/ss6/redoc",
    version=app_version,
)
app.add_middleware(
    ResponseMiddleware,
    root_url="/rsa/ss6",
    service_name="Requirement Similarity Assist",
)

from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

credential = ClientSecretCredential(
    tenant_id=env.USERLIST_TENANT_ID,
    client_id=env.ADF_CLIENT_ID,
    client_secret=env.ADF_CLIENT_SECRET,
)
vault_client = SecretClient(vault_url=env.KEY_VAULT_URL, credential=credential)

langfuse_public_key = vault_client.get_secret(env.LANGFUSE_PUBLIC_KEY).value
langfuse_secret_key = vault_client.get_secret(env.LANGFUSE_SECRET_KEY).value

setup_trace_propagation(
    app,
    root_url="/rsa/ss6",
    service_name="ss6-rsa",
    public_key=langfuse_public_key,
    secret_key=langfuse_secret_key,
    host=env.LANGFUSE_HOST,
    authentication_url=env.AUTHENTICATION_DECODE,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add routers
routers = [
    health_router.router,
    user_flow_router.router,
    gb_admin_router.router,
    notification_router.router,
    gb_admin_v2_router.router,
]

for router in routers:
    app.include_router(router)

# Add custom exception handler
app.add_exception_handler(MidasCustomHTTPException, custom_http_exception_handler)

# Run the application locally
if __name__ == "__main__":
    uvicorn.run(
        "appmain:app",
        host="127.0.0.1",
        port=env.APPLICATION_PORT,
        reload=env.APPLICATION_RELOAD,
        workers=env.APPLICATION_WORKERS,
    )

