"""Anschluss zuruecksetzen: mit eingerichtetem Helfer ohne Windows-Rueckfrage (geplante Aufgabe), sonst einmal mit Erlaubnis."""
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simplevna import core  # noqa: E402


class Ergebnis:
    def __init__(self, code=0, out=b""):
        self.returncode, self.stdout = code, out


def _lauf(helfer_da):
    aufrufe = []

    def run(cmd, **kw):
        aufrufe.append(cmd)
        if cmd[0] == "schtasks" and cmd[1] == "/Query":
            return Ergebnis(0 if helfer_da else 1, b"Status:  Ready\r\n")
        return Ergebnis(0)
    with mock.patch.object(core.sys, "platform", "win32"), mock.patch("subprocess.run", run), \
            mock.patch.object(core, "belegter_anschluss", lambda: ""), mock.patch.object(core, "present", lambda: {"COM14": "x"}), \
            mock.patch.object(core.time, "sleep", lambda s: None), mock.patch.object(core, "_port_ablegen", lambda p: True):
        ok = core.anschluss_zuruecksetzen("COM14")
    return ok, aufrufe


def test_mit_helfer_ohne_rueckfrage():
    ok, aufrufe = _lauf(True)
    assert ok
    assert any(c[:2] == ["schtasks", "/Run"] for c in aufrufe)
    assert not any("RunAs" in " ".join(c) for c in aufrufe)


def test_ohne_helfer_einmal_mit_erlaubnis_und_helfer_einrichten():
    ok, aufrufe = _lauf(False)
    assert ok
    runas = [c for c in aufrufe if "RunAs" in " ".join(c)]
    assert len(runas) == 1
    import base64, re
    kodiert = re.search(r"'-EncodedCommand','([^']+)'", " ".join(runas[0])).group(1)
    skript = base64.b64decode(kodiert).decode("utf-16-le")
    assert "einrichten.ps1" in skript and "anschluss-reset.ps1" in skript, skript


def test_nur_windows():
    with mock.patch.object(core.sys, "platform", "linux"):
        assert core.anschluss_zuruecksetzen("COM14") is False


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok    ", n)
    print("3 von 3 in Ordnung")
