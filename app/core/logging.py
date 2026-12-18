"""Logging setup and a request-id middleware."""

import logging
import time
import uuid

from fastapi import FastAPI, Request

from app.core.config import settings

logger = logging.getLogger("ledgerly")


def configure_logging() -> None:
    """Configure root logging at `settings.log_level`; called once at app startup."""
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def install_request_logging(app: FastAPI) -> None:
    """Add middleware that logs one line per request and echoes an `X-Request-Id` header.

    The id is taken from the incoming header (gateway tracing) or generated, so logs can be correlated.
    """

    @app.middleware("http")
    async def _log_requests(request: Request, call_next):
        """Time the request, tag the response with its request id and log method, path, status, ms."""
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
