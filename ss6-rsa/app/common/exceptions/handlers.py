from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from common.exceptions.custom_exceptions import MidasCustomHTTPException
from loguru import logger


def get_severity(exception: Exception) -> str:
    """
    Determines the severity level of an exception.

    Args:
        exception (Exception): The raised exception instance.

    Returns:
        str: Severity level ("info", "warning", "critical").
    """
    severity_map = {
        ValueError: "warning",
        KeyError: "info",
        IndexError: "info",
        TypeError: "warning",
        AttributeError: "warning",
        FileNotFoundError: "critical",
        ArithmeticError: "critical",
        MemoryError: "critical",
        NameError: "warning",
        OSError: "critical",
        TimeoutError: "critical",
        HTTPException: "warning",
        MidasCustomHTTPException: None,
        Exception: "critical",
    }

    try:
        for exc_type, severity in severity_map.items():
            if isinstance(exception, exc_type):
                return (
                    severity if severity else getattr(exception, "severity", "critical")
                )
    except (AttributeError, KeyError, TypeError) as e:
        logger.error(f"Error determining severity: {str(e)}")

    return "critical"


async def custom_http_exception_handler(
    request: Request, exc: MidasCustomHTTPException
) -> JSONResponse:
    """
    Custom handler for `MidasCustomHTTPException` in FastAPI.

    Args:
        request (Request): The incoming HTTP request.
        exc (MidasCustomHTTPException): The raised custom exception.

    Returns:
        JSONResponse: Structured error response.
    """
    logger.error(f"Error in request {request.method} {request.url}: {exc.detail}")

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "message": exc.detail,
            "error_code": exc.error_code,
            "severity": exc.severity,
            "details": exc.details,
        },
    )

