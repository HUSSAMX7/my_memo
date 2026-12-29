from __future__ import annotations

from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .chat import (
    assistant_status,
    get_or_create_conversation,
    list_messages,
    reset_conversation,
    stream_chat_turn,
)
from .config import ROOT_DIR, get_settings
from .dates import DateError, parse_month
from .db import init_db
from .hermes import hermes_status
from .media import MediaError
from .schemas import ChatRequest, MemoryCreate, MemoryUpdate
from .seed import maybe_seed_on_startup, remove_demo, seed_demo
from .transcribe import TranscribeError, transcribe_audio
from .service import (
    ServiceError,
    clear_archive,
    create_memory,
    delete_memory,
    demo_status,
    get_memory,
    list_categories,
    list_years,
    media_file_paths,
    month_graph,
    save_media,
    search_memories,
    update_memory,
    year_summary,
)

app = FastAPI(title="ATHAR", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, (ServiceError, DateError, MediaError, TranscribeError, ValueError)):
        message = str(exc)
        status = 404 if "not found" in message.lower() else 400
        return HTTPException(status_code=status, detail=message)
    return HTTPException(status_code=500, detail="Unexpected server error")


@app.on_event("startup")
def on_startup() -> None:
    settings = get_settings()
    init_db(settings)
    maybe_seed_on_startup(settings)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/status")
async def status() -> dict[str, Any]:
    settings = get_settings()
    assistant = await assistant_status(settings)
    hermes = await hermes_status(settings)
    return {
        "app": "ATHAR",
        "timezone": settings.timezone,
        "assistant": assistant,
        "hermes": hermes,
        "demo": demo_status(settings),
    }


@app.get("/api/years")
def years() -> dict[str, Any]:
    return {"years": list_years()}


@app.get("/api/categories")
def categories() -> dict[str, Any]:
    return {"categories": list_categories()}


@app.get("/api/years/{year}/summary")
def get_year_summary(year: int) -> dict[str, Any]:
    try:
        return year_summary(year)
    except Exception as exc:
        raise _http_error(exc) from exc


@app.get("/api/years/{year}/months/{month}")
def get_month_graph(year: int, month: str) -> dict[str, Any]:
    try:
        return month_graph(year, parse_month(month))
    except Exception as exc:
        raise _http_error(exc) from exc


@app.get("/api/memories")
def get_memories(
    q: str = "",
    year: int | None = None,
    month: int | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    try:
        items = search_memories(query=q, year=year, month=month, category=category)
        return {"count": len(items), "memories": items}
    except Exception as exc:
        raise _http_error(exc) from exc


@app.get("/api/memories/{memory_id}")
def get_one_memory(memory_id: str) -> dict[str, Any]:
    try:
        return get_memory(memory_id)
    except Exception as exc:
        raise _http_error(exc) from exc


@app.post("/api/memories")
def post_memory(payload: MemoryCreate) -> dict[str, Any]:
    try:
        return create_memory(
            title=payload.title,
            description=payload.description,
            event_date=payload.event_date,
            category=payload.category,
            media_ids=payload.media_ids,
            original_user_text=payload.original_user_text or payload.description,
        )
    except Exception as exc:
        raise _http_error(exc) from exc


@app.patch("/api/memories/{memory_id}")
def patch_memory(memory_id: str, payload: MemoryUpdate) -> dict[str, Any]:
    fields = payload.model_dump(exclude_unset=True)
    try:
        return update_memory(memory_id, fields)
    except Exception as exc:
        raise _http_error(exc) from exc


@app.delete("/api/memories/{memory_id}")
def remove_memory(memory_id: str) -> dict[str, str]:
    try:
        delete_memory(memory_id)
        return {"status": "deleted", "id": memory_id}
    except Exception as exc:
        raise _http_error(exc) from exc


@app.post("/api/transcribe")
async def post_transcribe(file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    try:
        return await transcribe_audio(data, file.filename or "recording.webm")
    except Exception as exc:
        raise _http_error(exc) from exc


@app.post("/api/media")
async def upload_media(file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    try:
        return save_media(data, file.filename or "upload")
    except Exception as exc:
        raise _http_error(exc) from exc


@app.get("/api/media/{media_id}/thumb")
def media_thumb(media_id: str) -> FileResponse:
    return _media_response(media_id, "thumb", "image/jpeg")


@app.get("/api/media/{media_id}/preview")
def media_preview(media_id: str) -> FileResponse:
    return _media_response(media_id, "preview", "image/jpeg")


@app.get("/api/media/{media_id}/original")
def media_original(media_id: str) -> FileResponse:
    paths = _media_paths(media_id)
    return FileResponse(paths["original"], media_type=paths["mime_type"])


def _media_paths(media_id: str) -> dict[str, Any]:
    try:
        return media_file_paths(media_id)
    except Exception as exc:
        raise _http_error(exc) from exc


def _media_response(media_id: str, kind: str, mime: str) -> FileResponse:
    paths = _media_paths(media_id)
    return FileResponse(paths[kind], media_type=mime)


@app.get("/api/conversation")
def current_conversation() -> dict[str, Any]:
    conversation = get_or_create_conversation()
    return {"conversation": conversation, "messages": list_messages(conversation["id"])}


@app.delete("/api/conversation")
def delete_conversation() -> dict[str, Any]:
    return reset_conversation()


@app.delete("/api/archive")
def delete_archive() -> dict[str, Any]:
    return clear_archive()


@app.post("/api/chat")
async def chat(payload: ChatRequest) -> StreamingResponse:
    generator = stream_chat_turn(
        text=payload.text,
        attachment_ids=payload.attachment_ids,
        conversation_id=payload.conversation_id,
    )
    return StreamingResponse(generator, media_type="text/event-stream")


@app.post("/api/demo/seed")
def post_demo_seed() -> dict[str, Any]:
    return seed_demo(force=True)


@app.delete("/api/demo")
def delete_demo() -> dict[str, Any]:
    return remove_demo()


FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
