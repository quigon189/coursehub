"""Пул соединений PostgreSQL и хелперы для запросов.

Пул создаётся лениво (open=False) и открывается при первом обращении.
Это позволяет приложению стартовать даже при недоступной БД —
/health тогда честно покажет database: fail, а не упадёт на старте.

Все SQL-запросы в routes.py выполняются через эти хелперы и только
с параметризацией %s — никакой конкатенации.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Optional, Sequence

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Config

log = logging.getLogger(__name__)

# Глобальный пул на процесс. Инициализируется в init_pool() из create_app().
_pool: Optional[ConnectionPool] = None
_pool_lock = threading.Lock()


def init_pool(cfg: Config) -> ConnectionPool:
    """Создать пул (не открывая соединения) и сохранить в модуле."""
    global _pool
    if _pool is not None:
        return _pool
    _pool = ConnectionPool(
        kwargs={**cfg.db_kwargs, "row_factory": dict_row},
        min_size=1,
        max_size=5,
        open=False,          # не коннектимся при старте
        timeout=2.0,         # ожидание свободного соединения из пула
        name="coursehub",
    )
    log.info("Пул PostgreSQL создан (host=%s port=%s db=%s)",
             cfg.db_host, cfg.db_port, cfg.db_name)
    return _pool


def get_pool() -> ConnectionPool:
    if _pool is None:
        raise RuntimeError("Пул не инициализирован: вызовите init_pool() в create_app()")
    
    # Быстрая проверка без блокировки
    if _pool._closed:  # либо через публичное свойство _pool.closed (в psycopg_pool >= 3.2)
        with _pool_lock:
            if _pool._closed:
                _pool.open()
                
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


# --- хелперы запросов ---------------------------------------------------

def query_all(sql: str, params: Sequence[Any] = ()) -> list[dict]:
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def query_one(sql: str, params: Sequence[Any] = ()) -> Optional[dict]:
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def execute(sql: str, params: Sequence[Any] = ()) -> Optional[dict]:
    """Выполнить INSERT/UPDATE/DELETE. Возвращает RETURNING-строку, если есть."""
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description is not None:
                return cur.fetchone()
            return None


# --- health -------------------------------------------------------------

def ping(timeout: float = 2.0) -> bool:
    """SELECT 1 с таймаутом. Используется только в /health."""
    try:
        with get_pool().connection(timeout=timeout) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return True
    except Exception as exc:  # noqa: BLE001 — health не должен падать
        log.warning("PostgreSQL ping failed: %s", exc)
        return False
