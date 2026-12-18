"""Liveness/readiness endpoint for load balancers and the dev container."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
def health(session: Session = Depends(get_session)):
    """GET /health: return {"status": "ok"} once a trivial SELECT 1 succeeds.

    No auth headers: probes must work without a tenant; a DB failure surfaces as a 5xx.
    """
    session.execute(text("SELECT 1"))
    return {"status": "ok"}
