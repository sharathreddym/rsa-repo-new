import asyncio
from functools import wraps
from fastapi import HTTPException
from requests.exceptions import ReadTimeout
from jwt import PyJWTError

from common.exceptions.custom_exceptions import MidasCustomHTTPException
from common.exceptions.handlers import get_severity
from loguru import logger


def exception_decorator(func):
    """Decorator to handle common exceptions for both sync and async functions."""

    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            raise handle_exception(e) from e

    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            raise handle_exception(e) from e

    return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper


def handle_exception(e: Exception):
    """Handles different exception types and raises MidasCustomHTTPException."""
    exception_map = {
        KeyError: (400, "A required key is missing.", "MISSING_KEY"),
        IndexError: (400, "Invalid list or array index access.", "OUT_OF_BOUNDS"),
        TypeError: (400, "Invalid data type provided.", "INVALID_TYPE"),
        ValueError: (400, "Invalid value provided.", "INVALID_VALUE"),
        AttributeError: (
            400,
            "Attempted to access a non-existent attribute.",
            "INVALID_ATTRIBUTE",
        ),
        FileNotFoundError: (404, "The requested file was not found.", "FILE_NOT_FOUND"),
        ArithmeticError: (
            400,
            "Arithmetic operation error occurred.",
            "ARITHMETIC_ERROR",
        ),
        MemoryError: (500, "System is running out of memory.", "MEMORY_ERROR"),
        NameError: (400, "A variable or function is not defined.", "UNDEFINED_NAME"),
        TimeoutError: (504, "The request has failed due to a timeout.", "TIMEOUT"),
        ReadTimeout: (504, "The request has failed due to a timeout.", "TIMEOUT"),
        HTTPException: (
            None,
            "The request has failed due to an HTTP error.",
            "HTTP_ERROR",
        ),
        PyJWTError: (403, "Invalid token.", "INVALID_TOKEN"),
        OSError: (500, "An operating system error occurred.", "OS_ERROR"),
    }

    for exc_type, (status, message, code) in exception_map.items():
        if isinstance(e, exc_type):
            logger.exception(f"{exc_type.__name__} Exception: {str(e)}")
            details = [{"code": code, "message": str(e)}]
            if isinstance(e, KeyError) and e.args:
                details[0]["field"] = str(e.args[0])
            return MidasCustomHTTPException(
                status_code=e.status_code if isinstance(e, HTTPException) else status,
                message=str(e),
                severity=get_severity(e),
                details=details,
            )

    # Log and re-raise unexpected exceptions
    logger.exception(f"Unhandled Exception: {str(e)}")
    raise MidasCustomHTTPException(
        status_code=500,
        message="An unexpected error occurred.",
        severity=get_severity(e),
        details=[{"code": "UNKNOWN_ERROR", "message": str(e)}],
    )

