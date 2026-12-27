"""Fenster darf beim Schliessen (und damit beim Sprachwechsel mit Neustart) nicht haengen, wenn der USB-Treiber stehen bleibt."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"]
os.environ["HOME"] = os.environ["APPDATA"]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6 import QtWidgets  # noqa: E402
from simplevna import app as A  # noqa: E402


def main():
    qt = QtWidgets.QApplication([])
    w = A.Main()
    w.show()
    qt.processEvents()
    w.device.close = lambda: time.sleep(30)   # haengender Treiber
    t = time.time()
    w.close()
    dauer = time.time() - t
    assert dauer < 5, f"Schliessen dauerte {dauer:.1f} s"
    print(f"ok     test_schliessen_haengt ({dauer:.1f} s)")
    print("1 von 1 in Ordnung")


if __name__ == "__main__":
    main()
