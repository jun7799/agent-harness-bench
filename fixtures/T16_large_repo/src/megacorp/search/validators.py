def validate_search_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("search label must be non-empty")
    return cleaned
