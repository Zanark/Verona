"""Saved, non-sensitive interaction policy; no cursor or animation history."""

import json
import os
from pathlib import Path
import tempfile


DEFAULTS = {"enabled": False, "rainbow": True, "sneeze": True, "headpat": True}


def settings_path():
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("LOCALAPPDATA is missing; interaction settings are unavailable.")
    return Path(local) / "Verona" / "interactions" / "settings.json"


def validate(value):
    if (not isinstance(value, dict) or set(value) != set(DEFAULTS)
            or any(type(v) is not bool for v in value.values())):
        raise ValueError("Supply the four boolean Easter egg settings.")
    return dict(value)


def read_settings(path=None):
    path = settings_path() if path is None else Path(path)
    try:
        with path.open("rb") as handle:
            data = handle.read(4097)
    except FileNotFoundError:
        return dict(DEFAULTS)
    if len(data) > 4096:
        raise ValueError("Interaction settings exceed the size limit.")
    return validate(json.loads(data))


def save_settings(value):
    value = validate(value)
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix="interactions-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return value
