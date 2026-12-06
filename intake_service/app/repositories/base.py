import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exception import NotFoundError
from shared.models.base import BaseWithId

class BaseRepository[ModelT: BaseWithId]:
    def __init__(
        self,
        session: AsyncSession,
        model: type[ModelT],
    ) -> None:
        self.session = session
        self._model = model

    async def read_by_id(self, id_: uuid.UUID) -> ModelT | None:
        stmt = select(self._model).where(self._model.id == id_)
        result = await self.session.execute(stmt)

        return result.scalars().first()

    async def exist(self, id_: uuid.UUID) -> bool:
        stmt = select(self._model).where(self._model.id == id_)
        result = await self.session.execute(stmt)
        obj = result.scalars().first()
        return obj is not None

    async def create(self, obj_data: ModelT) -> ModelT:
        self.session.add(obj_data)

        return obj_data

    async def update(self) -> None:
        await self.session.flush()

    async def delete_by_id(self, id_: uuid.UUID) -> None:
        stmt = select(self._model).where(self._model.id == id_)
        result = await self.session.execute(stmt)
        obj = result.scalars().first()

        if obj is None:
            raise NotFoundError(detail=f"Record with this id({id_}) does not exist.")

        await self.session.delete(obj)
