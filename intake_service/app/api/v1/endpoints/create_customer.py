import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status

from app.core.dependencies import get_task_service
from app.schemas.task import TaskCreatedResponse, TaskRead
from app.services.task import TaskService
from shared.schemas.customer import Customer

router = APIRouter(prefix="/tasks", tags=["tasks"])

@router.post(
    "/customers",
    response_model=TaskCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_customer_task(
    service: Annotated[TaskService, Depends(get_task_service)],
    customer: Customer,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TaskCreatedResponse:
    return await service.add(
        schema=customer,
        idempotency_key=idempotency_key,
    )

@router.get(
    "/{task_id}",
    response_model=TaskRead,
    status_code=status.HTTP_200_OK,
)
async def get_task(
    service: Annotated[TaskService, Depends(get_task_service)],
    task_id: uuid.UUID,
) -> TaskRead:
    return await service.get_by_id(task_id)
