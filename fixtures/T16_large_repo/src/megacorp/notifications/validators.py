def validate_notifications_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("notifications label must be non-empty")
    return cleaned
