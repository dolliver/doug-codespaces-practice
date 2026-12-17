from datetime import date

from pydantic import BaseModel

from app.models.matter import AccessMode, MatterStatus
from app.schemas.common import ORMModel


class MatterIn(BaseModel):
    client_id: int
    title: str
    practice_area: str | None = None
    responsible_lawyer_id: int | None = None
    restricted: bool = False


class MatterUpdate(BaseModel):
    title: str | None = None
    status: MatterStatus | None = None
    practice_area: str | None = None
    responsible_lawyer_id: int | None = None
    restricted: bool | None = None


class MatterOut(ORMModel):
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
    user_id: int
    mode: AccessMode | None  # None removes the entry


class AccessOut(ORMModel):
    user_id: int
    mode: AccessMode


class RateIn(BaseModel):
    user_id: int
    rate: float


class RateOut(ORMModel):
    matter_id: int
    user_id: int
    rate: float


class MatterSearchHit(BaseModel):
    id: int
    title: str
    client_name: str
    status: MatterStatus
