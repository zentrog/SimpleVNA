"""Pakete und Quelltext muessen zusammenpassen (ohne Geraet, ohne Netz). Laeuft auf Windows, Linux, Raspberry Pi, Mac.
Prueft: die H4-Firmware im Repo traegt eine eigene Version, ihre Pruefsumme steht in der README, alle Paketskripte
nehmen dieselben Firmware-Dateien aus dem Repo, der Installer sperrt Windows vor 10."""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pc" / "src"))


def test_h4_firmware_hat_eigene_version():
    from simplevna import h4sicherung
    bild = ROOT / "firmware" / "H4" / "SimpleVNA-H4.bin"
    v = h4sicherung.bild_version(bild)
    assert v and h4sicherung.neuer(v, "1.0"), f"H4-Firmware meldet Version {v!r}; sie muss neuer als 1.0 sein"
    assert f"SimpleVNA H4 V{v}".encode() in (ROOT / "firmware/H4/simplevna-h4.patch").read_bytes(), "Patch und Image haben verschiedene Versionen"
    sha = hashlib.sha256(bild.read_bytes()).hexdigest().upper()
    assert sha in (ROOT / "firmware/H4/README.md").read_text("utf-8"), "SHA-256 in firmware/H4/README.md stimmt nicht"
    assert bild.stat().st_size <= 145408, "H4-Image ueber der Grenze (Werks-Kalibrierplatz)"


def test_alle_pakete_nehmen_dieselben_firmwaredateien():
    for name in ("bauen.py", "pc/simplevna-build/paket_linux.py", "pc/simplevna-build/paket_mac.py"):
        t = (ROOT / name).read_text("utf-8")
        assert '"H4" / "SimpleVNA-H4.bin"' in t, f"{name}: H4-Firmware nicht aus dem Repo"
        assert "F-V2" in t, f"{name}: F-V2-Firmware fehlt"


def test_installer_sperrt_windows_vor_10():
    iss = (ROOT / "pc/simplevna-build/simplevna.iss").read_text("utf-8-sig")
    assert "GetWindowsVersion >= $0A000000" in iss and "Check: NeuesWindows" in iss


def test_windows_7_ist_dokumentiert():
    assert (ROOT / 'pc/simplevna-build/paket_win7.py').is_file() and (ROOT / 'pc/simplevna-build/requirements-win7.txt').is_file()
    for f in ("docs/INSTALLATION.md", "docs/en/INSTALLATION.md"):
        assert "Windows 7" in (ROOT / f).read_text("utf-8"), f


def test_workflow_prueft_alles():
    wf = (ROOT / ".github/workflows/pakete.yml").read_text("utf-8")
    for t in re.findall(r"python pc/tests/(test_\w+\.py)", wf) + ["test_pakete_konsistent.py"]:
        assert (ROOT / "pc/tests" / t).is_file(), t
    assert "test_pakete_konsistent.py" in wf, "CI fuehrt test_pakete_konsistent.py nicht aus"


if __name__ == "__main__":
    fehler = 0
    laeufe = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in laeufe:
        try:
            fn()
            print("ok    ", name)
        except Exception as e:
            fehler += 1
            print("FEHLER", name, type(e).__name__, e)
    print(len(laeufe) - fehler, "von", len(laeufe), "in Ordnung")
    sys.exit(1 if fehler else 0)
