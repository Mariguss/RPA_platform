import datetime
import uuid
from enum import Enum
from typing import Any

from sqlalchemy import Index, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from shared.models.base import BaseWithId
from shared.models.mixin import CreatedAtMixin


class Topic(str, Enum):
    events = "events"
    tasks = "tasks"
    results = "results"


class Outbox(BaseWithId, CreatedAtMixin):
    __tablename__ = "outbox"

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    topic: Mapped[Topic] = mapped_column(default=Topic.events)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    sent_at:Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        Index("ix_outbox_unsent", "created_at", postgresql_where=(sent_at.is_(None))),
    )
