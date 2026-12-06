import asyncio
import json
import logging
import uuid
from typing import Any
from confluent_kafka import Consumer, KafkaError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.models.run import RunStatus
from shared.models.task import Status
from shared.models import Task, Run

logger = logging.getLogger(__name__)

# Топики, которые слушает intake-service для обновления статусов
RESULT_TOPICS = ["crm.customer.registered", "crm.customer.failed"]

async def handle_result_message(
    session: AsyncSession,
    topic: str,
    payload: dict[str, Any],
) -> None:
    """Обновляет tasks и robot_runs в зависимости от того, из какого топика пришел ответ."""
    task_id = uuid.UUID(str(payload["task_id"]))
    attempt = payload.get("attempt", 1)
    is_success = topic == "crm.customer.registered"

    async with session.begin():
        # 1. Обновляем попытку в robot_runs
        run_stmt = select(Run).where(
            Run.task_id == task_id,
            Run.attempt == attempt,
        )
        run = (await session.execute(run_stmt)).scalar_one_or_none()
        if run:
            run.status = RunStatus.succeeded if is_success else RunStatus.failed
            run.duration_ms = payload.get("duration_ms")
            run.error = None if is_success else payload.get("error_message")

        # 2. Обновляем задачу в tasks
        task_stmt = select(Task).where(Task.id == task_id)
        task = (await session.execute(task_stmt)).scalar_one_or_none()
        if task:
            if is_success:
                task.status = Status.completed
                task.result = payload.get("result", payload)
                task.error_type = None
                task.error_message = None
            else:
                task.status = Status.stopped
                task.error_type = payload.get("error_type", "ROBOT_ERROR")
                task.error_message = payload.get("error_message")

async def consume_results_loop(
    bootstrap_servers: str,
    session_maker,
    stop_event: asyncio.Event,
) -> None:
    conf = {
        "bootstrap.servers": bootstrap_servers,
        "security.protocol": "PLAINTEXT",
        "group.id": "intake_service_results_group",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    }

    consumer = Consumer(conf)
    # Подписываемся сразу на два топика результатов
    consumer.subscribe(RESULT_TOPICS)
    logger.info(f"Result-consumer подписан на топики: {RESULT_TOPICS}")

    try:
        while not stop_event.is_set():
            msg = await asyncio.to_thread(consumer.poll, 1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    logger.error(f"Ошибка Kafka: {msg.error()}")
                continue

            topic = msg.topic()
            payload = json.loads(msg.value().decode("utf-8"))

            async with session_maker() as session:
                await handle_result_message(session, topic, payload)

            await asyncio.to_thread(consumer.commit, msg)
            logger.info(f"Обработано событие из '{topic}' для задачи {payload.get('task_id')}")

    except asyncio.CancelledError:
        logger.info("Остановка result-consumer...")
    finally:
        await asyncio.to_thread(consumer.close)
