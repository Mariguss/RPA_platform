from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository
from shared.models import Outbox


class OutboxRepository(BaseRepository[Outbox]):
    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        super().__init__(session, Outbox)
