"""Sichern und Wiederherstellen aller eigenen Daten (Kalibrierung, Aussehen, Baender, Bauteile).
Eine einzige ZIP-Datei, auf Windows, Linux, Raspberry Pi und Mac gleich."""

import time
import zipfile
from pathlib import Path

ERLAUBT = {".json", ".npz", ".s1p", ".s2p", ".txt"}
MAX_EINZEL = 50 * 1024 * 1024
MAX_GESAMT = 200 * 1024 * 1024


def _dir():
    from . import core
    return core.data_dir()


def sichern(ziel):
    """Schreibt alle eigenen Dateien in die ZIP-Datei ziel. Liefert die Zahl der Dateien."""
    ziel = Path(ziel)
    n = 0
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(_dir().iterdir()):
            if p.is_file() and p.suffix.lower() in ERLAUBT and p.stat().st_size <= MAX_EINZEL:
                z.write(p, p.name)
                n += 1
        z.writestr("INFO.txt", "SimpleVNA Sicherung vom " + time.strftime("%d.%m.%Y %H:%M") + "\n")
    return n


def wiederherstellen(quelle):
    """Spielt eine Sicherung ein. Prueft jeden Namen, damit nichts ausserhalb des Datenordners landet.
    Die bisherigen Dateien werden vorher in vor-wiederherstellung.zip abgelegt. Liefert die Zahl der Dateien."""
    quelle = Path(quelle)
    try:
        z = zipfile.ZipFile(quelle)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Das ist keine gültige Sicherungsdatei.") from exc
    with z:
        eintraege = []
        gesamt = 0
        for info in z.infolist():
            name = info.filename
            if name == "INFO.txt":
                continue
            if "/" in name or "\\" in name or name.startswith(".") or Path(name).suffix.lower() not in ERLAUBT:
                raise ValueError(f"Die Sicherung enthält eine unerwartete Datei ({name}) und wird nicht eingespielt.")
            if info.file_size > MAX_EINZEL:
                raise ValueError(f"Die Datei {name} in der Sicherung ist zu groß.")
            gesamt += info.file_size
            eintraege.append(info)
        if not eintraege:
            raise ValueError("In der Sicherung sind keine Daten.")
        if gesamt > MAX_GESAMT:
            raise ValueError("Die Sicherung ist zu groß.")
        ordner = _dir()
        sichern(ordner / "vor-wiederherstellung.zip")
        for info in eintraege:
            (ordner / info.filename).write_bytes(z.read(info))
    return len(eintraege)
