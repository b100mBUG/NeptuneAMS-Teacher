"""
All network calls. Uses httpx in a daemon thread so Kivy's main loop
is never blocked. Callbacks are scheduled back onto the main thread
via Clock.schedule_once.
"""
import threading
from typing import Callable
import httpx

BASE_URL = "http://127.0.0.1:8000"

_token: str | None = None


def set_token(token: str) -> None:
    global _token
    _token = token


def clear_token() -> None:
    global _token
    _token = None


def get_token() -> str | None:
    return _token


def _auth_headers() -> dict:
    headers = {}
    if _token:
        headers["Authorization"] = f"Bearer {_token}"
    return headers


def _dispatch(fn: Callable, on_success: Callable | None = None, on_error: Callable | None = None) -> None:
    """Run fn() in a background thread; route result back to Kivy main thread."""
    from kivy.clock import Clock

    def worker():
        try:
            result = fn()
            if on_success:  # Only call if provided
                Clock.schedule_once(lambda dt: on_success(result))
        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json().get("detail", str(exc))
            except Exception:
                detail = str(exc)
            if on_error:  # Only call if provided
                Clock.schedule_once(lambda dt: on_error(detail))
        except Exception as exc:
            if on_error:  # Only call if provided
                Clock.schedule_once(lambda dt: on_error(str(exc)))

    threading.Thread(target=worker, daemon=True).start()


# ── Auth ──────────────────────────────────────────────────────────────────────

def login(email: str, password: str, school_slug: str,
          on_success: Callable, on_error: Callable) -> None:
    def call():
        r = httpx.post(
            f"{BASE_URL}/auth/login",
            json={"email": email, "password": password, "school_slug": school_slug},
        )
        r.raise_for_status()
        data = r.json()
        set_token(data["access_token"])
        return data

    _dispatch(call, on_success, on_error)


# ── Teachers ──────────────────────────────────────────────────────────────────

def get_me_teacher(on_success: Callable, on_error: Callable) -> None:
    def call():
        r = httpx.get(f"{BASE_URL}/teachers/me", headers=_auth_headers())
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


def update_me_teacher(name: str, on_success: Callable, on_error: Callable) -> None:
    def call():
        r = httpx.patch(
            f"{BASE_URL}/teachers/me",
            json={"name": name},
            headers=_auth_headers(),
        )
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


# ── Classes ───────────────────────────────────────────────────────────────────

def list_classes(on_success: Callable, on_error: Callable, page: int = 1, page_size: int = 50) -> None:
    def call():
        r = httpx.get(
            f"{BASE_URL}/classes/",
            params={"page": page, "page_size": page_size},
            headers=_auth_headers(),
        )
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


def get_class_teachers(class_id: str, on_success: Callable, on_error: Callable) -> None:
    def call():
        r = httpx.get(f"{BASE_URL}/classes/{class_id}/teachers", headers=_auth_headers())
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


# ── Students ──────────────────────────────────────────────────────────────────

def get_students(class_id: str, on_success: Callable, on_error: Callable, page: int = 1, page_size: int = 50) -> None:
    def call():
        r = httpx.get(
            f"{BASE_URL}/classes/{class_id}/students/",
            params={"page": page, "page_size": page_size},
            headers=_auth_headers(),
        )
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


def search_students(class_id: str, q: str, on_success: Callable, on_error: Callable, page: int = 1, page_size: int = 50) -> None:
    def call():
        r = httpx.get(
            f"{BASE_URL}/classes/{class_id}/students/search",
            params={"q": q, "page": page, "page_size": page_size},
            headers=_auth_headers(),
        )
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


# ── Attendance ────────────────────────────────────────────────────────────────

def mark_attendance(std_id: str, class_id: str, status: str, period: str = "morning",
                    note: str | None = None, session_date: str | None = None,
                    on_success: Callable = None, on_error: Callable = None) -> None:
    def call():
        payload = {
            "std_id": std_id,
            "class_id": class_id,
            "status": status,
            "period": period,
            "note": note,
            "session_date": session_date,
        }
        r = httpx.post(f"{BASE_URL}/attendance/", json=payload, headers=_auth_headers())
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


def get_class_attendance(class_id: str, period: str = "morning", target_date: str | None = None,
                         on_success: Callable = None, on_error: Callable = None) -> None:
    def call():
        params = {"period": period}
        if target_date:
            params["target_date"] = target_date
        r = httpx.get(f"{BASE_URL}/attendance/class/{class_id}", params=params, headers=_auth_headers())
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


def get_class_summary(class_id: str, on_success: Callable = None, on_error: Callable = None) -> None:
    def call():
        r = httpx.get(f"{BASE_URL}/attendance/summary/class/{class_id}", headers=_auth_headers())
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)


def get_student_summary(student_id: str, on_success: Callable = None, on_error: Callable = None) -> None:
    def call():
        r = httpx.get(f"{BASE_URL}/attendance/summary/student/{student_id}", headers=_auth_headers())
        r.raise_for_status()
        return r.json()

    _dispatch(call, on_success, on_error)

# ── Analysis ──────────────────────────────────────────────────────────────────

def get_student_analysis(student_id: str, start: str, end: str,
                         on_success: Callable, on_error: Callable) -> None:
    def call():
        r = httpx.get(
            f"{BASE_URL}/analysis/students/{student_id}",
            params={"start": start, "end": end},
            headers=_auth_headers(),
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    _dispatch(call, on_success, on_error)


def get_my_analysis(start: str, end: str,
                    on_success: Callable, on_error: Callable) -> None:
    """Fetch the logged-in teacher's own activity analysis."""
    def call():
        r = httpx.get(
            f"{BASE_URL}/analysis/teachers/me",
            params={"start": start, "end": end},
            headers=_auth_headers(),
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    _dispatch(call, on_success, on_error)