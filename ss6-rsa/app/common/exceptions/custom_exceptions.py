from fastapi import HTTPException
from http import HTTPStatus
from typing import Optional


class MidasCustomHTTPException(HTTPException):
    def __init__(
        self,
        status_code: int,
        message: str,
        severity: str = "warning",
        details: Optional[list[dict[str, any]]] = None,
    ):
        """
        Custom HTTPException with structured error response.

        Args:
            status_code (int): HTTP status code (e.g., 400, 404, 500).
            message (str): User-friendly error message.
            severity (str, optional): Error severity level ("info", "warning", "critical"). Defaults to "warning".
            details (list[dict[str, any]], optional): Field-specific validation errors. Defaults to None.
        """
        self.error_code = HTTPStatus(status_code).name
        self.severity = severity
        self.details = details or []
        super().__init__(status_code=status_code, detail=message)

