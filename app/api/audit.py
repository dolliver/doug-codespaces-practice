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


# Paginated audit trail for the caller's firm, newest first, optionally filtered by entity_type.
# Restricted to the OWNER role; the firm-scoped repository keeps other tenants' events out.
@router.get("/audit", response_model=Page[AuditOut])
def list_audit(params: PageParams = Depends(page_params), entity_type: str | None = None,
               current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    require_role(current, Role.OWNER)
    stmt = AuditRepository(session, current.firm_id).query()
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    return paginate(session, stmt.order_by(AuditEvent.id.desc()), params, AuditOut.model_validate)


# Dumps the firm's audit events as CSV text (one row per event) for compliance reviews.
# Owner-only; builds the whole file in an in-memory buffer and returns it as plain text, unpaginated.
@router.get("/audit/export.csv", response_class=PlainTextResponse)
def export_audit(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """Full audit trail for regulators and compliance reviews."""
    require_role(current, Role.OWNER)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "actor_id", "action", "entity_type", "entity_id", "details"])
    for e in AuditRepository(session, current.firm_id).list():
        writer.writerow([e.id, e.created_at.isoformat(), e.actor_id, e.action, e.entity_type, e.entity_id, e.details])
    return buf.getvalue()


class _JobRepo(FirmRepository[Job]):
    model = Job


# Lists the background Job rows belonging to the caller's firm so owners can inspect them.
# Owner-only; uses the small firm-scoped _JobRepo defined above rather than a dedicated repository.
@router.get("/jobs", response_model=list[JobOut])
def list_jobs(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    require_role(current, Role.OWNER)
    return _JobRepo(session, current.firm_id).list()


# Dev helper that triggers the job worker's run_pending immediately instead of waiting for a schedule.
# Owner-only, but per its docstring it processes due jobs for all firms; the worker is imported lazily
# inside the function body.
@router.post("/jobs/run")
def run_jobs(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """Dev helper: process due jobs now (all firms)."""
    from app.jobs.worker import run_pending

    require_role(current, Role.OWNER)
    return run_pending(session)
