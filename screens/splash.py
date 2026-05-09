from kivy.animation import Animation
from kivy.clock import Clock
from kivy.lang import Builder
from kivymd.uix.screen import MDScreen

Builder.load_file("screens/splash.kv")


class SplashScreen(MDScreen):

    def on_enter(self, *args):
        self._animate()
        Clock.schedule_once(self._check_session, 2.4)

    def _animate(self):
        icon  = self.ids.splash_icon
        title = self.ids.splash_title
        sub   = self.ids.splash_sub

        for w in (icon, title, sub):
            w.opacity = 0

        Animation(opacity=1, duration=0.7, t="out_quad").start(icon)
        Clock.schedule_once(
            lambda dt: Animation(opacity=1, duration=0.5, t="out_quad").start(title), 0.5)
        Clock.schedule_once(
            lambda dt: Animation(opacity=1, duration=0.5, t="out_quad").start(sub), 0.9)

    def _check_session(self, dt):
        from utils.session import load
        from api.client import set_token
        token, user = load()
        if token and user:
            set_token(token)
            dash = self.manager.get_screen("dashboard")
            dash.teacher = user
            self.manager.current = "dashboard"
        else:
            self.manager.transition.direction = "left"
            self.manager.current = "login"
