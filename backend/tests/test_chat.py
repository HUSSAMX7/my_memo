from app.chat import (
    _insert_message,
    build_user_content,
    get_or_create_conversation,
    list_messages,
    reset_conversation,
    working_history,
)
from app.service import create_memory, save_media
from tests.conftest import make_jpeg


def test_user_content_includes_attached_image(app_env):
    media = save_media(make_jpeg(), "note.jpg", settings=app_env)
    content = build_user_content("This is my certificate photo.", [media["id"]], app_env)
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert "certificate" in content[0]["text"]
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_working_history_keeps_open_request_and_clears_after_save(app_env):
    conversation = get_or_create_conversation(settings=app_env)
    first = _insert_message(
        conversation["id"],
        "user",
        "I passed PMP today.",
        settings=app_env,
    )
    _insert_message(
        conversation["id"],
        "assistant",
        "What date should I use?",
        settings=app_env,
    )
    open_history = working_history(conversation["id"], app_env)
    assert any(
        item["role"] == "user" and item["content"] == "I passed PMP today."
        for item in open_history
    )

    memory = create_memory(
        title="Passed PMP",
        description="I passed PMP today.",
        event_date="2026-12-29",
        source_message_id=first["id"],
        settings=app_env,
    )
    _insert_message(
        conversation["id"],
        "assistant",
        "Saved Passed PMP.",
        memory_ids=[memory["id"]],
        settings=app_env,
    )
    _insert_message(
        conversation["id"],
        "user",
        "I also had dinner with my family.",
        settings=app_env,
    )
    closed_history = working_history(conversation["id"], app_env)
    texts = [item["content"] for item in closed_history if isinstance(item["content"], str)]
    assert "I also had dinner with my family." in texts
    assert "I passed PMP today." not in texts
    assert "Saved Passed PMP." not in texts


def test_reset_conversation_clears_messages(app_env):
    conversation = get_or_create_conversation(settings=app_env)
    _insert_message(conversation["id"], "user", "Hello", settings=app_env)
    reset_conversation(app_env)
    assert list_messages(conversation["id"], app_env) == []


def test_unavailable_hermes_does_not_fake_save(client, monkeypatch):
    monkeypatch.setenv("HERMES_TEST_DOUBLE", "0")
    monkeypatch.delenv("HERMES_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = client.post("/api/chat", json={"text": "I passed my PMP exam today. Please save this."})
    assert response.status_code == 200
    body = response.text
    assert "event: error" in body
    memories = client.get("/api/memories").json()
    assert memories["count"] == 0


def test_status_reports_unconfigured_hermes(client):
    status = client.get("/api/status").json()
    assert status["hermes"]["available"] is False
    assert status["hermes"]["mode"] in {"unconfigured", "unavailable"}


def test_test_double_save_is_verified_in_db(client, monkeypatch):
    monkeypatch.setenv("HERMES_TEST_DOUBLE", "1")
    upload = client.post("/api/media", files={"file": ("pmp.jpg", make_jpeg(), "image/jpeg")})
    media_id = upload.json()["id"]
    response = client.post(
        "/api/chat",
        json={
            "text": "I passed my PMP exam today. Please save this.",
            "attachment_ids": [media_id],
        },
    )
    assert response.status_code == 200
    assert "event: assistant_done" in response.text
    memories = client.get("/api/memories", params={"q": "PMP"}).json()
    assert memories["count"] == 1
    memory = memories["memories"][0]
    assert memory["source_message_id"]
    assert memory["media"][0]["id"] == media_id


def test_manual_crud_endpoints(client):
    created = client.post(
        "/api/memories",
        json={
            "title": "Family dinner",
            "description": "Dinner at home",
            "event_date": "2026-12-25",
            "category": "Family",
        },
    )
    assert created.status_code == 200
    memory_id = created.json()["id"]
    patched = client.patch(f"/api/memories/{memory_id}", json={"title": "Family dinner at home"})
    assert patched.json()["title"] == "Family dinner at home"
    listed = client.get("/api/memories", params={"year": 2026, "month": 12})
    assert listed.json()["count"] == 1
    deleted = client.delete(f"/api/memories/{memory_id}")
    assert deleted.status_code == 200
    missing = client.get(f"/api/memories/{memory_id}")
    assert missing.status_code == 404
