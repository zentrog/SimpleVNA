"""Standardordner für Bilder, Messdaten, Protokolle und Kalibrierungen. GPL v3 oder neuer.

Ohne Einstellung ist das der Ordner „SimpleVNA“ in den Dokumenten des Benutzers (gleich auf Windows, Linux und Mac).
Der Ordner lässt sich auf der Seite „Aussehen“ ändern. Die Dateidialoge fragen trotzdem jedes Mal nach dem Namen.
"""
import json
import os

from PySide6 import QtCore, QtWidgets

from . import core


def _datei():
    return core.data_dir() / "speichern.json"


def standard_ordner():
    docs = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.StandardLocation.DocumentsLocation)
    return os.path.normpath(os.path.join(docs or os.path.expanduser("~"), "SimpleVNA"))


def eigener_ordner():
    """Vom Benutzer gewählter Ordner oder ''."""
    try:
        return json.loads(_datei().read_text("utf-8")).get("ordner", "")
    except (OSError, ValueError):
        return ""


def setze_ordner(pfad):
    """'' stellt den Standard wieder her."""
    _datei().write_text(json.dumps({"ordner": pfad}, indent=1), "utf-8")


def ordner():
    """Der Ordner, in dem die Dialoge starten. Wird bei Bedarf angelegt."""
    pfad = eigener_ordner() or standard_ordner()
    try:
        os.makedirs(pfad, exist_ok=True)
    except OSError:
        pfad = os.path.expanduser("~")
    return pfad


def _vorschlag(vorgabe):
    """Aus einem blossen Dateinamen wird Ordner + Name; ein schon vollständiger Pfad bleibt."""
    if vorgabe and os.path.dirname(vorgabe):
        return vorgabe
    return os.path.join(ordner(), vorgabe or "")


def speichern_dialog(parent, titel, vorgabe="", filter=""):
    """Wie QFileDialog.getSaveFileName, startet aber im SimpleVNA-Ordner. Gibt (Pfad, Filter) zurück."""
    return QtWidgets.QFileDialog.getSaveFileName(parent, titel, _vorschlag(vorgabe), filter)


def oeffnen_dialog(parent, titel, vorgabe="", filter=""):
    """Wie QFileDialog.getOpenFileName, startet aber im SimpleVNA-Ordner. Gibt (Pfad, Filter) zurück."""
    return QtWidgets.QFileDialog.getOpenFileName(parent, titel, vorgabe or ordner(), filter)
