"""Eigene Antennenart anlegen oder bearbeiten, mit Herstellerangaben."""
from .i18n import _t
from PySide6 import QtWidgets
from .widgets import Zahlenfeld

FELDER = (
    ("hersteller", _t("Hersteller / Modell"), _t("zum Beispiel Diamond X-50")),
    ("bereich", _t("Frequenzbereich laut Hersteller"), _t("zum Beispiel 144–146 und 430–440 MHz")),
    ("laenge", _t("Länge / Maße laut Hersteller"), _t("zum Beispiel 1,70 m")),
    ("gewinn", _t("Gewinn / Besonderheiten"), _t("zum Beispiel 4,5 dBi")),
    ("swr", _t("SWR laut Hersteller"), _t("zum Beispiel unter 1,5")),
)


def info_text(info):
    """Die Herstellerangaben als lesbarer Text für die Anzeige unter der Auswahl."""
    zeilen = []
    for key, name, _h in FELDER:
        if info.get(key):
            zeilen.append(f"{name}: {info[key]}")
    if info.get("notizen"):
        zeilen.append(_t('Notizen: {0}').format(info['notizen']))
    return "\n".join(zeilen)


class AntennenDialog(QtWidgets.QDialog):
    def __init__(self, parent, name="", faktor=0.0, where="", info=None):
        super().__init__(parent)
        info = info or {}
        self.setWindowTitle(_t("Eigene Antennenart"))
        self.setMinimumWidth(520)
        lay = QtWidgets.QVBoxLayout(self)
        erklaerung = QtWidgets.QLabel(
            _t("Trage ein, was du über die Antenne weißt, zum Beispiel aus dem Datenblatt oder von der Verpackung. "
            "Alles außer dem Namen ist freiwillig. Die Angaben stehen später unter der Auswahl und helfen dir "
            "beim Vergleichen mit der Messung."))
        erklaerung.setWordWrap(True)
        lay.addWidget(erklaerung)
        form = QtWidgets.QFormLayout()
        self.name = QtWidgets.QLineEdit(name)
        self.name.setPlaceholderText(_t("zum Beispiel Fuchs-Dipol 40 m"))
        form.addRow(_t("Name der Antennenart *"), self.name)
        self.edits = {}
        for key, titel, hilfe in FELDER:
            e = QtWidgets.QLineEdit(info.get(key, ""))
            e.setPlaceholderText(hilfe)
            self.edits[key] = e
            form.addRow(titel, e)
        self.notizen = QtWidgets.QPlainTextEdit(info.get("notizen", ""))
        self.notizen.setPlaceholderText(_t("Alles, was dir wichtig ist: Aufbauhöhe, Radials, Besonderheiten, Bezugsquelle ..."))
        self.notizen.setFixedHeight(80)
        form.addRow(_t("Eigene Notizen"), self.notizen)
        self.where = QtWidgets.QLineEdit(where)
        self.where.setPlaceholderText(_t("zum Beispiel am Drahtende (leer lassen, wenn du es nicht weißt)"))
        form.addRow(_t("Wo wird gekürzt oder verlängert?"), self.where)
        self.faktor = Zahlenfeld()
        self.faktor.setRange(0, 5000)
        self.faktor.setDecimals(1)
        self.faktor.setValue(faktor or 0.0)
        self.faktor.setSpecialValueText(_t("unbekannt"))
        self.faktor.setToolTip(_t("Länge in Metern mal Frequenz in MHz. Ein Halbwellen-Dipol hat 142,5. "
                               "Unbekannt: Das Programm gibt dann nur eine Prozentangabe."))
        form.addRow(_t("Faustwert (Länge in m mal MHz)"), self.faktor)
        lay.addLayout(form)
        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText(_t("Speichern"))
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(_t("Abbrechen"))
        knoepfe.accepted.connect(self._ok)
        knoepfe.rejected.connect(self.reject)
        lay.addWidget(knoepfe)

    def _ok(self):
        if self.name.text().strip():
            self.accept()
        else:
            self.name.setFocus()

    def ergebnis(self):
        info = {k: e.text().strip() for k, e in self.edits.items() if e.text().strip()}
        if self.notizen.toPlainText().strip():
            info["notizen"] = self.notizen.toPlainText().strip()
        return self.name.text().strip(), self.faktor.value(), self.where.text().strip(), info
