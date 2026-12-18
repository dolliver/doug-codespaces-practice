"""Repository for matters plus their per-user access lists and rate overrides."""

from sqlalchemy import delete, select

from app.models import Matter, MatterAccess, MatterRate
from app.models.matter import AccessMode
from app.repositories.base import FirmRepository


class MatterRepository(FirmRepository[Matter]):
    """Firm-scoped access to matters, matter access entries and matter rate overrides."""

    model = Matter

    def set_access(self, matter_id: int, user_id: int, mode: AccessMode | None) -> None:
        """Replace a user's access entry on a matter with mode, or remove it when mode is None.

        Deletes all existing modes first so a user has at most one entry (the unique constraint alone allows
        both allow and block). Firm-scoped; flushes, does not commit.
        """
        self.session.execute(
            delete(MatterAccess).where(
                MatterAccess.firm_id == self.firm_id,
                MatterAccess.matter_id == matter_id,
                MatterAccess.user_id == user_id,
            )
        )
        if mode is not None:
            self.session.add(MatterAccess(firm_id=self.firm_id, matter_id=matter_id, user_id=user_id, mode=mode))
        self.session.flush()

    def access_list(self, matter_id: int) -> list[MatterAccess]:
        """Return all allow/block entries for a matter within this firm.

        Used for ethical-wall checks on restricted matters.
        """
        return list(
            self.session.scalars(
                select(MatterAccess).where(MatterAccess.firm_id == self.firm_id, MatterAccess.matter_id == matter_id)
            )
        )

    def rate_override(self, matter_id: int, user_id: int) -> MatterRate | None:
        """Return the user's billing rate override on this matter, or None.

        When None, billing falls back to the user's default_rate. Firm-scoped.
        """
        return self.session.scalar(
            select(MatterRate).where(
                MatterRate.firm_id == self.firm_id,
                MatterRate.matter_id == matter_id,
                MatterRate.user_id == user_id,
            )
        )
