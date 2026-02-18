import aiohttp
import functools
import requests
import json
import uuid
import re
import os
import httpx
import urllib.request
from typing import Optional, Dict, List, Any
from fastapi import Request, FastAPI
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse
from starlette.responses import JSONResponse, Response
from langfuse import get_client, Langfuse
from contextvars import ContextVar
from starlette.datastructures import UploadFile


# -------------------- CONTEXT VARIABLES -------------------- #

trace_id_var = ContextVar("trace_id", default=None)
observation_id_var = ContextVar("observation_id", default=None)
session_id_var = ContextVar("session_id", default=None)
user_id_var = ContextVar("user_id", default=None)
gb_bu_var = ContextVar("gb_bu", default=None)  # Added context var for gb_bu mapping
tracing_disabled_var = ContextVar("tracing_disabled", default=None)  
entry_span_name_var = ContextVar("entry_span_name", default=None)  


# -------------------- CONSTANTS -------------------- #
MAX_SIZE_ALLOWED_MB = 4  # Maximum size allowed for input/output in MB


# -------------------- LANGFUSE HOLDER -------------------- #
class LangfuseHolder:
    """Singleton holder for the Langfuse instance."""
    _instance: Optional[Langfuse] = None
    _initialized: bool = False

    @classmethod
    def initialize(
        cls,
        secret_key: Optional[str] = None,
        public_key: Optional[str] = None,
        host: Optional[str] = None
    ) -> None:
        """
        Initialize the global Langfuse client with the provided credentials.
        This should be called once during application startup.
        """
        if not cls._initialized:
            if not all([secret_key, public_key, host]):
                raise ValueError(
                    "Langfuse must be initialized with secret_key, public_key, and host on first call."
                )
            # Set environment variables or initialize client
            os.environ["LANGFUSE_SECRET_KEY"] = secret_key
            os.environ["LANGFUSE_PUBLIC_KEY"] = public_key
            os.environ["LANGFUSE_HOST"] = host
            os.environ["OTEL_EXPORTER_OTLP_TRACES_INSECURE"] = "True"
            os.environ["OTEL_EXPORTER_OTLP_CERTIFICATE"] = "./core/config/certs/ssl_cert.pem"
            
            # Create instance for configuration
            cls._instance = Langfuse(
                secret_key=secret_key,
                public_key=public_key,
                host=host,
                httpx_client=httpx.Client(verify=os.environ["OTEL_EXPORTER_OTLP_CERTIFICATE"])
            )
            cls._initialized = True

    @classmethod
    def get(cls) -> Langfuse:
        """
        Get the global Langfuse client instance.
        In v3, this uses get_client() which relies on environment variables.
        """
        if not cls._initialized:
            raise ValueError(
                "Langfuse must be initialized first by calling LangfuseHolder.initialize()"
            )
        # Use get_client() for v3 compatibility
        return get_client()


# -------------------- MIDDLEWARE -------------------- #

class TraceMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware for distributed tracing with Langfuse integration.
    
    This middleware automatically:
    - Propagates trace headers across requests
    - Creates Langfuse traces and spans
    - Extracts user authentication information
    - Handles streaming responses
    - Captures request/response data
    """

    def __init__(
        self,
        app,
        root_url: str,
        service_name: str,
        secret_key: str,
        public_key: str,
        host: str,
        authentication_url: str,
        ssl_verify: bool = True,
    ):
        """
        Initialize the tracing middleware.
        
        Args:
            app: FastAPI application instance
            root_url: Root URL path for the service
            service_name: Name of the service for tracing
            secret_key: Langfuse secret key
            public_key: Langfuse public key
            host: Langfuse host URL
            authentication_url: Authentication service URL
            ssl_verify: Whether to verify SSL certificates for authentication requests (default: True)
        """
        super().__init__(app)
        self.root_url = root_url
        self.service_name = service_name
        self.authentication_url = authentication_url
        self.ssl_verify = ssl_verify
        
        # Initialize the global Langfuse client
        LangfuseHolder.initialize(
            secret_key=secret_key,
            public_key=public_key,
            host=host
        )
        self.langfuse = LangfuseHolder.get()

    async def dispatch(self, request: Request, call_next):
        """Process the request and add tracing."""
        # Skip tracing for docs, health, and OAuth2 endpoints
        if (
            request.url.path == self.root_url + "/openapi.json"
            or request.url.path == self.root_url + "/docs"
            or request.url.path == self.root_url + "/redoc"
            or request.url.path.endswith("/health")
            or request.url.path.endswith("/auth/me")
            or request.url.path.endswith("/auth/authorize-url")
            or request.url.path.endswith("/auth/exchange-code")
            or request.url.path.endswith("/docs/oauth2-redirect")
            or not request.url.path.startswith(self.root_url)
        ):
            return await call_next(request)

        # Check if tracing is disabled
        tracing_disabled = (
            request.headers.get("X-Trace-Disabled", "false").lower() == "true"
        )
        if tracing_disabled:
            tracing_disabled_var.set(True)
            return await call_next(request)

        # Extract trace headers
        session_id = request.headers.get("X-Session-ID") or ""
        # In v3, trace ID must be 32-character lowercase hexadecimal (16 bytes)
        trace_id = request.headers.get("X-Trace-ID")
        parent_observation_id = request.headers.get("X-Parent-Observation-ID") or uuid.uuid4().hex[:16]

        entry_span_flag = False
        entry_span_name = None
        if not trace_id:
            entry_span_flag = True
            trace_id = uuid.uuid4().hex  # 32-char hex string
            entry_span_name = f"{self.service_name} - Received Request"

        if not entry_span_name:
            entry_span_name = request.headers.get("X-Entry-Span-Name") or ""

        # Extract user information
        if not request.headers.get("X-User-ID") and self.root_url != "/security":
            user_id, gb_bu_list = extract_user_id_and_gb_bu(request, self.authentication_url, self.ssl_verify)
        else:
            user_id = request.headers.get("X-User-ID")
            gb_bu_list = json.loads(request.headers.get("X-GB-BU-Mapping", "[]"))

        # Create trace and span using v3 patterns
        # In v3, we create a root span manually and manage its lifecycle
        current_span = self.langfuse.start_span(
            name=f"{self.service_name} - Received Request",
            trace_context={"trace_id": trace_id, "parent_span_id": parent_observation_id}  
        )
        
        # Update trace with user and session information
        current_span.update_trace(
            name=f"{self.service_name} - Received Request",
            session_id=session_id,
            user_id=user_id,
            metadata={"gb_bu": gb_bu_list},
        )
        
        print(f"Middleware Trace_id: {trace_id}")
        print(f"Middleware Parent Observation ID: {parent_observation_id}")
        print(f"Middleware Current Observation ID: {current_span.id}")
        print(f"Middleware Session ID: {session_id}")
        print(f"Middleware User ID: {user_id}")
        print(f"Middleware GB BU List: {gb_bu_list}")
        
        # Set context variables
        session_id_var.set(session_id)
        trace_id_var.set(trace_id)
        observation_id_var.set(current_span.id)
        user_id_var.set(user_id)
        gb_bu_var.set(gb_bu_list)
        entry_span_name_var.set(entry_span_name)

        # Read and store request body safely
        body_bytes = await request.body()
        body_text = body_bytes.decode("utf-8", errors="ignore")
        
        # Detect if it's a multipart/form-data POST request
        if "multipart/form-data" in request.headers.get("content-type", ""):
            form = await request.form()
            parsed_body = {}

            for key, value in form.items():
                if isinstance(value, UploadFile):
                    parsed_body[key] = f"<Uploaded file: {value.filename}>"
                else:
                    parsed_body[key] = value
        else:
            # Fallback to JSON or plain text
            try:
                json_body = json.loads(body_text) if body_text else {}
                parsed_body = json_body
            except json.JSONDecodeError:
                parsed_body = {"raw_body": body_text}

        # Check parsed_body size and truncate if necessary
        try:
            body_size_mb = len(json.dumps(parsed_body).encode('utf-8')) / (1024 * 1024)
            if body_size_mb > MAX_SIZE_ALLOWED_MB:
                parsed_body = {"input_truncated": f"<Output truncated due to size exceeding {MAX_SIZE_ALLOWED_MB} MB>"}
        except (TypeError, OverflowError):
            # Fallback if JSON serialization fails or size calculation issues
            parsed_body = {"input_truncated": "<Output truncated due to size calculation error>"}

        # Create a new Request with the stored body for downstream processing
        request = Request(
            request.scope, receive=lambda: {"type": "http.request", "body": body_bytes}
        )

        metadata = {
            "URL": str(request.url),
            "Method": request.method,
            "gb_bu": gb_bu_list,
            "trace_name": entry_span_name_var.get(),
        }      
        current_span.update(
            input={"query_params": dict(request.query_params), "body": parsed_body},
            metadata=metadata,
        )
        
        try:
            response = await call_next(request)
        except Exception as e:
            current_span.update(level="ERROR", status_message=str(e))
            current_span.end()
            self.create_empty_span(entry_span_flag=entry_span_flag, metadata_payload={"gb_bu": gb_bu_list})
            raise e

        route_path = (
            request.scope.get("route").path
            if "route" in request.scope
            else str(request.url.path)
        )
        metadata["Route"] = route_path
        current_span.update(metadata=metadata)

        # Handle streaming responses
        if "text/event-stream" in response.headers.get(
            "content-type", ""
        ) or "text/plain" in response.headers.get("content-type", ""):

            # Create a streaming response wrapper that captures chunks
            async def streaming_wrapper():
                captured_chunks = []
                try:
                    async for chunk in response.body_iterator:
                        captured_chunks.append(chunk)
                        yield chunk
                except Exception as e:
                    current_span.update(level="ERROR", status_message=str(e))
                    raise
                finally:
                    # Store the complete response after streaming is done
                    try:
                        metadata = {}
                        output = b"".join(captured_chunks).decode(
                            "utf-8", errors="ignore"
                        )
                        # Check output size and truncate if necessary
                        output_size_mb = len(b"".join(captured_chunks)) / (1024 * 1024)
                        if output_size_mb > MAX_SIZE_ALLOWED_MB:
                            output = "<Output truncated due to size exceeding 10 MB>"
                        else:
                            output = b"".join(captured_chunks).decode(
                                "utf-8", errors="ignore"
                            )
                        current_span.update(output=output)
                    except Exception as e:
                        metadata = {"capture_error": str(e)}
                        current_span.update(
                            output=f"<streaming response - {len(captured_chunks)} chunks captured>",
                            metadata=metadata,
                        )
                    finally:
                        current_span.end()
                        self.create_empty_span(entry_span_flag=entry_span_flag, metadata_payload={"gb_bu": gb_bu_list})


            # Return streaming response with our wrapper
            return StreamingResponse(
                streaming_wrapper(),
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

        # Read response body for non-streaming responses
        response_body = b""
        async for chunk in response.body_iterator:
            response_body += chunk

        if response.headers.get("content-type") == "application/octet-stream":
            file_size = len(response_body)
            filename = response.headers.get("content-disposition", "")
            if "filename=" in filename:
                filename = filename.split("filename=")[-1].strip('"')
            else:
                filename = "Unknown"

            response_data = {
                "file_size_bytes": file_size,
                "filename": filename,
                "content_type": "application/octet-stream",
            }
        else:
            # Decode response body (safely)
            try:
                response_data = response_body.decode("utf-8")
            except UnicodeDecodeError:
                response_data = "<non-textual response>"

        if response.status_code < 200 or response.status_code >= 300:
            current_span.update(level="ERROR", status_message=str(response.status_code))
        else:
            # Check output size and truncate if necessary
            output_size_mb = len(response_body) / (1024 * 1024)
            if output_size_mb > MAX_SIZE_ALLOWED_MB:
                response_data_for_trace = f"<Output truncated due to size exceeding {MAX_SIZE_ALLOWED_MB} MB>"
            else:
                response_data_for_trace = response_data

            current_span.update(output=response_data_for_trace)

        current_span.end()
        self.create_empty_span(entry_span_flag=entry_span_flag, metadata_payload={"gb_bu": gb_bu_list})


        headers = dict(response.headers)
        headers.pop("content-length", None)  # Avoid mismatch

        if response.headers.get("content-type") == "application/json":
            try:
                json_content = (
                    json.loads(response_data)
                    if isinstance(response_data, str)
                    else response_data
                )
            except Exception:
                json_content = response_data
            return JSONResponse(
                content=json_content,
                status_code=response.status_code,
                headers=headers,
            )
        else:
            return Response(
                content=response_body,
                status_code=response.status_code,
                headers=headers,
                media_type=response.media_type or headers.get("content-type"),
            )

    def create_empty_span(self, entry_span_flag: bool, metadata_payload: dict) -> None:
        """Create an empty span to close the trace if needed."""
        if entry_span_flag:
            metadata_payload['URL'] = 'NA'
            metadata_payload['Route'] = 'NA'
            metadata_payload['Method'] = 'NA'
            empty_span = self.langfuse.start_span(
                name="Trace Request",
                trace_context={
                    "trace_id": trace_id_var.get(),
                    "parent_span_id": observation_id_var.get(),
                },
                input={},
                output={},
                metadata=metadata_payload
            )
            empty_span.end()

# -------------------- UTILITY FUNCTIONS -------------------- #

def extract_user_id_and_gb_bu(request: Request, authentication_url: str, ssl_verify: bool) -> tuple[Optional[str], List[str]]:
    """
    Extract user ID and business unit mapping from request headers.
    
    Args:
        request: FastAPI request object
        authentication_url: Authentication service URL
        ssl_verify: Whether to verify SSL certificates for the request
        
    Returns:
        Tuple of (user_id, gb_bu_list)
    """

    USER_ID_STR = "{user_email} : {department}"
    user_id = None
    gb_bu_list = []
    auth_header = request.headers.get("Authorization")
    if auth_header:
        token = (
            auth_header.split("Bearer ")[1]
            if auth_header.startswith("Bearer ")
            else auth_header
        )

        try:
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            response = requests.get(authentication_url, headers=headers, timeout=600, verify=ssl_verify)
            response_data = response.json()

            if not response_data["status"].get("success", False):
                error_message = response_data.get("message", "Unknown error")
                print(f"Authentication failed. Response data: {response_data}")
                raise Exception(
                    f"Authentication failed: {error_message}. HTTP Status: {response.status_code}"
                )

            departments, gb_bu_list = (
                response_data["data"]["departments"],
                response_data["data"]["gb_bu"],
            )
            user_id = USER_ID_STR.format(
                user_email=response_data["data"]["user_email"], department=departments
            )
        
        except Exception as e:
            print(f"Error extracting user ID in the tracing_middleware: {str(e)}")
            print(f"auth_header: {str(auth_header)}")
            raise
    
    return user_id, gb_bu_list


# -------------------- PATCHING LOGIC -------------------- #

def add_trace_headers(headers: Dict[str, str]) -> None:
    """Add tracing headers to outgoing requests."""
    tracing_disabled = tracing_disabled_var.get()
    if tracing_disabled:
        headers["X-Trace-Disabled"] = "true"
    user_id = user_id_var.get()
    if user_id:
        headers["X-User-ID"] = user_id
    session_id = session_id_var.get()
    if session_id:
        headers["X-Session-ID"] = session_id
    trace_id = trace_id_var.get()
    if trace_id:
        headers["X-Trace-ID"] = trace_id
    parent_observation_id = observation_id_var.get()
    if parent_observation_id:
        headers["X-Parent-Observation-ID"] = parent_observation_id
    gb_bu_mapping = gb_bu_var.get()
    if gb_bu_mapping:
        headers["X-GB-BU-Mapping"] = json.dumps(gb_bu_mapping)
    entry_span_name = entry_span_name_var.get()
    if entry_span_name:
        headers["X-Entry-Span-Name"] = entry_span_name


def should_intercept_session_creation(method: str, url: str) -> bool:
    """Check if this is a session creation request."""
    return method.upper() == "POST" and re.search(
        r"session-analytics/api/v\d+/session/?$", url
    )


def handle_session_id_from_response(resp_json: Dict[str, Any]) -> None:
    """Extract and set session ID from response."""
    
    session_id = resp_json.get("data", {}).get("session_id")
    if session_id:
        session_id_var.set(session_id)
        langfuse = LangfuseHolder.get()
        if langfuse:
            # In v3, we should update the current trace instead of creating a new one
            try:
                # Update the current trace's session_id
                langfuse.update_current_trace(session_id=session_id)
            except Exception as e:
                print(f"[Tracing] Failed to update trace session_id: {e}")


def patch_http_clients() -> None:
    """
    Patch aiohttp, requests, httpx, and urllib libraries to automatically add trace headers.
    
    This function modifies the global behavior of HTTP client libraries to include 
    tracing headers in all outgoing requests.
    """
    # Patch aiohttp
    original_aiohttp_request = aiohttp.ClientSession._request

    @functools.wraps(original_aiohttp_request)
    async def patched_aiohttp_request(self, method, url, **kwargs):
        headers = kwargs.get("headers") or {}
        kwargs["headers"] = headers
        add_trace_headers(headers)
        # Intercept session creation API
        if should_intercept_session_creation(method, url):
            try:
                response = await original_aiohttp_request(self, method, url, **kwargs)
                resp_json = await response.json()
                handle_session_id_from_response(resp_json)
                return response
            except Exception as e:
                print(
                    f"[Tracing] Failed to extract session_id from aiohttp response: {e}"
                )
                raise e
        else:
            return await original_aiohttp_request(self, method, url, **kwargs)

    aiohttp.ClientSession._request = patched_aiohttp_request

    # Patch requests
    original_requests_request = requests.Session.request

    @functools.wraps(original_requests_request)
    def patched_requests_request(self, method, url, **kwargs):
        headers = kwargs.get("headers") or {}
        kwargs["headers"] = headers
        add_trace_headers(headers)
        # Intercept session creation API
        if should_intercept_session_creation(method, url):
            try:
                response = original_requests_request(self, method, url, **kwargs)
                resp_json = response.json()
                handle_session_id_from_response(resp_json)
                return response
            except Exception as e:
                print(
                    f"[Tracing] Failed to extract session_id from requests response: {e}"
                )
                raise e
        else:
            return original_requests_request(self, method, url, **kwargs)

    requests.Session.request = patched_requests_request

    # Patch httpx
    original_httpx_request = httpx.AsyncClient.request

    @functools.wraps(original_httpx_request)
    async def patched_httpx_request(self, method, url, **kwargs):
        headers = kwargs.get("headers") or {}
        kwargs["headers"] = headers
        add_trace_headers(headers)
        # Intercept session creation API
        if should_intercept_session_creation(method, url):
            try:
                response = await original_httpx_request(self, method, url, **kwargs)
                resp_json = response.json()
                handle_session_id_from_response(resp_json)
                return response
            except Exception as e:
                print(
                    f"[Tracing] Failed to extract session_id from httpx response: {e}"
                )
                raise e
        else:
            return await original_httpx_request(self, method, url, **kwargs)

    httpx.AsyncClient.request = patched_httpx_request

    # Patch urllib.request
    original_urllib_urlopen = urllib.request.urlopen

    @functools.wraps(original_urllib_urlopen)
    def patched_urllib_urlopen(url, data=None, timeout=None, **kwargs):
        # For urllib, we need to check if it's a Request object
        if isinstance(url, urllib.request.Request):
            # Add headers to existing Request object
            add_trace_headers(url.headers)
            # Check for session creation interception
            if should_intercept_session_creation(url.get_method(), url.full_url):
                try:
                    response = original_urllib_urlopen(url, data, timeout, **kwargs)
                    content = response.read()
                    resp_json = json.loads(content.decode('utf-8'))
                    handle_session_id_from_response(resp_json)
                    # Create a new response-like object with the content
                    import io
                    response._original_read = response.read
                    response.read = lambda: content
                    return response
                except Exception as e:
                    print(
                        f"[Tracing] Failed to extract session_id from urllib response: {e}"
                    )
                    raise e
                
        return original_urllib_urlopen(url, data, timeout, **kwargs)

    urllib.request.urlopen = patched_urllib_urlopen


# -------------------- TRACING SETUP FUNCTION -------------------- #

def setup_trace_propagation(
    app: FastAPI,
    root_url: str,
    service_name: str,
    secret_key: str,
    public_key: str,
    host: str,
    authentication_url: str,
    ssl_verify: bool = True,
) -> None:
    """
    Setup trace propagation for a FastAPI application.
    
    Args:
        app: FastAPI application instance (optional)
        root_url: Root URL path for the service
        service_name: Name of the service for tracing
        secret_key: Langfuse secret key
        public_key: Langfuse public key
        host: Langfuse host URL
        authentication_url: Authentication service URL
        ssl_verify: Whether to verify SSL certificates for authentication requests (default: True)
    """
    app.add_middleware(
        TraceMiddleware,
        root_url=root_url,
        service_name=service_name,
        secret_key=secret_key,
        public_key=public_key,
        host=host,
        authentication_url=authentication_url,
        ssl_verify=ssl_verify,
    )
    patch_http_clients()
