def validate_marketing_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("marketing label must be non-empty")
    return cleaned
