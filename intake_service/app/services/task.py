import uuid
from loguru import logger
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.exception import DuplicatedError, NotFoundError
from app.repositories.outbox import OutboxRepository
from app.repositories.run import RunRepository
from app.repositories.task import TaskRepository
from app.schemas.run import RunRead
from app.schemas.task import TaskCreatedResponse, TaskRead
from shared.models import Outbox, Run, Task
from shared.models.outbox import Topic
from shared.models.run import RunStatus
from shared.models.task import Status
from shared.schemas.customer import Customer, CustomerCreated

PROCESS_NAME = "register_customer"


class TaskService:
    def __init__(
        self,
        repository_task: TaskRepository,
        repository_run: RunRepository,
        repository_outbox: OutboxRepository,
    ) -> None:
        self._repository_task = repository_task
        self._repository_run = repository_run
        self._repository_outbox = repository_outbox

    async def add(
        self,
        schema: Customer,
        idempotency_key: str | None = None,
    ) -> TaskCreatedResponse:
        # 1. Проверка идемпотентности до начала вставки
        if idempotency_key:
            existing_task = await self._repository_task.get_by_idempotency_key(
                idempotency_key
            )
            if existing_task:
                existing_run = await self._repository_run.get_latest_by_task_id(
                    existing_task.id
                )
                return TaskCreatedResponse(
                    task_id=existing_task.id,
                    run_id=existing_run.id,
                    process_name=existing_task.process_name,
                    status=existing_task.status,
                )

        try:
            # 2. Создаём задачу в tasks
            task_obj = Task(
                process_name=PROCESS_NAME,
                payload=schema.model_dump(mode="json"),
                status=Status.queued,
                idempotency_key=idempotency_key,
            )
            created_task = await self._repository_task.create(task_obj)
            await self._repository_task.session.flush()

            # 3. Создаём первую попытку в runs
            run_obj = Run(
                task_id=created_task.id,
                attempt=1,
                status=RunStatus.pending,
            )
            created_run = await self._repository_run.create(run_obj)
            await self._repository_run.session.flush()

            # 4. Формируем событие для Kafka и пишем в outbox
            kafka_event = CustomerCreated(
                task_id=created_task.id,
                attempt=created_run.attempt,
                customer=schema,
            )
            outbox_obj = Outbox(
                task_id=created_task.id,
                topic=Topic.tasks,
                payload=kafka_event.model_dump(mode="json"),
            )
            await self._repository_outbox.create(outbox_obj)

            # 5. Коммитим общую транзакцию (сессия у всех репозиториев одна)
            await self._repository_task.session.commit()

            return TaskCreatedResponse(
                task_id=created_task.id,
                run_id=created_run.id,
                process_name=created_task.process_name,
                status=created_task.status,
            )

        except IntegrityError:
            logger.exception("Ошибка в TaskService.add (IntegrityError)")
            await self._repository_task.session.rollback()
            raise DuplicatedError(
                detail="Задача с таким ключом идемпотентности уже существует."
            )
        except SQLAlchemyError:
            logger.exception("Ошибка в TaskService.add (SQLAlchemyError)")
            await self._repository_task.session.rollback()
            raise

    async def get_by_id(self, task_id: uuid.UUID) -> TaskRead:
        task_obj = await self._repository_task.read_by_id(task_id)
        if not task_obj:
            raise NotFoundError(detail="Задача не найдена")

        runs = await self._repository_run.get_all_by_task_id(task_obj.id)

        return TaskRead(
            id=task_obj.id,
            process_name=task_obj.process_name,
            payload=task_obj.payload,
            status=task_obj.status,
            idempotency_key=task_obj.idempotency_key,
            result=task_obj.result,
            error_type=task_obj.error_type,
            error_message=task_obj.error_message,
            created_at=task_obj.created_at,
            updated_at=task_obj.updated_at,
            runs=[RunRead.model_validate(r) for r in runs],
        )
