"""Entfernt aus einem frischen PyInstaller-onedir-Build die Qt-Teile, die SimpleVNA nicht braucht.

Aufruf: python paket_windows.py <Pfad zum frisch gebauten SimpleVNA-Ordner>
Weniger Teile bedeuten weniger Lizenzpflichten. Danach bleiben Qt Base, Qt SVG und PySide6.
Es wird nichts veraendert, nur weggelassen. Bricht ab, wenn noch etwas davon gebraucht wird.
"""
import sys
from pathlib import Path

import pefile

DROP = ("qt6pdf", "qpdf", "qt6virtualkeyboard", "qtvirtualkeyboard", "qt6qml", "qt6quick",
        "qwebp", "qtiff", "qicns", "qtga", "qwbmp")

root = Path(sys.argv[1]).resolve()
if not (root / "SimpleVNA.exe").is_file() or not (root / "_internal").is_dir():
    raise SystemExit("Kein gueltiger SimpleVNA-onedir-Build.")
pyside = root / "_internal" / "PySide6"
files = [p for p in root.rglob("*") if p.is_file()]
removed = {p for p in files if p.suffix.lower() == ".dll" and p.name.lower().startswith(DROP)}
removed |= {p for p in files if pyside / "translations" in p.parents and p.name != "qtbase_de.qm"}
gone = {p.name.lower() for p in removed}
for p in files:
    if p in removed or p.suffix.lower() not in {".dll", ".pyd", ".exe"}:
        continue
    pe = pefile.PE(str(p), fast_load=True)
    pe.parse_data_directories(directories=[1, 13])
    for attr in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
        for item in getattr(pe, attr, []):
            if item.dll.decode("ascii").lower() in gone:
                raise SystemExit(f"Wird noch gebraucht: {item.dll.decode()} von {p}")
    pe.close()
for p in removed:
    p.unlink()
print(f"{len(removed)} Dateien weggelassen")
for p in sorted(pyside.rglob("*.dll")):
    print(p.relative_to(root))
