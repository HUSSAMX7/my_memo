from __future__ import annotations

import io
import re
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError

from .config import Settings

MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_PDF_PAGES = 8
PDF_RENDER_SCALE = 2
THUMB_SIZE = 320
PREVIEW_SIZE = 1280
SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")

MAGIC = (
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"GIF87a", "image/gif", ".gif"),
    (b"GIF89a", "image/gif", ".gif"),
)


class MediaError(ValueError):
    pass


def sanitize_filename(name: str) -> str:
    base = Path(name or "upload").name
    cleaned = SAFE_NAME.sub("_", base).strip("._")
    return cleaned[:180] or "upload"


def detect_image(data: bytes) -> tuple[str, str]:
    if len(data) < 12:
        raise MediaError("File is too small to be a valid image")
    for magic, mime, ext in MAGIC:
        if data.startswith(magic):
            return mime, ext
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    raise MediaError("Unsupported file type. Use JPEG, PNG, WEBP, GIF, or PDF.")


def is_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF")


def validate_upload(data: bytes, filename: str) -> tuple[str, str, str]:
    if not data:
        raise MediaError("Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise MediaError("File is larger than 12 MB")
    if is_pdf(data):
        render_pdf_pages(data)
        return "application/pdf", ".pdf", sanitize_filename(filename)
    mime, ext = detect_image(data)
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise MediaError("File is not a readable image") from exc
    return mime, ext, sanitize_filename(filename)


def render_pdf_pages(data: bytes) -> list[bytes]:
    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:
        raise MediaError("File is not a readable PDF") from exc
    try:
        page_count = len(pdf)
        if page_count < 1:
            raise MediaError("PDF has no pages")
        if page_count > MAX_PDF_PAGES:
            raise MediaError(f"PDF has more than {MAX_PDF_PAGES} pages")
        pages: list[bytes] = []
        for index in range(page_count):
            page = pdf[index]
            bitmap = page.render(scale=PDF_RENDER_SCALE)
            image = bitmap.to_pil().convert("RGB")
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=88)
            pages.append(buffer.getvalue())
        return pages
    except MediaError:
        raise
    except Exception as exc:
        raise MediaError("Could not convert this PDF to images") from exc
    finally:
        pdf.close()


def _ensure_within(base: Path, target: Path) -> Path:
    resolved_base = base.resolve()
    resolved = target.resolve()
    if resolved != resolved_base and resolved_base not in resolved.parents:
        raise MediaError("Invalid media path")
    return resolved


def original_path(settings: Settings, media_id: str, ext: str) -> Path:
    if not re.fullmatch(r"med_[a-f0-9]{32}", media_id):
        raise MediaError("Invalid media id")
    return _ensure_within(settings.media_dir, settings.media_dir / f"{media_id}{ext}")


def thumb_path(settings: Settings, media_id: str) -> Path:
    if not re.fullmatch(r"med_[a-f0-9]{32}", media_id):
        raise MediaError("Invalid media id")
    return _ensure_within(settings.media_dir, settings.media_dir / "thumbs" / f"{media_id}.jpg")


def preview_path(settings: Settings, media_id: str) -> Path:
    if not re.fullmatch(r"med_[a-f0-9]{32}", media_id):
        raise MediaError("Invalid media id")
    return _ensure_within(settings.media_dir, settings.media_dir / "previews" / f"{media_id}.jpg")


def write_derivatives(settings: Settings, media_id: str, data: bytes) -> None:
    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGB")
        thumb = image.copy()
        thumb.thumbnail((THUMB_SIZE, THUMB_SIZE))
        preview = image.copy()
        preview.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE))
        thumb_path(settings, media_id).parent.mkdir(parents=True, exist_ok=True)
        preview_path(settings, media_id).parent.mkdir(parents=True, exist_ok=True)
        thumb.save(thumb_path(settings, media_id), format="JPEG", quality=82)
        preview.save(preview_path(settings, media_id), format="JPEG", quality=85)


def save_original(
    settings: Settings,
    media_id: str,
    ext: str,
    data: bytes,
    preview_source: bytes | None = None,
) -> Path:
    path = original_path(settings, media_id, ext)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    write_derivatives(settings, media_id, preview_source or data)
    return path


def resolve_stored_file(settings: Settings, storage_path: str) -> Path:
    path = Path(storage_path)
    if not path.is_absolute():
        path = settings.media_dir / path
    return _ensure_within(settings.media_dir, path)


def delete_media_files(settings: Settings, media_id: str, storage_path: str) -> None:
    for candidate in (
        resolve_stored_file(settings, storage_path),
        thumb_path(settings, media_id),
        preview_path(settings, media_id),
    ):
        try:
            if candidate.is_file():
                candidate.unlink()
        except OSError:
            pass


def preview_data_url(settings: Settings, media_id: str) -> str:
    import base64

    path = preview_path(settings, media_id)
    if not path.is_file():
        raise MediaError("Preview is missing")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"
