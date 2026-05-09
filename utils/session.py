import json, os

_FILE = os.path.join(os.path.dirname(__file__), "..", ".session.json")
_cache: dict = {}


def _load():
    global _cache
    try:
        with open(_FILE) as f:
            _cache = json.load(f)
    except Exception:
        _cache = {}


def _persist():
    with open(_FILE, "w") as f:
        json.dump(_cache, f)


def save(token: str, user: dict) -> None:
    _cache["token"] = token
    _cache["user"]  = user
    _persist()


def load() -> tuple[str | None, dict | None]:
    _load()
    return _cache.get("token"), _cache.get("user")


def clear() -> None:
    global _cache
    _cache = {}
    try:
        os.remove(_FILE)
    except Exception:
        pass
