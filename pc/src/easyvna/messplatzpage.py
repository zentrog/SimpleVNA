"""Seite „Messplatz“: Messkabel mit Klemmen kalibrieren, damit Bauteile genau gemessen werden. GPL v3 oder neuer."""
from .i18n import _t
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from .theme import T
from .widgets import button, label

EINFUEHRUNG = (
    (_t("Worum geht es?"),
     _t("Wenn du ein Bauteil wie eine Spule oder einen Kondensator misst, steckst du es meistens nicht direkt am "
     "Gerät an. Du nimmst ein Messkabel mit Krokoklemmen und klemmst das Bauteil an das Kabelende. Das Kabel "
     "gehört dann mit zur Messung: Für das Gerät sieht „Kabel plus Bauteil“ aus wie ein einziges Bauteil.")),
    (_t("Warum muss ich das Kabel kalibrieren?"),
     _t("Schon ein Meter Kabel wirkt wie eine kleine Spule in Reihe und wie ein kleiner Kondensator nach Masse "
     "(zusammen etwa 250 nH und 80 pF). Bei einem 1-nF-Kondensator oder einer 33-µH-Spule verfälscht das die "
     "Werte deutlich, vor allem bei höheren Frequenzen. Kalibrierst du am Kabelende, rechnet das Gerät das Kabel "
     "samt Klemmen heraus. Dann misst du genau das Bauteil.")),
    (_t("Was brauche ich?"),
     _t("Dein Messkabel mit den Klemmen und einen Widerstand mit 50 Ohm (den Wert kannst du mit einem Multimeter "
     "nachprüfen, 49,9 Ohm oder 51 Ohm sind in Ordnung). Mehr nicht. Ein Widerstand mit "
     "kurzen Beinen ist besser als einer mit langen, denn lange Beine wirken bei hohen Frequenzen wie eine Spule.")),
    (_t("Was ist der Unterschied zur normalen Kalibrierung?"),
     _t("Die Seite „Kalibrieren“ stellt das Gerät direkt an den Anschlüssen ein, mit den Teilen aus dem Kalibriersatz. "
     "Der Messplatz stellt es am Ende deines Kabels ein. Es gilt immer die zuletzt gemachte Kalibrierung. "
     "Das Programm zeigt dir links unten, welche gerade gilt, damit du sie nicht verwechselst. "
     "Wechselst du das Kabel, musst du den Messplatz neu kalibrieren.")),
)

SCHRITTE = (
    ("open", _t("OFFEN: Klemmen auseinander"),
     _t("Halte die beiden Krokoklemmen am Kabelende auseinander in die Luft. Sie dürfen nichts berühren, auch dich "
     "nicht und nicht den Tisch. Dann geht kein Strom, das ist „offen“.")),
    ("short", _t("KURZ: Klemmen zusammen"),
     _t("Klemme die beiden Krokoklemmen direkt aneinander, Metall auf Metall. Das ist der Kurzschluss.")),
    ("load", _t("LAST: 50-Ohm-Widerstand"),
     _t("Klemme den 50-Ohm-Widerstand zwischen die beiden Klemmen, eine Klemme an jedes Bein. Er ist der Abschluss, "
     "den das Gerät als „genau 50 Ohm“ kennt. Fass den Widerstand dabei nicht an den Beinen an.")),
)


class Anschluss(QtWidgets.QWidget):
    """Kleines Bild: Gerät, Kabel, Klemmen und was zwischen den Klemmen sitzt."""

    def __init__(self):
        super().__init__()
        self.was = ""
        self.setFixedHeight(80)

    def set(self, was):
        self.was = was
        self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 2))
        p.setBrush(QtGui.QColor(T.panel))
        p.drawRoundedRect(QtCore.QRectF(2, 14, 110, 52), 8, 8)
        p.setPen(QtGui.QColor(T.text))
        p.drawText(QtCore.QRectF(2, 14, 110, 52), Qt.AlignmentFlag.AlignCenter, _t("Gerät"))
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 3))
        p.drawLine(112, 40, 330, 40)
        p.setPen(QtGui.QColor(T.dim))
        p.drawText(150, 32, _t("Messkabel (1 m)"))
        # Klemmen
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 3))
        p.drawLine(330, 40, 350, 28)
        p.drawLine(330, 40, 350, 52)
        if self.was == "short":
            p.drawLine(350, 28, 350, 52)
            note = _t("Klemmen zusammen")
        elif self.was == "load":
            p.drawLine(350, 28, 372, 28)
            p.drawLine(350, 52, 372, 52)
            p.setBrush(QtGui.QColor(T.panel))
            p.drawRoundedRect(QtCore.QRectF(372, 26, 56, 28), 5, 5)
            p.setPen(QtGui.QColor(T.text))
            p.drawText(QtCore.QRectF(372, 26, 56, 28), Qt.AlignmentFlag.AlignCenter, "50 Ω")
            note = _t("Widerstand zwischen den Klemmen")
        else:
            note = _t("Klemmen offen, in der Luft")
        p.setPen(QtGui.QColor(T.dim))
        p.drawText(300, 72, note)
