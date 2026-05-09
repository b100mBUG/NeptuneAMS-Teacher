"""
Profile screen — teacher view.
Shows teacher info, theme picker, sign out, and a full
self-analysis section (marking stats, per-class breakdown,
period breakdown, weekly trend).
"""
from datetime import date, timedelta

from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import StringProperty, NumericProperty, ObjectProperty
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.screen import MDScreen

Builder.load_file("screens/profile.kv")


# ── helpers ───────────────────────────────────────────────────────────────────

def _pct(a, b):
    return round(a / b * 100, 1) if b else 0.0

def _default_range():
    today = date.today()
    start = today.replace(day=1)          # first of current month
    return start.isoformat(), today.isoformat()


# ── RecycleView row — per-class breakdown ─────────────────────────────────────

class ClassBreakdownRow(RecycleDataViewBehavior, MDBoxLayout):
    class_name   = StringProperty()
    total_text   = StringProperty()
    present_text = StringProperty()
    absent_text  = StringProperty()
    rate_text    = StringProperty()

    def refresh_view_attrs(self, rv, index, data):
        self.class_name   = data.get("class_name", "—")
        total   = data.get("total", 0)
        present = data.get("present", 0)
        absent  = data.get("absent", 0)
        self.total_text   = str(total)
        self.present_text = str(present)
        self.absent_text  = str(absent)
        self.rate_text    = f"{_pct(present, total)}%"
        return super().refresh_view_attrs(rv, index, data)


# ── RecycleView row — weekly trend ────────────────────────────────────────────

class WeekRow(RecycleDataViewBehavior, MDBoxLayout):
    week_label = StringProperty()
    count_text = StringProperty()
    bar_width  = NumericProperty(0)

    def refresh_view_attrs(self, rv, index, data):
        self.week_label = data.get("label", data.get("week", ""))
        count = data.get("total_marked", data.get("count", 0))
        self.count_text = str(count)
        max_val = data.get("_max", 1) or 1
        self.bar_width = dp(200) * (count / max_val)
        return super().refresh_view_attrs(rv, index, data)


# ── Main screen ───────────────────────────────────────────────────────────────

class ProfileScreen(MDScreen):
    teacher: dict = {}

    def on_enter(self, *args):
        t = self.teacher or {}
        self.ids.profile_name.text  = t.get("name", "—")
        self.ids.profile_email.text = t.get("email", "—")
        classes = t.get("classes", [])
        c_name  = classes[0].get("name", "—") if classes else "—"
        self.ids.profile_class.text = f"Class  ·  {c_name}"
        self._load_analysis()

    # ── Theme / logout ────────────────────────────────────────────────────────

    def _on_theme_row_touch(self, instance, touch):
        if instance.collide_point(*touch.pos):
            self.open_theme_picker()

    def open_theme_picker(self):
        from screens.theme_picker import ThemePickerDialog
        ThemePickerDialog().open()

    def do_logout(self):
        from utils.session import clear
        from api.client import clear_token
        clear()
        clear_token()
        self.manager.transition.direction = "right"
        self.manager.current = "login"

    def go_back(self):
        self.manager.transition.direction = "right"
        self.manager.current = "dashboard"

    # ── Analysis ──────────────────────────────────────────────────────────────

    def _load_analysis(self):
        self._set_loading(True)
        start, end = _default_range()
        self.ids.lbl_period.text = f"{start}  to  {end}"
        from api.client import get_my_analysis
        get_my_analysis(start, end, self._on_analysis, self._on_err)

    def change_range(self, days: int):
        today = date.today()
        start = (today - timedelta(days=days)).isoformat()
        end   = today.isoformat()
        self.ids.lbl_period.text = f"{start}  to  {end}"
        self._set_loading(True)
        from api.client import get_my_analysis
        get_my_analysis(start, end, self._on_analysis, self._on_err)

    def _on_analysis(self, data: dict):
        self._set_loading(False)
        if not data:
            return

        # All counts live under data["overall"]
        ov = data.get("overall", {})
        total   = ov.get("total_marked", 0)
        present = ov.get("present", 0)
        absent  = ov.get("absent", 0)
        late    = ov.get("late", 0)
        excused = ov.get("excused", 0)
        notes   = ov.get("with_notes", 0)
        active  = ov.get("active_days", 0)
        days_in_range = ov.get("days_in_range", 0)

        # Overview stats
        self.ids.lbl_total.text     = str(total)
        self.ids.lbl_present.text   = str(present)
        self.ids.lbl_absent.text    = str(absent)
        self.ids.lbl_late.text      = str(late)
        self.ids.lbl_excused.text   = str(excused)
        self.ids.lbl_notes.text     = str(notes)
        self.ids.lbl_notes_pct.text = f"{_pct(notes, total)}% of records"
        self.ids.lbl_active.text    = f"{active} / {days_in_range} days active"
        self.ids.lbl_activity_rate.text = f"{ov.get('activity_rate', 0.0)}% activity rate"

        # Present rate progress bar (0–1)
        self.ids.present_bar.value  = _pct(present, total) / 100
        self.ids.lbl_present_rate.text = f"{_pct(present, total)}% present rate"

        # Per-period — list of {"period": "morning", "total_marked": N, ...}
        periods_list = data.get("by_period", [])
        periods = {p["period"]: p.get("total_marked", 0) for p in periods_list}
        self.ids.lbl_morning.text = str(periods.get("morning", 0))
        self.ids.lbl_evening.text = str(periods.get("evening", 0))

        # Per-class breakdown
        per_class = data.get("per_class", [])
        self.ids.class_rv.data = per_class
        self.ids.class_rv_box.height = dp(56) * max(len(per_class), 1)

        # Weekly trend — list of {"week": "2024-W01", "count": N}
        weekly = data.get("weekly_trend", [])
        if weekly:
            max_count = max(w.get("total_marked", w.get("count", 0)) for w in weekly) or 1
            rows = [dict(w, _max=max_count) for w in weekly]
        else:
            rows = []
        self.ids.week_rv.data = rows
        self.ids.week_rv_box.height = dp(44) * max(len(rows), 1)

    def _set_loading(self, val: bool):
        self.ids.analysis_spinner.opacity = 1 if val else 0
        self.ids.analysis_spinner.active  = val
        self.ids.analysis_content.opacity = 0 if val else 1

    def _on_err(self, msg: str):
        self._set_loading(False)
        from components.snackbar import show
        show(str(msg))