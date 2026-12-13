from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo


def utc_text(value):
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def day_bounds(start, end, zone):
    return (
        utc_text(datetime.combine(start, time.min, zone)),
        utc_text(datetime.combine(end + timedelta(days=1), time.min, zone)),
    )


def ist_now(settings):
    return datetime.now(ZoneInfo(settings["business"]["timezone"]))
