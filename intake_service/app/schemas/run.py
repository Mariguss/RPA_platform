from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from shared.models.run import RunStatus


class RunRead(BaseModel):
    """Представление попытки запуска из таблицы runs."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    attempt: int
    status: RunStatus
    duration_ms: int | None = None
    error: str | None = None
    created_at: datetime

