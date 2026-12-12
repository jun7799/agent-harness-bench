def validate_hr_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("hr label must be non-empty")
    return cleaned
