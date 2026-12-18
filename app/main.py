"""FastAPI application factory."""

from fastapi import FastAPI

from app.api import audit, billing, calendar, clients, documents, firms, health, matters, trust
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, install_request_logging


# Application factory: configures logging, builds the FastAPI app, installs error handlers and request
# logging, then mounts every API module's router. Kept as a function so a fresh app can be built on
# demand instead of only existing as an import side effect.
def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="Ledgerly", version="0.9.0")
    register_error_handlers(app)
    install_request_logging(app)
    for module in (health, firms, clients, matters, billing, trust, documents, calendar, audit):
        app.include_router(module.router)
    return app


app = create_app()
