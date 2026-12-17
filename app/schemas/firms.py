from pydantic import BaseModel

from app.models.user import Role
from app.schemas.common import ORMModel


class FirmOut(ORMModel):
    id: int
    name: str
    country: str
    locale: str
    jurisdiction: str
    payment_terms_days: int


class FirmUpdate(BaseModel):
    name: str | None = None
    locale: str | None = None
    jurisdiction: str | None = None
    payment_terms_days: int | None = None


class UserOut(ORMModel):
    id: int
    name: str
    email: str
    role: Role
    default_rate: float
    active: bool


class UserIn(BaseModel):
    name: str
    email: str
    role: Role = Role.LAWYER
    default_rate: float = 0.0


class UserUpdate(BaseModel):
    name: str | None = None
    role: Role | None = None
    default_rate: float | None = None
    active: bool | None = None


class ClientOut(ORMModel):
    id: int
    name: str
    email: str | None
    kind: str
    locale: str | None


class ClientIn(BaseModel):
    name: str
    email: str | None = None
    kind: str = "person"
    locale: str | None = None


class ClientUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    locale: str | None = None


