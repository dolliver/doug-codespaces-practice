"""Request/response schemas for matters, ethical-wall access and rate overrides."""

from datetime import date

from pydantic import BaseModel

from app.models.matter import AccessMode, MatterStatus
from app.schemas.common import ORMModel


class MatterIn(BaseModel):
    """Request to open a matter for a client; status and opened_on are set server-side."""

    client_id: int
    title: str
    practice_area: str | None = None
    responsible_lawyer_id: int | None = None
    restricted: bool = False


class MatterUpdate(BaseModel):
    """Partial update of a matter, including status changes (e.g. closing it)."""

    title: str | None = None
    status: MatterStatus | None = None
    practice_area: str | None = None
    responsible_lawyer_id: int | None = None
    restricted: bool | None = None


class MatterOut(ORMModel):
    """Matter as returned by the API."""

    id: int
    client_id: int
    title: str
    status: MatterStatus
    practice_area: str | None
    responsible_lawyer_id: int | None
    restricted: bool
    opened_on: date
    closed_on: date | None


class MatterSummary(BaseModel):
    """Matter list row enriched with client/lawyer names and unbilled hours (assembled, not ORM)."""

    id: int
    title: str
    status: MatterStatus
    practice_area: str | None
    client_id: int
    client_name: str
    responsible_lawyer: str | None
    unbilled_hours: float
    opened_on: date


class AccessIn(BaseModel):
    """Request to set or clear one user's ethical-wall entry on a matter."""

    user_id: int
    mode: AccessMode | None  # None removes the entry


class AccessOut(ORMModel):
    """One ethical-wall entry as returned by the API."""

    user_id: int
    mode: AccessMode


class RateIn(BaseModel):
    """Request to set a user's hourly rate override on a matter."""

    user_id: int
    rate: float


class RateOut(ORMModel):
    """Matter rate override as returned by the API."""

    matter_id: int
    user_id: int
    rate: float


class MatterSearchHit(BaseModel):
    """Compact matter search result for pickers/autocomplete."""

    id: int
    title: str
    client_name: str
    status: MatterStatus
