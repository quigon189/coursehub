"""Роуты CourseHub. Полная реализация — следующим шагом."""

from flask import Blueprint, redirect, url_for

bp = Blueprint("routes", __name__)


@bp.get("/")
def index():
    # временная заглушка до реализации каталога
    return redirect(url_for("health.stats"))

@bp.get("/courses/add")
def add_course():
    return "TODO: add_course"
