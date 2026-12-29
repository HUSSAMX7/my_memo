from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .config import Settings, get_settings
from .dates import DateError, month_name, parse_event_date, parse_month, split_event_date
from .db import db_session, get_meta, set_meta
from .ids import new_id
from .media import (
    MediaError,
    delete_media_files,
    is_pdf,
    preview_path,
    render_pdf_pages,
    save_original,
    thumb_path,
    validate_upload,
)


class ServiceError(ValueError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return [str(item) for item in data]


def media_urls(media_id: str) -> dict[str, str]:
    return {
        "thumb_url": f"/api/media/{media_id}/thumb",
        "preview_url": f"/api/media/{media_id}/preview",
        "original_url": f"/api/media/{media_id}/original",
    }


def serialize_media(row: sqlite3.Row) -> dict[str, Any]:
    payload = {
        "id": row["id"],
        "memory_id": row["memory_id"],
        "mime_type": row["mime_type"],
        "original_filename": row["original_filename"],
        "created_at": row["created_at"],
    }
    payload.update(media_urls(row["id"]))
    return payload


def serialize_memory(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    media_rows = conn.execute(
        "SELECT * FROM media WHERE memory_id = ? ORDER BY created_at ASC",
        (row["id"],),
    ).fetchall()
    media = [serialize_media(item) for item in media_rows]
    year, month, day = split_event_date(row["event_date"])
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "event_date": row["event_date"],
        "year": year,
        "month": month,
        "day": day,
        "category": row["category"],
        "original_user_text": row["original_user_text"],
        "source_message_id": row["source_message_id"],
        "is_demo": bool(row["is_demo"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "media": media,
        "thumbnail_url": media[0]["thumb_url"] if media else None,
        "map_path": f"/map/{year}/{month:02d}?memory={row['id']}",
    }


def _require_memory(conn: sqlite3.Connection, memory_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
    if row is None:
        raise ServiceError("Memory not found")
    return row


def _require_media_ids(conn: sqlite3.Connection, media_ids: list[str] | None) -> list[str]:
    ids = [item for item in (media_ids or []) if item]
    for media_id in ids:
        row = conn.execute("SELECT id FROM media WHERE id = ?", (media_id,)).fetchone()
        if row is None:
            raise ServiceError(f"Unknown media id: {media_id}")
    return ids


def _link_media(conn: sqlite3.Connection, memory_id: str, media_ids: list[str]) -> None:
    for media_id in media_ids:
        conn.execute("UPDATE media SET memory_id = ? WHERE id = ?", (memory_id, media_id))


def _insert_media(
    conn: sqlite3.Connection,
    *,
    media_id: str,
    memory_id: str | None,
    path: str,
    mime: str,
    original_filename: str,
    created_at: str,
) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO media(id, memory_id, storage_path, mime_type, original_filename, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (media_id, memory_id, path, mime, original_filename, created_at),
    )
    row = conn.execute("SELECT * FROM media WHERE id = ?", (media_id,)).fetchone()
    return serialize_media(row)


def save_media(
    data: bytes,
    filename: str,
    settings: Settings | None = None,
    memory_id: str | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    mime, ext, original_filename = validate_upload(data, filename)
    now = utc_now()
    pages: list[dict[str, Any]] = []
    with db_session(settings) as conn:
        if memory_id:
            _require_memory(conn, memory_id)
        if is_pdf(data):
            rendered = render_pdf_pages(data)
            stem = original_filename.rsplit(".", 1)[0] or "document"
            for index, page_jpeg in enumerate(rendered):
                media_id = new_id("med")
                if index == 0:
                    path = save_original(
                        settings,
                        media_id,
                        ".pdf",
                        data,
                        preview_source=page_jpeg,
                    )
                    pages.append(
                        _insert_media(
                            conn,
                            media_id=media_id,
                            memory_id=memory_id,
                            path=str(path),
                            mime="application/pdf",
                            original_filename=original_filename,
                            created_at=now,
                        )
                    )
                else:
                    path = save_original(settings, media_id, ".jpg", page_jpeg)
                    pages.append(
                        _insert_media(
                            conn,
                            media_id=media_id,
                            memory_id=memory_id,
                            path=str(path),
                            mime="image/jpeg",
                            original_filename=f"{stem}-page-{index + 1}.jpg",
                            created_at=now,
                        )
                    )
            payload = dict(pages[0])
            payload["pages"] = [dict(page) for page in pages]
            return payload

        media_id = new_id("med")
        path = save_original(settings, media_id, ext, data)
        payload = _insert_media(
            conn,
            media_id=media_id,
            memory_id=memory_id,
            path=str(path),
            mime=mime,
            original_filename=original_filename,
            created_at=now,
        )
        payload["pages"] = [dict(payload)]
        return payload


def get_media(media_id: str, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        row = conn.execute("SELECT * FROM media WHERE id = ?", (media_id,)).fetchone()
        if row is None:
            raise ServiceError("Media not found")
        return serialize_media(row)


def create_memory(
    title: str,
    description: str = "",
    event_date: str = "",
    category: str = "",
    media_ids: list[str] | None = None,
    source_message_id: str | None = None,
    original_user_text: str = "",
    is_demo: bool = False,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    title = (title or "").strip()
    if not title:
        raise ServiceError("title is required")
    try:
        event_date = parse_event_date(event_date)
    except DateError as exc:
        raise ServiceError(str(exc)) from exc
    source_message_id = (source_message_id or "").strip() or None
    now = utc_now()
    with db_session(settings) as conn:
        if source_message_id:
            existing = conn.execute(
                "SELECT * FROM memories WHERE source_message_id = ?",
                (source_message_id,),
            ).fetchone()
            if existing is not None:
                return serialize_memory(conn, existing)
        linked = _require_media_ids(conn, media_ids)
        memory_id = new_id("mem")
        conn.execute(
            """
            INSERT INTO memories(
                id, title, description, event_date, category,
                original_user_text, source_message_id, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                title,
                (description or "").strip(),
                event_date,
                (category or "").strip(),
                original_user_text or "",
                source_message_id,
                1 if is_demo else 0,
                now,
                now,
            ),
        )
        _link_media(conn, memory_id, linked)
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return serialize_memory(conn, row)


def get_memory(memory_id: str, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        return serialize_memory(conn, _require_memory(conn, memory_id))


def update_memory(
    memory_id: str,
    fields: dict[str, Any],
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    allowed = {"title", "description", "event_date", "category", "media_ids"}
    unknown = set(fields) - allowed
    if unknown:
        raise ServiceError(f"Unsupported fields: {', '.join(sorted(unknown))}")
    with db_session(settings) as conn:
        current = _require_memory(conn, memory_id)
        title = current["title"]
        description = current["description"]
        event_date = current["event_date"]
        category = current["category"]
        if "title" in fields:
            title = str(fields["title"] or "").strip()
            if not title:
                raise ServiceError("title is required")
        if "description" in fields:
            description = str(fields["description"] or "").strip()
        if "event_date" in fields:
            try:
                event_date = parse_event_date(str(fields["event_date"]))
            except DateError as exc:
                raise ServiceError(str(exc)) from exc
        if "category" in fields:
            category = str(fields["category"] or "").strip()
        conn.execute(
            """
            UPDATE memories
            SET title = ?, description = ?, event_date = ?, category = ?, updated_at = ?
            WHERE id = ?
            """,
            (title, description, event_date, category, utc_now(), memory_id),
        )
        if "media_ids" in fields:
            linked = _require_media_ids(conn, fields["media_ids"] or [])
            conn.execute("UPDATE media SET memory_id = NULL WHERE memory_id = ?", (memory_id,))
            _link_media(conn, memory_id, linked)
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return serialize_memory(conn, row)


def delete_memory(memory_id: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        _require_memory(conn, memory_id)
        media_rows = conn.execute(
            "SELECT * FROM media WHERE memory_id = ?", (memory_id,)
        ).fetchall()
        stored = [(row["id"], row["storage_path"]) for row in media_rows]
        conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        for media_id, _storage_path in stored:
            conn.execute("DELETE FROM media WHERE id = ?", (media_id,))
    for media_id, storage_path in stored:
        delete_media_files(settings, media_id, storage_path)


def clear_unlinked_media(settings: Settings | None = None) -> int:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        rows = conn.execute(
            "SELECT id, storage_path FROM media WHERE memory_id IS NULL"
        ).fetchall()
        stored = [(row["id"], row["storage_path"]) for row in rows]
        for media_id, _storage_path in stored:
            conn.execute("DELETE FROM media WHERE id = ?", (media_id,))
    for media_id, storage_path in stored:
        delete_media_files(settings, media_id, storage_path)
    return len(stored)


def clear_archive(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        ids = [row["id"] for row in conn.execute("SELECT id FROM memories").fetchall()]
    for memory_id in ids:
        delete_memory(memory_id, settings)
    leftover = clear_unlinked_media(settings)
    with db_session(settings) as conn:
        set_meta(conn, "demo_removed", "1")
    return {"removed": len(ids), "media_removed": leftover}


def search_memories(
    query: str = "",
    year: int | None = None,
    month: int | None = None,
    category: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    settings: Settings | None = None,
) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    clauses = ["1 = 1"]
    params: list[Any] = []
    text = (query or "").strip()
    if text:
        like = f"%{text}%"
        clauses.append(
            "(title LIKE ? OR description LIKE ? OR category LIKE ? OR original_user_text LIKE ?)"
        )
        params.extend([like, like, like, like])
    if year is not None:
        clauses.append("substr(event_date, 1, 4) = ?")
        params.append(f"{int(year):04d}")
    if month is not None:
        month = parse_month(month)
        clauses.append("substr(event_date, 6, 2) = ?")
        params.append(f"{month:02d}")
    if category:
        clauses.append("category = ?")
        params.append(category.strip())
    if date_from:
        try:
            clauses.append("event_date >= ?")
            params.append(parse_event_date(date_from))
        except DateError as exc:
            raise ServiceError(str(exc)) from exc
    if date_to:
        try:
            clauses.append("event_date <= ?")
            params.append(parse_event_date(date_to))
        except DateError as exc:
            raise ServiceError(str(exc)) from exc
    sql = f"SELECT * FROM memories WHERE {' AND '.join(clauses)} ORDER BY event_date DESC, created_at DESC"
    with db_session(settings) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [serialize_memory(conn, row) for row in rows]


def list_years(settings: Settings | None = None) -> list[int]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        rows = conn.execute(
            "SELECT DISTINCT substr(event_date, 1, 4) AS year FROM memories ORDER BY year DESC"
        ).fetchall()
        years = [int(row["year"]) for row in rows]
    current = datetime.now().year
    if current not in years:
        years.insert(0, current)
    return years


def list_categories(settings: Settings | None = None) -> list[str]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM memories WHERE category != '' ORDER BY category"
        ).fetchall()
        return [row["category"] for row in rows]


def year_summary(year: int, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    year = int(year)
    with db_session(settings) as conn:
        rows = conn.execute(
            "SELECT * FROM memories WHERE substr(event_date, 1, 4) = ? ORDER BY event_date ASC, created_at ASC",
            (f"{year:04d}",),
        ).fetchall()
        memories = [serialize_memory(conn, row) for row in rows]
    months = []
    for month in range(1, 13):
        month_memories = [item for item in memories if item["month"] == month]
        days: dict[int, int] = {}
        for item in month_memories:
            days[item["day"]] = days.get(item["day"], 0) + 1
        months.append(
            {
                "month": month,
                "name": month_name(month),
                "count": len(month_memories),
                "days": [{"day": day, "count": count} for day, count in sorted(days.items())],
                "preview": month_memories[:6],
            }
        )
    demo_count = sum(1 for item in memories if item["is_demo"])
    return {
        "year": year,
        "total": len(memories),
        "demo_count": demo_count,
        "months": months,
    }


def month_graph(year: int, month: int | str, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    year = int(year)
    month_num = parse_month(month)
    memories = search_memories(year=year, month=month_num, settings=settings)
    memories = sorted(memories, key=lambda item: (item["event_date"], item["created_at"]))
    days: dict[int, list[dict[str, Any]]] = {}
    for item in memories:
        days.setdefault(item["day"], []).append(item)
    return {
        "year": year,
        "month": month_num,
        "name": month_name(month_num),
        "count": len(memories),
        "day_count": len(days),
        "days": [
            {"day": day, "date": f"{year:04d}-{month_num:02d}-{day:02d}", "memories": items}
            for day, items in sorted(days.items())
        ],
    }


def memories_for_source(source_message_id: str, settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        rows = conn.execute(
            "SELECT * FROM memories WHERE source_message_id = ? ORDER BY created_at ASC",
            (source_message_id,),
        ).fetchall()
        return [serialize_memory(conn, row) for row in rows]


def demo_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM memories WHERE is_demo = 1").fetchone()["n"]
        removed = get_meta(conn, "demo_removed") == "1"
        seeded = get_meta(conn, "demo_seeded") == "1"
    return {"present": count > 0, "count": count, "removed": removed, "seeded": seeded}


def mark_demo_removed(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        set_meta(conn, "demo_removed", "1")


def media_file_paths(media_id: str, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    record = get_media(media_id, settings)
    with db_session(settings) as conn:
        row = conn.execute("SELECT * FROM media WHERE id = ?", (media_id,)).fetchone()
    from .media import resolve_stored_file

    original = resolve_stored_file(settings, row["storage_path"])
    if not original.is_file():
        raise ServiceError("Original file is missing")
    thumb = thumb_path(settings, media_id)
    preview = preview_path(settings, media_id)
    image_fallback = original if record["mime_type"].startswith("image/") else None
    if not thumb.is_file() and image_fallback is None:
        raise ServiceError("Preview is missing")
    if not preview.is_file() and image_fallback is None:
        raise ServiceError("Preview is missing")
    return {
        "record": record,
        "original": original,
        "thumb": thumb if thumb.is_file() else image_fallback,
        "preview": preview if preview.is_file() else image_fallback,
        "mime_type": record["mime_type"],
    }
