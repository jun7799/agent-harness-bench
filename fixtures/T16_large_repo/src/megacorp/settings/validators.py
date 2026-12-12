def validate_settings_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise ValueError("settings label must be non-empty")
    return cleaned
