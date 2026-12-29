"""Windows 7/8: meldet dfu-util LIBUSB_ERROR_NOT_SUPPORTED (ST-Treiber statt WinUSB), repariert das Programm
den Treiber selbst und fragt dann noch einmal. Ohne Fehler wird nichts repariert."""
import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from simplevna import h4sicherung as h4


def _lauf(stdout, stderr=""):
    return types.SimpleNamespace(stdout=stdout, stderr=stderr, returncode=0)


GUT = 'Found DFU: [0483:df11] ver=2200, devnum=7, cfg=1, intf=0, path="1-4", alt=0, name="@Internal Flash  /0x08000000/128*0002Kg", serial="1"\n'
SCHLECHT = "Cannot open DFU device 0483:df11 found on devnum 6 (LIBUSB_ERROR_NOT_SUPPORTED)\n"


def test_falscher_treiber_wird_repariert_und_neu_gefragt():
    antworten = [_lauf("", SCHLECHT), _lauf(GUT)]
    aufrufe = []
    h4._run = lambda args, timeout=120: antworten.pop(0)
    h4.dfu_treiber_binden = lambda: aufrufe.append(1) or True
    assert len(h4.dfu_geraete()) == 1
    assert aufrufe == [1]


def test_ohne_fehler_kein_eingriff():
    aufrufe = []
    h4._run = lambda args, timeout=120: _lauf(GUT)
    h4.dfu_treiber_binden = lambda: aufrufe.append(1) or True
    assert len(h4.dfu_geraete()) == 1
    assert aufrufe == []


def test_andere_systeme_tun_nichts():
    import importlib
    importlib.reload(h4)
    if os.name != "nt" or sys.getwindowsversion().major >= 10:
        assert h4.dfu_treiber_binden() is False


if __name__ == "__main__":
    alle = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in alle:
        t(); print("ok    ", t.__name__)
    print(f"{len(alle)} von {len(alle)} in Ordnung")
