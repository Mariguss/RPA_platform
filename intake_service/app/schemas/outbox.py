from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from shared.models.outbox import Topic


class OutboxRead(BaseModel):
    """Представление события из таблицы outbox."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    topic: Topic
    payload: dict[str, Any]
    sent_at: datetime | None = None
    created_at: datetime
