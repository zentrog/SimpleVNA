"""Farben und Schrift: Vorlagen, eigene Farben, gespeichert beim Benutzer."""
from .i18n import _t, _tk

import json

from . import core

ROLES = [("bg", _t("Hintergrund")), ("panel", _t("Felder und Kästen")), ("line", _t("Linien und Gitter")),
         ("text", _t("Schrift")), ("dim", _t("Nebentext")), ("accent", _t("Hauptfarbe (Knöpfe, erste Kurve)")),
         ("warn", _t("Warnung")), ("bad", _tk("Fehler", "Fehlerfarbe")), ("blue", _t("Zweite Kurve")), ("ref", _t("Referenzkurve"))]


def _p(*v):
    return dict(zip((r for r, _ in ROLES), v))


PRESETS = {
    "SimpleVNA (Grün, wie am Gerät)": _p("#0d1410", "#141f18", "#27382d", "#e6f4ea", "#9dbba8", "#3ddc84", "#ffc857", "#ff6b6b", "#5ab0ff", "#c58bff"),
    "Dunkelblau": _p("#0f1420", "#182033", "#2c3a57", "#e8eefc", "#a3b0cc", "#4da3ff", "#ffc857", "#ff6b6b", "#44e0c0", "#c58bff"),
    "Grau": _p("#1b1b1d", "#252528", "#3c3c42", "#eeeeee", "#aaaaaf", "#7aa2f7", "#e5b567", "#e5646e", "#9ece6a", "#bb9af7"),
    "Bernstein": _p("#15100a", "#211a10", "#40331f", "#ffedc7", "#c2ab7f", "#ffb000", "#ffd966", "#ff6b4a", "#6fd0ff", "#d0a0ff"),
    "Hell": _p("#f2f4f3", "#ffffff", "#ccd5d0", "#101815", "#51645a", "#0a7d45", "#9a6200", "#c22b2b", "#1463c4", "#7b3fc4"),
    "Hoher Kontrast": _p("#000000", "#000000", "#777777", "#ffffff", "#dddddd", "#00ff66", "#ffe000", "#ff4040", "#40c0ff", "#ff80ff"),
}


class Theme:
    def __init__(self):
        self.preset = next(iter(PRESETS))
        self.size = 11
        self.uhr_sync = True    # beim Verbinden die Uhr des Geraets auf die PC-Zeit stellen
        self.rl_minus = False   # Rueckflussdaempfung mit Minuszeichen zeigen (-26 dB statt 26 dB)
        self.__dict__.update(PRESETS[self.preset])

    def use(self, preset):
        self.preset = preset
        self.__dict__.update(PRESETS[preset])

    def level(self, n):
        return (self.accent, self.warn, self.bad)[n]

    def on_accent(self):
        """Lesbare Schrift auf der Hauptfarbe."""
        r, g, b = (int(self.accent[i:i + 2], 16) for i in (1, 3, 5))
        return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 140 else "#ffffff"

    def save(self):
        data = {r: getattr(self, r) for r, _ in ROLES}
        data.update(preset=self.preset, size=self.size, rl_minus=self.rl_minus, uhr_sync=self.uhr_sync)
        (core.data_dir() / "aussehen.json").write_text(json.dumps(data), encoding="utf-8")

    def load(self):
        try:
            data = json.loads((core.data_dir() / "aussehen.json").read_text(encoding="utf-8"))
            if data.get("preset") == "Grün (wie am Gerät)":   # frueherer Name der Standardfarben
                data["preset"] = next(iter(PRESETS))
            self.__dict__.update({k: v for k, v in data.items() if k in self.__dict__})
        except (OSError, ValueError):
            pass
        return self

    def stylesheet(self):
        t, s, on = self, self.size, self.on_accent()
        return _t('\nQWidget {{ background:{0}; color:{1}; font-size:{2}pt; font-family:"Segoe UI"; }}\nQLabel, QCheckBox {{ background:transparent; }}\n#side QLabel {{ background:transparent; }}\n#navgroup {{ color:{3}; font-size:{4}pt; font-weight:700; padding:0 6px 0 0; }}\n#navline {{ background:{5}; border:none; }}\n#sub {{ color:{6}; font-size:{7}pt; }}\n#state {{ background:{8}; border:1px solid {9}; border-radius:8px; padding:8px 10px; }}\n#side #state {{ background:{10}; }}\n#hilfe {{ background:{11}; border:2px solid {12}; border-radius:10px; padding:14px 18px; }}\n#side, #card, #card > QWidget, #card QScrollArea QWidget {{ background:{13}; }}\n#card {{ border:1px solid {14}; border-radius:10px; }}\n#title {{ font-size:{15}pt; font-weight:600; }}\n#brand {{ font-size:{16}pt; font-weight:800; color:{17}; }}\n#section {{ font-size:{18}pt; font-weight:700; color:{19}; }}\n#big {{ font-size:{20}pt; font-weight:700; }}\n#lead {{ font-size:{21}pt; }}\n#dim {{ color:{22}; }}\nQToolTip {{ background:{23}; color:{24}; border:1px solid {25}; padding:6px; }}\nQPushButton {{ background:{26}; border:1px solid {27}; border-radius:8px; padding:7px 14px; }}\nQPushButton:hover {{ border-color:{28}; }}\nQPushButton:checked, #card QPushButton:checked {{ background:{29}; color:{30}; border-color:{31}; font-weight:600; }}\nQPushButton:disabled {{ color:{32}; border-color:{33}; }}\nQPushButton#go {{ background:{34}; color:{35}; font-size:{36}pt; font-weight:700; padding:11px 30px; }}\nQPushButton#go:disabled {{ background:{37}; color:{38}; }}\nQPushButton#nav {{ text-align:left; padding:7px 12px 7px 14px; font-size:{39}pt; border:none; border-left:4px solid transparent; border-radius:6px; }}\nQPushButton#nav:hover {{ background:{40}; }}\nQPushButton#nav:checked {{ background:{41}; color:{42}; border-left:4px solid {43}; font-weight:700; }}\nQComboBox, QDoubleSpinBox, QSpinBox, QLineEdit, QPlainTextEdit {{ background:{44}; border:1px solid {45}; border-radius:6px; padding:5px 8px; }}\nQComboBox QAbstractItemView {{ background:{46}; selection-background-color:{47}; selection-color:{48}; }}\nQTabWidget::pane {{ border:1px solid {49}; }}\nQTabBar::tab {{ background:{50}; padding:8px 16px; border:1px solid {51}; }}\nQTabBar::tab:selected {{ background:{52}; color:{53}; }}\nQMenu {{ background:{54}; border:1px solid {55}; }}\nQMenu::item {{ padding:6px 24px; }}\nQMenu::item:selected {{ background:{56}; color:{57}; }}\nQTableWidget {{ background:{58}; gridline-color:{59}; border:none; }}\nQHeaderView::section {{ background:{60}; color:{61}; border:1px solid {62}; padding:4px; }}\nQRadioButton {{ background:transparent; spacing:10px; padding:4px; }}\nQRadioButton::indicator {{ width:14px; height:14px; border-radius:8px; border:2px solid {63}; }}\nQRadioButton::indicator:checked {{ background:{64}; border-color:{65}; }}\nQCheckBox::indicator {{ width:14px; height:14px; border-radius:3px; border:2px solid {66}; }}\nQCheckBox::indicator:checked {{ background:{67}; border-color:{68}; }}\nQProgressBar {{ background:{69}; border:none; border-radius:4px; max-height:8px; min-height:8px; }}\nQProgressBar::chunk {{ background:{70}; border-radius:4px; }}\nQScrollArea {{ border:none; }}\nQScrollBar:vertical {{ background:{71}; width:12px; margin:0; }}\nQScrollBar:horizontal {{ background:{72}; height:12px; margin:0; }}\nQScrollBar::handle {{ background:{73}; border-radius:5px; margin:1px; min-height:40px; min-width:40px; }}\nQScrollBar::handle:hover {{ background:{74}; }}\nQScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}\nQScrollBar::add-page, QScrollBar::sub-page {{ background:none; }}\nQSplitter::handle {{ background:{75}; }}\n').format(t.bg, t.text, s, t.dim, s - 2, t.line, t.dim, s - 1, t.bg, t.line, t.bg, t.panel, t.warn, t.panel, t.line, s + 9, s + 8, t.accent, s + 3, t.accent, s + 11, s + 3, t.dim, t.panel, t.text, t.accent, t.panel, t.line, t.accent, t.accent, on, t.accent, t.dim, t.line, t.accent, on, s + 3, t.line, t.dim, s + 1, t.bg, t.bg, t.accent, t.accent, t.panel, t.line, t.panel, t.accent, on, t.line, t.bg, t.line, t.accent, on, t.panel, t.line, t.accent, on, t.panel, t.line, t.bg, t.dim, t.line, t.dim, t.accent, t.accent, t.dim, t.accent, t.accent, t.panel, t.accent, t.bg, t.bg, t.line, t.accent, t.line)


T = Theme()
