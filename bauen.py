"""Baut SimpleVNA: Firmware, Windows-Programm, Installationsprogramm und Pruefsummen.

    .venv\\Scripts\\python.exe bauen.py              alles bauen, Ergebnis in ausgabe\\
    .venv\\Scripts\\python.exe bauen.py firmware     nur die Firmware
    .venv\\Scripts\\python.exe bauen.py flash COM13  Firmware bauen, Trockenlauf, nach Rueckfrage flashen
"""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FW = ROOT / "firmware" / "LITEVNA64"
BUILD = ROOT / "pc" / "simplevna-build"
OUT = ROOT / "ausgabe"
# Werkzeuge: Umgebungsvariable (ARM_TOOLCHAIN, GIT_BASH, ISCC), sonst PATH, sonst der uebliche Ort
TOOLCHAIN = os.environ.get("ARM_TOOLCHAIN") or ("" if shutil.which("arm-none-eabi-gcc") else
                                                r"C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\14.2 rel1\bin")
BASH = os.environ.get("GIT_BASH") or r"C:\Program Files\Git\bin\bash.exe"
ISCC = os.environ.get("ISCC") or shutil.which("ISCC") or str(
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe")


def run(*args, **kw):
    subprocess.run([str(a) for a in args], check=True, **kw)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_versions():
    """Programmversion in meta.py, simplevna.iss und version.txt muss uebereinstimmen."""
    import re

    txt = (BUILD / "version.txt").read_text("utf-8")
    found = {
        "meta.py": re.search(r'^VERSION = "([^"]+)"', (ROOT / "pc/src/simplevna/meta.py").read_text("utf-8"), re.M).group(1),
        "simplevna.iss": re.search(r'#define Version "([^"]+)"', (BUILD / "simplevna.iss").read_text("utf-8-sig")).group(1),
        "version.txt FileVersion": re.search(r"'FileVersion', '([^']+)'", txt).group(1),
        "version.txt ProductVersion": re.search(r"'ProductVersion', '([^']+)'", txt).group(1),
        "version.txt filevers": ".".join(re.search(r"filevers=\((\d+), (\d+)", txt).groups()),
    }
    if len(set(found.values())) != 1:
        raise SystemExit("Versionsnummern stimmen nicht ueberein: " + ", ".join(f"{k}={v}" for k, v in found.items()))


def firmware():
    env = dict(os.environ, DT_LANG="de", PATH=(TOOLCHAIN + os.pathsep if TOOLCHAIN else "") + os.environ["PATH"])
    shutil.rmtree(FW / "build", ignore_errors=True)
    run(BASH, "compile.sh", cwd=FW, env=env)
    (binfile,) = (FW / "build").glob("SimpleVNA_LiteVNA64-V*-DE.bin")
    OUT.mkdir(exist_ok=True)
    print("Firmware:", binfile.name, sha(binfile))
    return binfile


def firmware_fv2():
    """SimpleVNA fuer den NanoVNA-F V2 (Artery AT32F403A) bauen; die Datei liegt danach auch im Repo (firmware/F-V2), damit die Pakete sie mitnehmen."""
    env = dict(os.environ, DT_LANG="de", PATH=(TOOLCHAIN + os.pathsep if TOOLCHAIN else "") + os.environ["PATH"])
    env.pop("SV_VERSION", None)   # Version steht in firmware/F-V2/SV/build.sh
    d = ROOT / "firmware" / "F-V2" / "SV"
    shutil.rmtree(d / "build", ignore_errors=True)
    run(BASH, "build.sh", cwd=d, env=env)
    (b,) = (d / "build").glob("SimpleVNA_FV2-V*-DE.bin")
    for alt in (d.parent).glob("SimpleVNA_FV2-V*-DE.bin"):
        alt.unlink()
    shutil.copy2(b, d.parent)
    print("Firmware F V2:", b.name, sha(b))
    return d.parent / b.name


def firmware_fv2_revc():
    """SimpleVNA fuer den NanoVNA-F V2 Rev. C (Cortex-M3, 64 KB RAM, 72 MHz) bauen; Datei liegt danach auch im Repo (firmware/F-V2)."""
    env = dict(os.environ, DT_LANG="de", PATH=(TOOLCHAIN + os.pathsep if TOOLCHAIN else "") + os.environ["PATH"])
    env.pop("SV_VERSION", None)   # Version steht in firmware/F-V2/SV/build-revc.sh
    d = ROOT / "firmware" / "F-V2" / "SV"
    for alt in (d / "build").glob("SimpleVNA_FV2-RevC-V*-DE.*"):
        alt.unlink()
    run(BASH, "build-revc.sh", cwd=d, env=env)
    (b,) = (d / "build").glob("SimpleVNA_FV2-RevC-V*-DE.bin")
    for alt in (d.parent).glob("SimpleVNA_FV2-RevC-V*-DE.bin"):
        alt.unlink()
    shutil.copy2(b, d.parent)
    print("Firmware F V2 Rev.C:", b.name, sha(b))
    return d.parent / b.name


def program(binfile):
    check_versions()
    run(sys.executable, ROOT / "pc" / "tests" / "test_messung.py")  # Mess- und Auswerteregeln, wie in der CI
    run(sys.executable, ROOT / "pc" / "tests" / "test_sdkarte.py")  # SD-Karte über USB, gegen ein nachgebautes Gerät
    run(sys.executable, ROOT / "pc" / "tests" / "test_pakete_konsistent.py")  # H4-Version, Pruefsummen, Installer-Sperre
    run(sys.executable, ROOT / "pc" / "tests" / "test_englisch.py")  # englische Oberfläche: vollständig, Zahlen mit Punkt
    version = next(line.split('"')[1] for line in (ROOT / "pc/src/simplevna/meta.py").read_text("utf-8").splitlines()
                   if line.startswith("VERSION"))
    for d in ("dist", "build", f"stage-{version}", "ausgabe", "firmware", "art"):
        shutil.rmtree(BUILD / d, ignore_errors=True)
    (BUILD / "firmware").mkdir()
    shutil.copy2(binfile, BUILD / "firmware")
    _h4 = BUILD.parents[1] / "firmware" / "H4" / "SimpleVNA-H4.bin"   # deutsche H4-Firmware (GPL), liegt im Repo
    if not _h4.is_file():
        raise SystemExit("firmware/H4/SimpleVNA-H4.bin fehlt.")
    shutil.copy2(_h4, BUILD / "firmware")
    fv2 = firmware_fv2()
    shutil.copy2(fv2, BUILD / "firmware")
    fv2c = firmware_fv2_revc()
    shutil.copy2(fv2c, BUILD / "firmware")
    (BUILD / "firmware" / "SHA256SUMS.txt").write_text(f"{sha(binfile)}  {binfile.name}\n{sha(fv2)}  {fv2.name}\n{sha(fv2c)}  {fv2c.name}\n", "ascii")
    run(sys.executable, "grafik.py", cwd=BUILD)
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "SimpleVNA",
        "--icon", "art/simplevna.ico",
        "--version-file", "version.txt", "--paths", "../src", "--add-data", "firmware;firmware", "--add-data", "werkzeug;werkzeug",
        "simplevna_start.py", cwd=BUILD)
    run(sys.executable, "paket_windows.py", "dist/SimpleVNA", cwd=BUILD)
    stage = BUILD / f"stage-{version}"
    shutil.copytree(BUILD / "dist" / "SimpleVNA", stage)
    shutil.copytree(ROOT / "lizenzen", stage / "lizenzen")
    shutil.copy2(BUILD / "art" / "simplevna.ico", stage / "zeichen.ico")
    shutil.copy2(ROOT / "LIZENZEN.md", stage / "SimpleVNA-LIZENZEN.md")
    shutil.copy2(ROOT / "HERKUNFT.md", stage / "HERKUNFT-UND-LIZENZEN.md")
    run(ISCC, "/Qp", f"/DStage={stage.name}", "simplevna.iss", cwd=BUILD)

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    files = [BUILD / "ausgabe" / f"SimpleVNA-Setup-{version}.exe", binfile, fv2, fv2c]
    for f in files:
        shutil.copy2(f, OUT)
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{sha(f)}  {f.name}\n" for f in files), "ascii")
    shutil.copy2(ROOT / "bibliotheksquellen" / "SimpleVNA-Bibliotheksquellen.zip",
                 OUT / f"SimpleVNA-{version}-Bibliotheksquellen.zip")
    for f in sorted(OUT.iterdir()):
        print(f.name, f.stat().st_size)


def flash(binfile, port):
    tool = FW / "lv_flash.py"
    run(sys.executable, tool, "flash", "--port", port, "--file", binfile, "--dry-run")
    if input(f"Auf {port} wirklich flashen? (ja/nein) ") == "ja":
        run(sys.executable, tool, "flash", "--port", port, "--file", binfile)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "alles"
    if what == "alles":
        # LITE_FERTIG=<Datei>: eine schon veroeffentlichte LiteVNA-Firmware unveraendert mitnehmen statt neu zu bauen
        fertig = os.environ.get("LITE_FERTIG")
        program(Path(fertig).resolve() if fertig else firmware())
    elif what == "firmware":
        firmware()
        firmware_fv2()
        firmware_fv2_revc()
    elif what == "flash" and len(sys.argv) == 3:
        flash(firmware(), sys.argv[2])
    else:
        sys.exit(__doc__)
