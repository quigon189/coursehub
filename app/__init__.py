"""Фабрика приложения CourseHub."""

from __future__ import annotations

import atexit
import logging
import os

from flask import Flask

from . import cache, db
from .config import load_config


def create_app() -> Flask:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    log = logging.getLogger("coursehub")

    app = Flask(__name__)
    cfg = load_config()
    app.config["SECRET_KEY"] = cfg.flask_secret_key
    app.config["APP_CONFIG"] = cfg  # единый объект для роутов/health

    # ленивая инициализация клиентов — не коннектятся при старте
    db.init_pool(cfg)
    cache.init_redis(cfg)
    atexit.register(db.close_pool)

    # blueprint'ы
    from .health import bp as health_bp
    from .routes import bp as routes_bp
    app.register_blueprint(health_bp)
    app.register_blueprint(routes_bp)

    log.info(
        "CourseHub запущен: db=%s:%s/%s redis=%s:%s/%s ttl=%ss",
        cfg.db_host, cfg.db_port, cfg.db_name,
        cfg.redis_host, cfg.redis_port, cfg.redis_db, cfg.cache_ttl,
    )
    return app


def run() -> None:
    """Запуск dev-сервера: python -m app."""
    cfg = load_config()
    app = create_app()
    app.run(host="0.0.0.0", port=cfg.app_port, debug=True)


if __name__ == "__main__":
    run()
