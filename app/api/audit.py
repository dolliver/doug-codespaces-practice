"""Owner-only admin endpoints: audit trail browsing/export and background job inspection.

The audit trail is the firm's compliance record, so every endpoint here requires Role.OWNER.
"""

import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PageParams, get_current_user, get_session, page_params
from app.core.pagination import paginate
from app.core.permissions import require_role
from app.models import AuditEvent, Job
from app.models.user import Role
from app.repositories.audit import AuditRepository
from app.repositories.base import FirmRepository
from app.schemas.audit import AuditOut, JobOut
from app.schemas.common import Page

router = APIRouter(tags=["admin"])


@router.get("/audit", response_model=Page[AuditOut])
def list_audit(params: PageParams = Depends(page_params), entity_type: str | None = None,
               current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """GET /audit: page through the caller firm's audit events, newest first, optionally by entity_type.

    Owner only.
    """
    # Role enforced with require_role. Reads via AuditRepository, which scopes rows to X-Firm-Id for tenant isolation.
    require_role(current, Role.OWNER)
    stmt = AuditRepository(session, current.firm_id).query()
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    return paginate(session, stmt.order_by(AuditEvent.id.desc()), params, AuditOut.model_validate)


@router.get("/audit/export.csv", response_class=PlainTextResponse)
def export_audit(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """GET /audit/export.csv: full audit trail of the caller's firm as CSV, for regulators and compliance reviews.

    Owner only. Unpaginated on purpose: a regulator export must be complete.
    """
    # Firm-scoped via AuditRepository.
    require_role(current, Role.OWNER)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "actor_id", "action", "entity_type", "entity_id", "details"])
    for e in AuditRepository(session, current.firm_id).list():
        writer.writerow([e.id, e.created_at.isoformat(), e.actor_id, e.action, e.entity_type, e.entity_id, e.details])
    return buf.getvalue()


class _JobRepo(FirmRepository[Job]):
    """Firm-scoped repository over the jobs table, local to this module because only /jobs reads it."""
    model = Job


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """GET /jobs: list the caller firm's background jobs (reminders, recalculations) and their status.

    Owner only. Lets an admin see failed or retried jobs without database access.
    """
    require_role(current, Role.OWNER)
    return _JobRepo(session, current.firm_id).list()


@router.post("/jobs/run")
def run_jobs(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """POST /jobs/run: dev helper that processes due jobs now instead of waiting for the worker.

    Owner only. Returns done/failed/retried counts.
    """
    # Known gap (no issue filed yet): the role check is per firm, but app.jobs.worker.run_pending processes the
    # due jobs of ALL firms, not just the caller's.
    from app.jobs.worker import run_pending

    require_role(current, Role.OWNER)
    return run_pending(session)
