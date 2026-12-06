from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from shared.models.task import Status
from app.schemas.run import RunRead


class TaskCreatedResponse(BaseModel):
    """Ответ после постановки задачи в очередь."""
    task_id: UUID
    run_id: UUID
    process_name: str
    status: Status


class TaskRead(BaseModel):
    """Полное представление задачи из таблицы tasks."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    process_name: str
    payload: dict[str, Any]
    status: Status
    idempotency_key: str | None = None
    result: dict[str, Any] | None = None
    error_type: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    runs: list[RunRead] = Field(default_factory=list)
