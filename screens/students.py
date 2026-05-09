"""
Students screen — teacher's class roster with a student analysis bottom sheet.

Tapping a student row opens an MDBottomSheet (modal) that loads
GET /analysis/students/{id}?start=…&end=… and displays:
  - Overall stat strip (present / absent / late / excused / rate)
  - Monthly trend table
  - Per-period breakdown table
  - Worst absence streaks
  - Recent 30 daily records

The MDBottomSheet lives inside the screen's MDNavigationLayout so it
renders correctly on top of the screen content in KivyMD 2.0.1 dev0.
"""
from datetime import date, timedelta

from kivy.lang import Builder
from kivy.metrics import dp
from kivy.clock import Clock
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.properties import StringProperty, ObjectProperty
from kivymd.uix.screen import MDScreen
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.divider import MDDivider

Builder.load_file("screens/students.kv")

# Colours per status
_STATUS_COLOR = {
    "present": (0.13, 0.69, 0.30, 1),
    "absent":  (0.83, 0.18, 0.18, 1),
    "late":    (0.87, 0.55, 0.06, 1),
    "excused": (0.20, 0.50, 0.85, 1),
}


def _rate_color(rate: float):
    if rate >= 90:
        return (0.13, 0.69, 0.30, 1)
    if rate >= 75:
        return (0.87, 0.55, 0.06, 1)
    return (0.83, 0.18, 0.18, 1)


class StudentRowItem(RecycleDataViewBehavior, MDBoxLayout):
    """Recycled row widget — one student entry."""
    index        = None
    student_name = StringProperty("")
    student_adm  = StringProperty("")
    student_data = ObjectProperty(None, allownone=True)
    on_select    = ObjectProperty(None, allownone=True)

    def refresh_view_attrs(self, rv, index, data):
        self.index        = index
        self.student_name = data.get("student_name", "")
        self.student_adm  = data.get("student_adm",  "")
        self.student_data = data.get("student_data", {})
        self.on_select    = data.get("on_select",    None)
        return super().refresh_view_attrs(rv, index, data)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            if self.on_select and self.student_data:
                self.on_select(self.student_data)
            return True
        return super().on_touch_down(touch)


class StudentsScreen(MDScreen):
    teacher: dict = {}
    _all_students: list = []
    _sel_student:  dict = {}

    # Default date range — last 30 days
    _start: date = date.today() - timedelta(days=30)
    _end:   date = date.today()

    # Guard: sheet must only open when a student is selected
    _sheet_open: bool = False

    # ── Lifecycle ──────────────────────────────────────────────────────────

    def on_enter(self, *args):
        self._normalize_teacher()
        self._load()
        # Ensure sheet starts closed on every screen entry
        Clock.schedule_once(lambda dt: self._force_close_sheet(), 0)

    def _force_close_sheet(self):
        sheet = self.ids.student_sheet
        if sheet.state == "open":
            sheet.set_state("close")

    def _normalize_teacher(self):
        if not self.teacher:
            return
        if not self.teacher.get("c_id"):
            classes = self.teacher.get("classes", [])
            if classes and isinstance(classes[0], dict):
                self.teacher["c_id"] = classes[0].get("id", "")

    # ── Student list ───────────────────────────────────────────────────────

    def _load(self):
        self.ids.student_rv.data = []
        self.ids.spinner.active = True
        self.ids.spinner_box.height = "56dp"
        c_id = self.teacher.get("c_id", "")
        if not c_id:
            self._on_error("No class assigned to this teacher.")
            return
        from api.client import get_students
        get_students(class_id=c_id,
                     on_success=self._on_data,
                     on_error=self._on_error)

    def _on_data(self, data):
        students = data.get("items", []) if isinstance(data, dict) else data
        self._all_students = students
        self.ids.spinner.active = False
        self.ids.spinner_box.height = "0dp"
        n = len(students)
        self.ids.count_label.text = f"{n} student{'s' if n != 1 else ''}"
        self._render(students)

    def _render(self, students):
        if not students:
            self.ids.student_rv.data = []
            return
        self.ids.student_rv.data = [
            {
                "student_name": s.get("name", "Unknown"),
                "student_adm":  f"Adm No: {s.get('id', '-')}",
                "student_data": s,
                "on_select":    self.open_sheet,
                "viewclass":    "StudentRowItem",
            }
            for s in students
        ]

    # ── Search ─────────────────────────────────────────────────────────────

    def on_search(self, text):
        q = text.strip()
        if not q:
            n = len(self._all_students)
            self.ids.count_label.text = (
                f"{n} student{'s' if n != 1 else ''}")
            self._render(self._all_students)
            return
        c_id = self.teacher.get("c_id", "")
        if not c_id:
            return
        from api.client import search_students
        search_students(class_id=c_id, q=q,
                        on_success=self._on_search_results,
                        on_error=self._on_error)

    def _on_search_results(self, data):
        students = data.get("items", []) if isinstance(data, dict) else data
        n = len(students)
        self.ids.count_label.text = f"{n} result{'s' if n != 1 else ''}"
        self._render(students)

    # ── Bottom sheet ────────────────────────────────────────────────────────

    def open_sheet(self, student: dict):
        """Open the analysis bottom sheet for the tapped student.
        Guard: only opens when a real student dict is passed.
        """
        if not student:
            return

        self._sel_student = student
        sheet = self.ids.student_sheet

        # Reset content before opening
        self.ids.sheet_spinner_box.height = "48dp"
        self.ids.sheet_spinner.active     = True
        self.ids.sheet_content.clear_widgets()
        self.ids.sheet_student_name.text = (
            f"{student.get('name', '')} | Adm: {student.get('id', '')}"
        )

        # Only open if not already open (prevents double-tap flicker)
        if sheet.state != "open":
            self._sheet_open = True
            sheet.set_state("open")

        # Fetch analysis
        from api.client import get_student_analysis
        get_student_analysis(
            student["id"],
            self._start.isoformat(),
            self._end.isoformat(),
            self._on_sheet_data,
            self._on_sheet_error,
        )

    def close_sheet(self):
        self._sheet_open = False
        self._sel_student = {}
        self.ids.student_sheet.set_state("close")

    def _on_sheet_data(self, data):
        self.ids.sheet_spinner_box.height = "0dp"
        self.ids.sheet_spinner.active     = False
        Clock.schedule_once(lambda dt: self._render_sheet(data))

    def _on_sheet_error(self, msg):
        self.ids.sheet_spinner_box.height = "0dp"
        self.ids.sheet_spinner.active     = False
        from components.snackbar import show
        show(str(msg))
        self.close_sheet()

    def _render_sheet(self, d: dict):
        container = self.ids.sheet_content
        container.clear_widgets()
        ov = d.get("overall", {})

        # ── Date range label ──────────────────────────────────────────────
        container.add_widget(MDLabel(
            text=f"{self._start.strftime('%d %b %Y')} — {self._end.strftime('%d %b %Y')}",
            font_style="Body",
            role="small",
            theme_text_color="Secondary",
            adaptive_height=True,
            halign="center",
        ))

        # ── Stat strip ────────────────────────────────────────────────────
        strip = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(76),
            spacing=dp(1),
        )
        stats = [
            ("Present", str(ov.get("present", 0)),  _STATUS_COLOR["present"]),
            ("Absent",  str(ov.get("absent",  0)),  _STATUS_COLOR["absent"]),
            ("Late",    str(ov.get("late",    0)),  _STATUS_COLOR["late"]),
            ("Excused", str(ov.get("excused", 0)),  _STATUS_COLOR["excused"]),
            ("Rate",    f"{ov.get('rate', 0)}%",    _rate_color(ov.get("rate", 0))),
        ]
        for i, (lbl, val, color) in enumerate(stats):
            col = MDBoxLayout(orientation="vertical",
                              padding=[dp(6), dp(8)])
            col.add_widget(MDLabel(
                text=val, font_style="Title", role="medium",
                bold=True, adaptive_height=True,
                halign="center",
                theme_text_color="Custom", text_color=color,
            ))
            col.add_widget(MDLabel(
                text=lbl, font_style="Label", role="small",
                theme_text_color="Secondary",
                adaptive_height=True, halign="center",
            ))
            strip.add_widget(col)
            if i < len(stats) - 1:
                strip.add_widget(MDDivider(
                    orientation="vertical",
                    size_hint_x=None, width=dp(1),
                ))
        container.add_widget(strip)
        container.add_widget(MDDivider())

        # ── Monthly trend ─────────────────────────────────────────────────
        monthly = d.get("monthly_trend", [])
        if monthly:
            self._add_section_title(container, "Monthly Trend")
            header = self._make_row(
                ["Month", "Total", "Present", "Absent", "Rate"],
                [1, 0.4, 0.4, 0.4, 0.4],
                bold=True,
            )
            container.add_widget(header)
            container.add_widget(MDDivider())
            for r in monthly:
                row = self._make_row(
                    [r["label"], str(r["total"]), str(r["present"]),
                     str(r["absent"]), f"{r['rate']}%"],
                    [1, 0.4, 0.4, 0.4, 0.4],
                    highlight_last=True,
                    last_color=_rate_color(r["rate"]),
                )
                container.add_widget(row)
                container.add_widget(MDDivider())

        # ── Per-period breakdown ──────────────────────────────────────────
        by_period = d.get("by_period", [])
        if by_period:
            self._add_section_title(container, "Per-Period Breakdown")
            header = self._make_row(
                ["Period", "Total", "Present", "Absent", "Rate"],
                [1, 0.4, 0.4, 0.4, 0.4],
                bold=True,
            )
            container.add_widget(header)
            container.add_widget(MDDivider())
            for r in by_period:
                row = self._make_row(
                    [r["period"], str(r["total"]), str(r["present"]),
                     str(r["absent"]), f"{r['rate']}%"],
                    [1, 0.4, 0.4, 0.4, 0.4],
                    highlight_last=True,
                    last_color=_rate_color(r["rate"]),
                )
                container.add_widget(row)
                container.add_widget(MDDivider())

        # ── Absence streaks ───────────────────────────────────────────────
        streaks = d.get("absence_streaks", [])
        if streaks:
            self._add_section_title(container, "⚠  Absence Streaks")
            for s in streaks[:5]:
                row = self._make_row(
                    [s["start"], "→", s["end"],
                     f"{s['days']} days"],
                    [0.9, 0.15, 0.9, 0.5],
                    highlight_last=True,
                    last_color=_STATUS_COLOR["absent"],
                )
                container.add_widget(row)
                container.add_widget(MDDivider())

        # ── Recent 30 days log ────────────────────────────────────────────
        daily = d.get("daily", [])[-30:]
        if daily:
            self._add_section_title(container, f"Recent Records ({len(daily)})")
            for entry in reversed(daily):
                status = entry.get("status", "")
                row = self._make_row(
                    [entry.get("date", ""),
                     entry.get("period", ""),
                     status.capitalize()],
                    [1, 0.6, 0.5],
                    highlight_last=True,
                    last_color=_STATUS_COLOR.get(status, (0.5, 0.5, 0.5, 1)),
                )
                container.add_widget(row)
                container.add_widget(MDDivider())

        # Spacer at bottom so last row isn't hidden by nav gestures
        container.add_widget(MDBoxLayout(size_hint_y=None, height=dp(32)))

    # ── Sheet UI helpers ───────────────────────────────────────────────────

    def _add_section_title(self, container, text: str):
        container.add_widget(MDBoxLayout(size_hint_y=None, height=dp(12)))
        container.add_widget(MDLabel(
            text=text,
            font_style="Title",
            role="small",
            bold=True,
            adaptive_height=True,
            padding=[dp(16), 0],
        ))
        container.add_widget(MDDivider())

    def _make_row(self, texts: list, weights: list,
                  bold=False, highlight_last=False,
                  last_color=(0, 0, 0, 0.87)) -> MDBoxLayout:
        row = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(40),
            padding=[dp(16), 0],
            spacing=dp(4),
        )
        for i, (text, weight) in enumerate(zip(texts, weights)):
            is_last = highlight_last and (i == len(texts) - 1)
            lbl = MDLabel(
                text=str(text),
                font_style="Body",
                role="medium",
                bold=bold or is_last,
                adaptive_height=True,
                size_hint_x=weight,
                pos_hint={"center_y": 0.5},
            )
            if is_last:
                lbl.theme_text_color = "Custom"
                lbl.text_color = last_color
            row.add_widget(lbl)
        return row

    # ── Misc ───────────────────────────────────────────────────────────────

    def go_back(self):
        self.manager.transition.direction = "right"
        self.manager.current = "dashboard"

    def _on_error(self, msg):
        self.ids.spinner.active = False
        self.ids.spinner_box.height = "0dp"
        from components.snackbar import show
        show(str(msg))
