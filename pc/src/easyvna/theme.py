"""Farben und Schrift: Vorlagen, eigene Farben, gespeichert beim Benutzer."""

import json

from . import core

ROLES = [("bg", "Hintergrund"), ("panel", "Felder und Kästen"), ("line", "Linien und Gitter"),
         ("text", "Schrift"), ("dim", "Nebentext"), ("accent", "Hauptfarbe (Knöpfe, erste Kurve)"),
         ("warn", "Warnung"), ("bad", "Fehler"), ("blue", "Zweite Kurve"), ("ref", "Referenzkurve")]


def _p(*v):
    return dict(zip((r for r, _ in ROLES), v))


PRESETS = {
    "Grün (wie am Gerät)": _p("#0d1410", "#141f18", "#27382d", "#e6f4ea", "#9dbba8", "#3ddc84", "#ffc857", "#ff6b6b", "#5ab0ff", "#c58bff"),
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
            self.__dict__.update({k: v for k, v in data.items() if k in self.__dict__})
        except (OSError, ValueError):
            pass
        return self

    def stylesheet(self):
        t, s, on = self, self.size, self.on_accent()
        return f"""
QWidget {{ background:{t.bg}; color:{t.text}; font-size:{s}pt; font-family:"Segoe UI"; }}
QLabel, QCheckBox {{ background:transparent; }}
#side QLabel {{ background:transparent; }}
#navgroup {{ color:{t.dim}; font-size:{s - 2}pt; font-weight:700; padding:0 6px 0 0; }}
#navline {{ background:{t.line}; border:none; }}
#sub {{ color:{t.dim}; font-size:{s - 1}pt; }}
#state {{ background:{t.bg}; border:1px solid {t.line}; border-radius:8px; padding:8px 10px; }}
#side #state {{ background:{t.bg}; }}
#hilfe {{ background:{t.panel}; border:2px solid {t.warn}; border-radius:10px; padding:14px 18px; }}
#side, #card, #card > QWidget, #card QScrollArea QWidget {{ background:{t.panel}; }}
#card {{ border:1px solid {t.line}; border-radius:10px; }}
#title {{ font-size:{s + 9}pt; font-weight:600; }}
#brand {{ font-size:{s + 8}pt; font-weight:800; color:{t.accent}; }}
#section {{ font-size:{s + 3}pt; font-weight:700; color:{t.accent}; }}
#big {{ font-size:{s + 11}pt; font-weight:700; }}
#lead {{ font-size:{s + 3}pt; }}
#dim {{ color:{t.dim}; }}
QToolTip {{ background:{t.panel}; color:{t.text}; border:1px solid {t.accent}; padding:6px; }}
QPushButton {{ background:{t.panel}; border:1px solid {t.line}; border-radius:8px; padding:7px 14px; }}
QPushButton:hover {{ border-color:{t.accent}; }}
QPushButton:checked, #card QPushButton:checked {{ background:{t.accent}; color:{on}; border-color:{t.accent}; font-weight:600; }}
QPushButton:disabled {{ color:{t.dim}; border-color:{t.line}; }}
QPushButton#go {{ background:{t.accent}; color:{on}; font-size:{s + 3}pt; font-weight:700; padding:11px 30px; }}
QPushButton#go:disabled {{ background:{t.line}; color:{t.dim}; }}
QPushButton#nav {{ text-align:left; padding:7px 12px 7px 14px; font-size:{s + 1}pt; border:none; border-left:4px solid transparent; border-radius:6px; }}
QPushButton#nav:hover {{ background:{t.bg}; }}
QPushButton#nav:checked {{ background:{t.bg}; color:{t.accent}; border-left:4px solid {t.accent}; font-weight:700; }}
QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit, QPlainTextEdit {{ background:{t.panel}; border:1px solid {t.line}; border-radius:6px; padding:5px 8px; }}
QComboBox QAbstractItemView {{ background:{t.panel}; selection-background-color:{t.accent}; selection-color:{on}; }}
QTabWidget::pane {{ border:1px solid {t.line}; }}
QTabBar::tab {{ background:{t.bg}; padding:8px 16px; border:1px solid {t.line}; }}
QTabBar::tab:selected {{ background:{t.accent}; color:{on}; }}
QMenu {{ background:{t.panel}; border:1px solid {t.line}; }}
QMenu::item {{ padding:6px 24px; }}
QMenu::item:selected {{ background:{t.accent}; color:{on}; }}
QTableWidget {{ background:{t.panel}; gridline-color:{t.line}; border:none; }}
QHeaderView::section {{ background:{t.bg}; color:{t.dim}; border:1px solid {t.line}; padding:4px; }}
QRadioButton {{ background:transparent; spacing:10px; padding:4px; }}
QRadioButton::indicator {{ width:14px; height:14px; border-radius:8px; border:2px solid {t.dim}; }}
QRadioButton::indicator:checked {{ background:{t.accent}; border-color:{t.accent}; }}
QCheckBox::indicator {{ width:14px; height:14px; border-radius:3px; border:2px solid {t.dim}; }}
QCheckBox::indicator:checked {{ background:{t.accent}; border-color:{t.accent}; }}
QProgressBar {{ background:{t.panel}; border:none; border-radius:4px; max-height:8px; min-height:8px; }}
QProgressBar::chunk {{ background:{t.accent}; border-radius:4px; }}
QScrollArea {{ border:none; }}
QScrollBar:vertical {{ background:{t.bg}; width:12px; margin:0; }}
QScrollBar:horizontal {{ background:{t.bg}; height:12px; margin:0; }}
QScrollBar::handle {{ background:{t.line}; border-radius:5px; margin:1px; min-height:40px; min-width:40px; }}
QScrollBar::handle:hover {{ background:{t.accent}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:none; }}
QSplitter::handle {{ background:{t.line}; }}
"""


T = Theme()
