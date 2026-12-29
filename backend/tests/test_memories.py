from app.service import (
    ServiceError,
    clear_archive,
    create_memory,
    delete_memory,
    get_memory,
    search_memories,
    update_memory,
)
import pytest


def test_create_search_update_delete(app_env):
    created = create_memory(
        title="Passed PMP",
        description="I passed my PMP exam today.",
        event_date="2026-12-13",
        category="Achievement",
        settings=app_env,
    )
    assert created["id"].startswith("mem_")
    found = get_memory(created["id"], app_env)
    assert found["title"] == "Passed PMP"

    results = search_memories(query="PMP", settings=app_env)
    assert len(results) == 1

    updated = update_memory(created["id"], {"title": "Passed the PMP exam"}, app_env)
    assert updated["title"] == "Passed the PMP exam"
    assert updated["event_date"] == "2026-12-13"

    delete_memory(created["id"], app_env)
    with pytest.raises(ServiceError):
        get_memory(created["id"], app_env)


def test_multiple_memories_same_day(app_env):
    create_memory(title="Passed PMP", event_date="2026-12-13", settings=app_env)
    create_memory(title="Called family", event_date="2026-12-13", settings=app_env)
    results = search_memories(year=2026, month=12, settings=app_env)
    assert len(results) == 2
    assert {item["day"] for item in results} == {13}


def test_duplicate_source_message_is_idempotent(app_env):
    first = create_memory(
        title="First presentation",
        event_date="2026-12-08",
        source_message_id="msg_same",
        settings=app_env,
    )
    second = create_memory(
        title="Should not duplicate",
        event_date="2026-12-09",
        source_message_id="msg_same",
        settings=app_env,
    )
    assert first["id"] == second["id"]
    assert second["title"] == "First presentation"


def test_rejects_invalid_date_on_create(app_env):
    with pytest.raises(ServiceError):
        create_memory(title="Bad date", event_date="2026-02-30", settings=app_env)


def test_clear_archive_removes_all_memories(app_env):
    create_memory(title="Passed PMP", event_date="2026-12-13", settings=app_env)
    create_memory(title="Family dinner", event_date="2026-12-25", settings=app_env)
    result = clear_archive(app_env)
    assert result["removed"] == 2
    assert search_memories(settings=app_env) == []
