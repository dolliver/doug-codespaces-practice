"""Domain errors and their HTTP mapping.

Services raise these; `register_error_handlers` turns them into JSON responses
of the form {"error": {"code": ..., "message": ...}}.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    # Stores the human-readable message (defaulting to the class-level code) plus arbitrary detail kwargs.
    # The extra details are kept so the HTTP error handler can echo them back in the response body.
    def __init__(self, message: str = "", **details):
        super().__init__(message or self.code)
        self.message = message or self.code
        self.details = details


class NotFound(AppError):
    status_code = 404
    code = "not_found"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"


class Conflict(AppError):
    status_code = 409
    code = "conflict"


class ValidationFailed(AppError):
    status_code = 400
    code = "validation_failed"


# Installs one exception handler on the app covering AppError and all of its subclasses.
# This lets services raise domain errors without knowing anything about HTTP responses.
def register_error_handlers(app: FastAPI) -> None:
    # Converts a raised AppError into the JSON envelope {"error": {"code", "message"}} with its status code.
    # Details are only included when present, keeping the common error payload small.
    @app.exception_handler(AppError)
    async def _handle(_request: Request, exc: AppError):
        body = {"error": {"code": exc.code, "message": exc.message}}
        if exc.details:
            body["error"]["details"] = exc.details
        return JSONResponse(status_code=exc.status_code, content=body)
