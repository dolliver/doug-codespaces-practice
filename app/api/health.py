from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_session

router = APIRouter(tags=["health"])


# Liveness/readiness probe: runs SELECT 1 so a broken database connection surfaces as an error.
# Has no auth dependency so monitoring can call it; returns a fixed ok payload when the query works.
@router.get("/health")
def health(session: Session = Depends(get_session)):
    session.execute(text("SELECT 1"))
    return {"status": "ok"}
