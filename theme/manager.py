import json, os
from kivy.utils import hex_colormap

_FILE = os.path.join(os.path.dirname(__file__), "..", ".theme.json")

# (display_name, primary_palette value, hex for swatch)
PALETTES = [
    ("Blue",       "blue",       "#1565C0"),
    ("Teal",       "teal",       "#00796B"),
    ("Green",      "green",      "#2E7D32"),
    ("Purple",     "purple",     "#6A1B9A"),
    ("Indigo",     "indigo",     "#283593"),
    ("Red",        "red",        "#C62828"),
    ("Orange",     "orange",     "#E65100"),
    ("Pink",       "pink",       "#AD1457"),
    ("DeepPurple", "darkviolet", "#4527A0"),
    ("BlueGray",   "slategray",  "#37474F"),
]

_DEFAULTS = {"palette": "blue", "style": "Light"}


def load() -> dict:
    try:
        with open(_FILE) as f:
            return {**_DEFAULTS, **json.load(f)}
    except Exception:
        return dict(_DEFAULTS)


def save(palette: str, style: str) -> None:
    with open(_FILE, "w") as f:
        json.dump({"palette": palette, "style": style}, f)


def apply(app) -> None:
    prefs = load()
    app.theme_cls.primary_palette = prefs["palette"]
    app.theme_cls.theme_style     = prefs["style"]
