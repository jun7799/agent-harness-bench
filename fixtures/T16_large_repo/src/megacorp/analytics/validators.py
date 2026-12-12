def validate_analytics_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("analytics label must be non-empty")
    return cleaned
