"""Seite "Assistenten": gefuehrte Messungen mit Anschlussbild, Urteil, Tagebuch, Bericht und Abstimmton."""
from .i18n import _t, DEZ

import html
import re
import time

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from . import speichern
from PySide6.QtCore import Qt

from . import cables, core, deltaloop, guides, meta, t2lt, tone
from .charts import Chart
from .theme import T
from .widgets import Para, button, label, spin

MOXON = ("moxon_rechner", _t("Antennen"), _t("Moxon-Maße berechnen"))
T2LT = ("t2lt_rechner", _t("Antennen"), _t("T2LT berechnen (Koax-Dipol)"))
DELTA = ("delta_rechner", _t("Antennen"), _t("Delta-Loop berechnen"))


FREQ_VORSCHLAEGE = (1.85, 3.65, 7.1, 10.12, 14.2, 18.1, 21.2, 24.9, 28.5, 50.2, 145.0, 433.0, 868.0, 1296.0, 2400.0)


def _zahl(v):
    return f"{v:.6g}".replace(".", DEZ)


def _mhz_text(v):
    if v < 1:
        return _t('{0} kHz').format(_zahl(v * 1000))
    if v >= 1000:
        return _t('{0} GHz').format(_zahl(v / 1000))
    return _t('{0} MHz').format(_zahl(v))


class Wahlfeld(QtWidgets.QWidget):
    """Auswahlliste mit Standardwerten; erst wenn keiner passt, gibt man „Eigener Wert“ mit Einheit ein."""

    EINHEITEN = (("kHz", 1e-3), (_t("MHz"), 1.0), (_t("GHz"), 1e3))

    def __init__(self, p):
        super().__init__()
        self.p = p
        self.freq = p.suffix.strip() == "MHz"
        presets = p.presets or (FREQ_VORSCHLAEGE if self.freq else ())
        box = QtWidgets.QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.liste = QtWidgets.QComboBox()
        self.werte = []
        for item in presets:
            text, wert = item if isinstance(item, tuple) else (None, item)
            if text is None:
                text = _mhz_text(wert) if self.freq else f"{_zahl(wert)}{p.suffix}"
            self.liste.addItem(text, float(wert))
            self.werte.append(float(wert))
        self.liste.addItem(_t("Eigener Wert …"), None)
        box.addWidget(self.liste)
        self.eigen = spin(0, 1e9, 1, "", max(p.decimals, 3) if self.freq else p.decimals, p.tip)
        self.eigen.setMaximumWidth(110)
        box.addWidget(self.eigen)
        self.einheit = QtWidgets.QComboBox()
        for name, faktor in self.EINHEITEN:
            self.einheit.addItem(name, faktor)
        self.einheit.setCurrentIndex(1)
        box.addWidget(self.einheit)
        if not self.freq:
            self.einheit.hide()
            if p.suffix:
                self.eigen.setSuffix(p.suffix)
        box.addStretch()
        self.liste.currentIndexChanged.connect(self._umschalten)
        self.einheit.currentIndexChanged.connect(self._einheit)
        self._faktor = 1.0
        self.setze(p.value)

    def _umschalten(self):
        eigen = self.liste.currentData() is None
        self.eigen.setVisible(eigen)
        self.einheit.setVisible(eigen and self.freq)

    def _einheit(self):
        alt, neu = self._faktor, self.einheit.currentData()
        self._faktor = neu
        self.eigen.setValue(self.eigen.value() * alt / neu)

    def setze(self, wert):
        for i, w in enumerate(self.werte):
            if abs(w - float(wert)) < 1e-9:
                self.liste.setCurrentIndex(i)
                self._umschalten()
                return
        self.liste.setCurrentIndex(self.liste.count() - 1)
        faktor = 1.0
        if self.freq:
            faktor = 1e-3 if wert < 1 else 1e3 if wert >= 1000 else 1.0
            self.einheit.setCurrentIndex([f for _n, f in self.EINHEITEN].index(faktor))
            self._faktor = faktor
        self.eigen.setValue(float(wert) / faktor)
        self._umschalten()

    def value(self):
        data = self.liste.currentData()
        if data is not None:
            return data
        wert = self.eigen.value() * (self._faktor if self.freq else 1.0)
        return min(max(wert, self.p.lo), self.p.hi)


class Wiring(QtWidgets.QWidget):
    """Anschlussbild: Kaestchen von links nach rechts, durch Leitungen verbunden."""

    def __init__(self):
        super().__init__()
        self.parts = ()
        self.setMinimumHeight(74)

    def set(self, parts):
        self.parts = parts
        self.update()

    def paintEvent(self, _):
        if not self.parts:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        n = len(self.parts)
        gap = 34
        w = min(200, (self.width() - gap * (n - 1) - 4) / n)
        for i, text in enumerate(self.parts):
            r = QtCore.QRectF(2 + i * (w + gap), 8, w, 56)
            if i:
                p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 3))
                p.drawLine(QtCore.QPointF(r.left() - gap, r.center().y()), QtCore.QPointF(r.left(), r.center().y()))
            p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 2))
            p.setBrush(QtGui.QColor(T.panel))
            p.drawRoundedRect(r, 8, 8)
            p.setPen(QtGui.QColor(T.text))
            p.drawText(r.adjusted(4, 2, -4, -2),
                       Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)


def _zeile_sichtbar(form, field, sichtbar):
    """Zeile eines QFormLayout ein-/ausblenden. QFormLayout.setRowVisible gibt es erst ab Qt 6.4: die Classic-Fassung
    (Windows 7/8, Qt 5.15) hat es nicht, darum Beschriftung und Feld einzeln schalten."""
    label = form.labelForField(field)
    if label is not None:
        label.setVisible(sichtbar)
    field.setVisible(sichtbar)


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            _clear(item.layout())


def diary_dir(name):
    safe = re.sub(r"[^\w\- ]", "_", name).strip() or _t("Antenne")
    d = core.data_dir() / "tagebuch" / safe
    d.mkdir(parents=True, exist_ok=True)
    return d



class _NurAktuelle(QtWidgets.QStackedLayout):
    """Seitenstapel, der nur die gezeigte Seite misst. Sonst bestimmt die hoechste aller Seiten
    (auch ihre Hoehe bei schmaler Breite) die Groesse, und jede Seite muss scrollen."""

    def _seite(self):
        return self.currentWidget()

    def hasHeightForWidth(self):
        w = self._seite()
        return bool(w is not None and w.hasHeightForWidth())

    def heightForWidth(self, width):
        w = self._seite()
        return w.heightForWidth(width) if w is not None else -1

    def minimumSize(self):
        w = self._seite()
        return w.minimumSizeHint() if w is not None else QtCore.QSize(0, 0)

    def sizeHint(self):
        w = self._seite()
        return w.sizeHint() if w is not None else QtCore.QSize(0, 0)

class GuidePage(QtWidgets.QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.guide = None
        self.inputs = {}
        self.data = None          # (f, s11, s21, Werte) der letzten Messung
        self.result = None
        self.old = None           # Vergleichskurve aus dem Tagebuch: (f, swr, Datum)
        self.tone_on = False
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(26, 18, 26, 18)
        self.views = _NurAktuelle()
        outer.addLayout(self.views, 1)
        self.views.addWidget(self._overview())
        self.views.addWidget(self._topic())
        self.views.addWidget(self._calculator())
        self.views.addWidget(self._t2lt())
        self.views.addWidget(self._delta())

    # --- Uebersicht -----------------------------------------------------
    def _overview(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(label(_t("Assistenten"), "title"))
        box.addWidget(Para(_t("Was möchtest du prüfen? Jeder Assistent erklärt, was du brauchst, wie du anschließt, "
                           "und sagt dir am Ende in klaren Worten, was das Ergebnis bedeutet.")))
        entries = [(g.key, g.group, g.title) for g in guides.GUIDES] + [MOXON, T2LT, DELTA]
        for group in (_t("Antennen"), _t("Sperren und Übertrager"), _t("Kabel"), _t("Filter und Dämpfung"), _t("Bauteile")):
            box.addSpacing(10)
            box.addWidget(label(group, "section"))
            grid = QtWidgets.QGridLayout()
            mine = [e for e in entries if e[1] == group]
            for n, (key, _g, title) in enumerate(mine):
                b = button(title, lambda key=key: self.open(key))
                b.setMinimumHeight(46)
                grid.addWidget(b, n // 3, n % 3)
            for c in range(3):
                grid.setColumnStretch(c, 1)
            box.addLayout(grid)
        box.addStretch()
        return w

    # --- Thema ----------------------------------------------------------
    def _topic(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        box.setContentsMargins(0, 0, 0, 0)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(button(_t("‹ Alle Assistenten"), self.back))
        self.title = label("", "title")
        head.addWidget(self.title, 1)
        box.addLayout(head)
        self.what = Para("")
        box.addWidget(self.what)
        self.safety = Para("")
        box.addWidget(self.safety)
        box.addWidget(label(_t("Du brauchst"), "section"))
        self.need = Para("")
        box.addWidget(self.need)
        box.addWidget(label(_t("So schließt du an"), "section"))
        self.wiring = Wiring()
        box.addWidget(self.wiring)
        self.steps = Para("")
        box.addWidget(self.steps)
        self.form = QtWidgets.QFormLayout()
        box.addLayout(self.form)
        row = QtWidgets.QHBoxLayout()
        self.go = button(_t("Messen"), self.measure, "go")
        row.addWidget(self.go)
        self.tone = button(_t("♪ Abstimmen mit Piepton"), self.toggle_tone, checkable=True)
        self.tone.setToolTip(_t("Der PC piept: je höher der Ton, desto besser das SWR auf deiner Wunschfrequenz."))
        row.addWidget(self.tone)
        row.addStretch()
        box.addLayout(row)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        box.addWidget(self.bar)
        self.note = Para("")
        box.addWidget(self.note)
        self.verdict = label("", "big", wrap=True)
        box.addWidget(self.verdict)
        self.facts = QtWidgets.QGridLayout()
        self.facts.setColumnStretch(1, 1)
        box.addLayout(self.facts)
        self.todo = QtWidgets.QVBoxLayout()
        box.addLayout(self.todo)
        self.chart = Chart(300)
        box.addWidget(self.chart)
        row = QtWidgets.QHBoxLayout()
        self.keep = button(_t("Ins Antennen-Tagebuch"), self.save_diary)
        self.report = button(_t("Bericht als PDF"), self.save_report)
        row.addWidget(self.keep)
        row.addWidget(self.report)
        row.addStretch()
        box.addLayout(row)
        box.addStretch()
        return w

    def open(self, key):
        self.stop_tone()
        self.app.cancel()
        if key == MOXON[0]:
            self.views.setCurrentIndex(2)
            self.calculate()
            return
        if key == T2LT[0]:
            self.views.setCurrentIndex(3)
            self.calculate_t2lt()
            return
        if key == DELTA[0]:
            self.views.setCurrentIndex(4)
            self.calculate_delta()
            return
        g = self.guide = guides.GUIDE[key]
        self.data = self.result = self.old = None
        self.title.setText(g.title)
        self.what.setText(g.what)
        self.safety.setText("\n".join("⚠  " + t for t in g.safety))
        self.safety.setStyleSheet(f"color:{T.warn}; font-weight:600;")
        self.safety.setVisible(bool(g.safety))
        self.need.setText("\n".join("•  " + t for t in g.need))
        self.steps.setText("\n".join(f"{n}.  {t}" for n, t in enumerate(g.steps, 1)))
        self.wiring.set(g.wiring)
        while self.form.rowCount():
            self.form.removeRow(0)
        self.inputs = {}
        for p in g.params:
            if p.choices:
                field = QtWidgets.QComboBox()
                for text, value in p.choices:
                    field.addItem(text, value)
                field.setCurrentIndex(max(0, field.findData(p.value)))
            elif p.presets or p.suffix.strip() == "MHz":
                field = Wahlfeld(p)
            else:
                field = spin(p.lo, p.hi, p.value, p.suffix, p.decimals, p.tip)
            field.setMaximumWidth(380)
            self.inputs[p.key] = field
            self.form.addRow(p.name, field)
        self.tone.setVisible(g.antenna and g.key != "lora" and tone.available())
        self.clear_result()
        self.views.setCurrentIndex(1)

    def back(self):
        self.stop_tone()
        self.app.cancel()
        self.views.setCurrentIndex(0)

    def values(self):
        return {k: (f.currentData() if isinstance(f, QtWidgets.QComboBox) else f.value())
                for k, f in self.inputs.items()}

    def clear_result(self):
        self.verdict.setText("")
        self.note.setText("")
        self.bar.setValue(0)
        _clear(self.facts)
        _clear(self.todo)
        self.chart.clear()
        self.chart.hide()
        self.keep.hide()
        self.report.hide()

    def check_cal(self, start, stop):
        """Hinweistext; None, wenn ohne passende Kalibrierung nicht gemessen werden darf."""
        cal = self.app.cal
        dev = self.app.device
        if self.guide.two_port and self.app.connected and getattr(dev, "kal_im_geraet", getattr(dev, "text_family", False)):
            # NanoVNA-Familie: die Kalibrierung liegt im Geraet, SimpleVNA kann dort keine mit Durchgang anlegen
            pro = getattr(getattr(dev, "erkennung", None), "profil", None)
            name = pro.name if pro is not None else _t("verbundenen Gerät")
            self.note.setText(_t('⚠ Diese Messung ist mit dem {0} nicht möglich: Sie braucht eine Kalibrierung mit PORT 2 und Durchgang. Bei diesem Gerät liegt die Kalibrierung im Gerät, und SimpleVNA kann dort keine mit Durchgang anlegen. Mit dem LiteVNA geht es.').format(name))
            self.note.setStyleSheet(f"color:{T.warn};")
            return False
        if self.guide.two_port and not (cal.covers(start, stop) and cal.two_port):
            self.note.setText(_t("⚠ Für diese Messung muss PORT 2 mitkalibriert sein. Links auf „Kalibrieren“ und "
                              "die Variante mit Durchgang wählen."))
            self.note.setStyleSheet(f"color:{T.warn};")
            return False
        self.note.setText("" if self.app.kal_deckt(start, stop) else
                          _t("⚠ Für diesen Bereich ist nicht kalibriert. Die Werte sind nur grobe Anhaltspunkte."))
        self.note.setStyleSheet(f"color:{T.warn};")
        return True

    def measure(self):
        if self.app.busy() and not self.tone_on:
            return
        self.stop_tone()
        g, v = self.guide, self.values()
        start, stop, points = g.plan(v)
        if not self.check_cal(start, stop):
            return

        def work(job):
            got = core.sweep(self.app.device, start, stop, points, job.progress, job.cancelled)
            if got is None:
                return None
            f, s11, s21 = got
            cal = self.app.cal
            if cal.covers(start, stop):
                s11, s21 = cal.apply(f, s11, s21)
            return f, s11, s21

        def done(got):
            self.go.setEnabled(True)
            if got is not None and self.guide is g:
                self.show_result(*got, v)

        self.go.setEnabled(False)
        self.app.device.doubt = 0
        self.app.run(work, done, self.bar, lambda: self.go.setEnabled(True))

    def show_result(self, f, s11, s21, v):
        g = self.guide
        covered = self.app.cal.covers(f[0], f[-1])
        r = g.evaluate(f, s11, s21, {**v, "calibrated": covered})
        if not covered and not g.antenna:
            r.level, r.head = max(1, r.level), _t("Ohne Kalibrierung unsicher: ") + r.head
        self.data, self.result = (f, s11, s21, v), r
        self.verdict.setText(r.head)
        self.verdict.setStyleSheet(_t('font-size:{0}pt; font-weight:700; color:{1};').format(T.size + 7, T.level(r.level)))
        if self.app.device.doubt:
            self.note.setText("⚠ " + core.doubt_text(self.app.device.doubt, self.app.device.doubt_freqs))
        _clear(self.facts)
        for row, (name, value) in enumerate(r.facts):
            self.facts.addWidget(label(name, "dim"), row, 0, Qt.AlignmentFlag.AlignTop)
            self.facts.addWidget(label(value, "lead", wrap=True), row, 1)
        _clear(self.todo)
        if r.todo:
            self.todo.addWidget(label(_t("Das kannst du tun"), "section"))
            for n, text in enumerate(r.todo, 1):
                self.todo.addWidget(Para(f"{n}.  {text}"))
        curves = list(r.curves)
        self.old = self.last_diary(f) if g.antenna else None
        if self.old is not None:
            curves.append((_t('Tagebuch {0}').format(self.old[2]), self.old[1], "dim"))
        self.chart.set(f, curves, r.ylim, r.unit, limit=r.limit)
        self.chart.cursor = r.mark
        self.chart.show()
        self.keep.setVisible(g.antenna)
        self.report.show()

    # --- Tagebuch und Bericht -------------------------------------------
    def last_diary(self, f):
        """Juengster Eintrag zu diesem Antennentyp, der denselben Bereich abdeckt."""
        folder = core.data_dir() / "tagebuch"
        for path in sorted(folder.glob("*/*.npz"), key=lambda p: p.name, reverse=True):
            try:
                with np.load(path) as z:
                    if str(z["guide"]) != self.guide.key or z["f"][0] > f[0] + 1000 or z["f"][-1] < f[-1] - 1000:
                        continue
                    old = np.minimum(core.swr(np.interp(f, z["f"], z["s11"])), 10)
                    return f, old, f"{path.parent.name}, {path.name[8:10]}.{path.name[5:7]}.{path.name[:4]}"
            except (OSError, ValueError, KeyError):
                continue
        return None

    def save_diary(self):
        if not self.data:
            return
        name, ok = QtWidgets.QInputDialog.getText(self, _t("Antennen-Tagebuch"),
                                                  _t("Name der Antenne (z. B. Dipol Garten):"), text=self.guide.title)
        if not ok or not name.strip():
            return
        f, s11, _s21, _v = self.data
        folder = diary_dir(name)
        np.savez(folder / (time.strftime("%Y-%m-%d_%H-%M-%S") + ".npz"), f=f, s11=s11,
                 guide=np.array(self.guide.key))
        self.note.setText(_t("Gespeichert. Bei der nächsten Messung siehst du diese Kurve zum Vergleich im Diagramm."))
        self.note.setStyleSheet(f"color:{T.accent};")

    def report_html(self):
        e, g, r, v = html.escape, self.guide, self.result, self.data[3]
        rows = "".join(_t('<tr><td>{0}&nbsp;&nbsp;&nbsp;</td><td><b>{1}</b></td></tr>').format(e(n), e(val)) for n, val in r.facts)
        def gezeigt(p):
            for item in p.presets:
                if isinstance(item, tuple) and abs(item[1] - v[p.key]) < 1e-9:
                    return item[0]   # Text wie „keine Angabe“
            if p.suffix.strip() == "MHz":
                return _mhz_text(v[p.key])
            return str(dict((val, t) for t, val in p.choices).get(v[p.key], v[p.key])) + p.suffix
        used = "".join(_t('<tr><td>{0}&nbsp;&nbsp;&nbsp;</td><td>{1}</td></tr>').format(e(p.name), e(gezeigt(p))) for p in g.params)
        todo = "".join(f"<li>{e(t)}</li>" for t in r.todo)
        cal = "kalibriert" if self.app.cal.covers(self.data[0][0], self.data[0][-1]) else _t("NICHT kalibriert")
        return (_t('<h2>Messbericht: {0}</h2><p>{1} – {2} {3} – {4}</p><table>{5}</table><h3>{6}</h3><table>{7}</table>').format(e(g.title), time.strftime('%d.%m.%Y %H:%M'), meta.APP, meta.VERSION, cal, used, e(r.head), rows)
                + (_t('<h3>Empfehlungen</h3><ol>{0}</ol>').format(todo) if todo else "")
                + _t('<h3>Diagramm</h3><img src="chart" width="640">'))

    def write_report(self, path):
        doc = QtGui.QTextDocument()
        doc.setDefaultFont(QtGui.QFont("Segoe UI", 10))
        doc.addResource(QtGui.QTextDocument.ResourceType.ImageResource, QtCore.QUrl("chart"),
                        self.chart.grab().toImage())
        doc.setHtml(self.report_html())
        pdf = QtGui.QPdfWriter(str(path))
        pdf.setPageSize(QtGui.QPageSize(QtGui.QPageSize.PageSizeId.A4))
        pdf.setResolution(96)
        pdf.setPageMargins(QtCore.QMarginsF(15, 15, 15, 15), QtGui.QPageLayout.Unit.Millimeter)
        doc.print_(pdf)

    def save_report(self):
        if not self.result:
            return
        path, _ = speichern.speichern_dialog(self, _t("Bericht speichern"), _t("Messbericht") + f"_{self.guide.key}.pdf",
                                                        "PDF (*.pdf)")
        if path:
            self.write_report(path)

    # --- Abstimmen nach Gehoer ------------------------------------------
    def toggle_tone(self):
        if not self.tone.isChecked():
            self.stop_tone()
            return
        if self.app.busy():
            self.tone.setChecked(False)
            return
        target = self.values()["target"] * 1e6
        if not self.check_cal(target * 0.99, target * 1.01):
            return
        self.tone_on = True
        self.tone.setText(_t("Ton beenden"))
        self.tone_step(target)

    def tone_step(self, target):
        if not self.tone_on:
            return

        def work(job):
            got = core.sweep(self.app.device, target * 0.999, target * 1.001, 5, None, job.cancelled)
            if got is None:
                return None
            f, s11, s21 = got
            cal = self.app.cal
            if cal.covers(f[0], f[-1]):
                s11, s21 = cal.apply(f, s11, s21)
            return float(core.swr(s11[2]))

        def done(s):
            if s is None or not self.tone_on:
                return
            self.verdict.setText(_t('SWR {0} auf {1}').format(guides.swr_text(s), guides.mhz(target)))
            self.verdict.setStyleSheet(_t('font-size:{0}pt; font-weight:800; color:{1};').format(T.size + 20, T.level(0 if s <= 2 else 1 if s <= 3 else 2)))
            tone.beep(s)
            QtCore.QTimer.singleShot(250, lambda: self.tone_step(target))

        self.app.run(work, done, None, self.stop_tone)

    def stop_tone(self):
        if self.tone_on:
            self.tone_on = False
            self.app.cancel()
        self.tone.setChecked(False)
        self.tone.setText(_t("♪ Abstimmen mit Piepton"))

    def hideEvent(self, e):
        self.stop_tone()
        super().hideEvent(e)

    # --- Moxon-Rechner ---------------------------------------------------
    def _calculator(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        box.setContentsMargins(0, 0, 0, 0)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(button(_t("‹ Alle Assistenten"), self.back))
        head.addWidget(label(MOXON[2], "title"), 1)
        box.addLayout(head)
        warn = Para(_t("⚠  STROMLEITUNGEN: nur dort aufbauen, wo Mast und Draht auch beim Umfallen niemals eine "
                    "Leitung erreichen. Auf Leiter und Dach gegen Absturz sichern."))
        warn.setStyleSheet(f"color:{T.warn}; font-weight:600;")
        box.addWidget(warn)
        box.addWidget(Para(_t("Frequenz und Drahtstärke eintragen, die Maße kommen sofort. Die Rechnung gilt für "
                           "blanken, runden Draht im Freien und etwa 50 Ω Speisung. Isolierter Draht wirkt "
                           "elektrisch länger: Die fertige Antenne wird dann meist einige Prozent KÜRZER als "
                           "berechnet. Mit den berechneten Maßen zuschneiden (das ist deine Reserve) und "
                           "schrittweise mit dem VNA einkürzen.")))
        form = QtWidgets.QFormLayout()
        self.mox_f = spin(1.8, 500, 28.4, _t(" MHz"), 3)
        self.mox_d = spin(0.3, 30, 1.5, " mm", 2, _t("Durchmesser des Leiters ohne Isolierung"))
        for s in (self.mox_f, self.mox_d):
            s.setMaximumWidth(380)
            s.valueChanged.connect(lambda _=0: self.calculate())
        form.addRow(_t("Frequenz"), self.mox_f)
        form.addRow(_t("Drahtdurchmesser"), self.mox_d)
        box.addLayout(form)
        self.mox_out = label("", "lead", wrap=True)
        box.addWidget(self.mox_out)
        self.mox_pic = MoxonPicture()
        box.addWidget(self.mox_pic)
        box.addStretch()
        return w

    def calculate(self):
        m = guides.moxon(self.mox_f.value(), self.mox_d.value())
        cm = {k: guides.num(v * 100, 1) + " cm" for k, v in m.items()}
        self.mox_out.setText(
            _t('A  Breite (Strahler und Reflektor): {0}\nB  abgeknicktes Ende am Strahler: {1}\nC  Spalt zwischen den Enden: {2}\nD  abgeknicktes Ende am Reflektor: {3}\nE  Gesamttiefe: {4}\n\nDrahtlänge Strahler: {5} m (in der Mitte auftrennen und speisen)\nDrahtlänge Reflektor: {6} m (durchgehend)').format(cm['A'], cm['B'], cm['C'], cm['D'], cm['E'], guides.num(m['A'] + 2 * m['B'], 3), guides.num(m['A'] + 2 * m['D'], 3)))
        ratio = self.mox_d.value() / 1000 / (guides.C0 / (self.mox_f.value() * 1e6))
        if not 1e-5 <= ratio <= 1e-2:
            self.mox_out.setText(_t("⚠ Diese Drahtstärke passt nicht zu dieser Frequenz; die Formel gilt hier nicht. "
                                 "Die Maße NICHT verwenden."))


    # --- Delta-Loop-Rechner ----------------------------------------------
    def _delta(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        box.setContentsMargins(0, 0, 0, 0)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(button(_t("‹ Alle Assistenten"), self.back))
        head.addWidget(label(DELTA[2], "title"), 1)
        box.addLayout(head)
        warn = Para(_t("⚠  STROMLEITUNGEN: nur dort aufbauen, wo Mast und Draht auch beim Umfallen niemals eine "
                    "Leitung erreichen. Auf Leiter und Dach gegen Absturz sichern. Beim Senden führen Drahtenden "
                    "und Speisepunkt hohe Spannung: so anbringen, dass niemand sie berühren kann."))
        warn.setStyleSheet(f"color:{T.warn}; font-weight:600;")
        box.addWidget(warn)
        cols = QtWidgets.QHBoxLayout()
        left = QtWidgets.QVBoxLayout()
        right = QtWidgets.QVBoxLayout()
        cols.addLayout(left, 5)
        cols.addLayout(right, 4)
        box.addLayout(cols, 1)
        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self.d_geom = None
        self.d_f = spin(0.5, 1300, 7.1, _t(" MHz"), 3)
        self.d_form = QtWidgets.QComboBox()
        for key, text in deltaloop.formen_texte().items():
            self.d_form.addItem(text, key)
        self.d_base = spin(0.05, 200, 10.0, " m", 2, _t("Länge der waagerechten Seite"))
        self.d_feed = QtWidgets.QComboBox()
        for key, text in deltaloop.speisungs_texte().items():
            self.d_feed.addItem(text, key)
        self.d_vf = spin(0.3, 1.0, cables.CABLES["RG-59 (75 Ω)"].vf, "", 2,
                         _t("Verkürzungsfaktor des 75-Ω-Kabels, steht im Datenblatt (RG-59: 0,66)"))
        self.d_rows = {}
        for key, text, field in (("f", _t("Frequenz"), self.d_f), ("form", _t("Form des Dreiecks"), self.d_form),
                                 ("base", _t("Länge der Basis"), self.d_base),
                                 ("feed", _t("Wo wird gespeist?"), self.d_feed),
                                 ("vf", _t("Verkürzungsfaktor des 75-Ω-Kabels"), self.d_vf)):
            field.setMaximumWidth(440)
            if isinstance(field, QtWidgets.QComboBox):
                field.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                field.setMinimumContentsLength(36)
            form.addRow(text, field)
            self.d_rows[key] = field
            signal = field.currentIndexChanged if isinstance(field, QtWidgets.QComboBox) else field.valueChanged
            signal.connect(lambda _=0: self.calculate_delta())
        self.d_form_layout = form
        left.addLayout(form)
        self.d_warn = Para("")
        left.addWidget(self.d_warn)
        left.addWidget(label(_t("Deine Maße (Startwerte)"), "section"))
        self.d_out = label("", "lead", wrap=True)
        left.addWidget(self.d_out)
        left.addWidget(button(_t("Zum Messen: Delta-Loop-Assistent"), lambda: self.open("delta")), 0, Qt.AlignmentFlag.AlignLeft)
        left.addStretch()
        self.d_pic = DeltaPicture(self)
        self.d_pic.setFixedHeight(190)
        right.addWidget(self.d_pic)
        tabs = QtWidgets.QTabWidget()
        for titel, inhalt in ((_t("Grundlagen"), DELTA_BASICS),
                              (_t("Speisepunkt und Polarisation"), DELTA_FEED),
                              (_t("So baust du sie"), "\n".join(f"{n}.  {t}" for n, t in enumerate(DELTA_BUILD, 1))),
                              (_t("So gleichst du sie ab"), "\n".join(f"{n}.  {t}" for n, t in enumerate(DELTA_TUNE, 1))),
                              (_t("Woher die Zahlen kommen"), DELTA_SOURCES)):
            sa = QtWidgets.QScrollArea()
            sa.setWidgetResizable(True)
            sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            para = Para(inhalt)
            if hasattr(para, 'setAlignment'):
                para.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            sa.setWidget(para)
            sa.setAlignment(Qt.AlignmentFlag.AlignTop)
            tabs.addTab(sa, titel)
        tabs.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Ignored)
        tabs.setMinimumHeight(150)
        right.addWidget(tabs, 1)
        return w

    def calculate_delta(self):
        n = guides.num
        f = self.d_f.value()
        form = self.d_form.currentData()
        feed = self.d_feed.currentData()
        _zeile_sichtbar(self.d_form_layout, self.d_base, form == "eigene")
        geom = deltaloop.seiten(f, form, self.d_base.value())
        self.d_geom = geom
        p = deltaloop.umfang(f)
        if geom is None:
            self.d_warn.setText(_t('⚠  Mit dieser Basis gibt es kein Dreieck. Die Basis muss kürzer sein als der halbe Umfang ({0} m).').format(n(p / 2, 2)))
            self.d_warn.setStyleSheet(f"color:{T.warn}; font-weight:600;")
            self.d_warn.setVisible(True)
            self.d_out.setText("")
            self.d_pic.update()
            return
        self.d_warn.setVisible(False)
        base, left, right, height = geom
        lines = [_t('Umfang (ganzer Draht, einmal rundherum): {0} m. Zum Zuschneiden nimm 5 Prozent mehr: {1} m.').format(n(p, 2), n(p * 1.05, 2)),
                 _t('Basis (waagerechte Seite): {0} m, die zwei anderen Seiten je {1} m, Höhe des Dreiecks: {2} m.').format(n(base, 2), n(left, 2), n(height, 2))]
        if feed == "senkrecht":
            lines.append(_t('Speisepunkt: auf einer schrägen Seite, {0} m vom Eckpunkt der Spitze entfernt, entlang des Drahtes gemessen (ein Viertel Wellenlänge, auf etwa 5 Prozent genau reicht).').format(n(deltaloop.speisepunkt_abstand(f), 2)))
        elif feed == "basis_mitte":
            lines.append(_t('Speisepunkt: Mitte der Basis, also {0} m von jeder Ecke.').format(n(base / 2, 2)))
        elif feed == "ecke":
            lines.append(_t("Speisepunkt: direkt an einer der beiden unteren Ecken der Basis."))
        else:
            lines.append(_t("Speisepunkt: direkt in der unteren Spitze. Die Basis liegt dann oben."))
        lines.append(_t('Polarisation: {0}.').format(deltaloop.polarisation(feed)))
        z = deltaloop.impedanz_bereich(form)
        if z is None:
            lines.append(_t("Widerstand am Speisepunkt: bei eigener Form nicht vorhersagbar. Miss zuerst mit dem VNA (Assistent „Delta-Loop“) und rechne dann mit dem Wert weiter."))
        else:
            lo, hi = z
            mid = (lo * hi) ** 0.5
            z0 = deltaloop.transformator(mid)
            lines.append(_t('Widerstand am Speisepunkt: etwa {0} bis {1} Ω (je nach Höhe über dem Boden). Direkt an 50 Ω ergibt das SWR {2} bis {3}.').format(
                n(lo, 0), n(hi, 0), n(deltaloop.swr_ohne(lo), 1), n(deltaloop.swr_ohne(hi), 1)))
            stueck = deltaloop.viertelwelle(f, self.d_vf.value())
            lines.append(_t('Anpassung auf 50 Ω: ein Viertelwellen-Stück Kabel mit 75 Ω Wellenwiderstand (gerechnet: {0} Ω, also 75-Ω-Kabel, z. B. RG-59), {1} m lang (mit Verkürzungsfaktor {2}), zwischen Speisepunkt und 50-Ω-Kabel. Dann bleibt das SWR bei {3} bis {4}.').format(
                n(z0, 0), n(stueck, 2), n(self.d_vf.value(), 2),
                n(deltaloop.swr_nach_stueck(lo), 2), n(deltaloop.swr_nach_stueck(hi), 2)))
            if lo > 150:
                lines.append(_t("Bei dieser Form liegt der Widerstand deutlich über 150 Ω: Ein 75-Ω-Stück reicht nicht. Gleichseitig gebaut liegst du bei 105 bis 135 Ω."))
        self.d_out.setText("\n\n".join(lines))
        self.d_pic.update()

    # --- T2LT-Rechner ----------------------------------------------------
    def _t2lt(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        box.setContentsMargins(0, 0, 0, 0)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(button(_t("‹ Alle Assistenten"), self.back))
        head.addWidget(label(T2LT[2], "title"), 1)
        box.addLayout(head)
        box.addWidget(Para(
            _t("Eine T2LT ist ein senkrechter Halbwellendipol, der fast nur aus Koaxkabel besteht. Oben strahlt ein "
            "Draht, darunter die AUSSENSEITE eines Kabelstücks. Eine Spule aus demselben Kabel wirkt als Sperre: "
            "Dort ist die Antenne zu Ende, darunter läuft die normale Zuleitung zum Funkgerät. Du brauchst keine "
            "Radials. Beliebt für CB und 10 m.")))
        warn = Para(_t("⚠  STROMLEITUNGEN: nur dort aufhängen, wo Antenne und Mast auch beim Umfallen niemals eine "
                    "Leitung erreichen. Bei Gewitter abklemmen. Beim Senden führt die Spitze hohe Spannung."))
        warn.setStyleSheet(f"color:{T.warn}; font-weight:600;")
        box.addWidget(warn)
        form = QtWidgets.QFormLayout()
        self.t_f = spin(3.5, 450, 27.205, _t(" MHz"), 3)
        self.t_cable = QtWidgets.QComboBox()
        for name in cables.with_loss():
            if cables.CABLES[name].z == 50:
                self.t_cable.addItem(f"{name}  ({guides.num(cables.CABLES[name].od, 1)} mm)", name)
        self.t_cable.addItem(_t("Eigenes Kabel (Werte aus dem Datenblatt eintragen)"), "")
        self.t_cable.setCurrentIndex(self.t_cable.findData("RG-58"))
        self.t_od = spin(2, 16, 5.0, " mm", 1, _t("Außendurchmesser mit Mantel"))
        self.t_loss = spin(0.1, 100, 8.0, " dB je 100 m", 2, _t("Dämpfung nahe deiner Frequenz, laut Datenblatt"))
        self.t_former = spin(20, 200, 110, " mm", 0, _t("Außendurchmesser des Rohrs, auf das du wickelst"))
        self.t_feed = spin(0, 200, 5.0, " m", 1, _t("Kabel ab Ende der Spule bis zum Funkgerät"))
        self.t_watt = spin(0.1, 1500, 4, " W", 1)
        self.t_rows = {}
        for key, text, field in (("f", _t("Frequenz"), self.t_f), ("cable", _t("Kabel"), self.t_cable),
                                 ("od", _t("Kabeldurchmesser"), self.t_od), ("loss", _t("Kabeldämpfung"), self.t_loss),
                                 ("former", _t("Wickelrohr (Außen)"), self.t_former),
                                 ("feed", _t("Zuleitung nach der Spule"), self.t_feed),
                                 ("watt", _t("Sendeleistung"), self.t_watt)):
            field.setMaximumWidth(460)
            form.addRow(text, field)
            self.t_rows[key] = field
            signal = field.currentIndexChanged if field is self.t_cable else field.valueChanged
            signal.connect(lambda _=0: self.calculate_t2lt())
        self.t_form = form
        box.addLayout(form)
        self.t_warn = Para("")
        box.addWidget(self.t_warn)
        box.addWidget(label(_t("Deine Maße (Startwerte)"), "section"))
        self.t_out = label("", "lead", wrap=True)
        box.addWidget(self.t_out)
        self.t_pic = T2ltPicture()
        box.addWidget(self.t_pic)
        box.addWidget(label(_t("Andere Rohre für dieselbe Frequenz"), "section"))
        self.t_alt = Para("")
        box.addWidget(self.t_alt)
        box.addWidget(label(_t("So baust du sie"), "section"))
        box.addWidget(Para("\n".join(f"{n}.  {t}" for n, t in enumerate(T2LT_BUILD, 1))))
        box.addWidget(label(_t("So gleichst du sie ab"), "section"))
        box.addWidget(Para("\n".join(f"{n}.  {t}" for n, t in enumerate(T2LT_TUNE, 1))))
        box.addWidget(label(_t("Wissenswert"), "section"))
        box.addWidget(Para(T2LT_FACTS))
        box.addWidget(button(_t("Zum Messen: T2LT-Assistent"), lambda: self.open("t2lt")), 0, Qt.AlignmentFlag.AlignLeft)
        box.addStretch()
        return w

    def calculate_t2lt(self):
        name = self.t_cable.currentData()
        own = not name
        for field in (self.t_od, self.t_loss):
            _zeile_sichtbar(self.t_form, field, own)
        f = self.t_f.value()
        if own:
            od, points, bend = self.t_od.value(), ((f, self.t_loss.value()),), None
        else:
            c = cables.CABLES[name]
            od, points, bend = c.od, c.loss, c.bend
        r = t2lt.calculate(f, self.t_former.value(), od, points, self.t_feed.value(), self.t_watt.value(), bend)
        n, ch = guides.num, r["choke"]
        self.t_out.setText(
            _t('① Oberer Strahler: {0} cm  (plus 5 cm zum Umklappen und Abgleichen)\n② Unterer Teil, ganzes Koaxkabel: {1} cm, vom Speisepunkt bis Spulenanfang\n③ Luftspule: {2} Windungen auf {3} mm Rohr, eng nebeneinander (etwa {4} cm breit), dafür {5} m Kabel.  Rechnerische Sperrfrequenz {6} MHz\n④ Zuleitung: {7} m\n\nKabel insgesamt: mindestens {8} m (inklusive 30 cm Reserve für Stecker)\nKabelverlust bis zur Antenne: {9} dB – von {10} W kommen {11} W an.\nHat die Antenne SWR 2,00, zeigt das Messgerät am Funkgerät {12}.').format(n(r['upper'] * 100, 1), n(r['lower'] * 100, 1), n(ch['turns'], 1), n(self.t_former.value(), 0), n(ch['width'], 1), n(ch['cable'], 2), n(ch['srf'], 1), n(r['feed'], 1), n(r['total'], 1), n(r['db'], 2), n(self.t_watt.value(), 1), n(r['watt'], 1), n(r['swr_seen'], 2)))
        self.t_warn.setText("\n".join("⚠  " + t for t in r["warn"]))
        self.t_warn.setStyleSheet(f"color:{T.warn}; font-weight:600;")
        self.t_warn.setVisible(bool(r["warn"]))
        alt = t2lt.alternatives(f, od, bend)
        self.t_alt.setText("\n".join(_t('Rohr {0} mm: {1} Windungen, {2} m Kabel').format(d, n(t, 1), n(m, 2)) for d, t, m in alt)
                           or _t("Für diese Kombination gibt es kein übliches Rohr. Anderes Kabel wählen."))
        self.t_pic.update()


T2LT_BUILD = (
    _t("Kabel nehmen und am oberen Ende das Maß ① plus 5 cm abmessen. Das ist der obere Strahler."),
    _t("Auf diesem Stück den schwarzen Mantel längs vorsichtig aufschneiden und entfernen, dann das Schirmgeflecht "
    "abschneiden. Der Innenleiter mit seiner Isolierung bleibt und darf nicht verletzt werden. Kein Kontakt "
    "zwischen Innenleiter und Schirm: Die Stelle, an der das Geflecht endet, ist der Speisepunkt."),
    _t("(Ersatzweise kannst du das Geflecht auch ganz entfernen und oben einen Draht an den Innenleiter löten. "
    "Lötstelle mit Schrumpfschlauch abdichten.)"),
    _t("Vom Speisepunkt nach unten das Maß ② anzeichnen. Hier beginnt die Spule."),
    _t("Ab der Marke die Windungen ③ auf ein NICHT leitendes Rohr (PVC, HT- oder KG-Rohr) wickeln, eng "
    "nebeneinander, und mit Kabelbindern fixieren. Kein Metall im oder am Rohr."),
    _t("Am Ende den Stecker für das Funkgerät montieren. Speisepunkt und offene Enden wasserdicht machen."),
)
T2LT_TUNE = (
    _t("Senkrecht an einem Glasfiber- oder Holzmast aufhängen, so wie sie später hängt. Im Haus oder am Boden "
    "gemessene Werte stimmen nicht."),
    _t("Am unteren Ende der Zuleitung messen (Assistent „T2LT“)."),
    _t("Liegt die beste Stelle unter deiner Frequenz: oberen Strahler ein Stück umklappen. Liegt sie darüber: "
    "Umschlag wieder verlängern."),
    _t("Die Spule und das Kabel darunter anfassen und erneut messen. Bleibt das SWR fast gleich, sperrt die Spule. "
    "Ändert es sich stark: eine halbe Windung mehr oder weniger probieren."),
    _t("Wer die Spule vorher einzeln prüfen will: dieselbe Spule mit zwei kurzen Enden bauen und mit "
    "„Mantelwellensperre testen“ messen."),
)
T2LT_FACTS = (
    _t("Der Verkürzungsfaktor des Koaxkabels geht in ① und ② NICHT ein: Er beschreibt das Signal im Inneren. "
    "Strahlen tut die Außenseite. Das Kabel zählt für die Spule (Durchmesser) und für den Verlust.\n"
    "Die Länge der Zuleitung ist bei gut sperrender Spule egal. Länger bedeutet nur mehr Verlust. Lässt sich "
    "das SWR durch Ändern der Zuleitung beeinflussen, sperrt die Spule nicht richtig.\n"
    "Alle Maße sind Startwerte aus Erfahrungsbauten. Umgebung, Mast und Kabelsorte verschieben sie um einige "
    "Zentimeter: deshalb immer etwas länger schneiden und mit dem VNA abgleichen."))


DELTA_BASICS = _t(
    "Eine Delta-Loop ist ein Draht, der zu einem Dreieck gespannt und wieder mit sich selbst verbunden wird: "
    "eine geschlossene Schleife, deren ganzer Umfang etwa eine Wellenlänge lang ist. Eine Wellenlänge ist die Strecke, "
    "die eine Funkwelle während einer Schwingung zurücklegt (bei 7,1 MHz etwa 42 Meter). Gespeist wird an einer einzigen "
    "Stelle: Dort wird der Draht aufgetrennt und das Koaxkabel angeschlossen. Die Schleife braucht keine Radials und "
    "kein Gegengewicht. Ob sie waagerecht oder senkrecht polarisiert ist, hängt davon ab, WO du sie speist: "
    "Senkrecht polarisierte Antennen strahlen flacher zum Horizont, das hilft bei großen Entfernungen. Waagerecht "
    "polarisierte Antennen strahlen steiler nach oben, das hilft eher im Nahbereich. "
    "Am Speisepunkt liegen etwa 105 bis 135 Ω an, also mehr als die 50 Ω des Kabels. Ohne Anpassung zeigt der VNA "
    "deshalb SWR 2,1 bis 2,7, und das ist kein Fehler. Ein Viertelwellen-Stück 75-Ω-Kabel bringt es auf 50 Ω.")

DELTA_FEED = _t(
    "Speisung in der Mitte der Basis, in einer unteren Ecke oder in der Spitze: waagerecht polarisiert, der "
    "Unterschied liegt vor allem in der Anpassung. Speisung auf einer Seite, ein Viertel Wellenlänge von der "
    "Spitze: überwiegend senkrecht polarisiert. Anfänger wählen am besten die Basis in der Mitte (waagerecht) oder, "
    "wenn die Antenne flach zum Horizont strahlen soll, den senkrechten Speisepunkt. Am Speisepunkt gehört eine "
    "Mantelwellensperre (1:1) ins Kabel, sonst strahlt das Kabel mit.")

DELTA_BUILD = (
    _t("Frequenz und Form eintragen, die Maße ablesen und den Draht mit 5 Prozent Reserve zuschneiden."),
    _t("Drei Aufhängepunkte wählen (zum Beispiel zwei Bäume und ein Mast) und den Draht zum Dreieck spannen. "
    "Die Spitze nach oben ist am einfachsten, die Basis darf tiefer hängen."),
    _t("Am Speisepunkt den Draht auftrennen und beide Enden an einen Isolator oder eine Klemme mit Koaxanschluss führen."),
    _t("Das Viertelwellen-Stück 75-Ω-Kabel zwischen Speisepunkt und Hauptkabel legen (Steckverbinder oder Lötstelle, wasserdicht)."),
    _t("Mantelwellensperre (1:1) gleich dahinter ins Kabel."))

DELTA_TUNE = (
    _t("Mit dem Assistenten „Delta-Loop“ am Speisepunkt messen (dort kalibrieren, wo später das Kabel dranhängt)."),
    _t("Liegt die Resonanz zu tief, Draht kürzen, also das Dreieck ein Stück kleiner machen. Zu hoch: Draht anstückeln."),
    _t("Immer erst nur die Hälfte der errechneten Zentimeter ändern und neu messen. Die Änderung verteilst du "
    "gleichmäßig auf den Umfang, die Form des Dreiecks behältst du bei."))

DELTA_SOURCES = _t(
    "Umfang: 1005 geteilt durch MHz in Fuß (ARRL-Formel für Quad-Schleifen), das sind 306,3 geteilt durch MHz in Metern. "
    "Über Grund wird die Schleife etwas länger (Cebik W4RNL: 1 bis 5 Prozent), blanker Draht länger als isolierter. "
    "Formen und Widerstände: Cebik, „Antennas from the Ground Up“ (gleichseitig 105 bis 135 Ω, rechtwinklig 170 bis 220 Ω, "
    "in der Basismitte gespeist). Speisepunkte und Polarisation: Cebik und G3PTO (senkrechter Speisepunkt ein Viertel "
    "Wellenlänge von der Spitze, nicht kritisch auf etwa 5 Prozent). Anpassung: DK7ZB (110-Ω-Delta-Loop über 75-Ω-Viertelwellenstück). "
    "Das sind Näherungen für den Start. Die Feinarbeit macht dein VNA.")


class T2ltPicture(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(330)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        x = 80.0
        p.setPen(QtGui.QPen(QtGui.QColor(T.warn), 3))
        p.drawLine(QtCore.QPointF(x, 12), QtCore.QPointF(x, 112))
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 8))
        p.drawLine(QtCore.QPointF(x, 112), QtCore.QPointF(x, 212))
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(5):
            p.drawEllipse(QtCore.QRectF(x - 26, 214 + k * 11, 52, 14))
        p.drawLine(QtCore.QPointF(x, 276), QtCore.QPointF(x, 318))
        p.setPen(QtGui.QColor(T.text))
        for y, text in ((66, _t("① oberer Strahler")), (116, _t("Speisepunkt: Geflecht endet")),
                        (170, _t("② unterer Teil (Außenseite strahlt)")), (248, _t("③ Luftspule = Sperre")),
                        (308, _t("④ Zuleitung zum Funkgerät"))):
            p.drawText(QtCore.QPointF(x + 44, y), text)


class MoxonPicture(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(260)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        left, right, top, bottom = 40.0, min(self.width() - 60.0, 520.0), 30.0, 220.0
        b, d = top + 62, bottom - 80
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 4))
        mid = (left + right) / 2
        p.drawPolyline([QtCore.QPointF(left, b), QtCore.QPointF(left, top), QtCore.QPointF(mid - 12, top)])
        p.drawPolyline([QtCore.QPointF(mid + 12, top), QtCore.QPointF(right, top), QtCore.QPointF(right, b)])
        p.drawPolyline([QtCore.QPointF(left, d), QtCore.QPointF(left, bottom), QtCore.QPointF(right, bottom),
                        QtCore.QPointF(right, d)])
        p.setPen(QtGui.QColor(T.text))
        for x, y, text in ((mid - 55, top - 8, _t("A (Strahler, Speisung in der Mitte)")), (right + 10, top + 34, "B"),
                           (right + 10, (b + d) / 2 + 5, "C"), (right + 10, bottom - 36, "D"),
                           (left - 26, (top + bottom) / 2, "E"), (mid - 40, bottom + 22, _t("Reflektor"))):
            p.drawText(QtCore.QPointF(x, y), text)


class DeltaPicture(QtWidgets.QWidget):
    """Skizze des Dreiecks mit Speisepunkt (Punkt) und Beschriftung."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setMinimumHeight(190)

    def paintEvent(self, _):
        geom = self.page.d_geom
        if not geom:
            return
        base, left, right, height = geom
        feed = self.page.d_feed.currentData()
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        box_w, box_h = max(60.0, min(self.width() - 140.0, 520.0)), max(60.0, self.height() - 70.0)
        x0, y0 = 70.0, 24.0
        scale = min(box_w / base, box_h / height)
        bw, bh = base * scale, height * scale
        ax = x0 + (box_w - bw) / 2
        half = (left * left - height * height) ** 0.5     # waagerechter Abstand Ecke bis Spitze
        a = QtCore.QPointF(ax, y0 + bh)
        b = QtCore.QPointF(ax + bw, y0 + bh)
        c = QtCore.QPointF(ax + half * scale, y0)
        pts = [a, b, c]
        down = feed == "spitze"
        if down:
            pts = [QtCore.QPointF(q.x(), 2 * y0 + bh - q.y()) for q in pts]
        a, b, c = pts
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 4))
        p.drawPolygon(QtGui.QPolygonF(pts))
        if feed == "basis_mitte":
            mark = QtCore.QPointF((a.x() + b.x()) / 2, a.y())
        elif feed == "ecke":
            mark = a
        elif feed == "spitze":
            mark = c
        else:
            side = max(((b.x() - c.x()) ** 2 + (b.y() - c.y()) ** 2) ** 0.5, 1e-6) / scale
            t = min(0.95, deltaloop.speisepunkt_abstand(self.page.d_f.value()) / side)
            mark = QtCore.QPointF(c.x() + (b.x() - c.x()) * t, c.y() + (b.y() - c.y()) * t)
        p.setPen(QtGui.QPen(QtGui.QColor(T.warn), 2))
        p.setBrush(QtGui.QColor(T.warn))
        p.drawEllipse(mark, 7, 7)
        p.setPen(QtGui.QColor(T.text))
        links = mark.x() > ax + bw * 0.6        # rechts am Rand: Beschriftung nach links, sonst ragt sie ins Dreieck
        p.drawText(QtCore.QPointF(mark.x() - 86 if links else mark.x() + 12, mark.y() + (22 if feed == "spitze" else -12)), _t("Speisepunkt"))
        p.drawText(QtCore.QPointF((a.x() + b.x()) / 2 - 20, a.y() + (22 if not down else -10)), _t("Basis"))
