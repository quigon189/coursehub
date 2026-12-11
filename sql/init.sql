-- Схема CourseHub. Выполняется один раз при первичной инициализации
-- пустого data-каталога образа postgres.

CREATE TABLE IF NOT EXISTS courses (
    id             SERIAL PRIMARY KEY,
    title          VARCHAR(200) NOT NULL,
    description    TEXT,
    instructor     VARCHAR(100) NOT NULL,
    level          VARCHAR(20)  NOT NULL DEFAULT 'beginner',
    duration_hours INT          NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS enrollments (
    id            SERIAL PRIMARY KEY,
    course_id     INT          NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    student_name  VARCHAR(100) NOT NULL,
    student_email VARCHAR(200) NOT NULL,
    enrolled_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_enrollments_course ON enrollments(course_id);

-- Seed-данные. Простой INSERT: файл выполняется один раз на пустом томе.
-- Повторный запуск на существующей БД не предусмотрен — это учебный стенд.
INSERT INTO courses (title, description, instructor, level, duration_hours) VALUES
    ('Основы Linux для системного администратора',
     'Базовые команды, файловая система, права доступа и управление процессами в Linux.',
     'Иванов Алексей Петрович', 'beginner', 24),
    ('Сетевое администрирование: от IP до BGP',
     'Модель OSI на практике, маршрутизация, коммутация и основы динамических протоколов.',
     'Смирнова Ольга Викторовна', 'intermediate', 40),
    ('Docker и контейнеризация',
     'Образы, контейнеры, тома и сети Docker; от Dockerfile до многоконтейнерных приложений.',
     'Кузнецов Дмитрий Сергеевич', 'intermediate', 16),
    ('Ansible: инфраструктура как код',
     'Инвентарь, плейбуки, роли и идемпотентность. Управление конфигурацией без агентов.',
     'Петрова Мария Андреевна', 'intermediate', 20),
    ('PostgreSQL: администрирование и оптимизация',
     'Планировщик, индексы, VACUUM, репликация и типичные причины деградации запросов.',
     'Фёдоров Николай Игоревич', 'advanced', 32),
    ('Мониторинг и логирование в Linux',
     'Сбор и анализ метрик и логов: journald, syslog, Prometheus, Grafana, Loki.',
     'Соколова Екатерина Дмитриевна', 'intermediate', 24);
