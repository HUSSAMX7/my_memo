from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(ROOT_DIR / ".env")


def _abs_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path.resolve()


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    timezone: str
    data_dir: Path
    db_path: Path
    media_dir: Path
    hermes_base_url: str
    hermes_api_key: str
    hermes_model: str
    hermes_test_double: bool
    openai_api_key: str
    openai_model: str
    openai_transcribe_model: str
    prompt_path: Path

    @property
    def hermes_configured(self) -> bool:
        return bool(self.hermes_base_url and self.hermes_api_key)

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key)


def get_settings() -> Settings:
    data_dir = _abs_path(os.environ.get("DATA_DIR", str(ROOT_DIR / "data")))
    db_override = os.environ.get("ATHAR_DB_PATH")
    media_override = os.environ.get("ATHAR_MEDIA_DIR")
    return Settings(
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=int(os.environ.get("APP_PORT", "8000")),
        timezone=os.environ.get("APP_TIMEZONE", "Asia/Riyadh"),
        data_dir=data_dir,
        db_path=_abs_path(db_override) if db_override else data_dir / "athar.db",
        media_dir=_abs_path(media_override) if media_override else data_dir / "media",
        hermes_base_url=os.environ.get("HERMES_BASE_URL", "http://127.0.0.1:8642/v1").rstrip("/"),
        hermes_api_key=os.environ.get("HERMES_API_KEY", "").strip(),
        hermes_model=os.environ.get("HERMES_MODEL", "hermes-agent"),
        hermes_test_double=os.environ.get("HERMES_TEST_DOUBLE", "").strip() in {"1", "true", "yes"},
        openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        openai_transcribe_model=os.environ.get("OPENAI_TRANSCRIBE_MODEL", "gpt-transcribe").strip()
        or "gpt-transcribe",
        prompt_path=ROOT_DIR / "prompts" / "athar-memory-assistant.v1.md",
    )
