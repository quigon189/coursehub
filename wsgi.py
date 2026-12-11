"""WSGI-точка входа для gunicorn: gunicorn --bind 0.0.0.0:8000 --workers 2 wsgi:app"""

from app import create_app

app = create_app()
