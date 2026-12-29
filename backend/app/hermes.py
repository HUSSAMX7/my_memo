from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .config import Settings, get_settings
from .dates import today_in_timezone
from .service import create_memory, search_memories


class HermesError(RuntimeError):
    pass


def load_prompt(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    if settings.prompt_path.is_file():
        return settings.prompt_path.read_text(encoding="utf-8")
    return "You are ATHAR's personal memory assistant."


async def hermes_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    if settings.hermes_test_double:
        return {
            "configured": True,
            "available": True,
            "mode": "test-double",
            "detail": "Hermes test double is enabled for automated tests only.",
            "model": "test-double",
            "base_url": None,
        }
    if not settings.hermes_configured:
        return {
            "configured": False,
            "available": False,
            "mode": "unconfigured",
            "detail": (
                "Hermes is not configured. Set HERMES_BASE_URL and HERMES_API_KEY "
                "in .env, then start the Hermes gateway. See the README."
            ),
            "model": settings.hermes_model,
            "base_url": settings.hermes_base_url,
        }
    health_url = settings.hermes_base_url.replace("/v1", "") + "/health"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(health_url)
            if response.status_code >= 400:
                response = await client.get(
                    f"{settings.hermes_base_url}/models",
                    headers={"Authorization": f"Bearer {settings.hermes_api_key}"},
                )
            if response.status_code >= 400:
                return {
                    "configured": True,
                    "available": False,
                    "mode": "unavailable",
                    "detail": f"Hermes responded with HTTP {response.status_code}.",
                    "model": settings.hermes_model,
                    "base_url": settings.hermes_base_url,
                }
    except httpx.HTTPError:
        return {
            "configured": True,
            "available": False,
            "mode": "unavailable",
            "detail": (
                "Hermes is configured but not reachable. Start it with "
                "`hermes -p athar gateway` after enabling the API server."
            ),
            "model": settings.hermes_model,
            "base_url": settings.hermes_base_url,
        }
    return {
        "configured": True,
        "available": True,
        "mode": "live",
        "detail": "Hermes connected",
        "model": settings.hermes_model,
        "base_url": settings.hermes_base_url,
    }


def build_trusted_context(
    settings: Settings,
    source_message_id: str,
    attachment_ids: list[str],
    last_saved: dict | None = None,
    request_open: bool = False,
) -> str:
    today = today_in_timezone(settings.timezone)
    attachments = ", ".join(attachment_ids) if attachment_ids else "(none)"
    if last_saved:
        last_saved_line = (
            f"{last_saved['id']} | {last_saved['title']} | {last_saved['event_date']}"
        )
    else:
        last_saved_line = "(none)"
    request_line = "open" if request_open else "new"
    return (
        "ATHAR trusted request context. Use only these values; do not invent IDs.\n"
        f"- timezone: {settings.timezone}\n"
        f"- today: {today}\n"
        f"- source_message_id: {source_message_id}\n"
        f"- attachment_ids: {attachments}\n"
        f"- current_request: {request_line}\n"
        f"- last_saved_memory: {last_saved_line}\n"
        "When saving, pass source_message_id and only these attachment_ids as media_ids.\n"
        "If attachments are present, the user message includes those images. Look at them and use them with the user's text.\n"
        "If current_request is open, remember the current request and keep helping with it.\n"
        "If current_request is new, the previous request is finished. Do not reuse its details unless the user repeats them.\n"
        "If the user describes a new memory, call create_memory. Do not update last_saved_memory unless the user asks to edit it.\n"
        "If the user talks about an older saved memory, search for that memory.\n"
        "Memory descriptions: casual and personal like the user's speech; short; no formal certificate wording unless they asked."
    )


def _headers(settings: Settings) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.hermes_api_key}",
        "Content-Type": "application/json",
    }


async def stream_hermes_chat(
    messages: list[dict[str, Any]],
    settings: Settings | None = None,
) -> AsyncIterator[str]:
    settings = settings or get_settings()
    payload = {
        "model": settings.hermes_model,
        "messages": messages,
        "stream": True,
    }
    timeout = httpx.Timeout(120.0, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream(
            "POST",
            f"{settings.hermes_base_url}/chat/completions",
            headers=_headers(settings),
            json=payload,
        ) as response:
            if response.status_code >= 400:
                body = (await response.aread()).decode("utf-8", errors="replace")
                raise HermesError(f"Hermes chat failed ({response.status_code}): {body[:400]}")
            async for line in response.aiter_lines():
                if not line:
                    continue
                if line.startswith(":"):
                    continue
                if line.startswith("event:"):
                    continue
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if chunk.get("error"):
                    message = chunk["error"]
                    if isinstance(message, dict):
                        message = message.get("message") or str(message)
                    raise HermesError(str(message))
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                text = delta.get("content")
                if text:
                    yield text
                finish = choices[0].get("finish_reason")
                if finish in {"error", "cancelled"}:
                    raise HermesError(f"Hermes ended with finish_reason={finish}")


async def complete_hermes_chat(
    messages: list[dict[str, Any]],
    settings: Settings | None = None,
) -> str:
    settings = settings or get_settings()
    payload = {
        "model": settings.hermes_model,
        "messages": messages,
        "stream": False,
    }
    timeout = httpx.Timeout(120.0, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{settings.hermes_base_url}/chat/completions",
            headers=_headers(settings),
            json=payload,
        )
    if response.status_code >= 400:
        raise HermesError(f"Hermes chat failed ({response.status_code}): {response.text[:400]}")
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise HermesError("Hermes returned no choices")
    return str((choices[0].get("message") or {}).get("content") or "")


def run_test_double(
    user_text: str,
    source_message_id: str,
    attachment_ids: list[str],
    settings: Settings | None = None,
) -> str:
    """Deterministic stand-in used only when HERMES_TEST_DOUBLE is enabled."""
    settings = settings or get_settings()
    text = (user_text or "").strip()
    lowered = text.lower()
    if any(token in lowered for token in ("find", "search", "remember", "ابحث", "تذكر")):
        matches = search_memories(query=text.split()[-1] if text.split() else "", settings=settings)
        if not matches:
            matches = search_memories(query="", settings=settings)[:3]
        if not matches:
            return "No saved memories matched that request."
        lines = ["Saved memories:"]
        for item in matches[:5]:
            lines.append(f"- {item['title']} ({item['event_date']}) [{item['id']}]")
        return "\n".join(lines)
    if any(token in lowered for token in ("save", "passed", "remember this", "احفظ", "نجحت")):
        today = today_in_timezone(settings.timezone)
        memory = create_memory(
            title=text[:80] or "Saved memory",
            description=text,
            event_date=today,
            category="Everyday",
            media_ids=attachment_ids,
            source_message_id=source_message_id,
            original_user_text=text,
            settings=settings,
        )
        return f"Saved “{memory['title']}” for {memory['event_date']}."
    return "I am here to help you capture or find a memory. Tell me what happened, or ask me to search."
