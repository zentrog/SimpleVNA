"""Kleine Bausteine."""
from .i18n import _t, DEZ

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt


def label(text="", name="", wrap=False):
    w = QtWidgets.QLabel(text)
    if name:
        w.setObjectName(name)
    # lange Texte umbrechen immer, sonst zwingen sie das Fenster auf kleinen Bildschirmen zu waagerechtem Scrollen
    w.setWordWrap(wrap or len(text) > 40 or "\n" in text)
    return w


class _KlickLabel(QtWidgets.QLabel):
    def __init__(self, text, slot):
        super().__init__(text)
        self._slot = slot
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._slot()
        super().mousePressEvent(e)


def klick_label(slot, text="", name="", wrap=False):
    """Beschriftung, die beim Anklicken etwas ausloest (zum Beispiel zur passenden Seite springen)."""
    w = _KlickLabel(text, slot)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap or len(text) > 40 or "\n" in text)
    return w


def button(text, slot=None, name="", checkable=False):
    b = QtWidgets.QPushButton(text)
    if name:
        b.setObjectName(name)
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if slot:
        b.clicked.connect(lambda _=False: slot())
    return b


class Zahlenfeld(QtWidgets.QDoubleSpinBox):
    """Zahlenfeld, das Komma und Punkt als Dezimalzeichen annimmt und beim Anklicken alles markiert,
    damit ein Text wie „unbekannt“ nicht erst gelöscht werden muss."""

    def focusInEvent(self, e):
        super().focusInEvent(e)
        QtCore.QTimer.singleShot(0, self.selectAll)

    def _zeigt_sondertext(self):
        return bool(self.specialValueText()) and self.lineEdit().text() == self.specialValueText()

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        if self._zeigt_sondertext():
            self.selectAll()

    def keyPressEvent(self, e):
        if self._zeigt_sondertext() and e.text() and e.text().isprintable():
            self.selectAll()  # „unbekannt“ wird beim Tippen ersetzt statt abgelehnt
        super().keyPressEvent(e)

    def valueFromText(self, text):
        return super().valueFromText((text.replace(",", ".") if DEZ == "." else text.replace(".", ",")))

    def validate(self, text, pos):
        return super().validate((text.replace(",", ".") if DEZ == "." else text.replace(".", ",")), pos)


def spin(lo, hi, value, suffix="", decimals=0, tip=""):
    s = Zahlenfeld()
    s.setRange(lo, hi)
    s.setDecimals(decimals)
    s.setSuffix(suffix)
    s.setValue(value)
    s.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
    s.setMinimumWidth(80)
    s.setToolTip(tip)
    return s


class Para(QtWidgets.QLabel):
    """Umbrochener Absatz, der immer seine volle Hoehe bekommt."""

    def __init__(self, text):
        super().__init__(text)
        self.setWordWrap(True)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._passe_hoehe_an()

    def showEvent(self, e):
        super().showEvent(e)
        self._passe_hoehe_an()

    def _passe_hoehe_an(self):
        # Die Mindesthoehe muss auch wieder kleiner werden, wenn der Absatz breiter wird (sonst bleiben grosse Luecken stehen).
        alt = self.minimumHeight()
        self.setMinimumHeight(0)  # sonst liefert heightForWidth den alten, zu grossen Wert zurueck
        h = self.heightForWidth(self.width())
        self.setMinimumHeight(h if h != alt else alt)


def card(title):
    frame = QtWidgets.QFrame()
    frame.setObjectName("card")
    frame.setMaximumWidth(1000)
    box = QtWidgets.QVBoxLayout(frame)
    box.setContentsMargins(20, 14, 20, 16)
    box.addWidget(label(title, "section"))
    return frame, box


def text_window(parent, title, text):
    """Lange Erklaerung in einem eigenen, rollbaren Fenster."""
    d = QtWidgets.QDialog(parent)
    d.setWindowTitle(title)
    d.resize(720, 560)
    box = QtWidgets.QVBoxLayout(d)
    view = QtWidgets.QPlainTextEdit(text)
    view.setReadOnly(True)
    box.addWidget(view)
    box.addWidget(button(_t("Schließen"), d.accept), 0, Qt.AlignmentFlag.AlignRight)
    d.show()
    return d
