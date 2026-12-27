"""Zeichen von SimpleVNA: eine SWR-Kurve mit ihrem Tiefpunkt. Wird gezeichnet, nicht geladen. GPL v3 oder neuer."""
from PySide6 import QtCore, QtGui

GREEN, DARK, DEEP, GRID = "#3ddc84", "#12231a", "#08100c", "#24402f"


def pixmap(size):
    pm = QtGui.QPixmap(size, size)
    pm.fill(QtCore.Qt.GlobalColor.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.scale(size / 100, size / 100)
    back = QtGui.QLinearGradient(0, 0, 0, 100)
    back.setColorAt(0, QtGui.QColor(DARK))
    back.setColorAt(1, QtGui.QColor(DEEP))
    p.setPen(QtCore.Qt.PenStyle.NoPen)
    p.setBrush(back)
    p.drawRoundedRect(QtCore.QRectF(2, 2, 96, 96), 22, 22)
    if size >= 40:  # Gitter nur, wenn man es noch erkennt
        p.setPen(QtGui.QPen(QtGui.QColor(GRID), 1.4))
        for v in (30, 50, 70):
            p.drawLine(QtCore.QPointF(14, v), QtCore.QPointF(86, v))
    path = QtGui.QPainterPath(QtCore.QPointF(16, 24))
    path.cubicTo(36, 30, 40, 74, 50, 74)
    path.cubicTo(60, 74, 64, 30, 84, 24)
    pen = QtGui.QPen(QtGui.QColor(GREEN), 9 if size >= 40 else 13)
    pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
    p.strokePath(path, pen)
    p.setPen(QtCore.Qt.PenStyle.NoPen)
    p.setBrush(QtGui.QColor("#ffffff"))
    p.drawEllipse(QtCore.QPointF(50, 74), 8, 8)
    p.end()
    return pm


def icon():
    ic = QtGui.QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(pixmap(s))
    return ic
