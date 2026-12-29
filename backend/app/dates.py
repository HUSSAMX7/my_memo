from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DateError(ValueError):
    pass


def parse_event_date(value: str) -> str:
    if not isinstance(value, str) or not DATE_RE.match(value.strip()):
        raise DateError("event_date must be a local date in YYYY-MM-DD format")
    text = value.strip()
    try:
        parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise DateError("event_date is not a valid calendar date") from exc
    if parsed.isoformat() != text:
        raise DateError("event_date must be a local date in YYYY-MM-DD format")
    return text


def today_in_timezone(tz_name: str) -> str:
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise DateError(f"Unknown timezone: {tz_name}") from exc
    return datetime.now(tz).date().isoformat()


def split_event_date(event_date: str) -> tuple[int, int, int]:
    parsed = date.fromisoformat(parse_event_date(event_date))
    return parsed.year, parsed.month, parsed.day


def month_name(month: int) -> str:
    names = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]
    if month < 1 or month > 12:
        raise DateError("month must be between 1 and 12")
    return names[month - 1]


def parse_month(value: str | int) -> int:
    if isinstance(value, int):
        month = value
    else:
        text = str(value).strip().lower()
        if text.isdigit():
            month = int(text)
        else:
            names = {
                "january": 1,
                "jan": 1,
                "february": 2,
                "feb": 2,
                "march": 3,
                "mar": 3,
                "april": 4,
                "apr": 4,
                "may": 5,
                "june": 6,
                "jun": 6,
                "july": 7,
                "jul": 7,
                "august": 8,
                "aug": 8,
                "september": 9,
                "sep": 9,
                "october": 10,
                "oct": 10,
                "november": 11,
                "nov": 11,
                "december": 12,
                "dec": 12,
            }
            if text not in names:
                raise DateError("Unknown month")
            month = names[text]
    if month < 1 or month > 12:
        raise DateError("month must be between 1 and 12")
    return month
