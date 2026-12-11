"""Redis-клиент и обёртки.

Две функции по ТЗ:
  * кэш каталога  — ключ courses:all, setex(TTL), get, delete;
  * счётчик просмотров — ключ course:<id>:views, incr.

Плюс предохранитель: после первой ошибки Redis считаем его лежащим
COOLDOWN секунд, чтобы не платить по 2с таймаута за каждый вызов внутри
одной страницы. Через COOLDOWN — новая реальная попытка.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

import redis

from .config import Config

log = logging.getLogger(__name__)

_redis: Optional[redis.Redis] = None

KEY_CATALOG = "courses:all"

# --- circuit breaker ----------------------------------------------------

_DOWN_UNTIL = 0.0
_COOLDOWN = 5.0


def _is_down() -> bool:
    return time.monotonic() < _DOWN_UNTIL


def _mark_down(exc: Exception) -> None:
    global _DOWN_UNTIL
    _DOWN_UNTIL = time.monotonic() + _COOLDOWN
    log.warning("Redis недоступен — короткое замыкание %ss: %s", _COOLDOWN, exc)


# --- init / accessors ---------------------------------------------------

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


def catalog_key() -> str:
    return KEY_CATALOG


def views_key(course_id: int) -> str:
    return f"course:{course_id}:views"


# --- кэш каталога -------------------------------------------------------

def cache_get_json(key: str) -> Optional[Any]:
    if _is_down():
        return None
    try:
        raw = get_redis().get(key)
    except redis.RedisError as exc:
        _mark_down(exc)
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        log.warning("Битый JSON в кэше по ключу %s — удаляю", key)
        try:
            get_redis().delete(key)
        except redis.RedisError as exc:
            _mark_down(exc)
        return None


def cache_set_json(key: str, value: Any, ttl: int) -> None:
    if _is_down():
        return
    try:
        get_redis().setex(key, ttl, json.dumps(value, ensure_ascii=False, default=str))
    except redis.RedisError as exc:
        _mark_down(exc)


def cache_delete(key: str) -> None:
    if _is_down():
        return
    try:
        get_redis().delete(key)
    except redis.RedisError as exc:
        _mark_down(exc)


# --- простые строки (catalog:last_source) -------------------------------

def cache_set_string(key: str, value: str) -> None:
    if _is_down():
        return
    try:
        get_redis().set(key, value)
    except redis.RedisError as exc:
        _mark_down(exc)


def cache_get_string(key: str) -> Optional[str]:
    if _is_down():
        return None
    try:
        return get_redis().get(key)
    except redis.RedisError as exc:
        _mark_down(exc)
        return None


# --- счётчик просмотров -------------------------------------------------

def views_incr(course_id: int) -> int:
    if _is_down():
        return 0
    try:
        return int(get_redis().incr(views_key(course_id)))
    except redis.RedisError as exc:
        _mark_down(exc)
        return 0


def views_get(course_id: int) -> int:
    if _is_down():
        return 0
    try:
        raw = get_redis().get(views_key(course_id))
        return int(raw) if raw is not None else 0
    except redis.RedisError as exc:
        _mark_down(exc)
        return 0


# --- health -------------------------------------------------------------

def ping(timeout: float = 2.0) -> bool:
    """Всегда реально проверяет Redis — предохранитель здесь не нужен."""
    try:
        get_redis().ping()
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("Redis ping failed: %s", exc)
        return False
