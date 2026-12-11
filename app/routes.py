"""Роуты CourseHub."""

from __future__ import annotations

import logging

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from . import cache, db

bp = Blueprint("routes", __name__)
log = logging.getLogger(__name__)

KEY_LAST_SOURCE = "catalog:last_source"
LEVELS = ("beginner", "intermediate", "advanced")


# --- вспомогательное ----------------------------------------------------

def _mark_source(source: str) -> None:
    cache.cache_set_string(KEY_LAST_SOURCE, source)


def _invalidate_catalog() -> None:
    try:
        cache.cache_delete(cache.catalog_key())
    except Exception as exc:  # noqa: BLE001
        log.warning("Не удалось инвалидировать %s: %s", cache.catalog_key(), exc)


def _get_catalog() -> tuple[list[dict], str]:
    """Вернуть (курсы, источник). Источник: 'cache' или 'db'."""
    cfg = current_app.config["APP_CONFIG"]

    # 1) пробуем кэш
    try:
        cached = cache.cache_get_json(cache.catalog_key())
        if cached is not None:
            _mark_source("cache")
            return cached, "cache"
    except Exception as exc:  # noqa: BLE001
        log.warning("cache read failed: %s", exc)

    # 2) промах или ошибка Redis — читаем из БД
    rows = db.query_all(
        "SELECT id, title, description, instructor, level, duration_hours, created_at "
        "FROM courses ORDER BY id"
    )

    try:
        cache.cache_set_json(cache.catalog_key(), rows, ttl=cfg.cache_ttl)
    except Exception as exc:  # noqa: BLE001
        log.warning("cache write failed: %s", exc)

    _mark_source("db")
    return rows, "db"


# --- каталог и карточка -------------------------------------------------

@bp.get("/")
def index():
    try:
        courses, source = _get_catalog()
    except Exception as exc:  # noqa: BLE001
        log.exception("Каталог недоступен")
        return (
            render_template(
                "error.html",
                message="База данных недоступна",
                hint="Проверь DB_HOST / DB_PORT / DB_NAME и что контейнер БД запущен.",
                details=str(exc),
            ),
            503,
        )
    return render_template("index.html", courses=courses, source=source)


@bp.get("/courses/<int:course_id>")
def course_detail(course_id: int):
    course = db.query_one(
        "SELECT id, title, description, instructor, level, duration_hours, created_at "
        "FROM courses WHERE id = %s",
        (course_id,),
    )
    if course is None:
        abort(404)

    views = 0
    try:
        views = cache.views_incr(course_id)
    except Exception as exc:  # noqa: BLE001
        log.warning("views_incr failed for course %s: %s", course_id, exc)

    enrollments = db.query_all(
        "SELECT student_name, student_email, enrolled_at "
        "FROM enrollments WHERE course_id = %s "
        "ORDER BY enrolled_at DESC",
        (course_id,),
    )

    return render_template(
        "course_detail.html",
        course=course,
        views=views,
        enrolled=len(enrollments),
        enrollments=enrollments,
    )

# --- добавление курса ---------------------------------------------------

@bp.route("/courses/add", methods=["GET", "POST"])
def add_course():
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        instructor = (request.form.get("instructor") or "").strip()
        description = (request.form.get("description") or "").strip() or None
        level = request.form.get("level") or "beginner"
        duration_raw = (request.form.get("duration_hours") or "0").strip()

        errors: list[str] = []
        if not title:
            errors.append("Название обязательно")
        if not instructor:
            errors.append("Инструктор обязателен")
        if level not in LEVELS:
            errors.append("Недопустимый уровень")
        try:
            duration = int(duration_raw)
            if duration < 0:
                errors.append("Длительность не может быть отрицательной")
        except ValueError:
            errors.append("Длительность должна быть целым числом")
            duration = 0

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("add_course.html", form=request.form), 400

        new = db.execute(
            "INSERT INTO courses (title, description, instructor, level, duration_hours) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (title, description, instructor, level, duration),
        )
        _invalidate_catalog()
        flash(f"Курс «{title}» добавлен", "success")
        return redirect(url_for("routes.course_detail", course_id=new["id"]))

    return render_template("add_course.html", form={})


# --- запись на курс -----------------------------------------------------

@bp.route("/courses/<int:course_id>/enroll", methods=["GET", "POST"])
def enroll(course_id: int):
    course = db.query_one(
        "SELECT id, title FROM courses WHERE id = %s", (course_id,)
    )
    if course is None:
        abort(404)

    if request.method == "POST":
        name = (request.form.get("student_name") or "").strip()
        email = (request.form.get("student_email") or "").strip()

        errors: list[str] = []
        if not name:
            errors.append("Имя обязательно")
        if not email or "@" not in email:
            errors.append("Email обязателен и должен содержать @")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("enroll.html", course=course, form=request.form), 400

        db.execute(
            "INSERT INTO enrollments (course_id, student_name, student_email) "
            "VALUES (%s, %s, %s)",
            (course_id, name, email),
        )
        _invalidate_catalog()
        flash(f"Запись на курс «{course['title']}» оформлена", "success")
        return redirect(url_for("routes.course_detail", course_id=course_id))

    return render_template("enroll.html", course=course, form={})
