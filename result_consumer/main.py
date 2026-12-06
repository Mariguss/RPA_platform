import asyncio
import logging
import signal

from shared.config import settings
from shared.database import database  # проверьте путь к фабрике сессий
from result_consumer.consumer import consume_results_loop

# Настраиваем вывод логов в консоль, чтобы видеть каждое сообщение
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

async def main():
    stop_event = asyncio.Event()

    # Красивая остановка по Ctrl+C (SIGINT / SIGTERM)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # На Windows add_signal_handler не поддерживается, там сработает KeyboardInterrupt
            pass

    try:
        await consume_results_loop(
            bootstrap_servers=settings.kafka.bootstrap_servers,  # проверьте имя поля в settings
            session_maker=database.session,
            stop_event=stop_event,
        )
    except KeyboardInterrupt:
        stop_event.set()

if __name__ == "__main__":
    asyncio.run(main())
