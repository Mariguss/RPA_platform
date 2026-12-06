from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

BASE_DIR = Path(__file__).parent.parent
SQLITE_DB_PATH = str(BASE_DIR / "db.sqlite3")


class RunSettings(BaseModel):
    host: str = "127.0.0.5"
    port: int = 8005


class DatabaseSettings(BaseModel):
    url: str = f"sqlite+aiosqlite:///{SQLITE_DB_PATH}"
    db_name: str | None = None
    db_user: str | None = None
    db_password: str | None = None
    echo: bool = False

    naming_convention: dict[str, str] = {
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }

class KafkaSettings(BaseModel):
    bootstrap_servers: str = "localhost:19092"
    security_protocol: str = "PLAINTEXT"

    # Настройки продюсера (для outbox-relay и rpa-worker)
    acks: str = "all"
    enable_idempotence: bool = True

    # Настройки консьюмера (для rpa-worker и result-consumer)
    auto_offset_reset: str = "earliest"
    enable_auto_commit: bool = False
    worker_group_id: str = "rpa-worker-group"
    result_consumer_group_id: str = "result-consumer-group"

    # Топики
    topic_created: str = "crm.customer.created"
    topic_registered: str = "crm.customer.registered"
    topic_failed: str = "crm.customer.failed"
    topic_dlq: str = "crm.customer.dlq"

class DolibarrSettings(BaseModel):
    base_url: str = "http://localhost:8888"
    admin_login: str = "admin"
    admin_password: str = "admin"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env.template", BASE_DIR / ".env"),
        case_sensitive=False,
        env_nested_delimiter="__",
        env_prefix="APP_CONFIG__",
    )

    run: RunSettings = RunSettings()
    db: DatabaseSettings = DatabaseSettings()
    kafka: KafkaSettings = KafkaSettings()
    dolibarr: DolibarrSettings = DolibarrSettings()


settings = Settings()
