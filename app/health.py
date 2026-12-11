"""/health и /stats."""

from __future__ import annotations

import logging

from flask import Blueprint, current_app, jsonify, render_template

from . import cache, db

bp = Blueprint("health", __name__)
log = logging.getLogger(__name__)

KEY_LAST_SOURCE = "catalog:last_source"


@bp.get("/health")
def health():
    db_ok = db.ping(timeout=2.0)
    redis_ok = cache.ping(timeout=2.0)
    payload = {
        "status": "ok" if (db_ok and redis_ok) else "fail",
        "database": "ok" if db_ok else "fail",
        "redis": "ok" if redis_ok else "fail",
    }
    code = 200 if (db_ok and redis_ok) else 503
    return jsonify(payload), code


@bp.get("/stats")
def stats():
    cfg = current_app.config["APP_CONFIG"]
    r = cache.get_redis()

    info_view = {}
    keys: list[str] = []
    last_source: Optional[str] = None
    errors: list[str] = []

    # сначала честно проверим Redis — дальше идём только если он жив
    redis_ok = cache.ping(timeout=2.0)
    if redis_ok:
        try:
            info_raw = r.info()
            info_view = {
                "redis_version": info_raw.get("redis_version"),
                "uptime_in_seconds": info_raw.get("uptime_in_seconds"),
                "connected_clients": info_raw.get("connected_clients"),
                "used_memory_human": info_raw.get("used_memory_human"),
                "total_commands_processed": info_raw.get("total_commands_processed"),
                "keyspace_hits": info_raw.get("keyspace_hits"),
                "keyspace_misses": info_raw.get("keyspace_misses"),
                "db0": info_raw.get("db0"),
            }
            keys = sorted(r.keys("courses:*") + r.keys("course:*"))
            last_source = r.get(KEY_LAST_SOURCE)
        except Exception as exc:  # noqa: BLE001
            log.warning("/stats redis error: %s", exc)
            errors.append(f"redis: {exc}")
            redis_ok = False

    db_ok = db.ping(timeout=2.0)

    return render_template(
        "stats.html",
        config=cfg,
        info=info_view,
        keys=keys,
        last_source=last_source,
        db_ok=db_ok,
        redis_ok=redis_ok,
        errors=errors,
    )
