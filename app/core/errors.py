"""Domain errors and their HTTP mapping.

Services raise these; `register_error_handlers` turns them into JSON responses
of the form {"error": {"code": ..., "message": ...}}.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base for domain errors that map to an HTTP status and a stable machine-readable `code`.

    Services raise these instead of HTTPException so business logic stays framework-agnostic;
    keyword `details` are returned to the client under `error.details`.
    """

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str = "", **details):
        super().__init__(message or self.code)
        self.message = message or self.code
        self.details = details


class NotFound(AppError):
    """404: the resource does not exist, or is hidden from this firm/user (avoids leaking existence)."""

    status_code = 404
    code = "not_found"


class Forbidden(AppError):
    """403: the caller is known but their role or matter access does not allow the action."""

    status_code = 403
    code = "forbidden"


class Unauthorized(AppError):
    """401: the firm or user from the gateway headers cannot be resolved."""

    status_code = 401
    code = "unauthorized"


class Conflict(AppError):
    """409: the action clashes with current state (e.g. invalid status transition, duplicate)."""

    status_code = 409
    code = "conflict"


class ValidationFailed(AppError):
    """400: input breaks a business rule that schema validation cannot express."""

    status_code = 400
    code = "validation_failed"


def register_error_handlers(app: FastAPI) -> None:
    """Install the handler that renders any AppError as `{"error": {"code", "message", "details"?}}`.

    Gives every endpoint the same error envelope so clients can branch on `code`.
    """

    @app.exception_handler(AppError)
    async def _handle(_request: Request, exc: AppError):
        """Convert an AppError into a JSON response with the error's own status code."""
        body = {"error": {"code": exc.code, "message": exc.message}}
        if exc.details:
            body["error"]["details"] = exc.details
        return JSONResponse(status_code=exc.status_code, content=body)
