from __future__ import annotations

import mimetypes
from pathlib import Path

import httpx

from .config import Settings, get_settings

OPENAI_TRANSCRIPTIONS_URL = "https://api.openai.com/v1/audio/transcriptions"
MAX_TRANSCRIBE_BYTES = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {".flac", ".m4a", ".mp3", ".mp4", ".mpeg", ".mpga", ".ogg", ".wav", ".webm"}


class TranscribeError(ValueError):
    pass


def _guess_mime(filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    if mime and mime.startswith("audio/"):
        return mime
    ext = Path(filename or "").suffix.lower()
    fallback = {
        ".webm": "audio/webm",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".mpeg": "audio/mpeg",
        ".mpga": "audio/mpeg",
        ".ogg": "audio/ogg",
        ".flac": "audio/flac",
    }
    return fallback.get(ext, "application/octet-stream")


def validate_audio_upload(data: bytes, filename: str) -> tuple[str, str]:
    if not data:
        raise TranscribeError("Recording is empty")
    if len(data) > MAX_TRANSCRIBE_BYTES:
        raise TranscribeError("Recording is larger than 25 MB")
    name = Path(filename or "recording.webm").name
    ext = Path(name).suffix.lower()
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise TranscribeError("Use a supported audio format (webm, wav, mp3, m4a, …)")
    return name, _guess_mime(name)


async def transcribe_audio(
    data: bytes,
    filename: str,
    settings: Settings | None = None,
) -> dict[str, str]:
    settings = settings or get_settings()
    if not settings.openai_configured:
        raise TranscribeError("Voice input needs OPENAI_API_KEY in .env and a restarted API.")
    safe_name, mime = validate_audio_upload(data, filename)
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    files = {"file": (safe_name, data, mime)}
    form = {"model": settings.openai_transcribe_model, "response_format": "json"}
    timeout = httpx.Timeout(120.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            OPENAI_TRANSCRIPTIONS_URL,
            headers=headers,
            data=form,
            files=files,
        )
    if response.status_code >= 400:
        detail = response.text[:400].strip() or f"HTTP {response.status_code}"
        raise TranscribeError(f"Transcription failed: {detail}")
    payload = response.json()
    text = str(payload.get("text") or "").strip()
    if not text:
        raise TranscribeError("No speech was detected in the recording.")
    return {"text": text, "model": settings.openai_transcribe_model}