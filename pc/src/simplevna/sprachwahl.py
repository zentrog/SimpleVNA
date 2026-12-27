"""Zwei Flaggen oben rechts: Deutsch und Englisch (Standard: nach System). Die Wahl gilt nach einem Neustart des Programms."""
import os
import sys
import threading

from PySide6 import QtCore, QtGui, QtWidgets

from . import i18n
from .i18n import _t


def flagge(lang: str, w=24, h=16) -> QtGui.QIcon:
    pm = QtGui.QPixmap(w * 2, h * 2)
    pm.fill(QtCore.Qt.GlobalColor.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    W, H = w * 2, h * 2
    if lang == "de":
        for i, c in enumerate(("#000000", "#dd0000", "#ffce00")):
            p.fillRect(0, H * i // 3, W, H // 3 + 1, QtGui.QColor(c))
    else:
        blau, rot, weiss = QtGui.QColor("#012169"), QtGui.QColor("#c8102e"), QtGui.QColor("#ffffff")
        p.fillRect(0, 0, W, H, blau)
        for farbe, dicke in ((weiss, H * 0.22), (rot, H * 0.10)):
            pen = QtGui.QPen(farbe, dicke)
            p.setPen(pen)
            p.drawLine(0, 0, W, H)
            p.drawLine(0, H, W, 0)
            if farbe is rot:
                pass
        p.setPen(QtGui.QPen(weiss, H * 0.36))
        p.drawLine(W // 2, 0, W // 2, H)
        p.drawLine(0, H // 2, W, H // 2)
        p.setPen(QtGui.QPen(rot, H * 0.20))
        p.drawLine(W // 2, 0, W // 2, H)
        p.drawLine(0, H // 2, W, H // 2)
    p.end()
    return QtGui.QIcon(pm)


class Flaggen(QtWidgets.QWidget):
    def __init__(self, window, parent):
        super().__init__(parent)
        self.window = window
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        for lang, tip in (("de", "Deutsch"), ("en", "English")):
            b = QtWidgets.QToolButton()
            b.setIcon(flagge(lang))
            b.setIconSize(QtCore.QSize(24, 16))
            b.setToolTip(tip)
            b.setCheckable(True)
            b.setChecked(i18n.LANG == lang)
            b.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            b.setAccessibleName(tip)
            b.setStyleSheet("QToolButton{border:2px solid transparent;border-radius:4px;padding:1px;background:transparent}"
                            "QToolButton:hover{border-color:#888}QToolButton:checked{border-color:#3ddc84}")
            b.clicked.connect(lambda _=False, l=lang: self.waehle(l))
            row.addWidget(b)
        self.adjustSize()
        self.raise_()

    def positioniere(self):
        p = self.parentWidget()
        self.adjustSize()
        self.move(p.width() - self.width() - 16, 0)
        self.raise_()

    def waehle(self, lang):
        if lang == i18n.LANG:
            for b in self.findChildren(QtWidgets.QToolButton):
                b.setChecked(b.toolTip() == ("English" if lang == "en" else "Deutsch"))
            return
        if lang == "en":
            frage = "The program restarts now to switch to English. Continue?"
            ja, nein = "Restart", "Cancel"
        else:
            frage = "Das Programm startet jetzt neu und wechselt auf Deutsch. Weiter?"
            ja, nein = "Neu starten", "Abbrechen"
        box = QtWidgets.QMessageBox(self.window)
        box.setIcon(QtWidgets.QMessageBox.Icon.Question)
        box.setText(frage)
        b_ja = box.addButton(ja, QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(nein, QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not b_ja:
            for b in self.findChildren(QtWidgets.QToolButton):
                b.setChecked(b.toolTip() == ("English" if i18n.LANG == "en" else "Deutsch"))
            return
        i18n.setze(lang)
        self.window.close()
        orig = getattr(sys, "orig_argv", None) or [sys.executable] + sys.argv[1:]   # orig_argv gibt es erst ab Python 3.10 (Classic: 3.8)
        QtCore.QProcess.startDetached(sys.executable, [a for a in orig[1:] if a != "--neustart"] + ["--neustart"])
        QtWidgets.QApplication.quit()
        # Haengt der USB-Treiber beim Beenden, darf das alte Programm nicht ewig stehen bleiben
        threading.Timer(4.0, os._exit, args=(0,)).start()
