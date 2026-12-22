"""Aussehen im Windows-Rahmen: Fensterleiste in den Programmfarben und eigene Menuesymbole im Stil des Zeichens."""
import ctypes
import sys

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from .theme import T


def _colorref(color):
    c = QtGui.QColor(color)
    return ctypes.c_int(c.red() | c.green() << 8 | c.blue() << 16)


def title_bar(widget):
    """Fensterleiste einfaerben (Windows 11; unter Windows 10 nur hell/dunkel)."""
    if sys.platform != "win32":
        return
    bg = QtGui.QColor(T.bg)
    set_attr = ctypes.windll.dwmapi.DwmSetWindowAttribute
    hwnd = ctypes.c_void_p(int(widget.winId()))
    for attribute, value in ((20, ctypes.c_int(int(bg.lightness() < 128))), (34, _colorref(T.line)),
                             (35, _colorref(T.bg)), (36, _colorref(T.text))):
        set_attr(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))


class TitleBars(QtCore.QObject):
    """Faerbt jedes neue Fenster, auch Meldungen und Dateidialoge von Qt."""

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Type.Show and isinstance(obj, QtWidgets.QWidget) and obj.isWindow():
            title_bar(obj)
        return False


# Linienzeichnungen auf 24 x 24: ("l", Punkte...) Linienzug, ("c", x, y, r) Kreis, ("d", x, y, r) Punkt
SHAPES = (
    (("l", 12, 21, 12, 9), ("l", 5, 4, 12, 11, 19, 4), ("d", 12, 9, 2)),                      # Antenne
    (("c", 5, 17, 2.5), ("c", 19, 7, 2.5), ("l", 7.5, 17, 12, 17, 12, 7, 16.5, 7)),           # Kabel
    (("l", 3, 7, 8, 7, 11, 18, 14, 18, 17, 7, 21, 7),),                                       # Filter
    (("c", 12, 12, 9), ("l", 15.5, 8.5, 13.5, 13.5, 8.5, 15.5, 10.5, 10.5, 15.5, 8.5)),       # Assistenten
    (("c", 12, 12, 7), ("l", 12, 2, 12, 7), ("l", 12, 17, 12, 22), ("l", 2, 12, 7, 12),
     ("l", 17, 12, 22, 12), ("d", 12, 12, 2)),                                                # Kalibrieren
    (("c", 12, 12, 8), ("c", 12, 12, 3.5), ("l", 3, 5, 8, 9.5), ("l", 21, 19, 16, 14.5)),    # Bauen (Ringkern)
    (("l", 2, 12, 6, 12, 8, 7, 11, 17, 14, 7, 16, 12, 22, 12),),                              # Bauteile (Widerstand)
    (("l", 4, 7, 20, 7), ("l", 4, 12, 20, 12), ("l", 4, 17, 20, 17), ("d", 9, 7, 2.6),
     ("d", 15, 12, 2.6), ("d", 7, 17, 2.6)),                                                  # Experte
    (("l", 6, 3, 18, 3, 18, 21, 6, 21, 6, 3), ("l", 9, 7, 15, 7, 15, 13, 9, 13, 9, 7),
     ("d", 12, 17, 1.8)),                                                                     # Geraet
    (("c", 12, 12, 9), ("d", 8, 10, 1.8), ("d", 12, 7.5, 1.8), ("d", 16, 10, 1.8)),           # Aussehen
    (("l", 12, 6, 4, 4, 4, 18, 12, 20, 20, 18, 20, 4, 12, 6, 12, 20),),                       # Verstehen
    (("c", 12, 12, 9), ("l", 12, 11, 12, 17), ("d", 12, 7.5, 1.6)),                           # Ueber
    (("l", 12, 16, 12, 3), ("l", 7, 8, 12, 3, 17, 8), ("l", 4, 15, 4, 21, 20, 21, 20, 15)),   # Updates
    (("l", 4, 8, 20, 8), ("l", 4, 16, 20, 16), ("d", 9, 8, 2.4), ("d", 15, 16, 2.4)),             # Geraet einstellen
)


def icon(index, size=48):
    pm = QtGui.QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.scale(size / 24, size / 24)
    color = QtGui.QColor(T.accent)
    pen = QtGui.QPen(color, 2.2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    for kind, *v in SHAPES[index]:
        p.setPen(Qt.PenStyle.NoPen if kind == "d" else pen)
        p.setBrush(color if kind == "d" else Qt.BrushStyle.NoBrush)
        if kind == "l":
            p.drawPolyline([QtCore.QPointF(v[i], v[i + 1]) for i in range(0, len(v), 2)])
        else:
            p.drawEllipse(QtCore.QPointF(v[0], v[1]), v[2], v[2])
    p.end()
    return QtGui.QIcon(pm)
