import os
os.environ.setdefault("KIVY_ORIENTATION", "portrait")

from kivy.core.window import Window
#Window.size = (400, 800)

# Register all KivyMD widgets used in .kv files before loading screens
from kivymd.app import MDApp
from kivymd.uix.screenmanager import MDScreenManager
from kivymd.uix.gridlayout import MDGridLayout   # used in dashboard.kv
from kivy.uix.screenmanager import SlideTransition

from screens.splash     import SplashScreen
from screens.login      import LoginScreen
from screens.dashboard  import DashboardScreen
from screens.attendance import AttendanceScreen
from screens.students   import StudentsScreen
from screens.profile    import ProfileScreen, ClassBreakdownRow, WeekRow


class AttendEaseApp(MDApp):

    def build(self):
        self.title = "AttendEase"
        self.theme_cls.dynamic_color = False

        from theme.manager import apply
        apply(self)

        sm = MDScreenManager(transition=SlideTransition())
        sm.add_widget(SplashScreen(name="splash"))
        sm.add_widget(LoginScreen(name="login"))
        sm.add_widget(DashboardScreen(name="dashboard"))
        sm.add_widget(AttendanceScreen(name="attendance"))
        sm.add_widget(StudentsScreen(name="students"))
        sm.add_widget(ProfileScreen(name="profile"))

        sm.current = "splash"
        return sm


if __name__ == "__main__":
    AttendEaseApp().run()