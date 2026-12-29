"""Application settings with strict startup validation for mock safety."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

FORBIDDEN_DB_NAMES = frozenset(
    {
        "postgres",
        "template0",
        "template1",
        "prod",
        "production",
        "scc",
        "scc_prod",
        "main",
    }
)


class SettingsError(RuntimeError):
    """Raised when required configuration is missing or unsafe."""


def _default_handoff_dir() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "scc-handoff"


def _default_storage_root() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "storage"


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    mock_db_url: str
    mock_db_name: str
    source_api_key: str
    storage_root: Path
    handoff_dir: Path
    frontend_origins: tuple[str, ...]
    implemented_stage: int
    app_version: str
    allow_reset: bool
    admin_api_key: str = ""
    auth_enabled: bool = True

    def validate(self) -> None:
        if not self.mock_db_url or not self.mock_db_url.strip():
            raise SettingsError("MOCK_DB_URL must be set")
        if not self.mock_db_name or not self.mock_db_name.strip():
            raise SettingsError("MOCK_DB_NAME must be set")
        db_lower = self.mock_db_name.strip().lower()
        if db_lower in FORBIDDEN_DB_NAMES or "prod" in db_lower:
            raise SettingsError(
                f"MOCK_DB_NAME '{self.mock_db_name}' is not permitted for the mock environment"
            )
        if not self.source_api_key or not self.source_api_key.strip():
            raise SettingsError("SOURCE_API_KEY must be set")
        if self.auth_enabled and (not self.admin_api_key or not self.admin_api_key.strip()):
            raise SettingsError("ADMIN_API_KEY must be set when MOCK_AUTH_ENABLED is true")
        if self.auth_enabled and self.admin_api_key.strip() == self.source_api_key.strip():
            raise SettingsError("ADMIN_API_KEY and SOURCE_API_KEY must be distinct tokens")
        if self.implemented_stage < 1 or self.implemented_stage > 6:
            raise SettingsError("IMPLEMENTED_STAGE must be between 1 and 6")
        if not self.handoff_dir.is_dir():
            raise SettingsError(f"HANDOFF_DIR does not exist: {self.handoff_dir}")
        for origin in self.frontend_origins:
            if origin == "*":
                raise SettingsError("Wildcard CORS origin '*' is not permitted")
        resolved_storage = self.storage_root.resolve()
        if resolved_storage == Path(resolved_storage.anchor):
            raise SettingsError("STORAGE_ROOT cannot be a filesystem root directory")
        if resolved_storage == Path.home().resolve():
            raise SettingsError("STORAGE_ROOT cannot be the user home directory")


def load_settings() -> Settings:
    raw_origins = os.environ.get(
        "FRONTEND_ORIGIN", "http://127.0.0.1:5173,http://localhost:5173"
    )
    origins = tuple(o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip())
    storage_raw = os.environ.get("STORAGE_ROOT")
    handoff_raw = os.environ.get("HANDOFF_DIR")

    settings = Settings(
        mock_db_url=os.environ.get("MOCK_DB_URL", "").strip(),
        mock_db_name=os.environ.get("MOCK_DB_NAME", "scc_mock").strip(),
        source_api_key=os.environ.get("SOURCE_API_KEY", "").strip(),
        admin_api_key=os.environ.get("ADMIN_API_KEY", "").strip(),
        auth_enabled=_parse_bool(os.environ.get("MOCK_AUTH_ENABLED"), default=True),
        storage_root=Path(storage_raw).resolve() if storage_raw else _default_storage_root().resolve(),
        handoff_dir=Path(handoff_raw).resolve() if handoff_raw else _default_handoff_dir().resolve(),
        frontend_origins=origins,
        implemented_stage=int(os.environ.get("IMPLEMENTED_STAGE", "5")),
        app_version=os.environ.get("MOCK_APP_VERSION", "0.5.0"),
        allow_reset=_parse_bool(os.environ.get("MOCK_ENV_ALLOW_RESET"), default=True),
    )
    settings.validate()
    return settings
