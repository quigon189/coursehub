"""Redis-клиент и обёртки.

Две функции по ТЗ:
  * кэш каталога  — ключ courses:all, setex(TTL), get, delete;
  * счётчик просмотров — ключ course:<id>:views, incr.

Клиент создаётся один раз в init_redis() из create_app().
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import redis

from .config import Config

log = logging.getLogger(__name__)

_redis: Optional[redis.Redis] = None

KEY_CATALOG = "courses:all"


def catalog_key() -> str:
    return KEY_CATALOG


def views_key(course_id: int) -> str:
    return f"course:{course_id}:views"


def init_redis(cfg: Config) -> redis.Redis:
    global _redis
    if _redis is not None:
        return _redis
    _redis = redis.Redis(**cfg.redis_kwargs)
    log.info("Redis-клиент создан (host=%s port=%s db=%s)",
             cfg.redis_host, cfg.redis_port, cfg.redis_db)
    return _redis


def get_redis() -> redis.Redis:
    if _redis is None:
        raise RuntimeError("Redis не инициализирован: вызовите init_redis() в create_app()")
    return _redis


# --- кэш каталога -------------------------------------------------------

def cache_get_json(key: str) -> Optional[Any]:
    raw = get_redis().get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        log.warning("Битый JSON в кэше по ключу %s — удаляю", key)
        get_redis().delete(key)
        return None


def cache_set_json(key: str, value: Any, ttl: int) -> None:
    get_redis().setex(key, ttl, json.dumps(value, ensure_ascii=False, default=str))


def cache_delete(key: str) -> None:
    get_redis().delete(key)


# --- счётчик просмотров -------------------------------------------------

def views_incr(course_id: int) -> int:
    return int(get_redis().incr(views_key(course_id)))


def views_get(course_id: int) -> int:
    raw = get_redis().get(views_key(course_id))
    return int(raw) if raw is not None else 0


# --- health -------------------------------------------------------------

def ping(timeout: float = 2.0) -> bool:
    try:
        get_redis().ping()
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("Redis ping failed: %s", exc)
        return False
