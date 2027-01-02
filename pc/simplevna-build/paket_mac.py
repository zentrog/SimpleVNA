"""Baut das macOS-Paket von SimpleVNA PC, auf einem Mac auszufuehren (in der Regel durch GitHub Actions).

Aufruf:  python paket_mac.py <Firmware.bin>
Neben der Firmware muss ihre SHA256SUMS.txt liegen. Ergebnis: ausgabe/SimpleVNA-<Version>-macOS-<arm64|x86_64>.zip
Das Programm ist nicht von Apple beglaubigt: beim ersten Start Rechtsklick auf SimpleVNA, dann "Oeffnen".
"""
import hashlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parents[1]
SIZES = (16, 32, 64, 128, 256, 512, 1024)


def run(*args, **kw):
    subprocess.run([str(a) for a in args], check=True, cwd=BUILD, **kw)


def icns(env):
    """Programmsymbol .icns aus dem Zeichen des Programms (iconutil gibt es nur auf dem Mac)."""
    iconset = BUILD / "art" / "simplevna.iconset"
    iconset.mkdir(parents=True, exist_ok=True)
    code = ("import sys; sys.path.insert(0, '../src')\n"
            "from PySide6 import QtWidgets\n"
            "app = QtWidgets.QApplication([])\n"
            "from simplevna import logo\n"
            f"for s in {SIZES}:\n"
            "    logo.icon().pixmap(s, s).save(f'art/simplevna.iconset/_{s}.png')\n")
    run(sys.executable, "-c", code, env=env)
    for s in SIZES:  # Namen nach Apple-Schema: icon_16x16.png, icon_16x16@2x.png (= 32 Pixel) ...
        src = iconset / f"_{s}.png"
        if s <= 512:
            shutil.copy2(src, iconset / f"icon_{s}x{s}.png")
        if s >= 32:
            shutil.copy2(src, iconset / f"icon_{s // 2}x{s // 2}@2x.png")
    for s in SIZES:
        (iconset / f"_{s}.png").unlink()
    run("iconutil", "-c", "icns", iconset, "-o", BUILD / "art" / "simplevna.icns")


def main(binfile):
    binfile = Path(binfile).resolve()
    sums = binfile.with_name("SHA256SUMS.txt").read_text("utf-8")
    want = next(p[0] for p in (line.split() for line in sums.splitlines()) if len(p) == 2 and p[1].lstrip("*") == binfile.name)
    if hashlib.sha256(binfile.read_bytes()).hexdigest() != want:
        raise SystemExit("Pruefsumme der Firmware stimmt nicht.")
    version = next(line.split('"')[1] for line in (ROOT / "pc/src/simplevna/meta.py").read_text("utf-8").splitlines()
                   if line.startswith("VERSION"))
    for d in ("dist", "build", "firmware", "art", f"stage-mac-{version}"):
        shutil.rmtree(BUILD / d, ignore_errors=True)
    (BUILD / "firmware").mkdir()
    shutil.copy2(binfile, BUILD / "firmware")
    _h4 = BUILD.parents[1] / "firmware" / "H4" / "SimpleVNA-H4.bin"   # deutsche H4-Firmware (GPL), liegt im Repo
    if not _h4.is_file():
        raise SystemExit("firmware/H4/SimpleVNA-H4.bin fehlt.")
    shutil.copy2(_h4, BUILD / "firmware")
    for _f in (BUILD.parents[1] / "firmware" / "F-V2").glob("SimpleVNA_FV2-*V*-DE.bin"):   # SimpleVNA fuer den F V2, liegt im Repo
        shutil.copy2(_f, BUILD / "firmware")
    if not (BUILD / "werkzeug-unix" / "dfu-util").is_file():   # alles Noetige gehoert ins Paket: erst dfu_bauen.sh laufen lassen
        raise SystemExit("werkzeug-unix/dfu-util fehlt. Zuerst bauen: bash dfu_bauen.sh werkzeug-unix")
    (BUILD / "firmware" / "SHA256SUMS.txt").write_text(f"{want}  {binfile.name}\n", "ascii")
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    run(sys.executable, "grafik.py", env=env)
    icns(env)
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "SimpleVNA",
        "--icon", "art/simplevna.icns", "--osx-bundle-identifier", "de.do1anb.simplevna",
        "--paths", "../src", "--add-data", "firmware:firmware", "--add-data", "werkzeug-unix:werkzeug",
        "simplevna_start.py")
    app = BUILD / "dist" / "SimpleVNA.app"
    test = BUILD / "build" / "pakettest"
    test.mkdir(parents=True, exist_ok=True)
    run(app / "Contents" / "MacOS" / "SimpleVNA", "--pakettest", test, env=env)
    print((test / "pakettest.txt").read_text("utf-8"), flush=True)

    stage = BUILD / f"stage-mac-{version}" / "SimpleVNA"
    stage.mkdir(parents=True)
    run("ditto", app, stage / "SimpleVNA.app")
    shutil.copytree(ROOT / "lizenzen", stage / "lizenzen")
    shutil.copy2(ROOT / "LIZENZEN.md", stage / "SimpleVNA-LIZENZEN.md")
    shutil.copy2(ROOT / "HERKUNFT.md", stage / "HERKUNFT-UND-LIZENZEN.md")
    (stage / "LIESMICH.txt").write_text(
        "SimpleVNA (Beta fuer macOS)\n\nDas Programm ist nicht von Apple beglaubigt. Beim ersten Start:\n"
        "Rechtsklick auf SimpleVNA.app, dann \"Oeffnen\" und noch einmal bestaetigen.\n"
        "Die Datei danach in den Ordner Programme ziehen.\n", "utf-8")
    out = BUILD / "ausgabe"
    out.mkdir(exist_ok=True)
    target = out / f"SimpleVNA-{version}-macOS-{platform.machine()}.zip"
    target.unlink(missing_ok=True)
    run("ditto", "-c", "-k", "--keepParent", stage, target)
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
