from __future__ import annotations

import io
import os
from pathlib import Path

import pytest
from PIL import Image

from app.config import get_settings
from app.db import init_db


@pytest.fixture()
def app_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    media_dir = data_dir / "media"
    db_path = data_dir / "athar.db"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("ATHAR_DB_PATH", str(db_path))
    monkeypatch.setenv("ATHAR_MEDIA_DIR", str(media_dir))
    monkeypatch.setenv("APP_TIMEZONE", "Asia/Riyadh")
    monkeypatch.setenv("HERMES_TEST_DOUBLE", "0")
    monkeypatch.setenv("ATHAR_SKIP_SEED", "1")
    monkeypatch.delenv("HERMES_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    settings = get_settings()
    init_db(settings)
    return settings


@pytest.fixture()
def client(app_env):
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def make_jpeg(color: tuple[int, int, int] = (80, 90, 100)) -> bytes:
    image = Image.new("RGB", (64, 48), color)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def make_pdf(pages: int = 1) -> bytes:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument.new()
    for _ in range(pages):
        pdf.new_page(240, 320)
    buffer = io.BytesIO()
    pdf.save(buffer)
    pdf.close()
    return buffer.getvalue()
