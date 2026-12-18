"""Matter endpoints: list/search/CRUD, per-user access restrictions (ethical walls) and billing rates.

Visibility rules (blocked/restricted users) are enforced in matter_service and app.core.permissions.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PageParams, get_current_user, get_session, page_params
from app.models.matter import MatterStatus
from app.repositories.matters import MatterRepository
from app.schemas.common import Page
from app.schemas.matters import (
    AccessIn,
    AccessOut,
    MatterIn,
    MatterOut,
    MatterSearchHit,
    MatterSummary,
    MatterUpdate,
    RateIn,
    RateOut,
)
from app.services import matter_service

router = APIRouter(prefix="/matters", tags=["matters"])


@router.get("", response_model=Page[MatterSummary])
def list_matters(
    params: PageParams = Depends(page_params),
    status: MatterStatus | None = None,
    client_id: int | None = None,
    current: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """GET /matters: paginated matter summaries visible to the caller, filterable by status and client.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    matter_service.list_matters.
    """
    return matter_service.list_matters(session, current, params, status=status, client_id=client_id)


@router.get("/search", response_model=list[MatterSearchHit])
def search_matters(q: str = Query(..., min_length=2), current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    """GET /matters/search?q=: search matters by text (min 2 chars) for quick lookup.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    matter_service.search_matters.
    """
    return matter_service.search_matters(session, current, q)


@router.post("", response_model=MatterOut, status_code=201)
def create_matter(body: MatterIn, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """POST /matters: open a new matter for a client of the caller's firm.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    matter_service.create_matter.
    """
    return matter_service.create_matter(session, current, body)


@router.get("/{matter_id}", response_model=MatterOut)
def get_matter(matter_id: int, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    """GET /matters/{matter_id}: fetch one matter if the caller may access it.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    matter_service.get_matter (404 when not visible).
    """
    return matter_service.get_matter(session, current, matter_id)


@router.patch("/{matter_id}", response_model=MatterOut)
def update_matter(matter_id: int, body: MatterUpdate, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """PATCH /matters/{matter_id}: partially update a matter (status, title, lawyer).

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    matter_service.update_matter.
    """
    return matter_service.update_matter(session, current, matter_id, body)


@router.get("/{matter_id}/access", response_model=list[AccessOut])
def get_access(matter_id: int, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    """GET /matters/{matter_id}/access: list per-user access entries (ethical walls) on a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Checks matter
    visibility via matter_service.get_matter, then reads MatterRepository.access_list.
    """
    matter = matter_service.get_matter(session, current, matter_id)
    return MatterRepository(session, current.firm_id).access_list(matter.id)


@router.put("/{matter_id}/access", status_code=204)
def set_access(matter_id: int, body: AccessIn, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    """PUT /matters/{matter_id}/access: set or clear one user's access mode on a matter; returns 204.

    Owner or lawyer (checked in matter_service.set_access).
    """
    matter_service.set_access(session, current, matter_id, body.user_id, body.mode)


@router.put("/{matter_id}/rates", response_model=RateOut)
def set_rate(matter_id: int, body: RateIn, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    """PUT /matters/{matter_id}/rates: set a user's hourly rate override for this matter.

    Owner or lawyer (checked in matter_service.set_rate); used by time_service.resolve_rate.
    """
    return matter_service.set_rate(session, current, matter_id, body.user_id, body.rate)
