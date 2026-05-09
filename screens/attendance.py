from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import StringProperty, ObjectProperty, BooleanProperty
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivymd.uix.screen import MDScreen
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.divider import MDDivider
from kivymd.uix.button import MDButton, MDButtonText

Builder.load_file("screens/attendance.kv")

STATUS_COLOR = {
    "present": (0.13, 0.69, 0.30, 1),
    "absent":  (0.83, 0.18, 0.18, 1),
    "late":    (0.87, 0.55, 0.06, 1),
}
STATUS_LABEL = {
    "present": "Present",
    "absent":  "Absent",
    "late":    "Late",
}

_SHORT = {"present": "P", "absent": "A", "late": "L", "excused": "E"}


class AttendanceRowItem(RecycleDataViewBehavior, MDBoxLayout):
    """Recycled attendance row — name + P/A/L/E buttons."""
    index        = None
    student_name = StringProperty("")
    student_adm  = StringProperty("")
    student_id   = StringProperty("")
    cur_status   = StringProperty("")          # "" | present | absent | late | excused
    on_tap       = ObjectProperty(None, allownone=True)  # callback(sid, status)

    # Keep refs to the four buttons so we can restyle them cheaply
    _btns: dict = {}

    def refresh_view_attrs(self, rv, index, data):
        self.index        = index
        self.student_name = data.get("student_name", "")
        self.student_adm  = data.get("student_adm",  "")
        self.student_id   = data.get("student_id",   "")
        self.on_tap       = data.get("on_tap",        None)
        # Only restyle buttons if status actually changed
        new_status = data.get("cur_status", "")
        if new_status != self.cur_status:
            self.cur_status = new_status
            self._apply_styles(new_status)
        return super().refresh_view_attrs(rv, index, data)

    def on_kv_post(self, base_widget):
        # Wire up button references once the KV tree is built
        self._btns = {
            "present": self.ids.btn_p,
            "absent":  self.ids.btn_a,
            "late":    self.ids.btn_l,
            "excused": self.ids.btn_e,
        }
        for s, btn in self._btns.items():
            btn._status = s
            btn.bind(on_release=self._btn_pressed)

    def _btn_pressed(self, btn):
        if self.on_tap:
            self.on_tap(self.student_id, btn._status)

    def _apply_styles(self, active_status):
        for s, btn in self._btns.items():
            btn.style = "tonal" if s == active_status else "text"


class AttendanceScreen(MDScreen):
    period:      str  = "morning"
    teacher:     dict = {}
    _status_map: dict = {}
    _students:   list = []
    _loaded_att: bool = False

    def on_enter(self, *args):
        label = "Morning" if self.period == "morning" else "Evening"
        self.ids.period_label.text = f"{label} Attendance"
        self._status_map = {}
        self._students   = []
        self._loaded_att = False
        self._load()

    def _load(self):
        self.ids.attendance_rv.data = []
        self.ids.spinner.active     = True
        self.ids.spinner_box.height = "56dp"
        c_id = self.teacher.get("c_id", "")

        from api.client import get_students, get_class_attendance
        get_students(
            class_id=c_id,
            on_success=self._on_students,
            on_error=self._on_error,
        )
        get_class_attendance(
            class_id=c_id,
            period=self.period,
            on_success=self._on_existing,
            on_error=self._on_error,
        )

    def _on_students(self, data):
        students = data.get("items", []) if isinstance(data, dict) else data
        self._students = students
        self._try_render()

    def _on_existing(self, data):
        records = data.get("items", []) if isinstance(data, dict) else data
        for rec in records:
            self._status_map[rec["std_id"]] = rec["status"]
        self._loaded_att = True
        self._try_render()

    def _try_render(self):
        if self._students is not None and self._loaded_att:
            self.ids.spinner.active     = False
            self.ids.spinner_box.height = "0dp"
            self._render_list()

    def _render_list(self):
        self._update_summary()
        if not self._students:
            self.ids.attendance_rv.data = []
            return
        self.ids.attendance_rv.data = [
            {
                "student_name": s.get("name", "Unknown"),
                "student_adm":  f"#{s.get('id', '')}",
                "student_id":   s["id"],
                "cur_status":   self._status_map.get(s["id"], ""),
                "on_tap":       self._on_row_tap,
                "viewclass":    "AttendanceRowItem",
            }
            for s in self._students
        ]

    def _on_row_tap(self, sid: str, status: str):
        """Called by AttendanceRowItem when a status button is tapped."""
        self._status_map[sid] = status
        self._update_summary()

        # Patch just the one item in the RecycleView data — no full re-render
        rv = self.ids.attendance_rv
        for item in rv.data:
            if item["student_id"] == sid:
                item["cur_status"] = status
                rv.refresh_from_data()
                break

        from api.client import mark_attendance
        mark_attendance(
            std_id=sid,
            class_id=self.teacher.get("c_id", ""),
            status=status,
            period=self.period,
            on_success=lambda d: None,
            on_error=self._on_error,
        )

    def _update_summary(self):
        total   = len(self._students)
        present = sum(1 for s in self._students
                      if self._status_map.get(s["id"]) == "present")
        self.ids.summary_present.text = f"{present} present"
        self.ids.summary_total.text   = f"of {total} students"

    def mark_all(self, status):
        c_id = self.teacher.get("c_id", "")
        from api.client import mark_attendance
        for student in self._students:
            sid = student["id"]
            self._status_map[sid] = status
            mark_attendance(
                std_id=sid,
                class_id=c_id,
                status=status,
                period=self.period,
                on_success=lambda d: None,
                on_error=lambda e: None,
            )
        # Bulk-update all items in one shot — no widget teardown
        rv = self.ids.attendance_rv
        for item in rv.data:
            item["cur_status"] = status
        rv.refresh_from_data()
        self._update_summary()
        label = STATUS_LABEL.get(status, status)
        from components.snackbar import show
        show(f"All students marked {label.lower()}")

    def _on_error(self, msg):
        from components.snackbar import show
        show(str(msg))

    def go_back(self):
        self.manager.transition.direction = "right"
        self.manager.current = "dashboard"
