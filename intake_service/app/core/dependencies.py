from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.outbox import OutboxRepository
from app.repositories.run import RunRepository
from app.repositories.task import TaskRepository
from app.services.task import TaskService
from shared.database import database


async def get_task_repository(
    session: Annotated[AsyncSession, Depends(database.get_session)],
) -> TaskRepository:
    return TaskRepository(session)


async def get_run_repository(
    session: Annotated[AsyncSession, Depends(database.get_session)],
) -> RunRepository:
    return RunRepository(session)


async def get_outbox_repository(
    session: Annotated[AsyncSession, Depends(database.get_session)],
) -> OutboxRepository:
    return OutboxRepository(session)


async def get_task_service(
    repo_task: Annotated[TaskRepository, Depends(get_task_repository)],
    repo_run: Annotated[RunRepository, Depends(get_run_repository)],
    repo_outbox: Annotated[OutboxRepository, Depends(get_outbox_repository)],
) -> TaskService:
    return TaskService(
        repository_task=repo_task,
        repository_run=repo_run,
        repository_outbox=repo_outbox,
    )
