from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository
from shared.models import Task


class TaskRepository(BaseRepository[Task]):
    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        super().__init__(session, Task)

    async def get_by_idempotency_key(self, idempotency_key: str) -> Task | None:
        stmt = select(self._model).where(self._model.idempotency_key == idempotency_key)
        result = await self.session.execute(stmt)

        return result.scalars().first()
