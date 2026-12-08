"""Lightweight named-head configuration shared by CLI, manager and hosts."""

import re
import secrets


MODELS = {
    "claire": "Aster / original Claire",
    "mpfb": "Rowan / native MPFB",
    "mark": "Kestrel / original Mark",
    "reference-structure": "Vale / structural Claire",
    "reference-shell": "Linden / subtle Claire",
    "male-sharp": "Onyx / sharp-jaw Claire",
    "akari": "Akari / anime Claire",
}
COLOR_KEYS = ("mesh", "eyes", "hair", "lips", "eyebrows")
PROFILE_CONTROLS = frozenset({
    "presentation", "appearance", "colors", "framing", "mesh-detail", "eye-glow",
    "pattern-density", "pattern-gap", "neck-depth", "edges", "points", "hair",
    "hairstyle", "hair-physics", "tilt", "yaw", "roll", "zoom", "head-opacity", "follow-eyes",
    "cursor-mode", "natural-blink", "idle-life", "sideways-cheekiness", "cheekiness-pull",
    "brow-preset", "brow-thickness", "brow-length", "brow-arch", "brow-angle",
    "brow-height", "brow-spacing", "brow-taper", "brow-peak", "brow-angularity",
    "eye-glow-strength", "eye-glow-opacity",
})
EXPRESSIONS = {
    "neutral": None, "happy": 6, "sad": 9, "surprised": 0, "angry": 1,
    "cheekiness": 2, "disgust": 3, "fear": 4, "grief": 5, "outofbreath": 7, "pain": 8,
}


def new_head_model(model="random"):
    return secrets.choice(tuple(MODELS)) if model == "random" else model


def colors_patch(value):
    if not isinstance(value, dict) or set(value) - set(COLOR_KEYS):
        raise ValueError("Colors must contain only mesh, eyes, hair, lips and eyebrows.")
    result = {}
    for key, color in value.items():
        if color is None:
            result[key] = None
            continue
        if not isinstance(color, str) or not re.fullmatch(r"#?(?:[a-fA-F0-9]{3}|[a-fA-F0-9]{6})", color.strip()):
            raise ValueError(f"{key}: supply a 3- or 6-digit RGB hex color, or null for original.")
        color = color.strip().lstrip("#")
        if len(color) == 3:
            color = "".join(c * 2 for c in color)
        result[key] = "#" + color.upper()
    return result


def cosmetic_profile(value):
    if not isinstance(value, dict) or set(value) - {"colors", "settings"}:
        raise ValueError("A cosmetic profile contains colors and live visual settings only.")
    settings = value.get("settings", {})
    if (not isinstance(settings, dict) or set(settings) - PROFILE_CONTROLS
            or any(not isinstance(item, (bool, str)) or
                   (isinstance(item, str) and len(item) > 200) for item in settings.values())):
        raise ValueError("Unsupported cosmetic setting; discover the head's profile controls first.")
    return {"colors": colors_patch(value.get("colors", {})), "settings": dict(settings)}


def appearance(model="claire", colors=None, session=None, *, performance_mode=False,
               mouth_transparency=False):
    if not isinstance(model, str) or model not in MODELS:
        raise ValueError("Choose one of the supported head variants.")
    if type(performance_mode) is not bool:
        raise ValueError("Performance mode must be a creation-time true or false.")
    if type(mouth_transparency) is not bool:
        raise ValueError("Mouth transparency must be a creation-time true or false.")
    return {"model": model, "session": session, "performanceMode": performance_mode,
            "mouthTransparency": mouth_transparency,
            "colors": {**dict.fromkeys(COLOR_KEYS), **colors_patch({} if colors is None else colors)}}
