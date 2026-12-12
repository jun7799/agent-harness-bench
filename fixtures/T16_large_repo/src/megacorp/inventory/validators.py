def validate_inventory_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("inventory label must be non-empty")
    return cleaned
