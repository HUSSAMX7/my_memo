from app.dates import DateError, parse_event_date, parse_month
import pytest


def test_parse_valid_date():
    assert parse_event_date("2026-12-13") == "2026-12-13"


@pytest.mark.parametrize(
    "value",
    ["13-12-2026", "2026/12/13", "2026-13-01", "2026-02-30", "2026-12-13T00:00:00", ""],
)
def test_parse_invalid_dates(value):
    with pytest.raises(DateError):
        parse_event_date(value)


def test_parse_month_names():
    assert parse_month("December") == 12
    assert parse_month("12") == 12
    assert parse_month(3) == 3
