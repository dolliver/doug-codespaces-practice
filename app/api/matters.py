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


# Paginated list of matters, optionally filtered by status and/or client_id.
# Filtering and paging are done in matter_service.list_matters; this only maps query params.
@router.get("", response_model=Page[MatterSummary])
def list_matters(
    params: PageParams = Depends(page_params),
    status: MatterStatus | None = None,
    client_id: int | None = None,
    current: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return matter_service.list_matters(session, current, params, status=status, client_id=client_id)


# Free-text matter search; the q parameter is required and must be at least 2 characters.
# Declared before the /{matter_id} routes so that 'search' is not parsed as a matter id.
@router.get("/search", response_model=list[MatterSearchHit])
def search_matters(q: str = Query(..., min_length=2), current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return matter_service.search_matters(session, current, q)


# Opens a new matter from a MatterIn body; responds 201 with the created matter.
# Thin HTTP wrapper around matter_service.create_matter.
@router.post("", response_model=MatterOut, status_code=201)
def create_matter(body: MatterIn, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return matter_service.create_matter(session, current, body)


# Fetches one matter by id.
# Goes through matter_service.get_matter, the same lookup get_access below uses before listing access.
@router.get("/{matter_id}", response_model=MatterOut)
def get_matter(matter_id: int, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    return matter_service.get_matter(session, current, matter_id)


# Partially updates a matter (PATCH) from a MatterUpdate body.
# Delegates to matter_service.update_matter and returns the updated matter.
@router.patch("/{matter_id}", response_model=MatterOut)
def update_matter(matter_id: int, body: MatterUpdate, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return matter_service.update_matter(session, current, matter_id, body)


# Returns the access list entries for a matter.
# Loads the matter through matter_service.get_matter first, so the access list is only read for a
# matter that lookup returned, then reads the entries from the firm-scoped repository.
@router.get("/{matter_id}/access", response_model=list[AccessOut])
def get_access(matter_id: int, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    matter = matter_service.get_matter(session, current, matter_id)
    return MatterRepository(session, current.firm_id).access_list(matter.id)


# Sets one user's access mode on a matter (PUT, so repeating the call is meant to be idempotent).
# Delegates to matter_service.set_access and returns no body (204).
@router.put("/{matter_id}/access", status_code=204)
def set_access(matter_id: int, body: AccessIn, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    matter_service.set_access(session, current, matter_id, body.user_id, body.mode)


# Sets the billing rate for a given user on this matter and returns the resulting rate.
# Exists so a matter can carry a per-user rate; the write is done by matter_service.set_rate.
@router.put("/{matter_id}/rates", response_model=RateOut)
def set_rate(matter_id: int, body: RateIn, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    return matter_service.set_rate(session, current, matter_id, body.user_id, body.rate)
