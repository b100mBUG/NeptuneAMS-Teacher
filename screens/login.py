from kivy.animation import Animation
from kivy.clock import Clock
from kivy.lang import Builder
from kivymd.uix.screen import MDScreen

Builder.load_file("screens/login.kv")


class LoginScreen(MDScreen):

    def on_enter(self, *args):
        self._animate_in()

    def _animate_in(self):
        hero  = self.ids.hero_box
        form  = self.ids.form_box
        btn   = self.ids.login_btn

        for w in (hero, form, btn):
            w.opacity = 0

        Animation(opacity=1, duration=0.5, t="out_quad").start(hero)
        Clock.schedule_once(
            lambda dt: Animation(opacity=1, duration=0.45, t="out_quad").start(form), 0.25)
        Clock.schedule_once(
            lambda dt: Animation(opacity=1, duration=0.4, t="out_quad").start(btn), 0.45)

    def do_login(self):
        email    = self.ids.email_field.text.strip()
        password = self.ids.password_field.text.strip()
        slug = self.ids.slug_field.text.strip()

        if not email or not password or not slug:
            from components.snackbar import show
            show("Please fill in all the fields")
            return

        self.ids.login_btn.disabled = True
        self.ids.spinner.active     = True

        from api.client import login


        login(email, password, slug, self._on_success, self._on_error)

    def _on_success(self, data):
        if data.get("role") != "teacher":
            self._on_error("This app is for teachers only.")
            return
        self.ids.login_btn.disabled = False
        self.ids.spinner.active     = False
        from api.client import set_token, get_me_teacher
        set_token(data["access_token"])
        get_me_teacher(
            lambda user: self._finish_login(data["access_token"], user),
            self._on_error,
        )

    def _finish_login(self, token, user):
        from utils.session import save

        # Pick the first class from the teacher's classes list
        if user.get("classes"):
            user["c_id"] = user["classes"][0]["id"]
        else:
            user["c_id"] = None  # or handle "no class assigned" case

        save(token, user)

        dash = self.manager.get_screen("dashboard")
        dash.teacher = user
        self.manager.transition.direction = "left"
        self.manager.current = "dashboard"

    def _on_error(self, msg):
        self.ids.login_btn.disabled = False
        self.ids.spinner.active     = False
        from components.snackbar import show
        show(str(msg))
