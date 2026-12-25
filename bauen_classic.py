"""SimpleVNA Classic fuer Windows 7, 8, 8.1 (laeuft auch auf 10 und 11) bauen.

Aufruf:  python bauen_classic.py            (mit einem normalen Python, es startet das Classic-Python selbst)

Noetig: ein eigenes Python 3.8 mit PySide2 5.15, numpy 1.24, scipy 1.10, pyserial, certifi und
PyInstaller 5.13 (Pfad in CLASSIC_PYTHON, sonst E:\\sv-classic\\py38\\tools\\python.exe).
Die normale Fassung (Python 3.12, Qt 6) wird davon nicht beruehrt: Classic liest denselben Quelltext
und uebersetzt nur die Qt-Namen ueber pc/classic/PySide6.
Firmwaredateien nimmt es aus FIRMWARE_ORDNER (sonst ausgabe/ der normalen Fassung).
"""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "pc" / "easy-vna-build"
OUT = ROOT / "ausgabe-classic"
PY = os.environ.get("CLASSIC_PYTHON") or r"E:\sv-classic\py38\tools\python.exe"
ISCC = os.environ.get("ISCC") or shutil.which("ISCC") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe")


def run(*args, cwd=None, env=None):
    print("+", " ".join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], cwd=cwd, env=env, check=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def version():
    return next(line.split('"')[1] for line in (ROOT / "pc/src/easyvna/meta.py").read_text("utf-8-sig").splitlines()
                if line.startswith("VERSION"))


def main():
    if not Path(PY).is_file():
        raise SystemExit(f"Classic-Python fehlt: {PY}")
    v = version()
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    for t in ("test_messung.py", "test_sdkarte.py", "test_englisch.py", "test_update_sicher.py"):
        run(PY, "-c", "import runpy,sys; pc=sys.argv[1]; sys.path[:0]=[pc+'/classic',pc+'/src']; "
            "sys.argv=[sys.argv[2]]; runpy.run_path(sys.argv[0], run_name='__main__')",
            ROOT / "pc", ROOT / "pc" / "tests" / t, cwd=ROOT / "pc", env=env)
    for d in ("dist-classic", "build-classic", f"stage-classic-{v}", "ausgabe-classic", "firmware"):
        shutil.rmtree(BUILD / d, ignore_errors=True)
    fw = BUILD / "firmware"
    fw.mkdir()
    quelle = Path(os.environ.get("FIRMWARE_ORDNER") or ROOT.parent.parent / "projekt-easy-VNA" / "ausgabe")
    bins = [shutil.copy2(f, fw) for f in sorted(quelle.glob("SimpleVNA_*.bin"))]
    h4 = ROOT / "firmware" / "H4" / "SimpleVNA-H4.bin"
    bins.append(shutil.copy2(h4, fw))
    (fw / "SHA256SUMS.txt").write_text("".join(f"{sha(f)}  {Path(f).name}\n" for f in bins), "ascii")
    if not (BUILD / "art" / "easyvna.ico").is_file():
        art_von = Path(os.environ.get("ART_ORDNER") or ROOT.parent.parent / "projekt-easy-VNA" / "pc" / "easy-vna-build" / "art")
        shutil.copytree(art_von, BUILD / "art")
    run(PY, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "SimpleVNA",
        "--distpath", "dist-classic", "--workpath", "build-classic", "--specpath", "build-classic",
        "--icon", str(BUILD / "art" / "easyvna.ico"), "--version-file", str(BUILD / "version.txt"),
        "--paths", str(ROOT / "pc" / "src"), "--paths", str(ROOT / "pc" / "classic"),
        "--add-data", f"{BUILD / 'firmware'};firmware", "--add-data", f"{BUILD / 'werkzeug'};werkzeug",
        str(BUILD / "easyvna_start.py"), cwd=BUILD)
    # Windows 7/8 haben die Universal C Runtime nicht immer: wie von Microsoft vorgesehen mitliefern (App-local)
    ucrt = Path(os.environ.get("UCRT_ORDNER") or r"C:\Program Files (x86)\Windows Kits\10\Redist\ucrt\DLLs\x64")
    if not (ucrt / "ucrtbase.dll").is_file():
        raise SystemExit(f"UCRT-Dateien fehlen ({ucrt}); Windows 10 SDK installieren oder UCRT_ORDNER setzen.")
    ziel = BUILD / "dist-classic" / "SimpleVNA"
    for f in ucrt.glob("*.dll"):
        shutil.copy2(f, ziel)
    print("fertig:", ziel)
    installer(v, ziel)


def installer(v, dist):
    """Installer aus easyvna.iss ableiten: eigener Name, eigene Kennung, eigener Ordner (laeuft neben der normalen Fassung)."""
    iss = (BUILD / "easyvna.iss").read_text("utf-8-sig")
    ersetze = [
        ('AppName=SimpleVNA\n', 'AppName=SimpleVNA Classic\n'),
        ('AppVerName=SimpleVNA {#Version}', 'AppVerName=SimpleVNA Classic {#Version}'),
        ('DefaultGroupName=SimpleVNA\n', 'DefaultGroupName=SimpleVNA Classic\n'),
        ('OutputBaseFilename=SimpleVNA-Setup-{#Version}', 'OutputBaseFilename=SimpleVNA-Classic-Setup-{#Version}'),
        ('UninstallDisplayName=SimpleVNA\n', 'UninstallDisplayName=SimpleVNA Classic\n'),
        ("{autopf}\\SimpleVNA')", "{autopf}\\SimpleVNA-Classic')"),
        ('"6F1C3B52-9E0A-4F6B-9C1D-EA5E7A2B4D10"', '"B7C94E21-5D38-4A60-8E15-7F2A9C6B3D48"'),
        ('Name: "{group}\\SimpleVNA PC"', 'Name: "{group}\\SimpleVNA PC Classic"'),
        ('Name: "{autodesktop}\\SimpleVNA PC"', 'Name: "{autodesktop}\\SimpleVNA PC Classic"'),
        ('ArchitecturesAllowed=x64compatible', 'MinVersion=6.1sp1\nArchitecturesAllowed=x64compatible'),
        ('Type: filesandordirs; Name: "{app}\\_internal"', 'Type: filesandordirs; Name: "{app}\\PySide2"\nType: filesandordirs; Name: "{app}\\numpy"\nType: filesandordirs; Name: "{app}\\scipy"'),
    ]
    for alt, neu in ersetze:
        if alt not in iss:
            raise SystemExit(f"easyvna.iss hat sich geaendert, Textstelle fehlt: {alt!r}")
        iss = iss.replace(alt, neu)
    ziel_iss = BUILD / "easyvna-classic.iss"
    ziel_iss.write_text(iss, "utf-8-sig")
    stage = BUILD / f"stage-classic-{v}"
    shutil.rmtree(stage, ignore_errors=True)
    shutil.copytree(dist, stage)
    shutil.copytree(ROOT / "lizenzen", stage / "lizenzen")
    shutil.copy2(BUILD / "art" / "easyvna.ico", stage / "zeichen.ico")
    shutil.copy2(ROOT / "LIZENZEN.md", stage / "SimpleVNA-LIZENZEN.md")
    shutil.copy2(ROOT / "HERKUNFT.md", stage / "HERKUNFT-UND-LIZENZEN.md")
    run(ISCC, "/Qp", f"/DStage={stage.name}", ziel_iss.name, cwd=BUILD)
    OUT.mkdir(exist_ok=True)
    exe = BUILD / "ausgabe" / f"SimpleVNA-Classic-Setup-{v}.exe"
    shutil.copy2(exe, OUT)
    (OUT / "SHA256SUMS.txt").write_text(f"{sha(exe)}  {exe.name}\n", "ascii")
    print(exe.name, exe.stat().st_size)


if __name__ == "__main__":
    main()
