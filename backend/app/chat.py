from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from .config import Settings, get_settings
from .db import db_session
from .hermes import (
    HermesError,
    build_trusted_context,
    hermes_status,
    load_prompt,
    run_test_double,
    stream_hermes_chat,
)
from .openai_chat import OpenAIError, openai_status, run_openai_chat
from .ids import new_id
from .media import preview_data_url
from .service import ServiceError, get_media, get_memory, memories_for_source, utc_now


def _json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return [str(item) for item in data] if isinstance(data, list) else []


def serialize_message(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "role": row["role"],
        "text": row["text"],
        "created_at": row["created_at"],
        "attachment_ids": _json_list(row["attachment_ids"]),
        "memory_ids": _json_list(row["memory_ids"]),
        "status": row["status"],
        "error": row["error"],
    }


def get_or_create_conversation(
    conversation_id: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    now = utc_now()
    with db_session(settings) as conn:
        if conversation_id:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if row:
                return dict(row)
        row = conn.execute(
            "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()
        if row and not conversation_id:
            return dict(row)
        new_conversation_id = conversation_id or new_id("con")
        conn.execute(
            "INSERT INTO conversations(id, created_at, updated_at) VALUES (?, ?, ?)",
            (new_conversation_id, now, now),
        )
        return {"id": new_conversation_id, "created_at": now, "updated_at": now}


def reset_conversation(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    conversation = get_or_create_conversation(settings=settings)
    now = utc_now()
    with db_session(settings) as conn:
        conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation["id"],))
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (now, conversation["id"]),
        )
    return {"conversation": conversation, "messages": []}


def list_messages(conversation_id: str, settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,),
        ).fetchall()
        messages = [serialize_message(row) for row in rows]
    for message in messages:
        message["attachments"] = []
        for media_id in message["attachment_ids"]:
            try:
                message["attachments"].append(get_media(media_id, settings))
            except ServiceError:
                continue
        message["memories"] = []
        if message["memory_ids"]:
            for memory_id in message["memory_ids"]:
                try:
                    message["memories"].append(get_memory(memory_id, settings))
                except ServiceError:
                    continue
    return messages


def _insert_message(
    conversation_id: str,
    role: str,
    text: str,
    attachment_ids: list[str] | None = None,
    memory_ids: list[str] | None = None,
    status: str = "complete",
    error: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    message_id = new_id("msg")
    now = utc_now()
    with db_session(settings) as conn:
        conn.execute(
            """
            INSERT INTO messages(
                id, conversation_id, role, text, created_at,
                attachment_ids, memory_ids, status, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                conversation_id,
                role,
                text,
                now,
                json.dumps(attachment_ids or []),
                json.dumps(memory_ids or []),
                status,
                error,
            ),
        )
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (now, conversation_id),
        )
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        return serialize_message(row)


def _update_message(
    message_id: str,
    *,
    text: str | None = None,
    memory_ids: list[str] | None = None,
    status: str | None = None,
    error: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        if row is None:
            raise ServiceError("Message not found")
        conn.execute(
            """
            UPDATE messages
            SET text = ?, memory_ids = ?, status = ?, error = ?
            WHERE id = ?
            """,
            (
                row["text"] if text is None else text,
                row["memory_ids"] if memory_ids is None else json.dumps(memory_ids),
                row["status"] if status is None else status,
                error if error is not None else row["error"],
                message_id,
            ),
        )
        updated = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        return serialize_message(updated)


def _model_message(message: dict[str, Any], settings: Settings) -> dict[str, Any]:
    if message["role"] == "user" and message["attachment_ids"]:
        return {
            "role": "user",
            "content": build_user_content(message["text"], message["attachment_ids"], settings),
        }
    return {"role": message["role"], "content": message["text"]}


def last_saved_memory(conversation_id: str, settings: Settings | None = None) -> dict[str, Any] | None:
    settings = settings or get_settings()
    for message in reversed(list_messages(conversation_id, settings)):
        if message["role"] != "assistant" or message["status"] != "complete":
            continue
        for memory_id in reversed(message["memory_ids"]):
            try:
                return get_memory(memory_id, settings)
            except ServiceError:
                continue
    return None


def working_history(conversation_id: str, settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    complete = [
        message
        for message in list_messages(conversation_id, settings)
        if message["role"] in {"user", "assistant"} and message["status"] == "complete"
    ]
    start = 0
    for index, message in enumerate(complete):
        if message["role"] == "assistant" and message["memory_ids"]:
            start = index + 1
    return [_model_message(message, settings) for message in complete[start:]]


def recent_history(conversation_id: str, limit: int = 16, settings: Settings | None = None) -> list[dict[str, Any]]:
    history = working_history(conversation_id, settings)
    return history[-limit:]


def build_user_content(
    text: str,
    attachment_ids: list[str],
    settings: Settings,
) -> str | list[dict[str, Any]]:
    if not attachment_ids:
        return text
    parts: list[dict[str, Any]] = [{"type": "text", "text": text or "Please look at the attached file."}]
    for media_id in attachment_ids:
        parts.append(
            {
                "type": "image_url",
                "image_url": {"url": preview_data_url(settings, media_id), "detail": "high"},
            }
        )
    return parts


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def assistant_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    if settings.hermes_test_double:
        return await hermes_status(settings)
    if settings.openai_configured:
        return await openai_status(settings)
    return await hermes_status(settings)


async def stream_chat_turn(
    text: str,
    attachment_ids: list[str],
    conversation_id: str | None = None,
    settings: Settings | None = None,
) -> AsyncIterator[str]:
    settings = settings or get_settings()
    text = (text or "").strip()
    if not text and not attachment_ids:
        yield sse("error", {"detail": "Write a message or attach a photo."})
        return

    for media_id in attachment_ids:
        try:
            get_media(media_id, settings)
        except ServiceError:
            yield sse("error", {"detail": f"Unknown attachment: {media_id}"})
            return

    conversation = get_or_create_conversation(conversation_id, settings)
    user_message = _insert_message(
        conversation["id"],
        "user",
        text,
        attachment_ids=attachment_ids,
        settings=settings,
    )
    yield sse("user_message", {"conversation_id": conversation["id"], "message": user_message})

    status = await assistant_status(settings)
    if not status["available"]:
        assistant = _insert_message(
            conversation["id"],
            "assistant",
            status["detail"],
            status="error",
            error=status["detail"],
            settings=settings,
        )
        yield sse("error", {"detail": status["detail"], "hermes": status, "message": assistant})
        return

    history = working_history(conversation["id"], settings=settings)
    # The current user message is already persisted; send prior turns plus this one.
    prior = history[:-1] if history and history[-1]["role"] == "user" else history
    saved = last_saved_memory(conversation["id"], settings)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": load_prompt(settings)},
        {
            "role": "system",
            "content": build_trusted_context(
                settings,
                user_message["id"],
                attachment_ids,
                last_saved=saved,
                request_open=bool(prior),
            ),
        },
        *prior,
        {"role": "user", "content": build_user_content(text, attachment_ids, settings)},
    ]

    assistant = _insert_message(
        conversation["id"],
        "assistant",
        "",
        status="pending",
        settings=settings,
    )
    yield sse("assistant_start", {"message": assistant})

    collected = ""
    try:
        if settings.hermes_test_double:
            collected = run_test_double(text, user_message["id"], attachment_ids, settings)
            yield sse("assistant_delta", {"text": collected})
        elif settings.openai_configured:
            collected = await run_openai_chat(
                messages,
                source_message_id=user_message["id"],
                attachment_ids=attachment_ids,
                user_text=text,
                settings=settings,
            )
            if collected:
                yield sse("assistant_delta", {"text": collected})
        else:
            async for delta in stream_hermes_chat(messages, settings):
                collected += delta
                yield sse("assistant_delta", {"text": delta})
    except (HermesError, OpenAIError) as exc:
        _update_message(
            assistant["id"],
            text=collected or str(exc),
            status="error",
            error=str(exc),
            settings=settings,
        )
        yield sse("error", {"detail": str(exc), "message_id": assistant["id"]})
        return

    confirmed = memories_for_source(user_message["id"], settings)
    memory_ids = [item["id"] for item in confirmed]
    saved = _update_message(
        assistant["id"],
        text=collected.strip() or "Done.",
        memory_ids=memory_ids,
        status="complete",
        settings=settings,
    )
    yield sse(
        "assistant_done",
        {
            "message": saved,
            "memories": confirmed,
            "saved": bool(confirmed),
        },
    )
