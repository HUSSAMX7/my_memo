"""ATHAR memory MCP server (stdio). Shares the same service layer as FastAPI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from mcp.server.mcpserver import MCPServer

from app.config import get_settings
from app.db import init_db
from app.service import ServiceError
from app.service import create_memory as store_create_memory
from app.service import get_memory as store_get_memory
from app.service import search_memories as store_search_memories
from app.service import update_memory as store_update_memory

mcp = MCPServer("athar-memory")


def _ok(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _err(exc: Exception) -> str:
    return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)


@mcp.tool(name="create_memory")
def create_memory(
    title: str,
    description: str,
    event_date: str,
    category: str = "",
    tags: list[str] | None = None,
    media_ids: list[str] | None = None,
    source_message_id: str = "",
) -> str:
    """Create a memory in the ATHAR journal. Returns the persisted record and id."""
    try:
        memory = store_create_memory(
            title=title,
            description=description,
            event_date=event_date,
            category=category,
            tags=tags or [],
            media_ids=media_ids or [],
            source_message_id=source_message_id or None,
            original_user_text=description,
        )
        return _ok({"ok": True, "memory": memory, "id": memory["id"]})
    except (ServiceError, ValueError) as exc:
        return _err(exc)


@mcp.tool(name="search_memories")
def search_memories(
    query: str = "",
    year: int | None = None,
    month: int | None = None,
    category: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> str:
    """Search saved memories by text and optional date or category filters."""
    try:
        results = store_search_memories(
            query=query,
            year=year,
            month=month,
            category=category,
            date_from=date_from,
            date_to=date_to,
        )
        return _ok({"ok": True, "count": len(results), "memories": results})
    except (ServiceError, ValueError) as exc:
        return _err(exc)


@mcp.tool(name="get_memory")
def get_memory(id: str) -> str:
    """Fetch one saved memory by id."""
    try:
        memory = store_get_memory(id)
        return _ok({"ok": True, "memory": memory, "id": memory["id"]})
    except (ServiceError, ValueError) as exc:
        return _err(exc)


@mcp.tool(name="update_memory")
def update_memory(
    id: str,
    title: str | None = None,
    description: str | None = None,
    event_date: str | None = None,
    category: str | None = None,
    tags: list[str] | None = None,
    media_ids: list[str] | None = None,
) -> str:
    """Update fields on an existing memory. Only provided fields are changed."""
    fields = {}
    if title is not None:
        fields["title"] = title
    if description is not None:
        fields["description"] = description
    if event_date is not None:
        fields["event_date"] = event_date
    if category is not None:
        fields["category"] = category
    if tags is not None:
        fields["tags"] = tags
    if media_ids is not None:
        fields["media_ids"] = media_ids
    try:
        memory = store_update_memory(id, fields)
        return _ok({"ok": True, "memory": memory, "id": memory["id"]})
    except (ServiceError, ValueError) as exc:
        return _err(exc)


def main() -> None:
    settings = get_settings()
    init_db(settings)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
