import json
import signal

from confluent_kafka import Consumer, KafkaError, Producer
from loguru import logger
from pydantic import ValidationError
from selenium import webdriver
from selenium.common import WebDriverException
from selenium.webdriver.chrome.options import Options

from rpa_worker.exceptions import BusinessException, SystemException
from rpa_worker.handlers.register_customer import register_customer
from rpa_worker.pages import LoginPage
from shared.config import settings
from shared.schemas.customer import CustomerCreated, RegisterResult


def create_driver() -> webdriver.Chrome:
    options = Options()
    # options.add_argument("--headless=new")  # раскомментируйте для работы без окна браузера
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Chrome(options=options)


def create_consumer() -> Consumer:
    conf = {
        "bootstrap.servers": settings.kafka.bootstrap_servers,
        "security.protocol": settings.kafka.security_protocol,
        "group.id": settings.kafka.worker_group_id,
        "auto.offset.reset": settings.kafka.auto_offset_reset,
        "enable.auto.commit": False,  # фиксируем оффсет только после отправки результата
        "max.poll.interval.ms": 300_000,  # до 5 минут на выполнение Selenium-сценария
    }
    return Consumer(conf)


def create_producer() -> Producer:
    conf = {
        "bootstrap.servers": settings.kafka.bootstrap_servers,
        "security.protocol": settings.kafka.security_protocol,
        "acks": settings.kafka.acks,
        "enable.idempotence": settings.kafka.enable_idempotence,
    }
    return Producer(conf)


def process_message(raw_value: bytes, producer: Producer) -> None:
    try:
        data = json.loads(raw_value.decode("utf-8"))
        event = CustomerCreated.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        logger.error(f"Невалидное сообщение, отправляем в DLQ: {exc}")
        producer.produce(topic=settings.kafka.topic_dlq, value=raw_value)
        producer.flush(10.0)
        return

    logger.info(f"Получена задача task_id={event.task_id}, attempt={event.attempt}")
    driver = None

    try:
        driver = create_driver()

        # 1. Авторизация в Dolibarr
        try:
            login_page = LoginPage(driver, settings.dolibarr.base_url)
            login_page.login(
                username=settings.dolibarr.admin_login,
                password=settings.dolibarr.admin_password,
            )
        except WebDriverException as exc:
            raise SystemException(f"Ошибка авторизации в Dolibarr: {exc}") from exc

        # 2. Создание клиента в Dolibarr
        socid = register_customer(driver, settings.dolibarr.base_url, event.customer)

        result = RegisterResult(
            task_id=event.task_id,
            status="registered",
            attempt=event.attempt,
            customer_id=socid,
        )
        target_topic = settings.kafka.topic_registered
        logger.info(f"Задача {event.task_id} выполнена успешно (socid={socid})")

    except BusinessException as exc:
        logger.warning(f"Бизнес-ошибка для task_id={event.task_id}: {exc}")
        result = RegisterResult(
            task_id=event.task_id,
            status="failed",
            attempt=event.attempt,
            error=str(exc),
        )
        target_topic = settings.kafka.topic_failed

    except (SystemException, Exception) as exc:
        logger.exception(f"Системная ошибка при выполнении task_id={event.task_id}: {exc}")
        result = RegisterResult(
            task_id=event.task_id,
            status="error",
            attempt=event.attempt,
            error=str(exc),
        )
        target_topic = settings.kafka.topic_failed

    finally:
        if driver is not None:
            driver.quit()

    # Публикуем итог работы в соответствующий топик Kafka
    producer.produce(
        topic=target_topic,
        key=str(event.task_id).encode("utf-8"),
        value=result.model_dump_json().encode("utf-8"),
    )
    producer.flush(10.0)


def main() -> None:
    consumer = create_consumer()
    producer = create_producer()
    running = True

    def stop_handler(signum, frame):
        nonlocal running
        logger.info("Получен сигнал остановки, завершаем текущую задачу...")
        running = False

    signal.signal(signal.SIGINT, stop_handler)
    signal.signal(signal.SIGTERM, stop_handler)

    consumer.subscribe([settings.kafka.topic_created])
    logger.info(f"RPA Worker запущен (слушает топик: {settings.kafka.topic_created})...")

    try:
        while running:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue

            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                logger.error(f"Ошибка Kafka: {msg.error()}")
                break

            if msg.value():
                process_message(msg.value(), producer)
                consumer.commit(message=msg, asynchronous=False)

    except KeyboardInterrupt:
        logger.info("Остановка воркера вручную...")
    finally:
        producer.flush(10.0)
        consumer.close()


if __name__ == "__main__":
    main()
