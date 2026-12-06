from enum import Enum
from typing import Any

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from shared.models.base import BaseWithId
from shared.models.mixin.created_at import CreatedAtMixin
from shared.models.mixin.updated_at import UpdatedAtMixin

class Status(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    stopped = "stopped"

class Task(BaseWithId, CreatedAtMixin, UpdatedAtMixin):
    process_name: Mapped[str] = mapped_column(String(100)) # , index=True) можно добавить
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[Status] = mapped_column(default=Status.queued, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128), unique=True,
    )
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error_type: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)
