"""Logging setup and a request-id middleware."""

import logging
import time
import uuid

from fastapi import FastAPI, Request

from app.core.config import settings

logger = logging.getLogger("ledgerly")


# Configures root logging once with the level from settings and a timestamped line format.
# Called at startup so every `ledgerly.*` logger shares the same output format.
def configure_logging() -> None:
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


# Registers an HTTP middleware on the app that logs one line per request.
# Kept as an installer function so the app factory decides when the middleware is attached.
def install_request_logging(app: FastAPI) -> None:
    # Times the request, reuses the incoming X-Request-Id or generates a short random one, and logs the outcome.
    # The id is echoed back in the response header so clients can correlate their calls with server logs.
    @app.middleware("http")
    async def _log_requests(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:12]
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-Id"] = request_id
        logger.info(
            "request id=%s method=%s path=%s status=%s ms=%.1f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response
