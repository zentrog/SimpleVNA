"""Baut die Windows-7/8-Fassung ("Classic") von SimpleVNA: dieselben Quelltexte, aber mit Python 3.8 und Qt 5.15 (PySide2),
den letzten Versionen, die auf Windows 7 und 8 laufen. Die Win-10/11-Fassung (Python 3.12, PySide6) bleibt unberuehrt.

Aufruf:  py -3.8 paket_win7.py      (Python 3.8 mit PySide2 5.15.2.1,
         numpy 1.24, scipy 1.10, pyserial, certifi, pyinstaller 5.13 muss installiert sein: requirements-win7.txt)
Ergebnis: stage-win7/SimpleVNA  (wird vom Installer als zweite Nutzlast eingebunden, siehe simplevna.iss)
Es werden die Quelltexte unter pc/src NICHT veraendert: in einer Kopie wird nur der Name PySide6 durch PySide2 ersetzt.
Qt-Teile werden NICHT weggelassen (PySide2 haengt an Qt5Qml/Quick; ein erster Versuch mit Weglassen brach den Start).
Windows 7 braucht die Universal-CRT: sie wird aus dem Windows-10-SDK (Redist/ucrt) neben das Programm gelegt.
"""
import shutil
import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parents[1]
STAGE = BUILD / "stage-win7"
WORK = BUILD / "build-win7"
UCRT = Path(r"C:\Program Files (x86)\Windows Kits\10\Redist\ucrt\DLLs\x64")


def _annotationen_aufschieben(t):
    """Python 3.8 kennt list[int] / dict[..] in Typangaben nicht; 'from __future__ import annotations' schiebt deren
    Auswertung auf (nur Kopie, Original unveraendert). Muss nach dem Modul-Docstring und vor allem anderen stehen."""
    import ast
    if "from __future__ import annotations" in t:
        return t
    bom = "\ufeff" if t.startswith("\ufeff") else ""
    t = t[len(bom):]
    try:
        baum = ast.parse(t)
    except SyntaxError:
        return bom + t
    zeilen = t.split("\n")
    pos = 0
    if baum.body and isinstance(baum.body[0], ast.Expr) and isinstance(getattr(baum.body[0], "value", None), ast.Constant) \
            and isinstance(baum.body[0].value.value, str):
        pos = baum.body[0].end_lineno
    # vorhandene __future__-Importe muessen davor bleiben: ans Ende der ersten Zeile danach setzen
    for n in baum.body:
        if isinstance(n, ast.ImportFrom) and n.module == "__future__":
            pos = max(pos, n.end_lineno)
    zeilen.insert(pos, "from __future__ import annotations" + ("\r" if t.count("\r\n") else ""))
    return bom + "\n".join(zeilen)


def main():
    if sys.version_info[:2] != (3, 8):
        raise SystemExit("Bitte mit Python 3.8 starten: py -3.8 paket_win7.py")
    if not UCRT.is_dir():
        raise SystemExit("Windows-10-SDK (Redist/ucrt) fehlt; ohne die Universal-CRT laeuft das Programm auf Windows 7 nicht.")
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.rmtree(STAGE, ignore_errors=True)
    src = WORK / "src"
    shutil.copytree(ROOT / "pc" / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    for p in src.rglob("*.py"):   # Qt-Name und Python-3.8-Vertraeglichkeit (Typangaben, functools.cache)
        t = p.read_text("utf-8")
        t = t.replace("PySide6", "PySide2")
        t = t.replace("from functools import cache\n", "from functools import lru_cache\ncache = lru_cache(maxsize=None)\n")
        t = t.replace(".exec()", ".exec_()")   # PySide2 kennt nur exec_()
        t = _annotationen_aufschieben(t)
        p.write_text(t, "utf-8")
    start = WORK / "simplevna_start.py"   # auch die Startdatei nennt PySide6 (Selbsttest, Paketpruefung)
    start.write_text((BUILD / "simplevna_start.py").read_text("utf-8").replace("PySide6", "PySide2"), "utf-8")
    fw = BUILD / "firmware"
    fw.mkdir(exist_ok=True)
    spec = (BUILD / "SimpleVNA.spec").read_text("utf-8").replace("pathex=['../src']", f"pathex=[r'{src}']")
    spec = spec.replace("['simplevna_start.py']", f"[r'{start}']")
    spec = spec.replace("upx=True", "upx=False").replace("    optimize=0,\n", "")
    specdatei = BUILD / "_win7.spec"   # neben SimpleVNA.spec, damit die relativen Pfade (art, firmware, version.txt) stimmen
    specdatei.write_text(spec, "utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(WORK / "dist"), "--workpath",
                    str(WORK / "pyi"), str(specdatei)], cwd=BUILD, check=True)
    specdatei.unlink()
    out = WORK / "dist" / "SimpleVNA"
    for d in UCRT.glob("*.dll"):   # app-local Universal CRT (von Microsoft dafuer freigegeben)
        shutil.copy2(d, out)
    shutil.move(str(out), str(STAGE))
    import os
    ordner = WORK / "pakettest"
    ordner.mkdir(exist_ok=True)
    subprocess.run([str(STAGE / "SimpleVNA.exe"), "--pakettest", str(ordner)], check=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
    ergebnis = (ordner / "pakettest.txt").read_text("utf-8")
    if not ergebnis.startswith("OK"):
        raise SystemExit("Pakettest fehlgeschlagen:\n" + ergebnis)
    print("Fertig:", STAGE, "|", ergebnis)


if __name__ == "__main__":
    main()
