def validate_reporting_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("reporting label must be non-empty")
    return cleaned
