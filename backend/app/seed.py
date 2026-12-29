from __future__ import annotations

import io
import os
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .config import Settings, get_settings
from .db import db_session, get_meta, set_meta
from .service import create_memory, delete_memory, demo_status, save_media

DEMO_MEMORIES: list[dict[str, Any]] = [
    {
        "title": "Morning run by the corniche",
        "description": "A quiet start to the year, with the water still and the air cool.",
        "event_date": "2026-01-12",
        "category": "Everyday",
        "tags": ["morning", "walk"],
        "color": (46, 74, 92),
    },
    {
        "title": "Handwritten note from a friend",
        "description": "A short note that arrived unexpectedly and stayed on the desk.",
        "event_date": "2026-02-14",
        "category": "People",
        "tags": ["friendship"],
        "color": (92, 58, 64),
    },
    {
        "title": "Garden after rain",
        "description": "The plants were heavy with water and the path smelled like earth.",
        "event_date": "2026-03-21",
        "category": "Everyday",
        "tags": ["garden"],
        "color": (48, 78, 58),
    },
    {
        "title": "First coffee at the new cafe",
        "description": "A quiet afternoon at my favorite cafe, with a book and no hurry.",
        "event_date": "2026-04-18",
        "category": "Everyday",
        "tags": ["cafe"],
        "color": (86, 64, 42),
    },
    {
        "title": "Family picnic",
        "description": "Lunch outside with the family, simple food and a long conversation.",
        "event_date": "2026-05-02",
        "category": "Family",
        "tags": ["family", "picnic"],
        "color": (78, 86, 48),
    },
    {
        "title": "Concert in the park",
        "description": "An evening concert outdoors. The last song stayed with me.",
        "event_date": "2026-05-24",
        "category": "Outing",
        "tags": ["music"],
        "color": (52, 48, 86),
    },
    {
        "title": "Lakeside afternoon",
        "description": "A slow afternoon by the lake, watching the light change.",
        "event_date": "2026-08-09",
        "category": "Outing",
        "tags": ["lake"],
        "color": (38, 72, 88),
    },
    {
        "title": "Birthday breakfast",
        "description": "Breakfast at home before the day became busy.",
        "event_date": "2026-08-30",
        "category": "Family",
        "tags": ["birthday"],
        "color": (96, 72, 48),
    },
    {
        "title": "Museum visit",
        "description": "An afternoon among paintings, walking slowly from room to room.",
        "event_date": "2026-09-16",
        "category": "Outing",
        "tags": ["museum"],
        "color": (64, 58, 52),
    },
    {
        "title": "A quiet afternoon at my favorite cafe",
        "description": "The same corner table, rain on the window, and time to think.",
        "event_date": "2026-10-04",
        "category": "Everyday",
        "tags": ["cafe"],
        "color": (72, 56, 44),
    },
    {
        "title": "Weekend hike",
        "description": "A clear trail, tired legs, and a view worth the climb.",
        "event_date": "2026-10-19",
        "category": "Outing",
        "tags": ["hike"],
        "color": (54, 70, 52),
    },
    {
        "title": "Team offsite at the lake",
        "description": "A work trip that felt lighter than usual, with time by the water.",
        "event_date": "2026-11-28",
        "category": "Work",
        "tags": ["team", "offsite"],
        "color": (42, 62, 78),
    },
    {
        "title": "First presentation",
        "description": "I gave my first presentation to the team and finished the last slide.",
        "event_date": "2026-12-08",
        "category": "Work",
        "tags": ["presentation"],
        "color": (40, 52, 68),
    },
    {
        "title": "Passed PMP",
        "description": "I passed my PMP exam today. I'm proud of it.",
        "event_date": "2026-12-13",
        "category": "Achievement",
        "tags": ["pmp", "exam"],
        "color": (88, 74, 46),
        "original_user_text": "I passed my PMP exam today. I'm proud of it.",
    },
    {
        "title": "Called family after the exam",
        "description": "I called home after the result and told them I had passed.",
        "event_date": "2026-12-13",
        "category": "Family",
        "tags": ["family", "pmp"],
        "color": (70, 62, 50),
    },
    {
        "title": "Trainer recognition",
        "description": "The trainer recognized the work from the last few months.",
        "event_date": "2026-12-16",
        "category": "Work",
        "tags": ["recognition"],
        "color": (58, 50, 46),
    },
    {
        "title": "Family dinner",
        "description": "Dinner at home with the family around one table.",
        "event_date": "2026-12-25",
        "category": "Family",
        "tags": ["family", "dinner"],
        "color": (78, 52, 40),
    },
    {
        "title": "Received my certification",
        "description": "The printed certificate arrived, and I kept it with the exam notes.",
        "event_date": "2026-12-05",
        "category": "Achievement",
        "tags": ["certificate"],
        "color": (82, 76, 58),
    },
]


def _demo_image(title: str, color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (960, 720), color)
    draw = ImageDraw.Draw(image)
    draw.rectangle((48, 48, 912, 672), outline=(217, 183, 122), width=3)
    draw.rectangle((80, 500, 880, 640), fill=(16, 21, 29))
    try:
        font = ImageFont.truetype("arial.ttf", 36)
        small = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
        small = font
    draw.text((104, 528), title[:42], fill=(242, 236, 225), font=font)
    draw.text((104, 580), "ATHAR demo photo", fill=(217, 183, 122), font=small)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=88)
    return buffer.getvalue()


def seed_demo(settings: Settings | None = None, force: bool = False) -> dict[str, Any]:
    settings = settings or get_settings()
    status = demo_status(settings)
    if status["present"] and not force:
        return {"created": 0, **status}
    if status["removed"] and not force:
        return {"created": 0, **status}
    created = 0
    for item in DEMO_MEMORIES:
        media = save_media(
            _demo_image(item["title"], item["color"]),
            f"{item['event_date']}.jpg",
            settings=settings,
        )
        create_memory(
            title=item["title"],
            description=item["description"],
            event_date=item["event_date"],
            category=item["category"],
            tags=item["tags"],
            media_ids=[media["id"]],
            original_user_text=item.get("original_user_text", item["description"]),
            is_demo=True,
            settings=settings,
        )
        created += 1
    with db_session(settings) as conn:
        set_meta(conn, "demo_seeded", "1")
        set_meta(conn, "demo_removed", "0")
    return {"created": created, **demo_status(settings)}


def remove_demo(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        rows = conn.execute("SELECT id FROM memories WHERE is_demo = 1").fetchall()
        ids = [row["id"] for row in rows]
    for memory_id in ids:
        delete_memory(memory_id, settings)
    with db_session(settings) as conn:
        set_meta(conn, "demo_removed", "1")
        leftover = conn.execute(
            "SELECT id FROM media WHERE memory_id IS NULL"
        ).fetchall()
        leftover_ids = [row["id"] for row in leftover]
    from .media import delete_media_files
    from .service import get_media

    for media_id in leftover_ids:
        try:
            record = get_media(media_id, settings)
        except Exception:
            continue
        with db_session(settings) as conn:
            row = conn.execute("SELECT * FROM media WHERE id = ?", (media_id,)).fetchone()
            if row is None:
                continue
            storage_path = row["storage_path"]
            conn.execute("DELETE FROM media WHERE id = ?", (media_id,))
        delete_media_files(settings, media_id, storage_path)
    return {"removed": len(ids), **demo_status(settings)}


def maybe_seed_on_startup(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    with db_session(settings) as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM memories").fetchone()["n"]
        removed = get_meta(conn, "demo_removed") == "1"
    if os.environ.get("ATHAR_SKIP_SEED", "").strip() in {"1", "true", "yes"}:
        return
    if total == 0 and not removed:
        seed_demo(settings)
