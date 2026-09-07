"""Общая обвязка тестов.

Тесты идут против настоящего Postgres, а не SQLite: схема опирается
на нативные enum-типы и gen_random_uuid(), и на SQLite она просто не
соберётся. Проверять надо то, что поедет в бой.
"""

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://ktt:ktt@localhost:5433/ktt")

from app.core.db import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

TEST_DB_URL = os.environ["DATABASE_URL"] + "_test"


@pytest.fixture(scope="session")
def engine():
    admin_url = os.environ["DATABASE_URL"]
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    db_name = TEST_DB_URL.rsplit("/", 1)[-1]
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    admin.dispose()

    eng = create_engine(TEST_DB_URL)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    """Каждый тест — своя транзакция с откатом: тесты не видят друг друга."""
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autoflush=False)()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def student_payload():
    """Уникальный телефон на каждый вызов: телефон — уникальный ключ."""
    tail = uuid.uuid4().int % 10_000_000
    return {
        "full_name": "Тестов Тест",
        "phone": f"+7701{tail:07d}",
        "password": "parol12345",
        "birth_date": "2000-03-14",
        "consent": True,
    }
