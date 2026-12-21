"""Experte: freie Messung, alle Groessen, Marker, Referenz, Analyse, Dateien."""

import time

import numpy as np
from PySide6 import QtCore, QtWidgets
from . import speichern

from . import analysis, core, quantities as qs
from .charts import Chart
from .core import fmt_freq, num
from .widgets import button, label, spin

ROLES = ["accent", "blue"]
MARKERS = 8
MARK = ["warn", "blue", "bad", "ref"] * 2


class Tile(QtWidgets.QFrame):
    """Ein Diagramm mit Auswahl der Messgroesse."""

    changed = QtCore.Signal()

    def __init__(self, page, key):
        super().__init__()
        self.page = page
        self.limits = {}
        self.setObjectName("card")
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(6, 6, 6, 6)
        row = QtWidgets.QHBoxLayout()
        self.combo = QtWidgets.QComboBox()
        self.combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(12)
        for k, v in qs.Q.items():
            self.combo.addItem(v[0], k)
        self.combo.setCurrentIndex(self.combo.findData(key))
        self.combo.currentIndexChanged.connect(lambda _=0: self.changed.emit())
        row.addWidget(self.combo, 1)
        row.addWidget(button("Achse", self.axis))
        row.addWidget(button("?", self.explain))
        box.addLayout(row)
        self.chart = Chart(180)
        self.chart.clicked.connect(page.set_marker)
        box.addWidget(self.chart, 1)

    def axis(self):
        """Feste Grenzen der senkrechten Achse; leer lassen heisst automatisch."""
        key = self.combo.currentData()
        now = self.limits.get(key)
        text, ok = QtWidgets.QInputDialog.getText(
            self, "Achse einstellen", "Unterer und oberer Wert, z. B.  -40 0\nLeer = automatisch",
            text=f"{now[0]:g} {now[1]:g}" if now else "")
        if not ok:
            return
        try:
            values = [float(v.replace(",", ".")) for v in text.split()]
        except ValueError:
            values = None
        if values == []:
            self.limits.pop(key, None)
        elif values and len(values) == 2 and values[0] < values[1]:
            self.limits[key] = tuple(values)
        else:
            QtWidgets.QMessageBox.information(self, "Achse", "Bitte zwei Zahlen: erst die kleinere, dann die größere.")
            return
        self.changed.emit()

    def explain(self):
        v = qs.Q[self.combo.currentData()]
        unit = f"\n\nEinheit: {v[1]}" if v[1] else ""
        QtWidgets.QMessageBox.information(self, v[0], v[5] + unit)

    def draw(self, data, ref, markers, ctx, logx):
        name, unit, kind, needs21, fn, _text = qs.Q[self.combo.currentData()]
        f, a, b = data
        with np.errstate(all="ignore"):
            res = fn(f, a, b, ctx)
            if res[0][1] is None:
                self.chart.empty = "Für diese Ansicht den Knopf „Raster für Zeitbereich“ drücken und neu messen."
                self.chart.clear()
                return
            if kind == "tdr":
                dist, y = res[0][1]
                n = max(10, int(np.searchsorted(dist, self.page.tdr_range.value())))
                self.chart.set(dist[:n], [(res[0][0], y[:n], "accent")], unit=unit, xfmt=lambda v: f"{num(v, 2)} m")
                return
            curves = [(n, v, ROLES[i % 2]) for i, (n, v) in enumerate(res)]
            if ref is not None:
                rf, ra, rb = ref
                for i, (n, v) in enumerate(fn(rf, ra, rb, ctx)):
                    if kind == "xy":
                        v = np.interp(f, rf, v, left=np.nan, right=np.nan)
                    curves.insert(i, (f"Referenz {n}", v, "ref" if i == 0 else "dim"))
        ylim = None
        if self.combo.currentData() == "swr":
            ylim = (1, float(min(20, max(3, np.ceil(np.percentile(res[0][1], 90))))))
        ylim = self.limits.get(self.combo.currentData(), ylim)
        unit_text = unit
        if needs21 and not self.page.app.cal.two_port:
            unit_text += "   ⚠ Durchgang nicht kalibriert"
        self.chart.set(f, curves, ylim, unit_text, kind=kind, markers=markers, logx=logx,
                       limit=2.0 if self.combo.currentData() == "swr" else None)


class ExpertPage(QtWidgets.QWidget):
    title = "Experte"

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.data = self.ref = None
        self.markers = [None] * MARKERS
        self.ctx = qs.Ctx()
        self.raster = False
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(label("Experte – alle Messgrößen", "title"))
        head.addStretch()
        head.addWidget(button("Was passiert hier?", lambda: app.explain("experte")))
        outer.addLayout(head)

        row = QtWidgets.QHBoxLayout()
        self.start = spin(0.05, 6300, 1.0, " MHz", 4, "Untere Frequenz der Messung")
        self.stop = spin(0.05, 6300, 60.0, " MHz", 4, "Obere Frequenz der Messung")
        self.points = spin(11, 20000, 401, "", 0, "Anzahl der Messpunkte. Mehr ist feiner, aber langsamer.")
        self.avg = spin(1, 25, 1, " ×", 0, "Wie oft gemessen und gemittelt wird")
        self.drop = spin(0, 12, 0, "", 0, "So viele Ausreißer je Punkt werden beim Mitteln verworfen")
        for text, w in (("Von", self.start), ("bis", self.stop), ("Punkte", self.points), ("Mittelung", self.avg),
                        ("verwerfen", self.drop)):
            row.addWidget(label(text))
            row.addWidget(w)
        self.log = QtWidgets.QCheckBox("logarithmisch")
        self.log.setToolTip("Tiefe Frequenzen dichter messen und die Achse logarithmisch zeichnen")
        row.addWidget(self.log)
        row.addStretch()
        outer.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        self.preset = QtWidgets.QComboBox()
        self.preset.addItem("Bereich wählen …")
        for b in core.BANDS:
            self.preset.addItem(b[0], (b[1], b[2]))
        for name, lo, hi in (("Kurzwelle", 1.5, 30), ("Alles bis 900 MHz", 0.5, 900), ("Alles bis 6,3 GHz", 0.5, 6300)):
            self.preset.addItem(name, (lo, hi))
        self.preset.currentIndexChanged.connect(self.use_preset)
        row.addWidget(self.preset)
        row.addWidget(button("Als eigenes Band merken", self.keep_band))
        row.addWidget(button("Raster für Zeitbereich", self.tdr_raster))
        self.att = spin(0, 80, 0, " dB", 1, "Wert eines Dämpfungsgliedes vor PORT 2, wird herausgerechnet")
        self.delay = spin(-100000, 100000, 0, " ps", 0, "Zusätzliche Laufzeit an PORT 1 herausrechnen (z. B. Adapter)")
        self.layout_box = QtWidgets.QComboBox()
        self.layout_box.addItems(["1 Diagramm", "2 Diagramme", "4 Diagramme"])
        self.layout_box.setCurrentIndex(1)
        self.layout_box.currentIndexChanged.connect(self.arrange)
        for text, w in (("Ansicht", self.layout_box),):
            row.addWidget(label(text))
            row.addWidget(w)
        row.addStretch()
        outer.addLayout(row)

        split = QtWidgets.QSplitter()
        left = QtWidgets.QWidget()
        self.grid = QtWidgets.QGridLayout(left)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.tiles = [Tile(self, k) for k in ("swr", "smith", "s21", "z")]
        for t in self.tiles:
            t.changed.connect(self.redraw)
        split.addWidget(left)
        self.side = QtWidgets.QTabWidget()
        self.side.addTab(self._marker_tab(), "Marker")
        self.side.addTab(self._analysis_tab(), "Analyse")
        self.side.addTab(self._more_tab(), "Referenz und Zubehör")
        split.addWidget(self.side)
        split.setStretchFactor(0, 3)
        split.setSizes([900, 340])
        outer.addWidget(split, 1)

        self.note = label(wrap=True)
        outer.addWidget(self.note)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        outer.addWidget(self.bar)
        row = QtWidgets.QHBoxLayout()
        self.go = button("Messen", self.toggle_once, "go")
        self.live = button("Dauermessen", self.toggle_live, checkable=True)
        row.addWidget(self.go)
        row.addWidget(self.live)
        row.addStretch()
        row.addWidget(button("Datei öffnen", self.open_file))
        save = button("Speichern …")
        menu = QtWidgets.QMenu(save)
        for text, slot in (("Messdaten (S1P/S2P)", self.save_touchstone), ("Als Tabelle (CSV)", self.save_csv),
                           ("Als Bild", self.save_image)):
            menu.addAction(text, slot)
        save.setMenu(menu)
        row.addWidget(save)
        outer.addLayout(row)
        self.arrange()

    # --- Seitenleiste ---------------------------------------------------
    def _marker_tab(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        box.addWidget(label("Marker wählen, dann ins Diagramm klicken.", "dim", wrap=True))
        row = QtWidgets.QHBoxLayout()
        self.group = QtWidgets.QButtonGroup(self)
        for i in range(MARKERS):
            b = button(str(i + 1), checkable=True)
            self.group.addButton(b, i)
            row.addWidget(b)
        self.group.button(0).setChecked(True)
        box.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button("alle löschen", self.clear_markers))
        row.addStretch()
        box.addLayout(row)
        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setHorizontalHeaderLabels(["Größe", "Wert"])
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        box.addWidget(self.table, 1)
        self.delta = label(wrap=True)
        box.addWidget(self.delta)
        return w

    def _analysis_tab(self):
        w = QtWidgets.QWidget()
        box = QtWidgets.QVBoxLayout(w)
        self.what = QtWidgets.QComboBox()
        self.what.addItems(list(analysis.ALL))
        self.what.setCurrentText("Resonanzen finden")
        self.what.currentIndexChanged.connect(lambda _=0: self.analyse())
        box.addWidget(self.what)
        self.what_text = label(wrap=True)
        self.what_text.setObjectName("dim")
        box.addWidget(self.what_text)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(label("SWR-Grenze"))
        self.limit = spin(1.1, 20, 2.0, "", 2, "Grenze für „Bereiche mit gutem SWR“")
        self.limit.valueChanged.connect(lambda _=0: self.analyse())
        row.addWidget(self.limit)
        row.addStretch()
        box.addLayout(row)
        self.out = QtWidgets.QPlainTextEdit()
        self.out.setReadOnly(True)
        box.addWidget(self.out, 1)
        self.analyse()
        return w

    def _more_tab(self):
        w = QtWidgets.QScrollArea()
        w.setWidgetResizable(True)
        inner = QtWidgets.QWidget()
        w.setWidget(inner)
        box = QtWidgets.QVBoxLayout(inner)
        box.addWidget(label("Referenz (Vergleichskurve)", "section"))
        for text, slot in (("Aktuelle Messung festhalten", self.keep_ref), ("Referenz aus Datei laden", self.load_ref),
                           ("Referenz entfernen", self.drop_ref)):
            box.addWidget(button(text, slot))
        box.addWidget(label("Korrekturen", "section"))
        form = QtWidgets.QFormLayout()
        form.addRow("Dämpfungsglied vor PORT 2", self.att)
        form.addRow("Verlängerung PORT 1", self.delay)
        box.addLayout(form)
        box.addWidget(label("Zeitbereich (Kabel-Echo)", "section"))
        form = QtWidgets.QFormLayout()
        self.vf = spin(0.3, 1.0, 0.66, "", 2, "Verkürzungsfaktor des Kabels")
        self.window = QtWidgets.QComboBox()
        for name, beta in (("scharf", 0.0), ("normal", 6.0), ("glatt", 13.0)):
            self.window.addItem(name, beta)
        self.window.setCurrentIndex(1)
        self.tdr_range = spin(1, 2000, 50, " m", 0, "So weit wird die Entfernungsachse gezeichnet")
        form.addRow("Verkürzungsfaktor", self.vf)
        form.addRow("Glättung", self.window)
        form.addRow("Anzeigen bis", self.tdr_range)
        box.addLayout(form)
        box.addWidget(label("Ringkern (für Permeabilität)", "section"))
        form = QtWidgets.QFormLayout()
        self.le = spin(1, 1000, 50, " mm", 1, "Mittlere Weglänge im Kern (Datenblatt)")
        self.ae = spin(0.1, 5000, 40, " mm²", 1, "Querschnittsfläche des Kerns (Datenblatt)")
        self.turns = spin(1, 200, 1, "", 0, "Windungszahl")
        form.addRow("Weglänge", self.le)
        form.addRow("Querschnitt", self.ae)
        form.addRow("Windungen", self.turns)
        box.addLayout(form)
        for s in (self.vf, self.tdr_range, self.le, self.ae, self.turns, self.att, self.delay):
            s.valueChanged.connect(lambda _=0: self.redraw())
        self.window.currentIndexChanged.connect(lambda _=0: self.redraw())
        box.addStretch()
        return w

    # --- Ablauf ---------------------------------------------------------
    def arrange(self, _=None):
        n = (1, 2, 4)[self.layout_box.currentIndex()]
        for t in self.tiles:
            self.grid.removeWidget(t)
            t.hide()
        for i, t in enumerate(self.tiles[:n]):
            self.grid.addWidget(t, i // 2 if n == 4 else 0, i % 2 if n > 1 else 0)
            t.show()
        self.redraw()

    def use_preset(self, _=None):
        rng = self.preset.currentData()
        if rng:
            self.start.setValue(rng[0])
            self.stop.setValue(rng[1])
            self.raster = False

    def keep_band(self):
        a, b = self.start.value(), self.stop.value()
        name, ok = QtWidgets.QInputDialog.getText(self, "Eigenes Band", f"Name für {a:g} bis {b:g} MHz:")
        name = name.strip()
        if ok and name and b > a:
            core.add_band(name, a, b)
            self.preset.addItem(name, (a, b))
            self.note.setText(f"„{name}“ gemerkt. Auf der Seite „Antenne prüfen“ steht es nach dem nächsten Start. Dort kannst du Bereiche auch direkt speichern.")

    def tdr_raster(self):
        self.start.setValue(0.5)
        self.stop.setValue(900)
        self.points.setValue(1800)
        self.log.setChecked(False)
        self.note.setText("Raster für den Zeitbereich eingestellt: 0,5 bis 900 MHz, 1800 Punkte. Jetzt messen.")

    def toggle_once(self):
        if self.app.busy():
            self.app.cancel()
        else:
            self.measure()

    def toggle_live(self):
        if self.live.isChecked():
            if not self.app.busy():
                self.measure()
        else:
            self.app.cancel()

    def measure(self):
        a, b = self.start.value() * 1e6, self.stop.value() * 1e6
        points, avg, drop = int(self.points.value()), int(self.avg.value()), int(self.drop.value())
        log = self.log.isChecked()
        if b <= a or drop >= avg:
            self.note.setText("Bitte prüfen: „bis“ muss über „von“ liegen, und verworfen werden darf weniger als "
                              "gemittelt wird.")
            self.live.setChecked(False)
            return
        cal = self.app.cal
        calibrated = self.app.kal_deckt(a, b)
        self.note.setText("" if calibrated else "⚠ Dieser Bereich ist nicht kalibriert. Die Werte sind nur "
                          "Anhaltspunkte.")
        self.go.setText("Abbrechen")
        self.app.device.doubt = 0

        def work(job):
            def partial(f, s11, s21):
                if calibrated:
                    s11, s21 = cal.apply(f[:len(s11)], s11, s21)
                job.part.emit((f, s11, s21))

            got = core.sweep_advanced(self.app.device, a, b, points, avg, drop, log, job.progress, job.cancelled,
                                      partial)
            if got is None:
                return None
            f, s11, s21 = got
            if calibrated:
                s11, s21 = cal.apply(f, s11, s21)
            return f, s11, s21

        self.app.run(work, self.finished, self.bar, self.failed, self.preview)

    def preview(self, f, a, b):
        if self.data is None or not np.array_equal(self.data[0], f):
            return
        full_a, full_b = self.data[1].copy(), self.data[2].copy()
        full_a[:len(a)], full_b[:len(b)] = a, b
        keep, self.data = self.data, (f, full_a, full_b)
        self.redraw()
        self.data = keep

    def finished(self, data):
        self.go.setText("Messen")
        if data is not None:
            self.data = data
            self.redraw()
            if self.app.device.doubt:
                self.note.setText(core.doubt_text(self.app.device.doubt, self.app.device.doubt_freqs))
            if self.live.isChecked() and self.isVisible():
                QtCore.QTimer.singleShot(10, lambda: self.live.isChecked() and not self.app.busy() and self.measure())
                return
        self.live.setChecked(False)

    def failed(self):
        self.go.setText("Messen")
        self.live.setChecked(False)

    def shown_data(self):
        """Messdaten mit Daempfungsglied und Verlaengerung."""
        f, a, b = self.data
        if self.delay.value():
            a = a * np.exp(4j * np.pi * f * self.delay.value() * 1e-12)
        if self.att.value():
            b = b * 10 ** (self.att.value() / 20)
        return f, a, b

    def marker_list(self):
        return [(i + 1, fr, MARK[i]) for i, fr in enumerate(self.markers) if fr is not None]

    def redraw(self):
        if self.data is None or not hasattr(self, "table"):
            return
        self.ctx.vf, self.ctx.window = self.vf.value(), self.window.currentData()
        self.ctx.core_le, self.ctx.core_ae, self.ctx.turns = self.le.value(), self.ae.value(), int(self.turns.value())
        data = self.shown_data()
        n = (1, 2, 4)[self.layout_box.currentIndex()]
        for t in self.tiles[:n]:
            t.draw(data, self.ref, self.marker_list(), self.ctx, self.log.isChecked())
        self.fill_table()
        self.analyse()

    def set_marker(self, freq):
        if self.data is None or not (self.data[0][0] <= freq <= self.data[0][-1]):
            return  # Klick in ein Zeitbereichs-Diagramm
        self.markers[self.group.checkedId()] = freq
        self.redraw()

    def clear_markers(self):
        self.markers = [None] * MARKERS
        self.table.setRowCount(0)
        self.delta.setText("")
        self.redraw()

    def fill_table(self):
        data = self.shown_data()
        fr = self.markers[self.group.checkedId()]
        if fr is None:
            fr = data[0][int(np.argmin(core.swr(data[1])))]
        rows = qs.markers_table(*data, fr)
        self.table.setRowCount(len(rows))
        for i, (name, value) in enumerate(rows):
            self.table.setItem(i, 0, QtWidgets.QTableWidgetItem(name))
            self.table.setItem(i, 1, QtWidgets.QTableWidgetItem(value))
        m1, m2 = self.markers[0], self.markers[1]
        if m1 is not None and m2 is not None:
            f, a, b = data
            i, j = (int(np.argmin(np.abs(f - m))) for m in (m1, m2))
            db = 20 * np.log10(max(abs(b[j]), 1e-6) / max(abs(b[i]), 1e-6))
            self.delta.setText(f"Marker 2 minus Marker 1: {fmt_freq(f[j] - f[i])}, SWR "
                               f"{core.swr_text(float(core.swr(a[i])))} → {core.swr_text(float(core.swr(a[j])))}, "
                               f"Durchgang {num(float(db), 2)} dB")

    def analyse(self):
        fn, text = analysis.ALL[self.what.currentText()]
        self.what_text.setText(text)
        if self.data is None:
            self.out.setPlainText("Erst messen oder eine Datei öffnen.")
            return
        with np.errstate(all="ignore"):
            lines, _marks = fn(*self.shown_data(), self.limit.value())
        self.out.setPlainText("\n\n".join(lines))

    # --- Referenz und Dateien -------------------------------------------
    def keep_ref(self):
        if self.data is not None:
            self.ref = self.shown_data()
            self.redraw()

    def drop_ref(self):
        self.ref = None
        self.redraw()

    def _ask_open(self):
        path, _ = speichern.oeffnen_dialog(self, "Messdatei öffnen", "",
                                                        "Touchstone (*.s1p *.s2p);;Alle Dateien (*)")
        if not path:
            return None
        try:
            return core.load_touchstone(path)
        except (OSError, ValueError, IndexError) as exc:
            QtWidgets.QMessageBox.warning(self, "Datei", f"Die Datei ließ sich nicht lesen.\n{exc}")
            return None

    def load_ref(self):
        got = self._ask_open()
        if got:
            self.ref = got
            self.redraw()

    def open_file(self):
        got = self._ask_open()
        if got:
            self.data = got
            self.note.setText("Angezeigt werden Daten aus einer Datei.")
            self.redraw()

    def _ask_save(self, ext, kind):
        if self.data is None:
            self.note.setText("Erst messen, dann speichern.")
            return ""
        name = f"Messung_{time.strftime('%Y-%m-%d_%H-%M-%S')}.{ext}"
        path, _ = speichern.speichern_dialog(self, "Speichern", name, f"{kind} (*.{ext})")
        return path

    def save_touchstone(self):
        ext = "s2p" if self.app.cal.two_port else "s1p"
        path = self._ask_save(ext, "Touchstone")
        if path:
            f, a, b = self.shown_data()
            core.touchstone(path, f, a, b if path.lower().endswith("s2p") else None)

    def save_csv(self):
        path = self._ask_save("csv", "Tabelle")
        if not path:
            return
        f, a, b = self.shown_data()
        z, s = core.impedance(a), core.swr(a)
        with open(path, "w", encoding="utf-8-sig") as out:
            out.write("Frequenz Hz;SWR;R Ohm;X Ohm;S11 dB;S21 dB\n")
            for i in range(len(f)):
                vals = (s[i], z[i].real, z[i].imag, 20 * np.log10(max(abs(a[i]), 1e-6)),
                        20 * np.log10(max(abs(b[i]), 1e-6)))
                out.write(f"{int(f[i])};" + ";".join(num(float(v), 4) for v in vals) + "\n")

    def save_image(self):
        if self.data is None:
            self.note.setText("Erst messen, dann speichern.")
            return
        name = f"Messung_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
        path, _ = speichern.speichern_dialog(self, "Bild speichern", name,
                                                        "PNG-Bild (*.png);;JPG-Bild (*.jpg *.jpeg)")
        if path:
            self.grab().save(path)
