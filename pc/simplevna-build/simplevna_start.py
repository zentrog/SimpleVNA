"""Startdatei fuer die Windows-Fassung von SimpleVNA PC.

SimpleVNA.exe --selbsttest ordner   prueft ohne Fenster: Oberflaeche, Geraet, Messung
"""
import multiprocessing
import sys
import traceback
from pathlib import Path


def selftest(out):
    out.mkdir(parents=True, exist_ok=True)
    from PySide6 import QtWidgets
    from simplevna import app, core

    lines = []
    try:
        qt = QtWidgets.QApplication(sys.argv[:1] + ["-platform", "offscreen"])
        core.load_bands()
        window = app.Main()
        window.resize(1400, 860)
        window.show()
        window.show_page(len(window.pages) - 1)
        qt.processEvents()
        window.grab().save(str(out / "selbsttest.png"))
        lines.append(f"Seiten {len(window.pages)}, Kalibrierung {window.cal.valid}")
        d = core.Device()
        d.connect()
        f, s11, _s21 = core.sweep(d, 3.5e6, 3.8e6, 101)
        try:
            akku = f"{d.battery():.2f} V"
        except core.NichtUnterstuetzt:   # z. B. NanoVNA-H4 meldet keinen Akku
            akku = "nicht gemeldet"
        lines.append(f"Geraet {d.port}, Akku {akku}, {len(f)} Punkte")
        d.close()
        lines.append("OK")
    except Exception:
        lines.append(traceback.format_exc())
    (out / "selbsttest.txt").write_text("\n".join(lines), encoding="utf-8")
    if lines[-1] != "OK":
        raise SystemExit(1)


def package_test(out):
    out.mkdir(parents=True, exist_ok=True)
    """Prüft die Oberfläche ohne Gerätezugriff."""
    from PySide6 import QtWidgets
    from simplevna import app, flasher, meta, updatepage

    try:
        import numpy as np
        import scipy.signal

        if not np.allclose(np.fft.rfft([1., 0., 0., 0.]), [1., 1., 1.]):
            raise RuntimeError("NumPy-FFT fehlerhaft")
        if not np.allclose(np.linalg.solve([[2., 0.], [0., 4.]], [4., 8.]), [2., 2.]):
            raise RuntimeError("NumPy-LinAlg fehlerhaft")
        if not np.allclose(scipy.signal.convolve([1., 2.], [1., 1.]), [1., 3., 2.]):
            raise RuntimeError("SciPy fehlerhaft")
        qt = QtWidgets.QApplication(sys.argv[:1] + ["-platform", "offscreen"])
        window = app.Main()
        window.resize(1400, 860)
        window.show()
        for i in range(len(window.pages)):  # alle Seiten zeichnen
            window.show_page(i)
            qt.processEvents()
            if window.grab().isNull():
                raise RuntimeError(f"Seite {i} konnte nicht gezeichnet werden")
        if "LGPLv3" not in meta.ABOUT:
            raise RuntimeError("Lizenzhinweis fehlt")
        fw = updatepage.bundled_firmware()
        if fw is None:
            raise RuntimeError("Firmware fehlt im Paket")
        flasher.load_image(fw[1])
        window.grab().save(str(out / "lizenzseite.png"))
        (out / "pakettest.txt").write_text(f"OK: {len(window.pages)} Seiten, Lizenzhinweise", encoding="utf-8")
    except Exception:
        (out / "pakettest.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise SystemExit(1)


multiprocessing.freeze_support()
if len(sys.argv) == 3 and sys.argv[1] == "--selbsttest":
    selftest(Path(sys.argv[2]))
elif len(sys.argv) == 3 and sys.argv[1] == "--pakettest":
    package_test(Path(sys.argv[2]))
else:
    from simplevna.app import main

    main()
