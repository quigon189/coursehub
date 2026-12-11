"""Конфигурация приложения.

Единственная точка чтения переменных окружения. Никаких хардкодов
хостов вне этого модуля — остальной код берёт значения из Config.

В контейнере .env отсутствует, load_dotenv() тихо ничего не делает,
а переменные приходят из среды (docker run -e, compose environment, systemd).
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# silent-fail: если .env нет — просто False, без исключения.
load_dotenv()


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(
            f"Переменная окружения {name} должна быть целым числом, получено: {raw!r}"
        ) from exc


@dataclass(frozen=True)
class Config:
    # Flask
    flask_secret_key: str
    app_port: int

    # PostgreSQL
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str

    # Redis
    redis_host: str
    redis_port: int
    redis_db: int
    redis_password: str
    cache_ttl: int

    @property
    def db_kwargs(self) -> dict:
        """kwargs для psycopg.connect() / ConnectionPool()."""
        return {
            "host": self.db_host,
            "port": self.db_port,
            "dbname": self.db_name,
            "user": self.db_user,
            "password": self.db_password,
        }

    @property
    def redis_kwargs(self) -> dict:
        """kwargs для redis.Redis()."""
        return {
            "host": self.redis_host,
            "port": self.redis_port,
            "db": self.redis_db,
            "password": self.redis_password or None,
            "decode_responses": True,
            "socket_timeout": 2,
            "socket_connect_timeout": 2,
        }


def load_config() -> Config:
    """Собрать Config из os.environ.

    Значения по умолчанию — только для локальной разработки на
    localhost. В контейнерах все DB_* и REDIS_* задаются снаружи.
    """
    return Config(
        flask_secret_key=os.environ.get("FLASK_SECRET_KEY", "dev-not-secret"),
        app_port=_env_int("APP_PORT", 8000),
        db_host=os.environ.get("DB_HOST", "localhost"),
        db_port=_env_int("DB_PORT", 5432),
        db_name=os.environ.get("DB_NAME", "coursehub"),
        db_user=os.environ.get("DB_USER", "coursehub"),
        db_password=os.environ.get("DB_PASSWORD", "change-me"),
        redis_host=os.environ.get("REDIS_HOST", "localhost"),
        redis_port=_env_int("REDIS_PORT", 6379),
        redis_db=_env_int("REDIS_DB", 0),
        redis_password=os.environ.get("REDIS_PASSWORD", ""),
        cache_ttl=_env_int("CACHE_TTL", 300),
    )
