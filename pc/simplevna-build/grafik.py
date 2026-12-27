"""Erzeugt Programmsymbol und Bilder des Installationsprogramms im Ordner art."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

from simplevna import logo, meta  # noqa: E402


def png(pm):
    data = QtCore.QByteArray()
    buf = QtCore.QBuffer(data)
    buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    pm.save(buf, "PNG")
    return bytes(data)


def dib(pm):
    """Klassisches Bitmap im Symbol: Windows zeigt kleine PNG-Eintraege nicht ueberall sauber."""
    img = pm.toImage().convertToFormat(QtGui.QImage.Format.Format_ARGB32)
    s = img.width()
    pixels = b"".join(bytes(img.constScanLine(y))[:s * 4] for y in range(s - 1, -1, -1))
    mask = bytes((s + 31) // 32 * 4 * s)
    return struct.pack("<IiiHHIIiiII", 40, s, s * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0) + pixels + mask


def write_ico(path):
    sizes = (16, 20, 24, 32, 40, 48, 60, 64, 72, 96, 128, 256)
    images = [png(logo.pixmap(s)) if s == 256 else dib(logo.pixmap(s)) for s in sizes]
    offset = 6 + 16 * len(sizes)
    head = struct.pack("<HHH", 0, 1, len(sizes))
    for s, img in zip(sizes, images):
        head += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    path.write_bytes(head + b"".join(images))


def side(k):
    """Grosses Bild links im Installationsprogramm (164 x 314, k-fach)."""
    img = QtGui.QImage(164 * k, 314 * k, QtGui.QImage.Format.Format_RGB32)
    p = QtGui.QPainter(img)
    p.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.TextAntialiasing)
    p.scale(k, k)
    back = QtGui.QLinearGradient(0, 0, 0, 314)
    back.setColorAt(0, QtGui.QColor(logo.DARK))
    back.setColorAt(1, QtGui.QColor(logo.DEEP))
    p.fillRect(0, 0, 164, 314, back)
    p.drawPixmap(QtCore.QRect(38, 40, 88, 88), logo.pixmap(88 * k))

    def text(y, s, px, color, bold=False):
        f = QtGui.QFont("Segoe UI")
        f.setPixelSize(px)
        f.setBold(bold)
        p.setFont(f)
        p.setPen(QtGui.QColor(color))
        p.drawText(QtCore.QRect(0, y, 164, px + 8), QtCore.Qt.AlignmentFlag.AlignHCenter, s)

    text(142, meta.NAME, 26, "#ffffff", True)
    text(178, "Messen und verstehen", 12, logo.GREEN)
    text(270, f"Version {meta.VERSION}", 11, "#9dbba8")
    text(286, f"{meta.AUTHOR} · {meta.CALL}", 11, "#9dbba8")
    p.end()
    return img


if __name__ == "__main__":
    qt = QtWidgets.QApplication(sys.argv)
    out = Path(__file__).resolve().parent / "art"
    out.mkdir(exist_ok=True)
    write_ico(out / "simplevna.ico")
    for k in (1, 2):
        side(k).save(str(out / f"seite{k}.bmp"))
        small = QtGui.QImage(55 * k, 55 * k, QtGui.QImage.Format.Format_RGB32)
        small.fill(QtGui.QColor("#ffffff"))
        p = QtGui.QPainter(small)
        p.drawPixmap(0, 0, logo.pixmap(55 * k))
        p.end()
        small.save(str(out / f"klein{k}.bmp"))
