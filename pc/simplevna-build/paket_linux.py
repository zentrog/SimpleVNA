"""Baut das Linux-Paket von SimpleVNA PC (x86_64), auf einem Linux-Rechner auszufuehren.

Aufruf:  python paket_linux.py <Firmware.bin>
Neben der Firmware muss ihre SHA256SUMS.txt liegen. Ergebnis: ausgabe/SimpleVNA-<Version>-Linux-x86_64.tar.gz
Wie unter Windows werden nur Qt Base, Qt SVG und PySide6 mitgeliefert, ohne GTK-Anbindung.
"""
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parents[1]
DROP = ("libQt6Pdf", "libQt6VirtualKeyboard", "libQt6Qml", "libQt6Quick", "libqpdf", "libqwebp", "libqtiff",
        "libqicns", "libqtga", "libqwbmp",
        "libqgtk3", "libgtk-3", "libgdk-3", "libatk-")  # GTK-Thema: SimpleVNA nutzt Fusion


def run(*args, **kw):
    subprocess.run([str(a) for a in args], check=True, cwd=BUILD, **kw)


def main(binfile):
    binfile = Path(binfile).resolve()
    sums = binfile.with_name("SHA256SUMS.txt").read_text("utf-8")
    want = next(p[0] for p in (line.split() for line in sums.splitlines()) if len(p) == 2 and p[1].lstrip("*") == binfile.name)
    if hashlib.sha256(binfile.read_bytes()).hexdigest() != want:
        raise SystemExit("Pruefsumme der Firmware stimmt nicht.")
    version = next(line.split('"')[1] for line in (ROOT / "pc/src/simplevna/meta.py").read_text("utf-8").splitlines()
                   if line.startswith("VERSION"))
    for d in ("dist", "build", "firmware", "art", f"stage-linux-{version}"):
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
    run(sys.executable, "-c", "import sys; sys.path.insert(0, '../src'); from PySide6 import QtWidgets; "
        "app = QtWidgets.QApplication([]); from simplevna import logo; "
        "logo.icon().pixmap(256, 256).save('art/simplevna.png')", env=env)
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "SimpleVNA",
        "--paths", "../src", "--add-data", "firmware:firmware", "--add-data", "werkzeug-unix:werkzeug",
        "simplevna_start.py")
    app = BUILD / "dist" / "SimpleVNA"
    removed = [p for p in app.rglob("*") if p.is_file() and p.name.startswith(DROP)]
    removed += [p for p in app.rglob("*.qm") if p.name != "qtbase_de.qm"]
    for p in removed:
        p.unlink()
    print(f"{len(removed)} Dateien weggelassen", flush=True)
    test = BUILD / "build" / "pakettest"
    test.mkdir(parents=True, exist_ok=True)
    run(app / "SimpleVNA", "--pakettest", test, env=env)
    print((test / "pakettest.txt").read_text("utf-8"), flush=True)

    stage = BUILD / f"stage-linux-{version}"
    shutil.copytree(app, stage / "SimpleVNA")
    for f in ("installieren.sh", "60-simplevna.rules"):
        shutil.copy2(BUILD / "linux" / f, stage / "SimpleVNA" / f)
    (stage / "SimpleVNA" / "installieren.sh").chmod(0o755)  # Git unter Windows merkt sich das nicht
    shutil.copy2(BUILD / "art" / "simplevna.png", stage / "SimpleVNA" / "simplevna.png")
    shutil.copytree(ROOT / "lizenzen", stage / "SimpleVNA" / "lizenzen")
    shutil.copy2(ROOT / "LIZENZEN.md", stage / "SimpleVNA" / "SimpleVNA-LIZENZEN.md")
    shutil.copy2(ROOT / "HERKUNFT.md", stage / "SimpleVNA" / "HERKUNFT-UND-LIZENZEN.md")
    out = BUILD / "ausgabe"
    out.mkdir(exist_ok=True)
    target = out / f"SimpleVNA-{version}-Linux-{platform.machine()}.tar.gz"
    with tarfile.open(target, "w:gz") as tar:
        tar.add(stage / "SimpleVNA", arcname="SimpleVNA")
    print(target.name, target.stat().st_size)
    build_deb(version, app, out)


def build_deb(version, app, out):
    """Baut aus dem fertigen Programmordner ein .deb: Doppelklick installiert (Menue, USB-Regel, Bibliotheken)."""
    arch = {"x86_64": "amd64", "aarch64": "arm64"}[platform.machine()]
    root = BUILD / f"deb-{version}"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(app, root / "opt" / "simplevna", symlinks=True)
    (root / "usr/bin").mkdir(parents=True)
    (root / "usr/bin/simplevna").symlink_to("/opt/simplevna/SimpleVNA")
    for d in ("usr/share/applications", "usr/share/icons/hicolor/256x256/apps", "usr/share/doc/simplevna", "lib/udev/rules.d"):
        (root / d).mkdir(parents=True)
    shutil.copy2(BUILD / "art" / "simplevna.png", root / "usr/share/icons/hicolor/256x256/apps/simplevna.png")
    shutil.copy2(BUILD / "linux" / "60-simplevna.rules", root / "lib/udev/rules.d/60-simplevna.rules")
    shutil.copytree(ROOT / "lizenzen", root / "usr/share/doc/simplevna/lizenzen")
    shutil.copy2(ROOT / "LIZENZEN.md", root / "usr/share/doc/simplevna/SimpleVNA-LIZENZEN.md")
    shutil.copy2(ROOT / "HERKUNFT.md", root / "usr/share/doc/simplevna/HERKUNFT-UND-LIZENZEN.md")
    (root / "usr/share/applications/simplevna.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=SimpleVNA\nComment=Antennen, Kabel und Filter messen (LiteVNA 64, NanoVNA-H4, F V2)\nComment[en]=Measure antennas, cables and filters (LiteVNA 64, NanoVNA-H4, F V2)\n"
        "Exec=/opt/simplevna/SimpleVNA\nIcon=simplevna\nTerminal=false\nCategories=Science;Electronics;\n", "utf-8")
    size = sum(f.stat().st_size for f in (root / "opt").rglob("*") if f.is_file()) // 1024
    (root / "DEBIAN").mkdir()
    (root / "DEBIAN/control").write_text(
        f"Package: simplevna\nVersion: {version}\nSection: hamradio\nPriority: optional\nArchitecture: {arch}\n"
        f"Installed-Size: {size}\nMaintainer: SimpleVNA <simplevna@do1anb.de>\n"
        "Depends: libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-xkb1, "
        "libxkbcommon-x11-0, libegl1, libgl1\n"
        "Description: SimpleVNA - einfach messen mit dem Zeenko LiteVNA 64\n"
        " Deutsches Messprogramm fuer den LiteVNA 64: Antennen messen, abstimmen und die Firmware erneuern.\n", "utf-8")
    post = ("#!/bin/sh\nset -e\n"
            # alte, von Hand installierte Regel (tar.gz) wuerde die neue im Paket ueberdecken
            "for r in 60-simplevna.rules 60-easyvna.rules; do "   # 60-easyvna.rules: Dateiname bis 1.19
            "if [ -f /etc/udev/rules.d/$r ] && grep -q 'SimpleVNA: Zugriff' /etc/udev/rules.d/$r; "
            "then rm -f /etc/udev/rules.d/$r; fi; done\n"
            "rm -f /usr/share/applications/easy-vna.desktop\n"   # Menueeintrag aus Fassungen bis 1.12
            "udevadm control --reload-rules 2>/dev/null || true\n"
            "udevadm trigger --subsystem-match=tty 2>/dev/null || true\n"
            "update-desktop-database -q 2>/dev/null || true\n"
            "gtk-update-icon-cache -q /usr/share/icons/hicolor 2>/dev/null || true\nexit 0\n")
    for name in ("postinst", "postrm"):
        (root / "DEBIAN" / name).write_text(post, "utf-8")
        (root / "DEBIAN" / name).chmod(0o755)
    for d in [root] + [p for p in root.rglob("*") if p.is_dir()]:
        d.chmod(0o755)
    target = out / f"SimpleVNA-{version}-Linux-{arch}.deb"
    run("dpkg-deb", "--root-owner-group", "-Zxz", "-b", root, target)
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
