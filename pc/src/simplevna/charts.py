"""Diagramme: Linien (auch logarithmisch), Smith- und Polardiagramm, Marker, Fadenkreuz."""
from .i18n import _t, DEZ

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from .core import fmt_freq, num
from .theme import T

P = QtCore.QPointF
R = QtCore.QRectF


def nice_step(span, count):
    raw = max(span, 1e-12) / max(count, 1)
    mag = 10 ** np.floor(np.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def fmt_val(v):
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 1e5 or a < 1e-3:
        return f"{v:.2e}".replace(".", DEZ)
    return f"{v:.4g}".replace(".", DEZ)


def fmt_freq_achse(f):
    """Kurze Beschriftung der Frequenzachse: 250 MHz, 1,5 GHz, 500 kHz (statt 250,750 MHz)."""
    if abs(f) < 1:
        return "0"
    if f >= 1e9:
        return _t('{0:.4g} GHz').format(f / 1e9).replace(".", DEZ)
    if f >= 1e6:
        return _t('{0:.4g} MHz').format(f / 1e6).replace(".", DEZ)
    return _t('{0:.4g} kHz').format(f / 1e3).replace(".", DEZ)


def fmt_freq_fein(f, schritt):
    """Achsenbeschriftung mit so vielen Stellen, wie der Markenabstand braucht: 435,2 MHz statt 435 MHz."""
    if f >= 1e9:
        einheit, teiler = _t("GHz"), 1e9
    elif f >= 1e6:
        einheit, teiler = _t("MHz"), 1e6
    else:
        einheit, teiler = "kHz", 1e3
    stellen = max(0, int(np.ceil(-np.log10(max(schritt / teiler, 1e-12)) - 1e-9)))
    return f"{f / teiler:.{min(stellen, 6)}f} {einheit}".replace(".", DEZ)



def _pos(e):
    """Mausposition des Ereignisses: Qt 6 kennt position(), Qt 5 (Windows 7/8) nur localPos()."""
    return e.position() if hasattr(e, "position") else e.localPos()

class Chart(QtWidgets.QWidget):
    """Kurven: (Name, Werte, Farbrolle). Bei Smith/Polar sind die Werte komplex."""

    ansicht_geaendert = QtCore.Signal()   # Zoom oder Ausschnitt wurde verändert
    clicked = QtCore.Signal(float)  # Wert auf der x-Achse bzw. Frequenz

    def __init__(self, min_height=280):
        super().__init__()
        self.setMouseTracking(True)
        self.setToolTip(_t("Mausrad: hinein- und herauszoomen · Strg + Mausrad: Höhe ändern · Ziehen: verschieben · Doppelklick: alles zeigen"))
        self.view = self.yview = self._zug = None
        self._gezogen = False
        self.setMinimumHeight(min_height)
        self.hover = self.cursor = None
        self.empty = _t("Noch keine Messung. Unten auf „Messen“ drücken.")
        self.clear()

    def set(self, x, curves, ylim=None, unit="", band=None, limit=None, xfmt=fmt_freq, kind="xy",
            markers=(), logx=False, xteile=None):
        self.xteile = xteile   # (Anfang, Ende, Beschriftung): Achse in gleich breite Abschnitte teilen, z. B. ein Band je Abschnitt
        schluessel = (None if x is None else (float(x[0]), float(x[-1])), kind, bool(xteile), bool(logx))
        if schluessel != getattr(self, "_schluessel", None):
            self.view = self.yview = None   # andere Achse: Zoom zurücksetzen
        self._schluessel = schluessel
        self.x, self.curves, self.unit, self.band, self.limit = x, curves, unit, band, limit
        self.xfmt, self.kind, self.markers = xfmt, kind, list(markers)
        self.logx = logx and x is not None and x[0] > 0
        if ylim is None and kind == "xy" and curves:
            v = np.concatenate([np.asarray(c[1], float) for c in curves])
            v = v[np.isfinite(v)]
            lo, hi = (np.percentile(v, [1, 99]) if len(v) else (0, 1))
            pad = (hi - lo) * 0.1 or abs(hi) * 0.1 or 1
            ylim = (float(lo - pad), float(hi + pad))
        self.ylim = ylim
        self.update()

    # --- Zoomen und Verschieben (nur Diagramme mit Frequenzachse) ---
    def _xr(self):
        v = getattr(self, "view", None)
        return (v[0], v[1]) if v else (float(self.x[0]), float(self.x[-1]))

    def _yr(self):
        v = getattr(self, "yview", None)
        return (v[0], v[1]) if v else self.ylim

    def _tr(self, v):
        return np.log(v) if self.logx else v

    def _un(self, t):
        return float(np.exp(t)) if self.logx else float(t)

    def reset_view(self):
        self.view = self.yview = None
        self.update()
        self.ansicht_geaendert.emit()

    def zeige_bereich(self, a, b):
        """Nur den Bereich a bis b zeigen; die Höhe passt sich den sichtbaren Werten an."""
        self.view = (a, b)
        self.yview = None
        if self.x is not None and self.curves:
            x = np.asarray(self.x, float)
            sicht = (x >= a) & (x <= b)
            v = np.concatenate([np.asarray(c[1], float)[sicht] for c in self.curves])
            v = v[np.isfinite(v)]
            if len(v):
                lo, hi = float(v.min()), float(v.max())
                ymax = self.ylim[1]
                pad = max((hi - lo) * 0.15, 0.1)
                self.yview = (max(1.0, lo - pad), min(hi + pad, ymax))
                if self.yview[1] - self.yview[0] < 0.3:
                    self.yview = (self.yview[0], self.yview[0] + 0.3)
        self.update()
        self.ansicht_geaendert.emit()

    def zoom(self, e):
        if self.kind != "xy" or self.x is None:
            return
        r = self.plot_rect()
        pos = _pos(e)
        schritt = 0.8 ** (e.angleDelta().y() / 120.0)   # nach oben drehen = hineinzoomen
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:   # Strg + Rad: Höhe (SWR-Skala)
            y0, y1 = self._yr()
            k = (r.bottom() - pos.y()) / r.height()
            c = y0 + (y1 - y0) * min(max(k, 0), 1)
            self.yview = (c - (c - y0) * schritt, c + (y1 - c) * schritt)
        else:
            full = (self._tr(float(self.x[0])), self._tr(float(self.x[-1])))
            a, b = (self._tr(v) for v in self._xr())
            k = (pos.x() - r.left()) / r.width()
            c = a + (b - a) * min(max(k, 0), 1)
            na, nb = c - (c - a) * schritt, c + (b - c) * schritt
            if (nb - na) >= (full[1] - full[0]) * 0.9999:
                self.view = None
            elif (nb - na) > (full[1] - full[0]) * 1e-4:
                self.view = (self._un(max(na, full[0])), self._un(min(nb, full[1])))
        self.update()
        self.ansicht_geaendert.emit()

    def pan(self, dx, dy):
        r = self.plot_rect()
        if self.view:
            full = (self._tr(float(self.x[0])), self._tr(float(self.x[-1])))
            a, b = (self._tr(v) for v in self.view)
            d = -dx / r.width() * (b - a)
            d = min(max(d, full[0] - a), full[1] - b)
            self.view = (self._un(a + d), self._un(b + d))
        y0, y1 = self._yr()
        d = dy / r.height() * (y1 - y0)
        if d and (self.yview or self.view or True):
            self.yview = (y0 + d, y1 + d)
        self.update()
        self.ansicht_geaendert.emit()

    def wheelEvent(self, e):
        if self.kind == "xy" and self.x is not None:
            self.zoom(e)
            e.accept()
        else:
            e.ignore()

    def mouseDoubleClickEvent(self, e):
        self.reset_view()

    def clear(self):
        self.x, self.curves, self.markers, self.kind = None, [], [], "xy"
        self.xteile = None
        self.view = self.yview = None
        self._schluessel = None
        self.update()

    def plot_rect(self):
        return R(78, 46, self.width() - 98, self.height() - (86 + (22 if getattr(self, 'xteile', None) else 0)))

    def circle(self):
        d = min(self.width() - 20, self.height() - 58)
        return R((self.width() - d) / 2, 46, d, d)

    def _xpos(self, v, r):
        x0, x1 = self._xr()
        if self.logx:
            return r.left() + np.log(v / x0) / np.log(x1 / x0) * r.width()
        return r.left() + (v - x0) / (x1 - x0) * r.width()

    def _xval(self, px, r):
        x0, x1 = self._xr()
        k = (px - r.left()) / r.width()
        return x0 * (x1 / x0) ** k if self.logx else x0 + k * (x1 - x0)

    def _index_at(self, pos):
        """Messpunkt unter der Maus, sonst None."""
        if self.x is None or pos is None:
            return None
        if self.kind == "xy":
            r = self.plot_rect()
            if not r.contains(pos):
                return None
            return int(np.argmin(np.abs(self.x - self._xval(pos.x(), r))))
        c = self.circle()
        z = complex((pos.x() - c.center().x()) / (c.width() / 2), (c.center().y() - pos.y()) / (c.width() / 2))
        if abs(z) > 1.1 or not self.curves:
            return None
        return int(np.argmin(np.abs(np.asarray(self.curves[-1][1]) - z)))

    def mouseMoveEvent(self, e):
        if getattr(self, "_zug", None) is not None and self.kind == "xy" and self.x is not None:
            d = _pos(e) - self._zug
            if d.manhattanLength() > 3 or self._gezogen:
                self._gezogen = True
                self.pan(d.x(), d.y())
                self._zug = _pos(e)
        self.hover = _pos(e)
        self.update()

    def mousePressEvent(self, e):
        self._zug, self._gezogen = _pos(e), False

    def mouseReleaseEvent(self, e):
        gezogen = getattr(self, "_gezogen", False)
        self._zug = None
        if not gezogen:
            i = self._index_at(_pos(e))
            if i is not None:
                self.clicked.emit(float(self.x[i]))

    def leaveEvent(self, _):
        self.hover = None
        self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QtGui.QColor(T.panel))
        if self.x is None:
            p.setPen(QtGui.QColor(T.dim))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.empty)
            return
        p.setPen(QtGui.QColor(T.dim))
        p.drawText(P(8, 18), self.unit)
        lx, ly = self.width() - 16, 36
        for name, _v, role in reversed(self.curves):
            w = p.fontMetrics().horizontalAdvance(name)
            if lx - w < 40 and lx < self.width() - 16:  # Zeile voll
                lx, ly = self.width() - 16, ly - p.fontMetrics().height()
            lx -= w
            p.setPen(QtGui.QColor(getattr(T, role)))
            p.drawText(P(lx, ly), name)
            lx -= 24
        if self.kind == "xy":
            self._paint_xy(p)
        else:
            self._paint_round(p)

    def _box(self, p, at, lines):
        fm = p.fontMetrics()
        w = max(fm.horizontalAdvance(t) for t in lines) + 20
        h = fm.height() * len(lines) + 12
        x = at.x() + 14
        if x + w > self.width() - 4:
            x = at.x() - w - 14
        y = min(max(at.y() - h / 2, 46), self.height() - h - 4)
        p.setPen(QtGui.QPen(QtGui.QColor(T.line), 1))
        p.setBrush(QtGui.QColor(T.bg))
        p.drawRoundedRect(R(x, y, w, h), 6, 6)
        p.setPen(QtGui.QColor(T.text))
        for k, t in enumerate(lines):
            p.drawText(P(x + 10, y + 6 + fm.ascent() + k * fm.height()), t)

    def _paint_xy(self, p):
        r = self.plot_rect()
        x0, x1 = self._xr()
        y0, y1 = self._yr()

        def py(v):
            return r.bottom() - (v - y0) / (y1 - y0) * r.height()

        if self.band:
            a, b = max(self.band[0], x0), min(self.band[1], x1)
            if b > a:
                c = QtGui.QColor(T.accent)
                c.setAlpha(35)
                p.fillRect(R(self._xpos(a, r), r.top(), self._xpos(b, r) - self._xpos(a, r), r.height()), c)
        step = nice_step(y1 - y0, 6)
        v = np.ceil(y0 / step) * step
        while v <= y1 + step / 100:
            p.setPen(QtGui.QColor(T.line))
            p.drawLine(P(r.left(), py(v)), P(r.right(), py(v)))
            p.setPen(QtGui.QColor(T.dim))
            p.drawText(R(0, py(v) - 10, r.left() - 8, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       fmt_val(0.0 if abs(v) < step / 1000 else float(v)))
            v += step
        ticks = max(1, min(4, int(r.width() // 130)))
        if self.xteile:
            xa, xb = self._xr()
            schrift = p.font()
            schrift.setPointSizeF(max(7.0, schrift.pointSizeF() - 2))
            p.setFont(schrift)
            nah = (xb - xa) <= 3.2   # hineingezoomt: wenige Bänder, dann echte Frequenzen an der Achse
            for n, teil in enumerate(self.xteile):
                a, b, text = teil[:3]
                pa = r.left() + (a - xa) / (xb - xa) * r.width()
                pb = r.left() + (b - xa) / (xb - xa) * r.width()
                if pb < r.left() or pa > r.right():
                    continue
                p.setPen(QtGui.QColor(T.line))
                if pa >= r.left():
                    p.drawLine(P(pa, r.top()), P(pa, r.bottom()))
                p.setPen(QtGui.QColor(T.dim))
                if nah and len(teil) >= 5:
                    lo, hi = teil[3], teil[4]
                    sicht_a, sicht_b = max(pa, r.left()), min(pb, r.right())
                    p.drawText(R(sicht_a, r.bottom() + 6, sicht_b - sicht_a, 15), Qt.AlignmentFlag.AlignHCenter
                               | Qt.AlignmentFlag.AlignVCenter, text)
                    # sichtbarer Frequenzbereich dieses Bandes, feine runde Marken
                    fa = lo + (max(pa, r.left()) - pa) / (pb - pa) * (hi - lo)
                    fb = lo + (min(pb, r.right()) - pa) / (pb - pa) * (hi - lo)
                    breite = max(sicht_b - sicht_a, 1.0)
                    schritt = nice_step(fb - fa, max(2, int(breite // 90)))
                    v = np.ceil(fa / schritt - 1e-9) * schritt
                    if breite < 60 or (fb - fa) / schritt > 60:
                        continue
                    while v <= fb + schritt * 1e-9:
                        px = pa + (v - lo) / (hi - lo) * (pb - pa)
                        p.setPen(QtGui.QColor(T.line))
                        p.drawLine(P(px, r.top()), P(px, r.bottom()))
                        p.setPen(QtGui.QColor(T.dim))
                        p.drawText(R(min(max(px - 50, 0), self.width() - 100), r.bottom() + 22, 100, 15), Qt.AlignmentFlag.AlignHCenter
                                   | Qt.AlignmentFlag.AlignVCenter, fmt_freq_fein(float(v), schritt))
                        v += schritt
                    continue
                p.drawText(R(pa - 30, r.bottom() + 6 + (n % 3) * 15, pb - pa + 60, 15), Qt.AlignmentFlag.AlignHCenter
                           | Qt.AlignmentFlag.AlignVCenter, text)
        elif self.xfmt is fmt_freq and not self.logx and float(self.x[-1]) > float(self.x[0]):
            # Frequenzachse: runde Werte (250 MHz, 500 MHz …) statt gleich große Bruchteile (250,750 MHz)
            xa, xb = self._xr()
            step = nice_step(xb - xa, ticks + 2)
            marken = []
            v = np.ceil(xa / step - 1e-9) * step
            while v <= xb + step * 1e-9:
                marken.append(v)
                v += step
            for v in marken:
                px = r.left() + (v - xa) / (xb - xa) * r.width()
                p.setPen(QtGui.QColor(T.line))
                p.drawLine(P(px, r.top()), P(px, r.bottom()))
                p.setPen(QtGui.QColor(T.dim))
                left = min(max(px - 60, 0), self.width() - 120)
                p.drawText(R(left, r.bottom() + 8, 120, 22), Qt.AlignmentFlag.AlignCenter, fmt_freq_achse(float(v)))
        elif self.xfmt is fmt_freq and self.logx and float(self.x[-1]) > float(self.x[0]):
            # logarithmische Frequenzachse: runde Marken 1, 2, 5 je Zehnerpotenz
            xa, xb = self._xr()
            marken = [m * 10.0 ** e for e in range(int(np.floor(np.log10(xa))), int(np.ceil(np.log10(xb))) + 1)
                      for m in (1, 2, 5) if xa <= m * 10.0 ** e <= xb]
            if len(marken) > 7:   # zu dicht: nur die Zehnerpotenzen
                marken = [v for v in marken if abs(np.log10(v) - round(np.log10(v))) < 1e-9] or marken[::2]
            for v in marken:
                px = r.left() + r.width() * np.log(v / xa) / np.log(xb / xa)
                p.setPen(QtGui.QColor(T.line))
                p.drawLine(P(px, r.top()), P(px, r.bottom()))
                p.setPen(QtGui.QColor(T.dim))
                left = min(max(px - 60, 0), self.width() - 120)
                p.drawText(R(left, r.bottom() + 8, 120, 22), Qt.AlignmentFlag.AlignCenter, fmt_freq_achse(float(v)))
        else:
            for k in range(ticks + 1):
                px = r.left() + r.width() * k / ticks
                p.setPen(QtGui.QColor(T.line))
                p.drawLine(P(px, r.top()), P(px, r.bottom()))
                p.setPen(QtGui.QColor(T.dim))
                left = min(max(px - 60, 0), self.width() - 120)
                p.drawText(R(left, r.bottom() + 8, 120, 22), Qt.AlignmentFlag.AlignCenter, self.xfmt(self._xval(px, r)))
        if self.limit is not None and y0 <= self.limit <= y1:
            p.setPen(QtGui.QPen(QtGui.QColor(T.warn), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(P(r.left(), py(self.limit)), P(r.right(), py(self.limit)))
        p.save()
        p.setClipRect(r)
        xs = self._xpos(np.asarray(self.x, float), r)
        if self.cursor is not None and x0 <= self.cursor <= x1:
            p.setPen(QtGui.QPen(QtGui.QColor(T.text), 1.5))
            px = self._xpos(self.cursor, r)
            p.drawLine(P(px, r.top()), P(px, r.bottom()))
        for _name, ys, role in self.curves:
            ys = np.asarray(ys, float)
            have = ~np.isnan(ys)
            yy = py(np.clip(np.nan_to_num(ys, posinf=y1 * 10, neginf=y0 * 10),
                            y0 - (y1 - y0), y1 + (y1 - y0)))
            p.setPen(QtGui.QPen(QtGui.QColor(getattr(T, role)), 2.2))
            p.drawPolyline(QtGui.QPolygonF([P(a, b) for a, b in zip(xs[have], yy[have])]))
        p.restore()
        for n, fx, role in self.markers:
            if x0 <= fx <= x1:
                i = int(np.argmin(np.abs(self.x - fx)))
                px = self._xpos(self.x[i], r)
                p.setPen(QtGui.QPen(QtGui.QColor(getattr(T, role)), 1, Qt.PenStyle.DotLine))
                p.drawLine(P(px, r.top()), P(px, r.bottom()))
                p.drawText(P(px + 3, r.top() + 14), str(n))
        i = self._index_at(self.hover)
        if i is not None:
            px = self._xpos(self.x[i], r)
            p.setPen(QtGui.QPen(QtGui.QColor(T.dim), 1))
            p.drawLine(P(px, r.top()), P(px, r.bottom()))
            for _n, ys, role in self.curves:
                if np.isfinite(ys[i]) and y0 <= ys[i] <= y1:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QtGui.QColor(getattr(T, role)))
                    p.drawEllipse(P(px, py(ys[i])), 4, 4)
            self._box(p, P(px, self.hover.y()),
                      [self.xfmt(self.x[i])] + [f"{n}: {fmt_val(float(ys[i]))}" for n, ys, _ in self.curves])

    def _paint_round(self, p):
        c = self.circle()
        m, rad = c.center(), c.width() / 2

        def pt(z):
            z = complex(z)
            if abs(z) > 1.5:
                z *= 1.5 / abs(z)
            return P(m.x() + z.real * rad, m.y() - z.imag * rad)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QtGui.QPen(QtGui.QColor(T.line), 1))
        p.drawEllipse(c)
        p.drawLine(P(c.left(), m.y()), P(c.right(), m.y()))
        if self.kind == "smith":
            p.save()
            clip = QtGui.QPainterPath()
            clip.addEllipse(c)
            p.setClipPath(clip)
            for r in (0.2, 0.5, 1, 2, 5):  # Kreise gleichen Wirkwiderstands
                cx, rr = r / (1 + r), 1 / (1 + r)
                p.drawEllipse(pt(cx), rr * rad, rr * rad)
            for x in (0.2, 0.5, 1, 2, 5):  # Boegen gleichen Blindwiderstands
                for s in (1, -1):
                    p.drawEllipse(pt(complex(1, s / x)), rad / x, rad / x)
            p.restore()
            p.setPen(QtGui.QColor(T.dim))
            for r, text in ((0, "0 Ω"), (0.2, "10"), (0.5, "25"), (1, "50 Ω"), (2, "100"), (5, "250")):
                p.drawText(pt((r - 1) / (r + 1)) + P(2, -3), text)
            p.drawText(P(c.left(), c.top() + 30), _t("oben: induktiv (+)"))
            p.drawText(P(c.left(), c.bottom() - 20), _t("unten: kapazitiv (−)"))
        else:
            for k in (0.25, 0.5, 0.75):
                p.drawEllipse(m, k * rad, k * rad)
            for a in range(0, 180, 45):
                d = np.exp(1j * np.radians(a))
                p.drawLine(pt(d), pt(-d))
        for _name, zs, role in self.curves:
            p.setPen(QtGui.QPen(QtGui.QColor(getattr(T, role)), 2))
            p.drawPolyline(QtGui.QPolygonF([pt(z) for z in zs]))
        main = np.asarray(self.curves[-1][1])
        for n, fx, role in self.markers:
            if self.x[0] <= fx <= self.x[-1]:
                q = pt(main[int(np.argmin(np.abs(self.x - fx)))])
                p.setPen(QtGui.QPen(QtGui.QColor(getattr(T, role)), 2))
                p.drawEllipse(q, 5, 5)
                p.drawText(q + P(7, -5), str(n))
        i = self._index_at(self.hover)
        if i is not None:
            z = complex(main[i])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(T.text))
            p.drawEllipse(pt(z), 4, 4)
            lines = [self.xfmt(self.x[i])]
            if self.kind == "smith":
                d = 1 - z if abs(1 - z) > 1e-9 else 1e-9
                imp = 50 * (1 + z) / d
                lines.append(f"{num(imp.real)} {'+' if imp.imag >= 0 else '−'} j{num(abs(imp.imag))} Ω")
                lines.append(_t('SWR {0}').format(num((1 + min(abs(z), .999)) / (1 - min(abs(z), .999)), 2)))
            else:
                lines.append(_t('Betrag {0}').format(num(abs(z), 3)))
                lines.append(_t('Winkel {0}°').format(num(float(np.degrees(np.angle(z))))))
            self._box(p, self.hover, lines)
