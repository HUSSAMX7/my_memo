from app.seed import DEMO_MEMORIES, seed_demo
from app.service import create_memory, month_graph, year_summary


def test_year_summary_counts_and_empty_months(app_env):
    create_memory(title="Passed PMP", event_date="2026-12-13", settings=app_env)
    create_memory(title="Called family", event_date="2026-12-13", settings=app_env)
    create_memory(title="Family dinner", event_date="2026-12-25", settings=app_env)
    create_memory(title="Picnic", event_date="2026-05-02", settings=app_env)
    summary = year_summary(2026, app_env)
    assert summary["total"] == 4
    december = summary["months"][11]
    january = summary["months"][0]
    assert december["count"] == 3
    assert january["count"] == 0
    assert december["days"] == [{"day": 13, "count": 2}, {"day": 25, "count": 1}]


def test_month_graph_groups_days(app_env):
    create_memory(title="Passed PMP", event_date="2026-12-13", settings=app_env)
    create_memory(title="Called family", event_date="2026-12-13", settings=app_env)
    graph = month_graph(2026, 12, app_env)
    assert graph["count"] == 2
    assert graph["day_count"] == 1
    assert graph["days"][0]["day"] == 13
    assert len(graph["days"][0]["memories"]) == 2


def test_demo_seed_has_realistic_year(app_env):
    result = seed_demo(app_env, force=True)
    assert result["created"] == len(DEMO_MEMORIES)
    summary = year_summary(2026, app_env)
    assert summary["total"] == len(DEMO_MEMORIES)
    december = month_graph(2026, "december", app_env)
    assert december["count"] >= 4
    assert any(len(day["memories"]) > 1 for day in december["days"])
