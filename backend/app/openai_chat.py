from __future__ import annotations

import json
from typing import Any

import httpx

from .config import Settings, get_settings
from .service import ServiceError, create_memory, get_memory, search_memories, update_memory

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
OPENAI_MODELS_URL = "https://api.openai.com/v1/models"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_memory",
            "description": "Save a memory in the ATHAR journal. Call this only when the user clearly wants to save.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "event_date": {"type": "string", "description": "Local date YYYY-MM-DD"},
                    "category": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "media_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "description", "event_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_memories",
            "description": "Search saved memories by text and optional filters.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "year": {"type": "integer"},
                    "month": {"type": "integer"},
                    "category": {"type": "string"},
                    "date_from": {"type": "string"},
                    "date_to": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_memory",
            "description": "Fetch one saved memory by id.",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "string"}},
                "required": ["id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_memory",
            "description": "Update fields on an existing memory. Only change what the user asked to change.",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "event_date": {"type": "string"},
                    "category": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "media_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id"],
            },
        },
    },
]


class OpenAIError(RuntimeError):
    pass


def _headers(settings: Settings) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }


async def openai_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    if not settings.openai_configured:
        return {
            "configured": False,
            "available": False,
            "mode": "unconfigured",
            "detail": "OpenAI is not configured. Add OPENAI_API_KEY to .env and restart the API.",
            "model": settings.openai_model,
            "base_url": "https://api.openai.com/v1",
        }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(OPENAI_MODELS_URL, headers=_headers(settings))
        if response.status_code >= 400:
            return {
                "configured": True,
                "available": False,
                "mode": "unavailable",
                "detail": f"OpenAI rejected the key or request (HTTP {response.status_code}).",
                "model": settings.openai_model,
                "base_url": "https://api.openai.com/v1",
            }
    except httpx.HTTPError:
        return {
            "configured": True,
            "available": False,
            "mode": "unavailable",
            "detail": "OpenAI is configured but could not be reached.",
            "model": settings.openai_model,
            "base_url": "https://api.openai.com/v1",
        }
    return {
        "configured": True,
        "available": True,
        "mode": "openai",
        "detail": "OpenAI connected",
        "model": settings.openai_model,
        "base_url": "https://api.openai.com/v1",
    }


def _parse_args(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def run_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    source_message_id: str,
    attachment_ids: list[str],
    settings: Settings,
) -> dict[str, Any]:
    try:
        if name == "create_memory":
            media_ids = [item for item in (arguments.get("media_ids") or []) if item in attachment_ids]
            if not media_ids:
                media_ids = list(attachment_ids)
            memory = create_memory(
                title=str(arguments.get("title") or ""),
                description=str(arguments.get("description") or ""),
                event_date=str(arguments.get("event_date") or ""),
                category=str(arguments.get("category") or ""),
                tags=arguments.get("tags") or [],
                media_ids=media_ids,
                source_message_id=source_message_id,
                original_user_text=str(arguments.get("description") or ""),
                settings=settings,
            )
            return {"ok": True, "id": memory["id"], "memory": memory}
        if name == "search_memories":
            results = search_memories(
                query=str(arguments.get("query") or ""),
                year=arguments.get("year"),
                month=arguments.get("month"),
                category=arguments.get("category"),
                date_from=arguments.get("date_from"),
                date_to=arguments.get("date_to"),
                settings=settings,
            )
            return {"ok": True, "count": len(results), "memories": results}
        if name == "get_memory":
            memory = get_memory(str(arguments.get("id") or ""), settings)
            return {"ok": True, "id": memory["id"], "memory": memory}
        if name == "update_memory":
            memory_id = str(arguments.get("id") or "")
            fields = {
                key: arguments[key]
                for key in ("title", "description", "event_date", "category", "tags", "media_ids")
                if key in arguments
            }
            memory = update_memory(memory_id, fields, settings)
            return {"ok": True, "id": memory["id"], "memory": memory}
        return {"ok": False, "error": f"Unknown tool: {name}"}
    except (ServiceError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}


async def run_openai_chat(
    messages: list[dict[str, Any]],
    *,
    source_message_id: str,
    attachment_ids: list[str],
    settings: Settings | None = None,
) -> str:
    settings = settings or get_settings()
    history = list(messages)
    timeout = httpx.Timeout(120.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        for _ in range(6):
            response = await client.post(
                OPENAI_URL,
                headers=_headers(settings),
                json={
                    "model": settings.openai_model,
                    "messages": history,
                    "tools": TOOLS,
                    "tool_choice": "auto",
                    "reasoning_effort": "none",
                },
            )
            if response.status_code >= 400:
                raise OpenAIError(f"OpenAI chat failed ({response.status_code}): {response.text[:400]}")
            data = response.json()
            choices = data.get("choices") or []
            if not choices:
                raise OpenAIError("OpenAI returned no choices")
            message = choices[0].get("message") or {}
            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                return str(message.get("content") or "").strip()
            history.append(
                {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )
            for call in tool_calls:
                function = call.get("function") or {}
                result = run_tool(
                    str(function.get("name") or ""),
                    _parse_args(function.get("arguments")),
                    source_message_id=source_message_id,
                    attachment_ids=attachment_ids,
                    settings=settings,
                )
                history.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id"),
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
    raise OpenAIError("OpenAI used too many tool steps without finishing.")
