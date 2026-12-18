"""Request/response schemas for the firm, its users and clients."""

from pydantic import BaseModel

from app.models.user import Role
from app.schemas.common import ORMModel


class FirmOut(ORMModel):
    """Firm settings as returned by the API."""

    id: int
    name: str
    country: str
    locale: str
    jurisdiction: str
    payment_terms_days: int


class FirmUpdate(BaseModel):
    """Partial update of firm settings; country cannot be changed here."""

    name: str | None = None
    locale: str | None = None
    jurisdiction: str | None = None
    payment_terms_days: int | None = None


class UserOut(ORMModel):
    """Firm user as returned by the API."""

    id: int
    name: str
    email: str
    role: Role
    default_rate: float
    active: bool


class UserIn(BaseModel):
    """Request to add a user to the firm. email is a plain str (not validated as an email)."""

    name: str
    email: str
    role: Role = Role.LAWYER
    default_rate: float = 0.0


class UserUpdate(BaseModel):
    """Partial update of a user; email cannot be changed here."""

    name: str | None = None
    role: Role | None = None
    default_rate: float | None = None
    active: bool | None = None


class ClientOut(ORMModel):
    """Client as returned by the API."""

    id: int
    name: str
    email: str | None
    kind: str
    locale: str | None


class ClientIn(BaseModel):
    """Request to create a client; kind is person or company (not enforced by the schema)."""

    name: str
    email: str | None = None
    kind: str = "person"
    locale: str | None = None


class ClientUpdate(BaseModel):
    """Partial update of a client; omitted fields are unchanged."""

    name: str | None = None
    email: str | None = None
    locale: str | None = None
