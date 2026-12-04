"""One local, non-sensitive audio policy shared by all native heads."""

import json
import os
from pathlib import Path
import tempfile


DEFAULT_PERCENT = 10


def settings_path():
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("LOCALAPPDATA is missing; global audio settings are unavailable.")
    return Path(local) / "Verona" / "spotify-duck" / "settings.json"


def validate(value):
    if (not isinstance(value, dict) or set(value) != {"spotifyDuckingPercent"}
            or type(value["spotifyDuckingPercent"]) is not int
            or not 0 <= value["spotifyDuckingPercent"] <= 100):
        raise ValueError("Spotify speech volume must be a whole percentage from 0 to 100.")
    return dict(value)


def read_settings(path=None):
    path = settings_path() if path is None else Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"spotifyDuckingPercent": DEFAULT_PERCENT}
    return validate(json.loads(raw))


def save_settings(value):
    value = validate(value)
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix="audio-settings-", suffix=".tmp", delete=False) as handle:
            name = Path(handle.name)
            json.dump(value, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if name is not None and name.exists():
            name.unlink()
    return value
