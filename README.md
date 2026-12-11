# CourseHub

Учебное веб-приложение «система онлайн-курсов» на Python/Flask.
Артефакт для практики по сетевым технологиям: один и тот же код
запускается вручную в Docker, через Docker Compose и нативно на ВМ
под управлением Ansible.

## Стек

- Python 3.11+, Flask 3 (sync), gunicorn
- PostgreSQL 15+, psycopg 3 (без ORM)
- Redis 7 (кэш каталога + счётчик просмотров)
- Bootstrap 5 (локальная копия, без CDN)

## Функциональность

- Каталог курсов (кэш в Redis, TTL из `CACHE_TTL`)
- Карточка курса со счётчиком просмотров (Redis `INCR`)
- Запись на курс (форма, без аутентификации)
- Добавление курса (форма, без авторизации)
- `/health` — JSON-проверка БД и Redis (используется в Docker
  healthcheck и Ansible-верификации)
- `/stats` — отладочная страница: `INFO` от Redis, ключи `courses:*`,
  источник последнего ответа каталога (cache/db)

| Метод | URL | Назначение |
|-------|-----|-----------|
| GET   | `/` | Каталог курсов (cache → db) |
| GET   | `/courses/<id>` | Карточка курса + `INCR` счётчика |
| GET   | `/courses/add` | Форма добавления курса |
| POST  | `/courses/add` | Создание курса, инвалидация `courses:all` |
| GET   | `/courses/<id>/enroll` | Форма записи |
| POST  | `/courses/<id>/enroll` | Запись, инвалидация `courses:all` |
| GET   | `/health` | JSON, 200 или 503 |
| GET   | `/stats` | Отладка |

## Быстрый старт (локально, без Docker)

Для разработки достаточно нативных PostgreSQL и Redis на `localhost`.

```bash
# 1) окружение и зависимости
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2) поднять PostgreSQL и Redis (пример: локальные сервисы или контейнеры)
#    главное — чтобы на localhost:5432 и localhost:6379 что-то отвечало
psql -U coursehub -d coursehub -f sql/init.sql    # один раз, на пустой БД

# 3) конфигурация
cp .env.example .env
# при необходимости поправь DB_PASSWORD, FLASK_SECRET_KEY

# 4) dev-сервер, только локальный запуск
flask --app wsgi:app --debug run -p 8000
# → http://127.0.0.1:8000/

# или прод-режим gunicorn (как должно быть в заданиях)
gunicorn --bind 0.0.0.0:8000 --workers 2 wsgi:app
