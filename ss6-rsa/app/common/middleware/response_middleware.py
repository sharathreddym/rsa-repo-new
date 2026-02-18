import json
import logging
import time
from datetime import datetime, timezone
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response
from fastapi import Request

logger = logging.getLogger(__name__)


class ResponseMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, root_url, service_name: str):
        super().__init__(app)
        self.service_name = service_name
        self.root_url = root_url

    def updated_response(
        self,
        response,
        response_data,
        duration,
        deprecation,
        timestamp,
        locale,
        pagination,
        links,
    ):
        if response.status_code < 400:
            message = (
                response_data.pop("message", "Request successful")
                if isinstance(response_data, dict)
                else "Request successful"
            )
            modified_response = {
                "status": {
                    "code": response.status_code,
                    "success": True,
                    "message": message,
                },
                "data": (
                    response_data.get("data", response_data)
                    if isinstance(response_data, dict)
                    else response_data
                ),
                "metadata": {
                    "timestamp": timestamp,
                    "duration": f"{duration:.3f}s",
                    "service": self.service_name,
                    "locale": locale,
                    **({"deprecation": deprecation} if deprecation else {}),
                },
                **({"pagination": pagination} if pagination else {}),
                **({"links": links} if links else {}),
            }
        else:
            modified_response = {
                "status": {"code": response.status_code, "success": False},
                "error": {
                    "code": (
                        response_data.get("error_code", "UNKNOWN")
                        if isinstance(response_data, dict)
                        else "UNKNOWN"
                    ),
                    "message": (
                        response_data.get("message", "An error occurred")
                        if isinstance(response_data, dict)
                        else str(response_data)
                    ),
                    "severity": (
                        response_data.get("severity", "warning")
                        if isinstance(response_data, dict)
                        else "warning"
                    ),
                    "details": (
                        response_data.get("details", [])
                        if isinstance(response_data, dict)
                        else []
                    ),
                },
                "metadata": {
                    "timestamp": timestamp,
                    "duration": f"{duration:.3f}s",
                    "service": self.service_name,
                    "locale": locale,
                    **({"deprecation": deprecation} if deprecation else {}),
                },
            }
        return modified_response

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time

        headers = dict(response.headers)
        headers.pop("content-length", None)  # Remove Content-Length to prevent mismatch
        media_type = (
            response.media_type
            if response.media_type
            else response.headers.get("content-type")
        )

        if (
            request.url.path == self.root_url + "/openapi.json"
            or request.url.path == self.root_url + "/docs"
        ):
            return response

        if response.headers.get("content-type") == "text/plain; charset=utf-8" or response.headers.get("content-type") == "application/octet-stream":
            return response
        
        response_body = await self._get_response_body(response)

        if response.headers.get("content-type") == "application/json":
            try:
                if isinstance(response_body, str):
                    parsed_data = json.loads(response_body)
                    if isinstance(parsed_data, dict):
                        response_data = parsed_data
                    else:
                        response_data = {"data": parsed_data}
                else:
                    response_data = json.loads(response_body)
            except (json.JSONDecodeError, TypeError):
                response_data = {"data": response_body}

            pagination, links, deprecation, locale = {}, {}, {}, "en-US"
            if isinstance(response_data, dict):
                pagination = response_data.pop("pagination", {})
                links = response_data.pop("links", {})
                deprecation = response_data.pop("deprecation", {})
                locale = response_data.get("locale", "en-US")

            timestamp = datetime.now(timezone.utc).isoformat()

            modified_response = self.updated_response(
                response,
                response_data,
                duration,
                deprecation,
                timestamp,
                locale,
                pagination,
                links,
            )

            return JSONResponse(
                content=modified_response,
                status_code=response.status_code,
                headers=headers,
            )
        else:
            return Response(
                content=response_body,
                status_code=response.status_code,
                headers=headers,
                media_type=media_type,
            )

    async def _get_response_body(self, response: Response) -> str:
        try:
            body = b"".join([chunk async for chunk in self._response_stream(response)])
            return body.decode("utf-8") if body else ""
        except UnicodeDecodeError:
            logger.warning("Failed to decode response body.")
            return "Non-decodable response body"

    async def _response_stream(self, response: Response):
        async for chunk in response.body_iterator:
            yield chunk

