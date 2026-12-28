"""Pytest fixtures for real PostgreSQL Stage 01 integration tests."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.main import create_app
from app.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
HANDOFF_DIR = REPO_ROOT / "scc-handoff"


def _get_test_db_url() -> str:
    url = os.environ.get("TEST_MOCK_DB_URL") or os.environ.get("MOCK_DB_URL")
    if not url:
        pytest.fail(
            "Real PostgreSQL is required for Stage 01 tests. "
            "Set TEST_MOCK_DB_URL (or MOCK_DB_URL) pointing to a disposable mock DB."
        )
    return url


def _get_test_db_name() -> str:
    return os.environ.get("TEST_MOCK_DB_NAME") or os.environ.get("MOCK_DB_NAME") or "scc_mock"


@pytest.fixture(scope="session")
def test_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    db_url = _get_test_db_url()
    db_name = _get_test_db_name()
    source_key = os.environ.get("SOURCE_API_KEY", "test-source-key-stage01-only")
    admin_key = os.environ.get("ADMIN_API_KEY", "test-admin-key-stage01-only")
    if source_key == admin_key:
        admin_key = f"{admin_key}-admin"
    storage_root = tmp_path_factory.mktemp("kaw_mock_storage")
    settings = Settings(
        mock_db_url=db_url,
        mock_db_name=db_name,
        source_api_key=source_key,
        admin_api_key=admin_key,
        storage_root=storage_root.resolve(),
        handoff_dir=HANDOFF_DIR.resolve(),
        frontend_origins=("http://127.0.0.1:5173",),
        implemented_stage=5,
        app_version="0.5.0",
        allow_reset=True,
    )
    settings.validate()
    return settings


@pytest.fixture(scope="session")
def migrated_engine(test_settings: Settings) -> Iterator[Engine]:
    """Ensure clean empty PostgreSQL upgrade via Alembic 001_core -> 002_goods."""
    os.environ["MOCK_DB_URL"] = test_settings.mock_db_url
    os.environ["HANDOFF_DIR"] = str(test_settings.handoff_dir)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_settings.mock_db_url.replace("%", "%%"))

    # Start from a guaranteed empty schema state on the disposable test DB
    engine = create_engine(test_settings.mock_db_url, future=True)
    with engine.begin() as conn:
        current_db = conn.execute(text("SELECT current_database()")).scalar_one()
        assert current_db == test_settings.mock_db_name, (
            f"Refusing to run destructive test fixture on '{current_db}' != '{test_settings.mock_db_name}'"
        )
        command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="function")
def client(test_settings: Settings, migrated_engine: Engine) -> Iterator[TestClient]:
    """FastAPI TestClient backed by real migrated PostgreSQL; resets to EMPTY after if active."""
    app = create_app(test_settings)
    with TestClient(app) as tc:
        yield tc
