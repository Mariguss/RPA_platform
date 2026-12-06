import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository
from shared.models import Run


class RunRepository(BaseRepository[Run]):
    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        super().__init__(session, Run)

    async def get_latest_by_task_id(self, task_id: uuid.UUID) -> Run | None:
        stmt = select(self._model).where(self._model.task_id == task_id).order_by(self._model.created_at.desc()).limit(1)
        result = await self.session.execute(stmt)

        return result.scalars().first()

    async def get_all_by_task_id(self, task_id: uuid.UUID) -> list[Run] | None:
        stmt = select(self._model).where(self._model.task_id == task_id).order_by(self._model.created_at.desc())
        result = await self.session.execute(stmt)

        return list(result.scalars().all())
