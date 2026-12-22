"""Sichern und Wiederherstellen aller eigenen Daten (Kalibrierung, Aussehen, Baender, Bauteile).
Eine einzige ZIP-Datei, auf Windows, Linux, Raspberry Pi und Mac gleich."""
from .i18n import _t

import time
import zipfile
from pathlib import Path

ERLAUBT = {".json", ".npz", ".s1p", ".s2p", ".txt"}
MAX_EINZEL = 50 * 1024 * 1024
MAX_GESAMT = 200 * 1024 * 1024


def _dir():
    from . import core
    return core.data_dir()


def _passt(name):
    """Dieselbe Regel fuer Sichern und Wiederherstellen: was gesichert wird, laesst sich auch einspielen."""
    return (name != "INFO.txt" and "/" not in name and "\\" not in name and not name.startswith(".")
            and Path(name).suffix.lower() in ERLAUBT)


def sichern(ziel):
    """Schreibt alle eigenen Dateien in die ZIP-Datei ziel. Liefert die Zahl der Dateien.
    Zu grosse Dateien kommen nicht hinein; wird die Sicherung insgesamt zu gross, gibt es eine Meldung
    statt einer Datei, die sich spaeter nicht einspielen liesse."""
    ziel = Path(ziel)
    dateien, gesamt = [], 0
    for p in sorted(_dir().iterdir()):
        if p.is_file() and _passt(p.name) and p.stat().st_size <= MAX_EINZEL:
            dateien.append(p)
            gesamt += p.stat().st_size
    if gesamt > MAX_GESAMT:
        raise ValueError(_t("Die eigenen Daten sind zusammen zu groß für eine Sicherung (über 200 MB)."))
    tmp = ziel.with_name(ziel.name + ".neu")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for p in dateien:
                z.write(p, p.name)
            z.writestr("INFO.txt", _t("SimpleVNA Sicherung vom ") + time.strftime("%d.%m.%Y %H:%M") + "\n")
        tmp.replace(ziel)  # eine alte Sicherung gleichen Namens bleibt, bis die neue fertig ist
    finally:
        tmp.unlink(missing_ok=True)
    return len(dateien)


def wiederherstellen(quelle):
    """Spielt eine Sicherung ein. Prueft jeden Namen, damit nichts ausserhalb des Datenordners landet.
    Die bisherigen Dateien werden vorher in vor-wiederherstellung.zip abgelegt. Liefert die Zahl der Dateien."""
    quelle = Path(quelle)
    try:
        z = zipfile.ZipFile(quelle)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError(_t("Das ist keine gültige Sicherungsdatei.")) from exc
    with z:
        eintraege = []
        gesamt = 0
        for info in z.infolist():
            name = info.filename
            if name == "INFO.txt":
                continue
            if not _passt(name):
                raise ValueError(_t('Die Sicherung enthält eine unerwartete Datei ({0}) und wird nicht eingespielt.').format(name))
            if info.file_size > MAX_EINZEL:
                raise ValueError(_t('Die Datei {0} in der Sicherung ist zu groß.').format(name))
            gesamt += info.file_size
            eintraege.append(info)
        if not eintraege:
            raise ValueError(_t("In der Sicherung sind keine Daten."))
        if gesamt > MAX_GESAMT:
            raise ValueError(_t("Die Sicherung ist zu groß."))
        ordner = _dir()
        sichern(ordner / "vor-wiederherstellung.zip")
        daten = [(info.filename, z.read(info)) for info in eintraege]  # erst alles lesen (defekte ZIP bricht hier ab)
    for name, inhalt in daten:  # jede Datei erst ganz schreiben, dann tauschen: nie halbe Dateien
        tmp = ordner / (name + ".neu")
        tmp.write_bytes(inhalt)
        tmp.replace(ordner / name)
    return len(eintraege)
