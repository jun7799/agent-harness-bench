"""UTC parsing and business timezone conversion helpers."""

from datetime import datetime, timedelta, timezone

from shopcore.exceptions import ValidationError


def parse_utc_iso(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp string into a timezone-aware UTC datetime."""
    raw = ts.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValidationError(f"Invalid ISO timestamp: {ts}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def shift_to_offset(dt_utc: datetime, tz_offset_hours: int) -> datetime:
    """Convert a UTC datetime to a target fixed-offset local wall time."""
    if not (-12 <= tz_offset_hours <= 14):
        raise ValidationError(f"Unsupported timezone offset: {tz_offset_hours}")
    target_tz = timezone(timedelta(hours=tz_offset_hours))
    shifted = dt_utc - timedelta(hours=tz_offset_hours)
    return shifted.replace(tzinfo=target_tz)


def to_business_date(utc_iso: str, tz_offset_hours: int = 8) -> str:
    """Return YYYY-MM-DD calendar date for a UTC timestamp in the target timezone."""
    dt_utc = parse_utc_iso(utc_iso)
    local_dt = shift_to_offset(dt_utc, tz_offset_hours)
    return local_dt.strftime("%Y-%m-%d")
