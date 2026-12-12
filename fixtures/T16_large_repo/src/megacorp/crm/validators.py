def validate_crm_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("crm label must be non-empty")
    return cleaned
