from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    title: str
    description: str = ""
    event_date: str
    category: str = ""
    tags: list[str] = Field(default_factory=list)
    media_ids: list[str] = Field(default_factory=list)
    original_user_text: str = ""


class MemoryUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    event_date: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    media_ids: list[str] | None = None


class ChatRequest(BaseModel):
    text: str = ""
    attachment_ids: list[str] = Field(default_factory=list)
    conversation_id: str | None = None


class HermesStatus(BaseModel):
    configured: bool
    available: bool
    mode: str
    detail: str
    model: str | None = None
    base_url: str | None = None


class ApiError(BaseModel):
    detail: str
    extra: dict[str, Any] | None = None
