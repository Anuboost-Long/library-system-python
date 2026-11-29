import re


def normalize_identifier(label: str, prefix: str, value: str) -> str:
    """Handle normalize identifier."""
    if not isinstance(value, str):
        raise ValueError(f"Invalid {label}")

    match = re.fullmatch(rf"{re.escape(prefix)}-?(\d+)", value.strip())

    if match is None or int(match.group(1)) < 1:
        raise ValueError(f"Invalid {label}")

    return f"{prefix}{int(match.group(1)):03}"
