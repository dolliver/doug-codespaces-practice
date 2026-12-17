from sqlalchemy import delete, select

from app.models import Matter, MatterAccess, MatterRate
from app.models.matter import AccessMode
from app.repositories.base import FirmRepository


class MatterRepository(FirmRepository[Matter]):
    model = Matter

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

    def access_list(self, matter_id: int) -> list[MatterAccess]:
        return list(
            self.session.scalars(
                select(MatterAccess).where(MatterAccess.firm_id == self.firm_id, MatterAccess.matter_id == matter_id)
            )
        )

    def rate_override(self, matter_id: int, user_id: int) -> MatterRate | None:
        return self.session.scalar(
            select(MatterRate).where(
                MatterRate.firm_id == self.firm_id,
                MatterRate.matter_id == matter_id,
                MatterRate.user_id == user_id,
            )
        )
