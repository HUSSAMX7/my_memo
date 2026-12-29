import asyncio

import pytest

from app.config import get_settings
from app.transcribe import TranscribeError, transcribe_audio


def test_transcribe_requires_openai(app_env):
    with pytest.raises(TranscribeError, match="OPENAI_API_KEY"):
        asyncio.run(transcribe_audio(b"data", "x.webm", app_env))


def test_transcribe_returns_text(app_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    settings = get_settings()

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"text": "  hello world  "}

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return FakeResponse()

    monkeypatch.setattr("app.transcribe.httpx.AsyncClient", FakeClient)

    result = asyncio.run(transcribe_audio(b"\x00\x01", "note.webm", settings))
    assert result == {"text": "hello world", "model": "gpt-transcribe"}


def test_transcribe_endpoint_requires_key(client):
    response = client.post(
        "/api/transcribe",
        files={"file": ("note.webm", b"abc", "audio/webm")},
    )
    assert response.status_code == 400
    assert "OPENAI_API_KEY" in response.json()["detail"]