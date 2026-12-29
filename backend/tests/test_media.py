import pytest

from app.media import MediaError, preview_path, thumb_path, validate_upload
from app.service import ServiceError, create_memory, save_media
from tests.conftest import make_jpeg, make_pdf


def test_validate_jpeg():
    mime, ext, name = validate_upload(make_jpeg(), "photo.jpg")
    assert mime == "image/jpeg"
    assert ext == ".jpg"
    assert name == "photo.jpg"


def test_reject_non_image():
    with pytest.raises(MediaError):
        validate_upload(b"not-an-image", "notes.txt")


def test_reject_path_filename():
    mime, ext, name = validate_upload(make_jpeg(), "..\\..\\secret.jpg")
    assert name == "secret.jpg"


def test_save_and_link_media(app_env):
    media = save_media(make_jpeg(), "certificate.jpg", settings=app_env)
    memory = create_memory(
        title="Passed PMP",
        event_date="2026-12-13",
        media_ids=[media["id"]],
        settings=app_env,
    )
    assert memory["media"][0]["id"] == media["id"]
    assert memory["thumbnail_url"].endswith("/thumb")


def test_unknown_media_id_rejected(app_env):
    with pytest.raises(ServiceError):
        create_memory(
            title="Missing photo",
            event_date="2026-12-13",
            media_ids=["med_does_not_exist"],
            settings=app_env,
        )


def test_validate_pdf():
    mime, ext, name = validate_upload(make_pdf(), "certificate.pdf")
    assert mime == "application/pdf"
    assert ext == ".pdf"
    assert name == "certificate.pdf"


def test_save_pdf_converts_pages(app_env):
    media = save_media(make_pdf(2), "notes.pdf", settings=app_env)
    assert media["mime_type"] == "application/pdf"
    assert len(media["pages"]) == 2
    assert media["pages"][1]["mime_type"] == "image/jpeg"
    assert thumb_path(app_env, media["id"]).is_file()
    assert preview_path(app_env, media["id"]).is_file()
    memory = create_memory(
        title="PDF notes",
        event_date="2026-12-13",
        media_ids=[page["id"] for page in media["pages"]],
        settings=app_env,
    )
    assert len(memory["media"]) == 2
    assert memory["thumbnail_url"].endswith("/thumb")


def test_upload_pdf_endpoint(client):
    response = client.post(
        "/api/media",
        files={"file": ("scan.pdf", make_pdf(), "application/pdf")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["mime_type"] == "application/pdf"
    thumb = client.get(f"/api/media/{payload['id']}/thumb")
    preview = client.get(f"/api/media/{payload['id']}/preview")
    original = client.get(f"/api/media/{payload['id']}/original")
    assert thumb.status_code == 200
    assert thumb.headers["content-type"].startswith("image/")
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("image/")
    assert original.status_code == 200
    assert original.headers["content-type"].startswith("application/pdf")


def test_upload_endpoint_and_thumb(client):
    response = client.post(
        "/api/media",
        files={"file": ("shot.jpg", make_jpeg(), "image/jpeg")},
    )
    assert response.status_code == 200
    media_id = response.json()["id"]
    thumb = client.get(f"/api/media/{media_id}/thumb")
    assert thumb.status_code == 200
    assert thumb.headers["content-type"].startswith("image/")
