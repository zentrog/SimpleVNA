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
    installer(v, ziel, test="--test" in sys.argv)


def installer(v, dist, test=False):
    """Gemeinsamen Installer bauen: normale Fassung (Windows 10 ab 1809 und 11) und Classic (Windows 7, 8, 8.1) in einer Datei.

    Das Setup erkennt die Windows-Version selbst und spielt nur die passende Fassung ein (Aufruf mit /KLASSISCH=1 oder
    /KLASSISCH=0 erzwingt eine). Name und Kennung bleiben die der normalen Fassung, so ersetzt es sich beim Update gegenseitig.
    Mit test=True: eigene Kennung und eigener Name, damit eine vorhandene Installation nicht angefasst wird.
    """
    modern = Path(os.environ.get("MODERN_STAGE") or "")
    if not (modern / "SimpleVNA.exe").is_file():
        raise SystemExit("MODERN_STAGE fehlt: Ordner stage-<Version> der normalen Fassung (nach bauen.py) angeben.")
    iss = (BUILD / "easyvna.iss").read_text("utf-8-sig")
    ersetze = [
        ('Source: "{#Stage}\\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs',
         'Source: "{#Stage}\\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: NeuesWindows\n'
         'Source: "{#StageClassic}\\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: AltesWindows'),
        ('ArchitecturesAllowed=x64compatible', 'MinVersion=6.1sp1\nArchitecturesAllowed=x64compatible'),
        ('Type: filesandordirs; Name: "{app}\\_internal"',
         'Type: filesandordirs; Name: "{app}\\_internal"\nType: filesandordirs; Name: "{app}\\PySide2"\n'
         'Type: filesandordirs; Name: "{app}\\shiboken2"\nType: filesandordirs; Name: "{app}\\numpy"\n'
         'Type: filesandordirs; Name: "{app}\\scipy"\nType: filesandordirs; Name: "{app}\\scipy.libs"\n'
         'Type: filesandordirs; Name: "{app}\\certifi"\nType: files; Name: "{app}\\*.dll"\nType: files; Name: "{app}\\*.pyd"\n'
         'Type: files; Name: "{app}\\base_library.zip"'),
        ('[Code]\nfunction NeuStarten: Boolean;',
         """[Code]
// Windows 10 ab Version 1809 und Windows 11 bekommen die normale Fassung (Qt 6), alles Aeltere (7, 8, 8.1, frueheres 10) Classic (Qt 5)
function NeuesWindows: Boolean;
var
  V: TWindowsVersion;
  Vorgabe: String;
begin
  Vorgabe := ExpandConstant('{param:KLASSISCH|}');
  if Vorgabe = '1' then begin Result := False; Exit; end;
  if Vorgabe = '0' then begin Result := True; Exit; end;
  GetWindowsVersionEx(V);
  Result := (V.Major > 10) or ((V.Major = 10) and (V.Build >= 17763));
end;

function AltesWindows: Boolean;
begin
  Result := not NeuesWindows;
end;

function NeuStarten: Boolean;"""),
    ]
    if test:
        ersetze += [
            ('OutputBaseFilename=SimpleVNA-Setup-{#Version}', 'OutputBaseFilename=SimpleVNA-Setup-{#Version}-test'),
            ('AppName=SimpleVNA\n', 'AppName=SimpleVNA Test\n'),
            ('DefaultGroupName=SimpleVNA\n', 'DefaultGroupName=SimpleVNA Test\n'),
            ('"6F1C3B52-9E0A-4F6B-9C1D-EA5E7A2B4D10"', '"B7C94E21-5D38-4A60-8E15-7F2A9C6B3D48"'),
            ("{autopf}\\SimpleVNA')", "{autopf}\\SimpleVNA-Test')"),
        ]
    for alt, neu in ersetze:
        if alt not in iss:
            raise SystemExit(f"easyvna.iss hat sich geaendert, Textstelle fehlt: {alt!r}")
        iss = iss.replace(alt, neu)
    ziel_iss = BUILD / "easyvna-gemeinsam.iss"
    ziel_iss.write_text(iss, "utf-8-sig")
    stage = BUILD / f"stage-classic-{v}"
    shutil.rmtree(stage, ignore_errors=True)
    shutil.copytree(dist, stage)
    # Lizenzen, Herkunft und Zeichen sind in beiden Fassungen dieselben: aus der normalen Fassung uebernehmen
    shutil.copytree(modern / "lizenzen", stage / "lizenzen")
    for name in ("zeichen.ico", "SimpleVNA-LIZENZEN.md", "HERKUNFT-UND-LIZENZEN.md"):
        shutil.copy2(modern / name, stage)
    run(ISCC, "/Qp", f"/DStage={modern}", f"/DStageClassic={stage}", ziel_iss.name, cwd=BUILD)
    OUT.mkdir(exist_ok=True)
    exe = BUILD / "ausgabe" / (f"SimpleVNA-Setup-{v}-test.exe" if test else f"SimpleVNA-Setup-{v}.exe")
    shutil.copy2(exe, OUT)
    (OUT / "SHA256SUMS.txt").write_text(f"{sha(exe)}  {exe.name}\n", "ascii")
    print(exe.name, exe.stat().st_size)


if __name__ == "__main__":
    main()
