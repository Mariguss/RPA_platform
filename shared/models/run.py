import uuid
from enum import Enum

from sqlalchemy import UUID, UniqueConstraint, ForeignKey
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from shared.models.base import BaseWithId
from shared.models.mixin import CreatedAtMixin


class RunStatus(str, Enum):
    pending = "pending"
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    retrying = "retrying"
    timeout = "timeout"


class Run(BaseWithId, CreatedAtMixin):
    __table_args__ = (
        UniqueConstraint(
            "task_id",
            "attempt",
        ),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )

    attempt: Mapped[int] = mapped_column(default=1)
    status: Mapped[RunStatus] = mapped_column(default=RunStatus.pending)
    duration_ms: Mapped[int | None]
    error: Mapped[str | None]
