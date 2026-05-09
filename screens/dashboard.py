from kivy.lang import Builder
from kivy.clock import Clock
from kivy.animation import Animation
from kivymd.uix.screen import MDScreen
from datetime import datetime

Builder.load_file("screens/dashboard.kv")


class DashboardScreen(MDScreen):
    teacher: dict = {}

    def on_enter(self, *args):
        self._normalize_teacher()
        self._set_greeting()
        self._load_data()
        self._animate_cards()

    def _normalize_teacher(self):
        """
        Your backend returns:
        {
            ...
            "classes": [{"id": "...", "name": "..."}]
        }

        Frontend expects teacher["c_id"].
        So we inject it here.
        """
        if not self.teacher:
            return

        classes = self.teacher.get("classes", [])
        if classes and isinstance(classes, list):
            first_class = classes[0]
            if isinstance(first_class, dict):
                self.teacher["c_id"] = first_class.get("id", "")
                self.teacher["c_name"] = first_class.get("name", "")

    def _set_greeting(self):
        hour = datetime.now().hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"

        name = ""
        if self.teacher:
            name = self.teacher.get("name", "")
        first = name.split()[0] if name else "Teacher"
        self.ids.greeting.text = f"{greeting}, {first}"
        self.ids.date_label.text = datetime.now().strftime("%A, %d %B %Y")

    def _animate_cards(self):
        cards = ["banner_card", "card_morning", "card_evening", "card_students"]
        for i, cid in enumerate(cards):
            card = self.ids.get(cid)
            if not card:
                continue
            card.opacity = 0
            Clock.schedule_once(
                lambda dt, c=card: Animation(opacity=1, duration=0.35, t="out_quad").start(c),
                0.05 + i * 0.1,
            )

    def _load_data(self):
        c_id = self.teacher.get("c_id") if self.teacher else None

        print("DEBUG teacher:", self.teacher)
        print("DEBUG c_id:", c_id)

        if not c_id:
            self._on_error("No class assigned to this teacher.")
            return

        from api.client import get_students, get_class_attendance

        get_students(
            class_id=c_id,
            on_success=self._on_students,
            on_error=self._on_error
        )

        get_class_attendance(
            class_id=c_id,
            period="morning",
            on_success=self._on_morning,
            on_error=self._on_error
        )

        get_class_attendance(
            class_id=c_id,
            period="evening",
            on_success=self._on_evening,
            on_error=self._on_error
        )

    def refresh(self):
        self._load_data()

    def _on_students(self, data):
        students = data.get("items", []) if isinstance(data, dict) else data
        n = len(students)
        self.ids.count_students.text = f"{n} student{'s' if n != 1 else ''}"

    def _on_morning(self, data):
        records = data.get("items", []) if isinstance(data, dict) else data
        self.ids.count_morning.text = str(len(records))

    def _on_evening(self, data):
        records = data.get("items", []) if isinstance(data, dict) else data
        self.ids.count_evening.text = str(len(records))

    def _on_error(self, msg):
        from components.snackbar import show
        show(str(msg))

    def on_nav_switch(self, bar, item, item_icon, item_text):
        if item_text == "Students":
            self.go_students()
        elif item_text == "Profile":
            self.go_profile()

    def go_attendance(self, period):
        screen = self.manager.get_screen("attendance")
        screen.period = period
        screen.teacher = self.teacher
        self.manager.transition.direction = "left"
        self.manager.current = "attendance"

    def go_students(self):
        screen = self.manager.get_screen("students")
        screen.teacher = self.teacher
        self.manager.transition.direction = "left"
        self.manager.current = "students"

    def go_profile(self):
        screen = self.manager.get_screen("profile")
        screen.teacher = self.teacher
        self.manager.transition.direction = "left"
        self.manager.current = "profile"