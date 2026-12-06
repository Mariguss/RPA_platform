import asyncio
import json
import signal
from datetime import datetime, timezone

from confluent_kafka import KafkaException, Producer
from loguru import logger
from sqlalchemy import select, update

from shared.database import database
from shared.models.outbox import Outbox, Topic
from shared.models.run import Run, RunStatus
from shared.schemas.customer import TOPIC_CREATED

# Маппинг enum из БД в реальные имена топиков Kafka
TOPIC_MAP: dict[Topic, str] = {
    Topic.tasks: TOPIC_CREATED,  # "crm.customer.created"
    # Topic.events: "crm.customer.events",
}

BATCH_SIZE = 50
POLL_INTERVAL_SEC = 1.0


def create_producer() -> Producer:
    conf = {
        "bootstrap.servers": "localhost:19092",
        "security.protocol": "PLAINTEXT",
        "acks": "all",  # ждём подтверждения от брокера для надёжности
        "enable.idempotence": True,  # защита от дублей на уровне продюсера Kafka
    }
    return Producer(conf)


async def process_batch(producer: Producer) -> int:
    """Вычитывает пачку из outbox, шлёт в Kafka и обновляет статусы в одной транзакции."""
    async with database.session() as session:
        async with session.begin():
            # 1. Забираем неотправленные записи с пропуском заблокированных другими релеями
            stmt = (
                select(Outbox)
                .where(Outbox.sent_at.is_(None))
                .order_by(Outbox.created_at.asc())
                .limit(BATCH_SIZE)
                .with_for_update(skip_locked=True)
            )
            result = await session.scalars(stmt)
            events = list(result.all())

            if not events:
                return 0

            delivered_ids = []
            delivered_task_ids = []
            delivery_errors: list[str] = []

            for event in events:
                kafka_topic = TOPIC_MAP.get(event.topic)
                if not kafka_topic:
                    logger.warning(f"Неизвестный топик {event.topic} у события {event.id}")
                    continue

                def make_callback(ev=event):
                    def on_delivery(err, msg):
                        if err:
                            logger.error(f"Ошибка доставки события {ev.id}: {err}")
                            delivery_errors.append(str(err))
                        else:
                            delivered_ids.append(ev.id)
                            delivered_task_ids.append(ev.task_id)
                            logger.debug(
                                f"Событие {ev.id} доставлено в {msg.topic()} [{msg.partition()}]"
                            )

                    return on_delivery

                producer.produce(
                    topic=kafka_topic,
                    key=str(event.task_id).encode("utf-8"),
                    value=json.dumps(event.payload).encode("utf-8"),
                    on_delivery=make_callback(),
                )

            # 2. Ждём фактической отправки всей пачки в отдельном потоке, не блокируя asyncio
            await asyncio.to_thread(producer.flush, 10.0)

            if not delivered_ids:
                return 0

            # 3. Помечаем успешно доставленные записи в outbox
            now = datetime.now(timezone.utc)
            await session.execute(
                update(Outbox)
                .where(Outbox.id.in_(delivered_ids))
                .values(sent_at=now)
            )

            # 4. Переводим соответствующие попытки в runs из pending в queued
            await session.execute(
                update(Run)
                .where(
                    Run.task_id.in_(delivered_task_ids),
                    Run.status == RunStatus.pending,
                )
                .values(status=RunStatus.queued)
            )

            logger.info(f"Отправлено событий в Kafka: {len(delivered_ids)}")
            return len(delivered_ids)


async def run_relay() -> None:
    producer = create_producer()
    stop_event = asyncio.Event()

    # Корректная остановка по Ctrl+C / SIGTERM
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # На Windows add_signal_handler поддерживает не все сигналы
            pass

    logger.info("Outbox Relay запущен...")
    try:
        while not stop_event.is_set():
            try:
                processed_count = await process_batch(producer)
                # Если пачка была полная — сразу берём следующую без паузы
                if processed_count < BATCH_SIZE:
                    await asyncio.sleep(POLL_INTERVAL_SEC)
            except KafkaException as exc:
                logger.exception(f"Ошибка Kafka: {exc}")
                await asyncio.sleep(5.0)
            except Exception as exc:
                logger.exception(f"Непредвиденная ошибка в Outbox Relay: {exc}")
                await asyncio.sleep(5.0)
    finally:
        logger.info("Остановка Outbox Relay, сбрасываем буфер Kafka...")
        await asyncio.to_thread(producer.flush, 10.0)
        await database.engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(run_relay())
    except KeyboardInterrupt:
        logger.info("Outbox Relay остановлен вручную.")
