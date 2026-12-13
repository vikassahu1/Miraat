from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, inspect, make_url, text

from tests.conftest import BACKEND_DIR

NEW_TABLES = {
    "users",
    "sessions",
    "turns",
    "decisions",
    "questionnaire_responses",
    "results",
    "idempotency_keys",
}
V2_TABLES = {"user_info", "test_history"}
INITIAL_REVISION = "5eec2734ccb3"


@pytest.fixture
def empty_database(postgres_url, monkeypatch):
    """A throwaway database, so downgrading never touches real data."""
    name = f"miraat_test_{uuid4().hex}"
    server = create_engine(postgres_url, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = make_url(postgres_url).set(database=name).render_as_string(hide_password=False)

    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("GEMINI_API_KEY", "unused")
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    from app.settings import get_settings

    get_settings.cache_clear()
    engine = create_engine(url)
    yield engine
    engine.dispose()
    get_settings.cache_clear()
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name}"))
    server.dispose()


@pytest.fixture
def alembic_config():
    return Config(BACKEND_DIR / "alembic.ini")


def test_upgrade_then_downgrade(empty_database, alembic_config):
    command.upgrade(alembic_config, "head")
    assert set(inspect(empty_database).get_table_names()) == NEW_TABLES | {"alembic_version"}
    # Fails if the models and the migration have drifted apart.
    command.check(alembic_config)

    command.downgrade(alembic_config, "base")
    assert set(inspect(empty_database).get_table_names()) == {"alembic_version"}
    assert inspect(empty_database).get_enums() == []


def test_initial_migration_keeps_existing_v2_rows(empty_database, alembic_config):
    with empty_database.begin() as connection:
        connection.execute(text("CREATE TABLE user_info (name VARCHAR PRIMARY KEY)"))
        connection.execute(text("INSERT INTO user_info (name) VALUES ('existing')"))

    command.upgrade(alembic_config, INITIAL_REVISION)

    with empty_database.connect() as connection:
        assert connection.scalar(text("SELECT name FROM user_info")) == "existing"


def test_v2_tables_are_dropped_and_come_back_on_downgrade(empty_database, alembic_config):
    command.upgrade(alembic_config, INITIAL_REVISION)
    assert V2_TABLES <= set(inspect(empty_database).get_table_names())

    command.upgrade(alembic_config, "head")
    assert not V2_TABLES & set(inspect(empty_database).get_table_names())

    command.downgrade(alembic_config, INITIAL_REVISION)
    assert V2_TABLES <= set(inspect(empty_database).get_table_names())


def test_state_enum_and_cascade(empty_database, alembic_config):
    command.upgrade(alembic_config, "head")

    (enum,) = inspect(empty_database).get_enums()
    assert enum["labels"] == [
        "consent",
        "intake",
        "refine",
        "instrument",
        "report",
        "crisis",
        "out_of_scope",
        "abandoned",
    ]
    user_id, session_id = uuid4(), uuid4()
    with empty_database.begin() as connection:
        connection.execute(
            text("INSERT INTO users (id, email, password_hash) VALUES (:id, 'a@example.com', 'x')"),
            {"id": user_id},
        )
        connection.execute(
            text(
                "INSERT INTO sessions (id, user_id, state, version, turn_count, belief, expires_at)"
                " VALUES (:id, :user_id, 'consent', 1, 0, '{}', now())"
            ),
            {"id": session_id, "user_id": user_id},
        )
        connection.execute(
            text(
                "INSERT INTO turns (id, session_id, turn_no, role, content_enc, key_id)"
                " VALUES (:id, :session_id, 1, 'user', 'x', 'k')"
            ),
            {"id": uuid4(), "session_id": session_id},
        )
        connection.execute(text("DELETE FROM users"))
        assert connection.scalar(text("SELECT count(*) FROM sessions")) == 0
        assert connection.scalar(text("SELECT count(*) FROM turns")) == 0
