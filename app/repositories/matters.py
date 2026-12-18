from sqlalchemy import delete, select

from app.models import Matter, MatterAccess, MatterRate
from app.models.matter import AccessMode
from app.repositories.base import FirmRepository


class MatterRepository(FirmRepository[Matter]):
    model = Matter

    # Replaces a user's access entry on a matter: deletes any existing rows, then inserts one with the new mode.
    # Passing mode=None just removes the entry, returning the user to the matter's default visibility.
    def set_access(self, matter_id: int, user_id: int, mode: AccessMode | None) -> None:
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

    # Returns every access entry (allow and block) recorded for a matter in this firm.
    # Used to show or audit who has been explicitly granted or denied access.
    def access_list(self, matter_id: int) -> list[MatterAccess]:
        return list(
            self.session.scalars(
                select(MatterAccess).where(MatterAccess.firm_id == self.firm_id, MatterAccess.matter_id == matter_id)
            )
        )

    # Looks up the matter-specific billing rate override for a user, or None when there is none.
    # Callers use None to fall back to the user's standard rate.
    def rate_override(self, matter_id: int, user_id: int) -> MatterRate | None:
        return self.session.scalar(
            select(MatterRate).where(
                MatterRate.firm_id == self.firm_id,
                MatterRate.matter_id == matter_id,
                MatterRate.user_id == user_id,
            )
        )
