from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.widget import Widget
from kivy.graphics import Color, Ellipse, Line
from kivy.utils import get_color_from_hex
from kivymd.uix.dialog import (
    MDDialog, MDDialogHeadlineText,
    MDDialogContentContainer, MDDialogButtonContainer,
)
from kivymd.uix.button import MDButton, MDButtonText
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.selectioncontrol import MDCheckbox
from kivy.uix.gridlayout import GridLayout
from theme.manager import PALETTES, load, save, apply
from kivy.app import App


class _Swatch(ButtonBehavior, Widget):
    """Tappable colour circle."""

    def __init__(self, palette: str, hex_color: str,
                 selected: bool, on_tap, **kw):
        super().__init__(**kw)
        self.palette_name = palette
        self.hex_color    = hex_color
        self._selected    = selected
        self._on_tap      = on_tap
        self.size_hint    = None, None
        self.size         = dp(44), dp(44)
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        r, g, b, a = get_color_from_hex(self.hex_color)
        with self.canvas:
            Color(r, g, b, 1)
            Ellipse(pos=(self.x, self.y), size=self.size)
            if self._selected:
                Color(1, 1, 1, 1)
                cx = self.center_x
                cy = self.center_y
                radius = min(self.width, self.height) / 2
                Line(circle=(cx, cy, radius * 0.42), width=dp(2.5))

    def on_release(self):
        self._on_tap(self.palette_name)


class ThemePickerDialog(MDDialog):

    def __init__(self, **kw):
        self._prefs   = load()
        self._palette = self._prefs["palette"]
        self._style   = self._prefs["style"]

        # Colour grid
        grid = GridLayout(
            cols=5,
            spacing=dp(10),
            padding=[dp(8), dp(4)],
            size_hint_y=None,
            height=dp(110),
        )
        self._swatches = {}
        for display_name, palette, hex_c in PALETTES:
            sw = _Swatch(
                palette=palette,
                hex_color=hex_c,
                selected=(palette == self._palette),
                on_tap=self._select_palette,
            )
            grid.add_widget(sw)
            self._swatches[palette] = sw

        # Dark mode row — use MDCheckbox, not MDSwitch (MDSwitch crashes
        # when instantiated in Python before KV thumb rules are loaded)
        dark_row = MDBoxLayout(
            orientation="horizontal",
            adaptive_height=True,
            padding=[dp(4), dp(8)],
            spacing=dp(8),
        )
        lbl = MDLabel(
            text="Dark mode",
            font_style="Body",
            role="large",
            adaptive_height=True,
            size_hint_x=1,
            pos_hint={"center_y": 0.5},
        )
        self._checkbox = MDCheckbox(
            active=(self._style == "Dark"),
            size_hint=(None, None),
            size=(dp(36), dp(36)),
            pos_hint={"center_y": 0.5},
        )
        self._checkbox.bind(active=self._on_style_toggle)
        dark_row.add_widget(lbl)
        dark_row.add_widget(self._checkbox)

        content = MDDialogContentContainer(
            MDBoxLayout(
                grid,
                dark_row,
                orientation="vertical",
                adaptive_height=True,
                spacing=dp(8),
                pos_hint = {"center_x":.5}
            ),
            orientation="vertical",
        )

        buttons = MDDialogButtonContainer(
            MDButton(
                MDButtonText(text="Cancel"),
                style="text",
                on_release=lambda *_: self.dismiss(),
            ),
            MDButton(
                MDButtonText(text="Apply"),
                style="filled",
                on_release=self._apply,
            ),
            spacing=dp(8),
        )

        super().__init__(
            MDDialogHeadlineText(text="Choose Theme"),
            content,
            buttons,
            **kw,
        )

    def _select_palette(self, palette: str):
        old = self._swatches.get(self._palette)
        if old:
            old._selected = False
            old._draw()
        self._palette = palette
        new = self._swatches.get(palette)
        if new:
            new._selected = True
            new._draw()

    def _on_style_toggle(self, instance, value):
        self._style = "Dark" if value else "Light"

    def _apply(self, *_):
        save(self._palette, self._style)
        apply(App.get_running_app())
        self.dismiss()
