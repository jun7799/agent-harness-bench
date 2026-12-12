def validate_logistics_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("logistics label must be non-empty")
    return cleaned
