"""SimpleVNA PC - Antenne, Kabel, Filter messen, ohne VNA-Vorwissen."""

import ctypes
import json
import sys
import threading
import time

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from . import speichern
from PySide6.QtCore import Qt

from . import advice, chrome, core, flasher, logo, meta, texts, update
from .baupage import BauPage
from .bauteilpage import BauteilPage
from .expert import ExpertPage
from .guidepage import GuidePage
from .messplatzpage import Anschluss, EINFUEHRUNG, SCHRITTE
from .geraeteeinstellungen import GeraeteEinstellungenPage
from .pages import AboutPage, DevicePage, HelpPage, LookPage
from . import feedback, tone
from .updatepage import UpdatePage
from . import antennendialog, kalibriersets
from .antennendialog import AntennenDialog
from .wartespiel import Wartebereich
from .widgets import Zahlenfeld, button, klick_label, label, text_window
from .charts import Chart
from .theme import T
from .core import fmt_freq, num

class Wiring(QtWidgets.QWidget):
    geraet = "LiteVNA"   # wird beim Verbinden auf den Namen des Geraets gesetzt

    """Bild: was wird wo angeschlossen."""

    def __init__(self, port1, port2=""):
        super().__init__()
        self.port1, self.port2 = port1, port2
        self.setFixedHeight(96 if port2 else 64)

    def set(self, port1, port2=""):
        self.port1, self.port2 = port1, port2
        self.setFixedHeight(96 if port2 else 64)
        self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        h = self.height() - 4

        def box(rect, text, color):
            p.setPen(QtGui.QPen(QtGui.QColor(color), 2))
            p.setBrush(QtGui.QColor(T.panel))
            p.drawRoundedRect(rect, 8, 8)
            p.setPen(QtGui.QColor(T.text))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

        box(QtCore.QRectF(2, 2, 110, h), Wiring.geraet, T.accent)
        for n, (name, what) in enumerate((("PORT 1", self.port1), ("PORT 2", self.port2))):
            if not what:
                continue
            y = 26 if n == 0 else 70
            p.setPen(QtGui.QPen(QtGui.QColor(T.accent if n == 0 else T.blue), 3))
            p.drawLine(112, y, 300, y)
            p.setPen(QtGui.QColor(T.dim))
            p.drawText(122, y - 6, name)
            w = p.fontMetrics().horizontalAdvance(what) + 30
            box(QtCore.QRectF(300, y - 17, w, 34), what, T.accent if n == 0 else T.blue)


class Result(QtWidgets.QScrollArea):
    """Urteil in gross, darunter Erklaerung, Schritte und Werte."""

    def __init__(self, intro):
        super().__init__()
        self.setObjectName("card")
        self.setFixedWidth(430)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.intro = intro
        inner = QtWidgets.QWidget()
        self.setWidget(inner)
        box = QtWidgets.QVBoxLayout(inner)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(10)
        self.verdict = label(wrap=True)
        self.grid = QtWidgets.QVBoxLayout()
        self.grid.setSpacing(2)
        self.hint = label(wrap=True)
        self.steps = QtWidgets.QVBoxLayout()
        self.steps.setSpacing(8)
        box.addWidget(self.verdict)
        box.addWidget(self.hint)
        box.addLayout(self.steps)
        box.addLayout(self.grid)
        box.addStretch()
        self.reset()

    @staticmethod
    def empty_layout(layout):
        while layout.count():
            w = layout.takeAt(0).widget()
            w.hide()
            w.deleteLater()

    def show_result(self, verdict, level, rows, hint, steps=()):
        self.last = (verdict, level, list(rows), hint, list(steps))
        self.verdict.setText(verdict)
        self.level = level
        self.verdict.setStyleSheet(f"font-size:{T.size + 7}pt; font-weight:700; color:{T.level(level)};")
        self.empty_layout(self.grid)
        self.empty_layout(self.steps)
        if steps:
            title = label("Das kannst du tun", "section")
            self.steps.addWidget(title)
            for n, text in enumerate(steps, 1):
                self.steps.addWidget(label(f"{n}.  {text}", wrap=True))
        for name, value in rows:
            head = label(name, "dim")
            val = label(value, "lead", wrap=True)
            self.grid.addWidget(head)
            self.grid.addWidget(val)
        self.hint.setText(hint)

    def show_overview(self, verdict, level, rows, hint, pick=None, back=None):
        """Bandübersicht wie am Gerät (Multiband-Scan): je Band Name, Balken, SWR und Frequenz des besten Punkts.
        rows: (Name, bestes SWR oder None, Frequenz in Hz, Text für nicht gemessen)"""
        self.show_result(verdict, level, [], "")
        self.zurueck = None
        if back is not None:   # erscheint, sobald das Diagramm vergrößert ist
            self.zurueck = button("← Zurück zur Gesamtansicht", back)
            self.zurueck.setVisible(False)
            self.grid.addWidget(self.zurueck)
            self.grid.addSpacing(6)
        zeilen = []

        def link(k, text, farbe):   # ganze Zeile anklickbar, ohne Unterstreichung
            return f"<a href='{k}' style='text-decoration:none;color:{farbe}'>{text}</a>"

        for k, (name, swr, hz, zusatz) in enumerate(rows):
            if swr is None:
                zeilen.append(f"<tr><td style='padding:3px 12px 3px 0'>{link(k, '<b>' + name + '</b>', T.text)}</td>"
                              f"<td colspan='3' style='color:{T.dim}'>{zusatz}</td></tr>")
                continue
            stufe = 0 if swr <= 2 else 1 if swr <= 3 else 2
            voll = max(1, min(5, round(5 - (min(swr, 3.0) - 1) * 2)))
            quadrate = "■" * voll + "<span style='color:%s'>%s</span>" % (T.line, "■" * (5 - voll))
            zeilen.append(f"<tr><td style='padding:3px 12px 3px 0'>{link(k, '<b>' + name + '</b>', T.text)}</td>"
                          f"<td style='letter-spacing:2px'>{link(k, quadrate, T.level(stufe))}</td>"
                          f"<td style='padding-left:12px'>{link(k, '<b>' + core.swr_text(swr) + '</b>', T.text)}</td>"
                          f"<td style='padding-left:12px'>{link(k, fmt_freq(hz) + zusatz, T.dim)}</td></tr>")
        tab = label("<table cellspacing='0'>" + "".join(zeilen) + "</table>", wrap=True)
        tab.setTextFormat(Qt.TextFormat.RichText)
        tab.setOpenExternalLinks(False)
        if pick is not None:
            tab.linkActivated.connect(lambda h: pick(int(h)))
            tab.setToolTip("Klicken zeigt nur dieses Band im Diagramm")
        self.grid.addWidget(tab)
        self.grid.addSpacing(10)
        self.grid.addWidget(label(hint, wrap=True))

    def reset(self):
        self.show_result("So gehts", 0, [], self.intro)


class Page(QtWidgets.QWidget):
    """Gemeinsamer Aufbau: Titel, Anleitung, Auswahl, Diagramm, Ergebnis, Knoepfe."""

    title = ""
    steps = ""
    intro = ""
    ports = ("",)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.data = None
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setSpacing(12)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(label(self.title, "title"))
        head.addStretch()
        head.addWidget(button("Was passiert hier?", lambda: app.explain(self.key)))
        outer.addLayout(head)
        outer.addWidget(label(self.steps, "dim", wrap=True))
        self.wiring = Wiring(*self.ports)
        outer.addWidget(self.wiring)
        self.options = QtWidgets.QVBoxLayout()
        outer.addLayout(self.options)
        self.note = label(wrap=True)
        outer.addWidget(self.note)
        mid = QtWidgets.QHBoxLayout()
        self.chart = Chart()
        self.result = Result(self.intro)
        card = QtWidgets.QFrame()
        card.setObjectName("card")
        cl = QtWidgets.QVBoxLayout(card)
        self.views = QtWidgets.QHBoxLayout()
        cl.addLayout(self.views)
        cl.addWidget(self.chart, 1)
        mid.addWidget(card, 1)
        mid.addWidget(self.result)
        outer.addLayout(mid, 1)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        outer.addWidget(self.bar)
        row = QtWidgets.QHBoxLayout()
        self.go = button("Messen", self.toggle_once, "go")
        self.live = button("Dauermessen", self.toggle_live, checkable=True)
        self.btn_image = button("Bild speichern", self.save_image)
        self.btn_file = button("Messdaten speichern", self.save_data)
        self.btn_report = button("Protokoll speichern", self.save_report)
        row.addWidget(self.go)
        row.addWidget(self.live)
        row.addStretch()
        row.addWidget(self.btn_image)
        row.addWidget(self.btn_file)
        row.addWidget(self.btn_report)
        outer.addLayout(row)
        self.btn_image.setEnabled(False)
        self.btn_file.setEnabled(False)
        self.btn_report.setEnabled(False)

    def chips(self, names, slot, layout=None, current=0):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        group = QtWidgets.QButtonGroup(self)
        for i, name in enumerate(names):
            b = button(name, lambda i=i: slot(i), checkable=True)
            b.setChecked(i == current)
            group.addButton(b)
            row.addWidget(b)
        row.addStretch()
        (layout if layout is not None else self.options).addLayout(row)
        return group

    def range_row(self, lo, hi):
        w = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        boxes = []
        for text, value in (("Von", lo), ("bis", hi)):
            sp = Zahlenfeld()
            sp.setRange(0.5, 6300)
            sp.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
            sp.setDecimals(3)
            sp.setSuffix(" MHz")
            sp.setValue(value)
            row.addWidget(label(text))
            row.addWidget(sp)
            boxes.append(sp)
        row.addStretch()
        self.options.addWidget(w)
        return w, boxes

    # --- Ablauf ---------------------------------------------------------
    def plan(self):
        """(Start Hz, Stopp Hz, Punkte)"""
        raise NotImplementedError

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
        start, stop, points = self.plan()
        if stop <= start:
            self.note.setText("Die obere Frequenz muss über der unteren liegen.")
            self.live.setChecked(False)
            return
        if not self.app.kal_deckt(start, stop):
            self.note.setText("⚠ Für diesen Bereich ist nicht kalibriert – die Werte sind nur grobe Anhaltspunkte. "
                              "Links auf „Kalibrieren“ gehen.")
        else:
            self.note.setText("")
        self.note.setStyleSheet(f"color:{T.warn};")
        self.go.setText("Abbrechen")
        self.app.device.doubt = 0
        cal = self.app.cal

        def work(job):
            def partial(f, a, b):
                k = len(a)
                if cal.covers(start, stop):
                    a, b = cal.apply(f[:k], a, b)
                job.part.emit((f, a, b))

            got = core.sweep(self.app.device, start, stop, points, job.progress, job.cancelled, partial)
            if got is None:
                return None
            f, s11, s21 = got
            if cal.covers(start, stop):
                s11, s21 = cal.apply(f, s11, s21)
            return f, s11, s21

        self.app.run(work, self.finished, self.bar, self.failed, self.preview)

    def preview(self, f, a, b):
        """Kurve waehrend der Messung mitzeichnen; noch offene Punkte kommen von der letzten Messung."""
        full_a, full_b = np.full(len(f), np.nan + 0j), np.full(len(f), np.nan + 0j)
        if self.data is not None and np.array_equal(self.data[0], f):
            full_a, full_b = self.data[1].copy(), self.data[2].copy()
        full_a[:len(a)], full_b[:len(b)] = a, b
        self.live_chart(f, full_a, full_b)
        self.chart.cursor = float(f[len(a) - 1]) if len(a) < len(f) else None
        self.chart.update()

    def live_chart(self, f, s11, s21):
        """Nur das Diagramm; Seiten ohne laufende Kurve lassen das leer."""

    def finished(self, data):
        self.go.setText("Messen")
        self.chart.cursor = None
        if data is None and self.data is not None:
            self.redraw()
        if data is not None:
            self.data = data
            self.redraw()
            if self.app.device.doubt:
                self.note.setText(core.doubt_text(self.app.device.doubt, self.app.device.doubt_freqs))
            self.btn_image.setEnabled(True)
            self.btn_file.setEnabled(True)
            self.btn_report.setEnabled(True)
            if self.live.isChecked() and self.isVisible():
                QtCore.QTimer.singleShot(10, lambda: self.live.isChecked() and not self.app.busy() and self.measure())
                return
        self.live.setChecked(False)

    def failed(self):
        self.go.setText("Messen")
        self.live.setChecked(False)

    def redraw(self):
        raise NotImplementedError

    def reset(self):
        self.data = None
        self.chart.clear()
        self.result.reset()
        self.note.setText("")
        self.btn_image.setEnabled(False)
        self.btn_file.setEnabled(False)
        self.btn_report.setEnabled(False)

    # --- Speichern ------------------------------------------------------
    def save_image(self):
        name = f"Messung_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
        path, _ = speichern.speichern_dialog(self, "Bild speichern", name, "PNG-Bild (*.png);;JPG-Bild (*.jpg *.jpeg)")
        if path:
            self.grab().save(path)

    def save_report(self):
        from . import protokoll
        last = getattr(self.result, "last", None)
        if not self.data or not last:
            return
        verdict, _level, rows, hint, steps = last
        name = f"Protokoll_{time.strftime('%Y-%m-%d_%H-%M-%S')}.html"
        path, _ = speichern.speichern_dialog(self, "Protokoll speichern", name, "Webseite (*.html)")
        if not path:
            return
        buf = QtCore.QBuffer()
        buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        self.chart.grab().save(buf, "PNG")
        try:
            geraet = self.app.device.firmware_text() if self.app.connected else ""
            e = self.app.device.erkennung if self.app.connected else None
            if geraet and e is not None and len(e.kandidaten) == 1 and e.kandidaten[0].name not in geraet:
                geraet = f"{e.kandidaten[0].name}, Firmware {geraet}"
        except Exception:
            geraet = ""
        cal = self.app.cal_state.text().lstrip("●? ").strip()
        text = protokoll.erzeuge(self.title, meta.VERSION, geraet, cal, verdict, rows, hint, steps, bytes(buf.data()))
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            QtWidgets.QMessageBox.warning(self, "Protokoll", f"Das hat nicht geklappt: {exc}")

    def save_data(self):
        two = isinstance(self, FilterPage)
        ext = "s2p" if two else "s1p"
        name = f"Messung_{time.strftime('%Y-%m-%d_%H-%M-%S')}.{ext}"
        path, _ = speichern.speichern_dialog(self, "Messdaten speichern", name, f"Touchstone (*.{ext})")
        if path:
            f, s11, s21 = self.data
            core.touchstone(path, f, s11, s21 if two else None)


class AntennaPage(Page):
    key = "antenne"
    title = "Antenne prüfen"
    steps = (
             "1.  Ist die Antenne noch am Funkgerät? Dann das Antennenkabel vom Funkgerät abziehen und das Funkgerät "
             "AUSSCHALTEN (am besten Akku oder Netzteil ab), sodass es nicht senden kann. Sendeleistung zerstört das Messgerät sofort.\n"
             "2.  Das Antennenkabel an PORT 1 des Messgeräts schrauben (das ist der Anschluss, der auch beim Kalibrieren benutzt wurde).\n"
             "3.  Dein Band anklicken, deine Antennenart wählen und unten auf „Messen“ drücken.\n"
             )
    ports = ("Antennenkabel → Antenne",)
    intro = ("Wähle dein Band und drücke „Messen“. Danach steht hier in ganzen Sätzen, ob du senden kannst, "
             "auf welcher Frequenz die Antenne am besten arbeitet und ob du sie länger oder kürzer machen "
             "musst.\n\nDas Stehwellenverhältnis (SWR) sagt, wie gut die Antenne passt: 1 ist ideal, bis 2 "
             "ist gut, ab 3 solltest du nicht mit voller Leistung senden.\n\nDie LoRa-Bänder gelten auch für Meshtastic und "
             "MeshCore. Über 900 MHz (WLAN, 23 cm) muss das Messgerät bis 6,3 GHz kalibriert sein.")

    def __init__(self, app):
        super().__init__(app)
        self.band = 0
        self.view = 0
        self.memory = None
        self.chipbox = None
        self.build_bands()
        self.free, self.boxes = self.range_row(1.0, 60.0)
        self.free.hide()
        self.save_own_btn = button("Als eigenes Band speichern", self.save_own)
        self.save_own_btn.setToolTip("Gibt dem Bereich einen Namen. Er steht danach als Knopf oben in der Bandliste.")
        self.free.layout().addWidget(self.save_own_btn)
        self.del_own = button("Dieses eigene Band löschen", self.delete_own)
        self.options.addWidget(self.del_own)
        self.del_own.hide()
        row = QtWidgets.QHBoxLayout()
        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(list(advice.ANTENNAS))
        self.kind_new = button("Eigene Antennenart …", self.new_kind)
        self.kind_new.setToolTip("Eine Antennenart anlegen, die in der Liste fehlt. Sie bleibt gespeichert.")
        self.kind_edit = button("Bearbeiten", lambda: self.new_kind(True))
        self.kind_edit.hide()
        self.kind_info = label("")
        self.kind_info.setWordWrap(True)
        self.kind_info.hide()
        self.kind_del = button("Löschen", self.delete_kind)
        self.kind_del.setToolTip("Diese selbst angelegte Antennenart wieder entfernen.")
        self.kind_del.hide()
        self.goal = Zahlenfeld()
        self.goal.setRange(0, 6300)
        self.goal.setDecimals(3)
        self.goal.setSuffix(" MHz")
        self.goal.setSpecialValueText("Bandmitte")
        self.length = Zahlenfeld()
        self.goal.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.length.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.length.setRange(0, 200)
        self.length.setDecimals(2)
        self.length.setSuffix(" m")
        self.length.setSpecialValueText("unbekannt")
        for text, widget in (("Antennenart", self.kind), ("Wunschfrequenz", self.goal),
                             ("Heutige Länge (gesamt)", self.length)):
            if widget is self.length:
                row.addStretch()
                self.options.addLayout(row)
                row = QtWidgets.QHBoxLayout()
            row.addWidget(label(text))
            row.addWidget(widget)
            if widget is self.kind:
                row.addWidget(self.kind_new)
                row.addWidget(self.kind_edit)
                row.addWidget(self.kind_del)
            row.addSpacing(16)
        row.addStretch()
        self.options.addLayout(row)
        self.options.addWidget(self.kind_info)
        self.kind.currentIndexChanged.connect(lambda _=0: self.kind_info_zeigen())
        for changed in (self.kind.currentIndexChanged, self.goal.valueChanged, self.length.valueChanged):
            changed.connect(lambda _=0: self.data and not self.tone_on and self.redraw())
        self.keep = button("Kurve merken", self.remember, checkable=True)
        self.views.addWidget(self.keep)
        self.chips(["SWR", "Rückflussdämpfung", "Impedanz"], self.set_view, self.views)
        self.tone_on = False
        self.tone = button("♪ Abstimmen mit Piepton", self.toggle_tone, checkable=True)
        self.tone.setToolTip("Der PC piept: je höher der Ton, desto besser das SWR auf deiner Wunschfrequenz.")
        self.tone.setVisible(tone.available())
        row.insertWidget(row.count() - 1, self.tone)  # oben, damit man ihn ohne Scrollen sieht
        self.all = button("Alle Bänder prüfen", self.all_bands, checkable=True)
        self.all.setToolTip("Misst alle Bänder nacheinander und zeigt dir auf einen Blick, wo die Antenne passt.")
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(self.all)
        zeile.addWidget(label("Misst alle Bänder nacheinander und zeigt, auf welchen die Antenne passt.", "dim"))
        zeile.addStretch()
        self.options.insertLayout(1, zeile)   # gleich unter den Bändern

    # --- Bandliste mit eigenen Baendern ----------------------------------
    def build_bands(self, current=0):
        """Knopfreihen fuer alle Baender (feste und eigene) plus „Frei“ neu aufbauen."""
        if self.chipbox is None:
            self.chipbox = QtWidgets.QVBoxLayout()
            self.options.insertLayout(0, self.chipbox)
        while self.chipbox.count():
            lay = self.chipbox.takeAt(0).layout()
            while lay is not None and lay.count():
                w = lay.takeAt(0).widget()
                if w is not None:
                    w.hide()
                    w.deleteLater()
        names = [b[0] for b in core.BANDS] + ["Frei"]
        first = self.chips(names[:9], self.set_band, self.chipbox, current=current if current < 9 else -1)
        self.rows = [(self.chips(names[s:s + 9], lambda i, s=s: self.set_band(i + s), self.chipbox,
                                 current=current - s if s <= current < s + 9 else -1), s)
                     for s in range(9, len(names), 9)]
        self.group1 = first
        self.group1.setExclusive(True)

    def new_kind(self, bearbeiten=False):
        """Eigene Antennenart anlegen (oder bearbeiten) mit Herstellerangaben."""
        alt = self.kind.currentText() if bearbeiten else ""
        faktor, where = (advice.ANTENNAS[alt][0] or 0.0, advice.ANTENNAS[alt][1]) if alt else (0.0, "")
        dlg = AntennenDialog(self, alt, faktor, where, advice.INFO.get(alt, {}))
        if not dlg.exec():
            return
        name, faktor, where, info = dlg.ergebnis()
        if name in advice.ANTENNAS and not advice.is_own(name):
            self.kind.setCurrentText(name)   # eine feste Art lässt sich nicht überschreiben
            return
        neu = name not in advice.ANTENNAS
        advice.add_own(name, faktor, where, info)
        if neu:
            self.kind.addItem(name)
        self.kind.setCurrentText(name)
        self.kind_info_zeigen()

    def kind_info_zeigen(self):
        name = self.kind.currentText()
        text = antennendialog.info_text(advice.INFO.get(name, {}))
        self.kind_info.setText(("Angaben zu dieser Antenne:\n" + text) if text else "")
        self.kind_info.setVisible(bool(text))
        eigen = advice.is_own(name)
        self.kind_del.setVisible(eigen)
        self.kind_edit.setVisible(eigen)

    def delete_kind(self):
        name = self.kind.currentText()
        if not advice.is_own(name):
            return
        advice.remove_own(name)
        self.kind.removeItem(self.kind.currentIndex())

    def save_own(self):
        a, b = self.boxes[0].value(), self.boxes[1].value()
        if b <= a:
            self.note.setText("Die obere Frequenz muss über der unteren liegen.")
            return
        name, ok = QtWidgets.QInputDialog.getText(self, "Eigenes Band", f"Name für {a:g} bis {b:g} MHz:")
        name = name.strip()
        if not ok or not name:
            return
        if name in [x[0] for x in core.BANDS] or name == "Frei":
            self.note.setText(f"Den Namen „{name}“ gibt es schon. Bitte einen anderen nehmen.")
            return
        core.add_band(name, a, b)
        idx = len(core.BANDS) - 1
        self.build_bands(idx)
        self.set_band(idx)
        self.note.setText(f"„{name}“ ist gespeichert und steht jetzt in der Bandliste.")

    def delete_own(self):
        if not core.FEST <= self.band < len(core.BANDS):
            return
        name = core.BANDS[self.band][0]
        core.remove_band(name)
        self.build_bands(0)
        self.set_band(0)
        self.note.setText(f"„{name}“ ist gelöscht.")

    # --- Abstimmen nach Gehoer ------------------------------------------
    def target(self):
        """Frequenz in Hz, auf der abgestimmt wird: Wunschfrequenz, sonst Mitte."""
        if self.goal.value():
            return self.goal.value() * 1e6
        lo, hi = self.limits() or (self.boxes[0].value() * 1e6, self.boxes[1].value() * 1e6)
        return (lo + hi) / 2

    def toggle_tone(self):
        if not self.tone.isChecked():
            self.stop_tone()
            return
        if self.app.busy():
            self.tone.setChecked(False)
            self.note.setText("Es läuft noch eine Messung. Bitte erst beenden.")
            return
        self.tone_on = True
        target = self.target()
        calibrated = self.app.kal_deckt(target * 0.999, target * 1.001)
        self.note.setText("" if calibrated else "⚠ Hier ist nicht kalibriert – der Ton zeigt nur grob die Richtung.")
        self.note.setStyleSheet(f"color:{T.warn};")
        self.tone.setText("■ Ton beenden")
        self.result.show_result("Ton läuft …", 0, [], f"Gemessen wird nur auf {num(target / 1e6, 3)} MHz. "
                                "Je höher der Ton, desto besser.\n\nSo kannst du an der Antenne schrauben, ohne auf "
                                "den Bildschirm zu schauen. Eine andere Frequenz stellst du oben unter "
                                "„Wunschfrequenz“ ein.")
        self.tone_step()

    def tone_step(self):
        if not self.tone_on:
            return
        target = self.target()  # neu lesen: die Wunschfrequenz darf sich aendern

        def work(job):
            got = core.sweep(self.app.device, target * 0.999, target * 1.001, 5, None, job.cancelled)
            if got is None:
                return None
            f, s11, s21 = got
            if self.app.cal.covers(f[0], f[-1]):
                s11, s21 = self.app.cal.apply(f, s11, s21)
            return float(core.swr(s11[2]))

        def done(s):
            if s is None or not self.tone_on:
                self.stop_tone()
                return
            self.result.verdict.setText(f"SWR {core.swr_text(s)}")
            self.result.verdict.setStyleSheet(f"font-size:{T.size + 24}pt; font-weight:800; "
                                              f"color:{T.level(0 if s <= 2 else 1 if s <= 3 else 2)};")
            tone.beep(s)
            QtCore.QTimer.singleShot(250, self.tone_step)

        self.app.run(work, done, None, self.stop_tone)

    def stop_tone(self):
        if self.tone_on:
            self.tone_on = False
            self.app.cancel()
            self.result.reset()
            self.note.setText("")
            if self.data is not None:
                self.redraw()
        self.tone.setChecked(False)
        self.tone.setText("♪ Abstimmen mit Piepton")

    def after_tone(self, action):
        """Ton beenden und danach weitermachen, sobald das Geraet frei ist."""
        self.stop_tone()

        def wait():
            if self.app.busy():
                QtCore.QTimer.singleShot(50, wait)
            else:
                action()

        wait()

    def toggle_once(self):
        if self.tone_on:
            self.after_tone(self.measure)
        else:
            super().toggle_once()

    def toggle_live(self):
        if self.tone_on:
            self.after_tone(super().toggle_live)
        else:
            super().toggle_live()

    def hideEvent(self, e):
        self.stop_tone()
        super().hideEvent(e)

    def all_bands(self):
        if self.tone_on:
            self.after_tone(self.all_bands)
            return
        if self.app.busy():
            return
        cal = self.app.cal
        self.all.setEnabled(False)
        for gruppe, _o in [(self.group1, 0)] + self.rows:   # kein einzelnes Band mehr hervorheben
            gruppe.setExclusive(False)
            for b in gruppe.buttons():
                b.setChecked(False)
            gruppe.setExclusive(True)
        self.all.setChecked(True)

        def work(job):
            out = []
            bands = list(core.BANDS)
            dev = self.app.device
            for n, (name, lo, hi, _w) in enumerate(bands):
                job.progress(n / len(bands))
                try:
                    got = core.sweep(dev, lo * 1e6, hi * 1e6, 51, None, job.cancelled)
                except OSError as e:  # dieses Band kann das Geraet nicht oder ist dort nicht kalibriert
                    out.append((name, None, None, False, False, str(e).splitlines()[0], None, None, None))
                    continue
                if got is None:
                    return None
                f, a, b = got
                teil = f[0] > lo * 1e6 + 1e3 or f[-1] < hi * 1e6 - 1e3
                ok = bool(kal_im_geraet(dev)) or cal.covers(f[0], f[-1])
                if cal.covers(f[0], f[-1]):
                    a, b = cal.apply(f, a, b)
                s = core.swr(a)
                k = int(np.nanargmin(s))
                out.append((name, float(s.min()), float(s.max()), ok, teil, "", float(f[k]), f, s))
            job.progress(1.0)
            return out

        def done(rows):
            self.all.setEnabled(True)
            if not rows:
                return
            gemessen = [r for r in rows if r[1] is not None]
            good = [r[0] for r in gemessen if r[2] <= 2 and not r[4]]
            part = [r[0] for r in gemessen if r[1] <= 2 and (r[2] > 2 or r[4])]
            tuner = [r[0] for r in gemessen if 2 < r[1] <= 3]
            skip = [r[0] for r in rows if r[1] is None]
            text = ("Im ganzen Band gut: " + (", ".join(good) or "keines") + "\nIn einem Teil gut: "
                    + (", ".join(part) or "keines") + "\nNur mit Antennentuner: " + (", ".join(tuner) or "keines"))
            if skip:
                text += "\nNicht gemessen: " + ", ".join(skip)
            text += "\n\nDie Zahl ist das beste SWR im Band, daneben steht die Frequenz, bei der es auftritt."
            uebersicht = []
            for name, lo, hi, ok, teil, grund, hz, _f, _s in rows:
                if lo is None:
                    uebersicht.append((name, None, 0, "nicht gemessen: " + grund))
                    continue
                zusatz = (" · nur Teil gemessen" if teil else "") + ("" if ok else " · nicht kalibriert")
                uebersicht.append((name, lo, hz, zusatz))
            stufe = 0 if good else 1 if (part or tuner) else 2
            self.result.show_overview("Alle Bänder geprüft", stufe, uebersicht, text,
                                      pick=self.band_im_diagramm, back=self.chart.reset_view)
            if not getattr(self, "_verbunden", False):
                self.chart.ansicht_geaendert.connect(self.zurueck_zeigen)
                self._verbunden = True
            self.zurueck_zeigen()
            # Eine Kurve über alle Bänder: jedes Band bekommt gleich viel Platz, so sieht man bei jedem das Auf und Ab
            # vom besten bis zum schlechtesten Wert. Alles über SWR 10 wird oben abgeschnitten (interessiert nicht mehr).
            bands = list(core.BANDS)
            xs, ys, teile = [], [], []
            for k, (name, lo, hi, _w) in enumerate(bands):
                teile.append((float(k), float(k + 1), name, lo * 1e6, hi * 1e6))
                r = rows[k] if k < len(rows) else None
                if r is None or r[1] is None:
                    continue
                f, s = r[7], r[8]
                pos = np.clip(k + (f - lo * 1e6) / ((hi - lo) * 1e6), k, k + 0.999)
                xs.extend(list(pos) + [k + 0.9995])
                ys.extend(list(s) + [np.nan])
            if xs:
                xs, ys = np.array(xs), np.array(ys, float)
                ys = np.where(np.isfinite(ys), np.minimum(ys, 10.0), np.nan)
                top = 10.0 if np.nanmax(ys) > 5 else max(3.5, float(np.ceil(np.nanmax(ys) + 0.5)))

                def beschriftung(v, bands=bands):
                    k = min(max(int(v), 0), len(bands) - 1)
                    name, lo, hi, _w = bands[k]
                    return f"{name}  {fmt_freq((lo + (v - k) * (hi - lo)) * 1e6)}"

                xs = np.concatenate([[0.0], xs, [float(len(bands))]])
                ys = np.concatenate([[np.nan], ys, [np.nan]])
                self.chart.set(xs, [("SWR", ys, "accent")], (1, top), "SWR je Band, über 10 abgeschnitten (tiefer ist besser)",
                               None, 2.0, xfmt=beschriftung, xteile=teile)

        self.app.run(work, done, self.bar, lambda: self.all.setEnabled(True))

    def band_im_diagramm(self, k):
        """Zeile der Übersicht angeklickt: Diagramm zeigt nur dieses Band, mit eigener Höhenskala."""
        if self.chart.xteile and 0 <= k < len(self.chart.xteile):
            a, b = self.chart.xteile[k][:2]
            self.chart.zeige_bereich(a, b)

    def zurueck_zeigen(self):
        z = getattr(self.result, "zurueck", None)
        if z is not None:
            try:
                z.setVisible(self.chart.view is not None or self.chart.yview is not None)
            except RuntimeError:   # Knopf wurde mit der alten Anzeige entfernt
                pass

    def remember(self):
        self.memory = self.data if self.keep.isChecked() else None
        self.keep.setText("Gemerkte Kurve löschen" if self.memory else "Kurve merken")
        self.keep.setChecked(self.memory is not None)
        if self.data:
            self.redraw()

    def set_band(self, i):
        # zwei Knopfreihen, aber nur eine Auswahl
        for group, offset in [(self.group1, 0)] + self.rows:
            group.setExclusive(False)
            for k, b in enumerate(group.buttons()):
                b.setChecked(k + offset == i)
            group.setExclusive(True)
        self.band = i
        self.all.setChecked(False)
        self.free.setVisible(i == len(core.BANDS))
        self.del_own.setVisible(core.FEST <= i < len(core.BANDS))
        self.memory = None
        self.keep.setChecked(False)
        self.keep.setText("Kurve merken")
        self.stop_tone()
        self.goal.setValue(0)
        self.app.cancel()
        self.reset()

    def set_view(self, i):
        self.view = i
        if self.data:
            self.redraw()

    def limits(self):
        if self.band < len(core.BANDS):
            _n, lo, hi, _w = core.BANDS[self.band]
            return lo * 1e6, hi * 1e6
        return None

    def plan(self):
        band = self.limits()
        if band is None:
            return self.boxes[0].value() * 1e6, self.boxes[1].value() * 1e6, 401
        lo, hi = band
        margin = max((hi - lo) * 1.0, lo * 0.08)
        return max(lo - margin, 0.5e6), min(hi + margin, 6300e6), 201

    def live_chart(self, f, s11, _s21):
        band = self.limits()
        if self.view == 0:
            s = core.swr(s11)
            top = 3.5 if np.nanmin(s) < 2 and np.nanmax(s) < 3.5 else min(10.0, max(4.0, float(np.ceil(np.nanpercentile(s, 90)))))
            curves = [("SWR", s, "accent")]
            if self.memory is not None and len(self.memory[0]) == len(f) and self.memory[0][0] == f[0]:
                curves.insert(0, ("vorher", core.swr(self.memory[1]), "ref"))
            self.chart.set(f, curves, (1, top), "SWR (tiefer ist besser)", band, 2.0)
        elif self.view == 1:
            rl = -20 * np.log10(np.maximum(np.abs(s11), 1e-4))
            top = float(np.ceil((np.nanmax(rl) + 2) / 10) * 10)
            if T.rl_minus:   # gleiche Messung, nur mit Minuszeichen geschrieben (Einstellung unter Aussehen)
                self.chart.set(f, [("Rückflussdämpfung", -rl, "accent")], (-top, 0), "dB (tiefer ist besser)", band, -9.54)
            else:
                self.chart.set(f, [("Rückflussdämpfung", rl, "accent")], (0, top), "dB (mehr ist besser)", band, 9.54)
        else:
            z = core.impedance(s11)
            lim = float(min(500, max(100, np.nanpercentile(np.abs(z), 95))))
            self.chart.set(f, [("R (Wirkanteil)", z.real, "accent"), ("X (Blindanteil)", z.imag, "blue")],
                           (-lim, lim), "Ω", band)

    def redraw(self):
        f, s11, _ = self.data
        band = self.limits()
        self.live_chart(f, s11, None)
        verdict, level, rows, _hint = core.antenna_report(f, s11, band)
        watts = core.BANDS[self.band][3] if band else 100
        goal = self.goal.value() * 1e6 or None
        meaning, steps = advice.antenna_advice(f, s11, band, self.kind.currentText(), watts, goal,
                                               self.length.value() or None)
        if self.memory is not None and self.memory is not self.data and len(self.memory[0]) == len(f):
            old, new = core.swr(self.memory[1]).min(), core.swr(s11).min()
            shift = (f[int(np.argmin(core.swr(s11)))] - self.memory[0][int(np.argmin(core.swr(self.memory[1])))]) / 1e6
            meaning += (f"\n\nVergleich mit vorher: bestes SWR {num(float(old), 2)} → {num(float(new), 2)}, "
                        f"Resonanz um {num(float(shift), 3)} MHz verschoben.")
        self.result.show_result(verdict, level, rows, meaning, steps)
        if self.live.isChecked():
            self.big_swr(f, s11, band, goal, level)

    def big_swr(self, f, s11, band, goal, level):
        """Dauermessen: das SWR als riesige Zahl, auf der Wunschfrequenz oder am besten Punkt im Band."""
        s = core.swr(s11)
        if goal:
            value = float(np.interp(goal, f, s))
            where = f"bei {num(goal / 1e6, 3)} MHz"
        else:
            inside = (f >= band[0]) & (f <= band[1]) if band else np.ones(len(f), bool)
            part = s[inside] if inside.any() else s
            value = float(np.nanmin(part))
            where = "bester Wert im Band"
        v = self.result.verdict
        v.setText(f"SWR {core.swr_text(value)}\n{where}")
        v.setStyleSheet(f"font-size:{T.size + 56}pt; font-weight:800; color:{T.level(0 if value <= 2 else 1 if value <= 3 else 2)};")


class CablePage(Page):
    key = "kabel"
    title = "Kabel prüfen"
    steps = (
             "1.  Ein Ende des Kabels an PORT 1 schrauben. Am anderen Ende darf nichts angeschlossen sein.\n"
             "2.  Den Kabeltyp wählen (steht oft auf dem Kabelmantel).\n"
             "3.  Unten auf „Messen“ drücken. Die Messung dauert etwa 25 Sekunden.\n"
             )
    ports = ("Kabel → fernes Ende offen",)
    intro = ("Hier misst du, wie lang ein Kabel ist, oder findest heraus, in welcher Entfernung es "
             "unterbrochen oder kurzgeschlossen ist. Das funktioniert bis etwa 170 Meter (bei Schaumkabeln weiter).\n\nDas Messgerät "
             "schickt ein Signal hinein und misst, wie lange das Echo vom Ende braucht.")

    def __init__(self, app):
        super().__init__(app)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(label("Kabeltyp"))
        self.combo = QtWidgets.QComboBox()
        for name, vf in core.CABLES:
            self.combo.addItem(f"{name}  (VF {num(vf, 2)})", vf)
        self.combo.currentIndexChanged.connect(lambda _=0: self.data and self.redraw())
        row.addWidget(self.combo)
        row.addStretch()
        self.options.addLayout(row)
        # Kabeltyp bestimmen: echte Länge mit dem Maßband, daraus Verkürzungsfaktor und Dämpfung
        typ = QtWidgets.QHBoxLayout()
        typ.addWidget(label("Kabeltyp unbekannt? Echte Länge (Maßband)"))
        self.real_len = Zahlenfeld()
        self.real_len.setRange(0, 170)
        self.real_len.setDecimals(2)
        self.real_len.setSuffix(" m")
        self._real_faktor = 1.0
        self.real_len.setSpecialValueText("unbekannt")
        self.real_len.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        typ.addWidget(self.real_len)
        self.real_einheit = QtWidgets.QComboBox()
        self.real_einheit.addItem("Meter", 1.0)
        self.real_einheit.addItem("Zentimeter", 0.01)
        self.real_einheit.setToolTip("Einheit für die echte Länge. Zentimeter für kurze Kabel, zum Beispiel ein Messkabel.")
        self.real_einheit.currentIndexChanged.connect(self._einheit_gewechselt)
        typ.addWidget(self.real_einheit)
        typ.addWidget(label("Außendurchmesser"))
        self.real_od = QtWidgets.QComboBox()
        for text, mm in (("weiß ich nicht", 0), ("etwa 3 mm (sehr dünn)", 3), ("etwa 5 mm (dünn)", 5),
                         ("etwa 7 mm", 7), ("etwa 10 mm (dick)", 10), ("etwa 12 mm oder mehr (sehr dick)", 12.5)):
            self.real_od.addItem(text, mm)
        self.real_od.setToolTip("Grob schätzen reicht: Ein Bleistift ist etwa 7 mm dick, ein Finger etwa 15 mm.")
        typ.addWidget(self.real_od)
        self.guess = button("Kabeltyp bestimmen (experimentell)", self.guess_type)
        self.guess.setToolTip("EXPERIMENTELL: Aus der echten Länge und der Messung wird der Kabeltyp geschätzt. Das ist eine Tendenz und kein bewiesener Fakt.")
        typ.addWidget(self.guess)
        typ.addStretch()
        self.options.addLayout(typ)
        self.wackel = button("Wackeltest", self.toggle_wackel, checkable=True)
        self.wackel.setToolTip("Misst dauernd. Dabei das Kabel bewegen und an den Steckern rütteln. Springt der Wert, ist es "
                               "eine Tendenz zu einem Wackelkontakt.")
        typ.insertWidget(typ.count() - 1, self.wackel)
        self.hist = []
        self._letzte = None
        self.guess_info = label("")
        self.guess_info.setWordWrap(True)
        self.guess_info.hide()
        self.options.addWidget(self.guess_info)
        self.live.hide()

    def _einheit_gewechselt(self, *_):
        """Meter oder Zentimeter: Wert und Anzeige umrechnen, die echte Länge bleibt gleich."""
        neu = self.real_einheit.currentData()
        meter = self.real_len.value() * self._real_faktor
        self._real_faktor = neu
        self.real_len.setRange(0, 170 / neu)
        self.real_len.setSuffix(" m" if neu == 1.0 else " cm")
        self.real_len.setValue(round(meter / neu, 2))

    def real_laenge_m(self):
        return self.real_len.value() * self._real_faktor

    def guess_type(self):
        """Aus der letzten Messung und der echten Länge den Kabeltyp erraten."""
        if not self.data:
            self.guess_info.setText("Bitte zuerst messen: Kabel an PORT 1, ferner Ende offen, unten auf „Messen“.")
            self.guess_info.show()
            return
        if self.real_laenge_m() <= 0:
            self.guess_info.setText("Bitte oben die echte Länge des Kabels mit dem Maßband eintragen, vom Stecker bis zum offenen Ende.")
            self.guess_info.show()
            return
        f, s11, _ = self.data
        r = core.kabeltyp_raten(f, s11, self.combo.currentData(), self.real_laenge_m(), self.real_od.currentData() or None)
        if r is None:
            self.guess_info.setText("Ich finde in der Messung kein deutliches Kabelende. Ferne Ende offen lassen und noch einmal messen.")
            self.guess_info.show()
            return
        vf, loss_m, f_mhz, top = r
        text = "EXPERIMENTELL: nur eine Schätzung, kein bewiesener Fakt.\n"
        text += f"Gemessener Verkürzungsfaktor: {num(vf, 2)}."
        if loss_m is not None:
            text += f" Dämpfung bei {num(f_mhz, 0)} MHz: {num(loss_m * 100, 1)} dB je 100 m."
        text += "\nAm besten passt:\n" + "\n".join(f"  {n + 1}. {name} (VF {num(v, 2)})" for n, (name, v, _s) in enumerate(top))
        if not self.real_od.currentData():
            text += "\nTipp: Trage auch den Außendurchmesser ein (Lineal oder Schieblehre), dann wird die Schätzung sicherer."
        text += ("\nDas ist eine Schätzung. Mehrere Kabel haben fast die gleichen Werte, und ob es ein 50- oder 75-Ohm-Kabel ist, "
                 "lässt sich so nicht erkennen. Schau auf den Aufdruck am Mantel und miss den Durchmesser, wenn du es "
                 "genau wissen willst.")
        self.guess_info.setText(text)
        self.guess_info.show()
        for k in range(self.combo.count()):
            if self.combo.itemText(k).startswith(top[0][0] + "  ("):
                self.combo.setCurrentIndex(k)   # übernimmt die beste Wahl, Länge wird dann neu berechnet
                break

    def toggle_wackel(self):
        if self.wackel.isChecked():
            self.hist = []
            self._letzte = None
            self.data = None
            self.chart.clear()
            self.result.reset()
            self.guess_info.hide()
            self.note.setStyleSheet("")
            self.note.setText("Wackeltest läuft: Bewege das Kabel jetzt vorsichtig, biege es und rüttle an den Steckern. "
                              "Das ferne Ende offen lassen oder einen Dummyload anschließen.")
            self.live.setChecked(True)
            if not self.app.busy():
                self.measure()
        else:
            self.live.setChecked(False)
            self.app.cancel()
            self.note.setText("")
            self.data = None   # die schmale Messung gehört nicht zur normalen Kabelprüfung

    def failed(self):
        self.wackel.setChecked(False)
        super().failed()

    def plan(self):
        if self.wackel.isChecked():
            return 100_000_000, 200_000_000, 51   # kleiner Bereich, damit oft gemessen wird
        return 500_000, 900_000_000, 1801

    def redraw_wackel(self):
        f, s11, _ = self.data
        if self._letzte is not id(self.data):
            self._letzte = id(self.data)
            self.hist.append(float(np.mean(np.abs(s11))))
        verdict, level, rows = core.wackel_bewerten(self.hist)
        y = np.array(self.hist)
        lo, hi = max(0.0, float(y.min()) - 0.05), min(1.2, float(y.max()) + 0.05)
        if hi - lo < 0.1:
            hi = lo + 0.1
        self.chart.set(np.arange(len(y), dtype=float), [("Reflexion", y * 100, "accent")], (lo * 100, hi * 100),
                       "Reflexion in %", xfmt=lambda v: f"{int(v)}")
        self.result.show_result(verdict, level, rows,
                                "Bewege das Kabel, biege es und rüttle an den Steckern, während der Test läuft. "
                                "Springt die Kurve dabei, ist das eine Tendenz zu einem Wackelkontakt, und kein bewiesener Fakt. "
                                "Zum Beenden den Knopf Wackeltest noch einmal drücken.",
                                ["Stecker nachziehen und die Messung wiederholen.",
                                 "Springt es nur an einem Ende, den Stecker dort neu anlöten oder tauschen."] if level else [])

    def redraw(self):
        if self.wackel.isChecked():
            return self.redraw_wackel()
        f, s11, _ = self.data
        dist, h, verdict, level, rows, hint = core.cable_report(f, s11, self.combo.currentData(), self.combo.currentText().split('  (')[0])
        found = dist[int(np.argmax(h))]
        show = max(5.0, min(float(found) * 1.6, float(dist[-1])))
        n = int(np.searchsorted(dist, show))
        self.chart.set(dist[:n], [("Reflexion", h[:n] * 100, "accent")],
                       (0, max(20.0, float(h[:n].max()) * 115)), "Reflexion in %",
                       xfmt=lambda v: f"{num(v)} m")
        todo = ["Stimmt die Länge mit dem echten Kabel überein? Wenn die Stelle viel näher liegt, ist das Kabel "
                "dort geknickt, gequetscht oder gebrochen.",
                "Stecker am nahen und fernen Ende prüfen – das sind die häufigsten Fehlerstellen.",
                "Ist die Dämpfung deutlich höher als im Datenblatt, ist oft Wasser im Kabel: austauschen."]
        self.result.show_result(verdict, level, rows, hint, todo)


class FilterPage(Page):
    key = "filter"
    title = "Filter und Durchgang messen"
    steps = (
             "1.  Den Eingang des Teils, das du prüfen willst, an PORT 1 anschließen und den Ausgang an PORT 2.\n"
             "2.  Den Frequenzbereich wählen, in dem du etwas wissen willst.\n"
             "3.  Unten auf „Messen“ drücken.\n"
             )
    ports = ("Eingang Prüfling", "Ausgang Prüfling")
    intro = ("Hier siehst du, wie viel Signal durch ein Filter, ein Kabel oder ein Dämpfungsglied "
             "hindurchkommt.\n\n0 Dezibel (dB) heißt: alles kommt an. −3 dB heißt: die Hälfte der "
             "Leistung kommt an. −20 dB heißt: nur noch ein Hundertstel.")

    def __init__(self, app):
        super().__init__(app)
        self.presets = [("Kurzwelle", 1, 60), ("2-Meter-Band", 100, 200), ("70-Zentimeter-Band", 380, 500),
                        ("Alles bis 900 MHz", 1, 900)]
        self.chips([p[0] for p in self.presets], self.preset)
        _w, self.boxes = self.range_row(1, 60)

    def preset(self, i):
        self.boxes[0].setValue(self.presets[i][1])
        self.boxes[1].setValue(self.presets[i][2])
        self.app.cancel()
        self.reset()

    def plan(self):
        return self.boxes[0].value() * 1e6, self.boxes[1].value() * 1e6, 401

    def measure(self):
        super().measure()
        if self.app.cal.valid and not self.app.cal.two_port:
            self.note.setText("⚠ Der Durchgang ist nicht kalibriert. Unter „Kalibrieren“ die Variante "
                              "mit PORT 2 wählen.")

    def live_chart(self, f, _s11, s21):
        db = 20 * np.log10(np.maximum(np.abs(s21), 1e-6))
        low = float(max(-90, np.floor((np.nanmin(db) - 5) / 10) * 10))
        top = float(max(5, np.ceil((np.nanmax(db) + 3) / 5) * 5))
        self.chart.set(f, [("Durchgang", db, "accent")], (low, top), "dB")

    def redraw(self):
        f, _s11, s21 = self.data
        _db, verdict, level, rows = core.filter_report(f, s21)
        self.live_chart(f, None, s21)
        self.result.show_result(verdict, level, rows, "Mit der Maus über die Kurve fahren, um Werte abzulesen.")


STEPS = [
    ("open", "OFFEN anschließen", "Schraube das Teil mit der Aufschrift „OPEN“ an PORT 1. Innen ist der Anschluss "
     "offen, es zeigt dem Gerät: hier kommt alles zurück."),
    ("short", "KURZSCHLUSS anschließen", "Schraube das Teil „SHORT“ an PORT 1. Es verbindet den Innenleiter "
     "mit dem Schirm."),
    ("load", "DUMMYLOAD anschließen", "Schraube den Dummyload („LOAD“, ein Abschluss mit 50 Ohm) an PORT 1. "
     "Er schluckt das Signal vollständig."),
    ("isolation", "Dummyload bleibt dran",
     "Der Dummyload bleibt an PORT 1. An PORT 2 nichts anschließen (oder einen zweiten Dummyload)."),
    ("through", "DURCHGANG anschließen", "PORT 1 und PORT 2 mit dem Kabel oder Verbinder verbinden."),
]


PLAN_TEXT = {
    "funk": "Für Kurzwelle, CB, 6 m, 2 m und 70 cm. Dauert am kürzesten und reicht für fast alle Antennen- und Kabelmessungen. "
            "Zeit am LiteVNA 64: je Schritt unter einer Minute (geschätzt), mit PORT 1 und 2 zusammen wenige Minuten.",
    "bis1500": "Für NanoVNA-H und H4, die nur bis 1,5 GHz messen. Deckt alles bis 23 cm ab.",
    "voll": "Misst bis 6,3 GHz, zum Beispiel für WLAN 5 GHz. Dauert deutlich länger, weil der Bereich so groß ist. "
            "Zeit am LiteVNA 64: je Schritt etwa 1 bis 2 Minuten (geschätzt).",
    "baender": "Misst um jedes Band (auch deine eigenen) besonders fein, dazwischen grob. Liefert die genauesten Werte. "
               "ACHTUNG, DAUERT LANGE: Am LiteVNA 64 gemessen etwa 4 Minuten je Schritt, mit PORT 1 und PORT 2 "
               "(5 Schritte) rund 20 Minuten, nur mit PORT 1 (3 Schritte) rund 11 Minuten. Dafür kalibrierst du "
               "nur einmal und kannst danach jedes Band messen. Zeit mitbringen, am besten mit einer Tasse Kaffee. "
               "Währenddessen gibt es etwas zu lesen und zu spielen.",
}


class PlanWahl(QtWidgets.QWidget):
    """Kalibrierbereich als anklickbare Karten mit Erklärung (statt Auswahlliste). Gleiche Bedienung wie QComboBox."""

    def __init__(self):
        super().__init__()
        self._lay = QtWidgets.QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._group = QtWidgets.QButtonGroup(self)
        self._items = []   # (key, Radio, Rahmen)
        head = label("Welchen Bereich möchtest du kalibrieren? Die Kalibrierung gilt nur für den gemessenen Bereich, "
                     "und sie braucht man nur einmal.")
        head.setWordWrap(True)
        self._lay.addWidget(head)

    def addItem(self, name, key):
        frame = QtWidgets.QFrame()
        fl = QtWidgets.QVBoxLayout(frame)
        fl.setContentsMargins(8, 6, 8, 6)
        radio = QtWidgets.QRadioButton(name)
        f = radio.font()
        f.setBold(True)
        radio.setFont(f)
        fl.addWidget(radio)
        info = label(PLAN_TEXT.get(key, ""))
        info.setWordWrap(True)
        info.setContentsMargins(24, 0, 0, 0)
        fl.addWidget(info)
        self._group.addButton(radio)
        self._lay.addWidget(frame)
        self._items.append((key, radio, frame))
        if len(self._items) == 1:
            radio.setChecked(True)

    def clear(self):
        for _k, radio, frame in self._items:
            self._group.removeButton(radio)
            self._lay.removeWidget(frame)
            frame.deleteLater()
        self._items = []

    def currentData(self):
        for k, radio, _f in self._items:
            if radio.isChecked():
                return k
        return None

    def findData(self, key):
        for i, (k, _r, _f) in enumerate(self._items):
            if k == key:
                return i
        return -1

    def setCurrentIndex(self, i):
        if 0 <= i < len(self._items):
            self._items[i][1].setChecked(True)


class CalPage(QtWidgets.QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.step = -1
        self.new = None
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setSpacing(14)
        outer.addWidget(label("Kalibrieren", "title"))
        outer.addWidget(label("Einmal kalibrieren, dann merkt sich das Programm das Ergebnis. Neu kalibrieren, "
                              "wenn du Kabel oder Adapter an den Ports wechselst.", "dim", wrap=True))
        card = QtWidgets.QFrame()
        card.setObjectName("card")
        box = QtWidgets.QVBoxLayout(card)
        box.setContentsMargins(34, 30, 34, 30)
        box.setSpacing(16)
        self.head = label(wrap=True)
        self.head.setObjectName("big")
        self.text = label(wrap=True)
        self.text.setObjectName("lead")
        box.addWidget(self.head)
        box.addWidget(self.text)
        self.wiring = Wiring("")
        box.addWidget(self.wiring)
        self.bild = Anschluss()
        self.bild.hide()
        box.addWidget(self.bild)
        self.setup = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(self.setup)
        sl.setContentsMargins(0, 0, 0, 0)
        self.one = QtWidgets.QRadioButton("Nur PORT 1 – für Antennen und Kabel")
        self.two = QtWidgets.QRadioButton("PORT 1 und PORT 2 – zusätzlich für Filter und Durchgang")
        self.two.setChecked(True)
        sl.addWidget(self.one)
        sl.addWidget(self.two)
        sl.addSpacing(10)
        self.plan = PlanWahl()
        for key, (name, _s) in core.CAL_PLANS.items():
            self.plan.addItem(name, key)
        sl.addWidget(self.plan)
        self.slotrow = QtWidgets.QWidget()
        sr = QtWidgets.QHBoxLayout(self.slotrow)
        sr.setContentsMargins(0, 10, 0, 0)
        sr.addWidget(label("Speicherplatz im Gerät für diese Kalibrierung:"))
        self.slot = QtWidgets.QSpinBox()
        self.slot.setRange(0, 17)  # der SV4401A hat die Plaetze 0 bis 17
        sr.addWidget(self.slot)
        sr.addStretch()
        sl.addWidget(self.slotrow)
        box.addWidget(self.setup)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        box.addWidget(self.bar)
        self.plausch = Wartebereich()
        self.bar.valueChanged.connect(self.plausch.fortschritt)
        box.addWidget(self.plausch)
        box.addStretch()
        row = QtWidgets.QHBoxLayout()
        self.go = button("Kalibrieren starten", self.next, "go")
        self.stop = button("Abbrechen", self.abort)
        row.addWidget(self.go)
        row.addWidget(self.stop)
        row.addStretch()
        box.addLayout(row)
        outer.addWidget(card, 1)
        # zweiter Kalibrierpunkt: Messplatz (Messkabel mit Klemmen), nur bei Geraeten mit gefuehrter Kalibrierung
        self.mp_card = QtWidgets.QFrame()
        self.mp_card.setObjectName("card")
        mb = QtWidgets.QVBoxLayout(self.mp_card)
        mb.setContentsMargins(34, 22, 34, 22)
        mb.setSpacing(10)
        self.mp_head = label("Messplatz – Messkabel mit Klemmen kalibrieren", "big", wrap=True)
        mb.addWidget(self.mp_head)
        self.mp_text = label(wrap=True)
        mb.addWidget(self.mp_text)
        mrow = QtWidgets.QHBoxLayout()
        self.mp_slotlab = label("Speicherplatz im Gerät für den Messplatz:")
        mrow.addWidget(self.mp_slotlab)
        self.mp_slot = QtWidgets.QSpinBox()
        self.mp_slot.setRange(0, 17)
        self.mp_slot.setValue(1)
        mrow.addWidget(self.mp_slot)
        mrow.addSpacing(20)
        self.mp_go = button("Messplatz kalibrieren", self.mp_start, "go")
        mrow.addWidget(self.mp_go)
        mrow.addStretch()
        mb.addLayout(mrow)
        self.mp_card.hide()
        outer.addWidget(self.mp_card)
        # Kalibrierset: Welche Offen-/Kurzschluss-/Last-Teile hast du benutzt? (nur bei Kalibrierung im Programm)
        self.kitrow = QtWidgets.QWidget()
        kl = QtWidgets.QHBoxLayout(self.kitrow)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.addWidget(label("Kalibrierset:"))
        self.kitbox = QtWidgets.QComboBox()
        self.kitbox.addItems([kalibriersets.STANDARD] + list(kalibriersets.SETS) + [kalibriersets.EIGENE])
        self.kitbox.setToolTip("Wähle hier das Set, mit dem du kalibrierst. Das Programm rechnet dann mit den genauen "
                               "Werten deiner Teile. Ohne Auswahl rechnet es mit idealen Teilen.")
        self.kitbox.activated.connect(self.kit_gewaehlt)
        kl.addWidget(self.kitbox)
        self.kitinfo = label("", "dim", wrap=True)
        kl.addWidget(self.kitinfo, 1)
        outer.addWidget(self.kitrow)
        adv = QtWidgets.QHBoxLayout()
        adv.addWidget(label("Für Fortgeschrittene:", "dim"))
        for text, slot in (("Eigene Werte der Kalibrierteile", self.standards), ("Kalibrierung in Datei speichern", self.save_file),
                           ("Kalibrierung aus Datei laden", self.load_file), ("Kalibrierung löschen", self.delete)):
            adv.addWidget(button(text, slot))
        adv.addStretch()
        adv.addWidget(button("Was passiert hier?", lambda: app.explain("kalibrieren")))
        outer.addLayout(adv)
        self.geraet_modus = False
        self.overview()

    mp_mode = False
    geraet_lauf = False  # Messplatz am H4: die Schritte laufen ueber die Befehle des Geraets

    def messplatz(self):
        return bool(self.mp_mode)

    def mp_start(self):
        """Eigener Startknopf des Messplatzes: ab hier laufen die Schritte als Messplatz-Kalibrierung."""
        self.mp_mode = True
        self.slot.setValue(self.mp_slot.value())
        if self.app.device.geraete_mp_h4():
            self.geraet_lauf = True
            self.slot.setValue(self.app.device.H4_MESSPLATZ[0])
        self.next()

    def sx(self):
        """Index in STEPS fuer den aktuellen Schritt (am Geraet: Offen, Kurzschluss, Dummy, Durchgang)."""
        return (0, 1, 2, 4)[self.step] if self.geraet_modus else self.step

    def geraete_schritt(self):
        art = {"open": "open", "short": "short", "load": "load", "through": "thru"}[STEPS[self.sx()][0]]
        first = self.step == 0
        self.go.setEnabled(False)
        self.go.setText("Bitte warten, bis der Balken ganz durchgelaufen ist …")

        def work(job):
            if first:
                self.app.device.geraete_cal_beginnen()
            return self.app.device.geraete_cal_schritt(art, job.cancelled, job.progress)

        self.app.run(work, self.geraete_gemessen, self.bar, self.show_step)

    def geraete_gemessen(self, ok):
        if not ok or self.step < 0:
            return
        self.step += 1
        if self.step < self.count():
            self.show_step()
            return
        self.go.setText("Schließe ab …")
        platz, mp = self.slot.value(), self.messplatz()
        self.app.run(lambda job: self.app.device.geraete_cal_fertig(
            platz, "messplatz" if mp else "port", ohne_thru=mp), self.geraete_fertig, None, self.overview)

    def geraete_fertig(self, result):
        words, platz = result
        self.app.update_status()
        if self.messplatz():
            self.overview(f"Fertig. Das Gerät ist jetzt am Kabelende kalibriert und hat es im Speicherplatz {platz} "
                          "abgelegt. Klemme dein Bauteil an die Klemmen und miss.")
            self.head.setText("✔ Messplatz kalibriert")
            return
        self.overview("Das Gerät hat die Kalibrierung übernommen (" + ", ".join(sorted(words)) + ")"
                      + (f" und im Speicherplatz {platz} abgelegt." if platz is not None else "."))
        self.head.setText("✔ Fertig kalibriert")

    def kit_zeigen(self):
        """Auswahlfeld des Kalibriersets passend zur geladenen Kalibrierung einstellen."""
        name = self.app.cal.kit or kalibriersets.STANDARD
        if self.kitbox.findText(name) < 0:
            name = kalibriersets.EIGENE
        self.kitbox.blockSignals(True)
        self.kitbox.setCurrentText(name)
        self.kitbox.blockSignals(False)
        self.kitinfo.setText(kalibriersets.beschreibung(name))

    def kit_gewaehlt(self, _i=0):
        name = self.kitbox.currentText()
        if name == kalibriersets.EIGENE:
            self.standards()
            self.kit_zeigen()
            return
        cal = self.app.cal
        cal.std = dict(core.Calibration.STD)
        if name != kalibriersets.STANDARD:
            cal.std.update(kalibriersets.werte(name))
        cal.kit = "" if name == kalibriersets.STANDARD else name
        if cal.valid:
            cal.save()
        self.kit_zeigen()
        self.overview("Kalibrierset „" + name + "“ ist eingestellt."
                      + (" Schon gemessene Kalibrierwerte werden damit neu verrechnet." if cal.valid else ""))

    NAMES = {"load_r": "Dummyload: Widerstand (Ω)", "load_l_nh": "Dummyload: Induktivität (nH)",
             "load_c_pf": "Dummyload: Kapazität (pF)", "open_c_ff": "Offen: Streukapazität (fF)",
             "open_ps": "Offen: Laufzeit (ps)", "short_l_ph": "Kurzschluss: Induktivität (pH)",
             "short_ps": "Kurzschluss: Laufzeit (ps)"}

    def standards(self):
        d = QtWidgets.QDialog(self)
        d.setWindowTitle("Eigene Werte der Kalibrierteile")
        form = QtWidgets.QFormLayout(d)
        form.addRow(label("Nur ändern, wenn für deine Teile genaue Werte bekannt sind. Die Vorgaben bedeuten "
                          "„ideale Teile“ und passen für den Amateurfunk auf Kurzwelle.", wrap=True))
        boxes = {}
        for key, name in self.NAMES.items():
            boxes[key] = Zahlenfeld()
            boxes[key].setRange(-10000, 10000)
            boxes[key].setDecimals(3)
            boxes[key].setValue(self.app.cal.std[key])
            form.addRow(name, boxes[key])
        ok = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                        | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        ok.accepted.connect(d.accept)
        ok.rejected.connect(d.reject)
        form.addRow(ok)
        if d.exec():
            neu = {k: b.value() for k, b in boxes.items()}
            if any(abs(neu[k] - self.app.cal.std.get(k, 0.0)) > 1e-9 for k in neu):
                self.app.cal.std.update(neu)
                self.app.cal.kit = kalibriersets.EIGENE
            if self.app.cal.valid:
                self.app.cal.save()
            self.overview("Werte übernommen.")

    def save_file(self):
        if not self.app.cal.valid:
            self.overview("Es gibt noch nichts zu speichern.")
            return
        path, _ = speichern.speichern_dialog(self, "Kalibrierung speichern", "kalibrierung.npz",
                                                        "Kalibrierung (*.npz)")
        if path:
            self.app.cal.save(path)

    def load_file(self):
        path, _ = speichern.oeffnen_dialog(
            self, "Kalibrierung laden", "", "Kalibrierung (*.npz *.cal);;Alle Dateien (*)")
        if not path:
            return
        try:
            cal = core.Calibration.load_file(path)
            if cal.phase_alt:
                raise ValueError("Diese Kalibrierung stammt aus der Zeit vor der Phasenkorrektur (Programm bis 1.12) "
                                 "und passt nicht mehr zur neuen Messung. Bitte unter „Kalibrieren“ neu messen.")
            if not cal.valid:
                raise ValueError("Die Datei enthält keine vollständige Kalibrierung.")
        except Exception as exc:  # fremde Dateien koennen beliebig kaputt sein
            self.overview(f"⚠ Laden fehlgeschlagen: {exc}")
            QtWidgets.QMessageBox.warning(self, "Kalibrierung laden", f"Laden fehlgeschlagen:\n\n{exc}")
            return
        here = self.app.device.serial if self.app.connected else ""
        if here and cal.device and cal.device != here:
            answer = QtWidgets.QMessageBox.question(
                self, "Kalibrierung laden",
                "Diese Kalibrierung stammt von einem anderen VNA. Die Messwerte können dadurch falsch werden.\n\n"
                "Trotzdem für das angeschlossene Gerät verwenden?")
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        if here:
            cal.device = here
        self.app.cal = cal
        cal.save()
        self.app.update_status()
        self.overview("Kalibrierung aus Datei geladen.")

    def delete(self):
        answer = QtWidgets.QMessageBox.question(self, "Kalibrierung löschen",
                                                "Die gespeicherte Kalibrierung wirklich löschen?")
        if answer == QtWidgets.QMessageBox.StandardButton.Yes:
            if self.app.cal.art == "messplatz":
                core.cal_path(self.app.cal.device, "messplatz").unlink(missing_ok=True)
            else:
                if self.app.cal.device:
                    core.cal_path(self.app.cal.device).unlink(missing_ok=True)
                core.cal_path().unlink(missing_ok=True)
            self.app.cal = core.Calibration()
            self.app.update_status()
            self.overview()

    def plan_filtern(self):
        """Nur Bereiche anbieten, die das verbundene Geraet kann (H/H4: bis 1,5 GHz); ohne Geraet alle ausser dem H-Bereich."""
        g = self.app.device.grenzen() if self.app.connected else None
        hoechst = g[1] if g else None
        alt = self.plan.currentData()
        self.plan.blockSignals(True)
        self.plan.clear()
        for key, (name, segs) in core.CAL_PLANS.items():
            if key == "baender":
                self.plan.addItem(name, key)
                continue
            ende = max(b for _a, b, _n in segs)
            if hoechst is None:
                if key == "bis1500":
                    continue
            elif ende > hoechst:
                continue
            elif key == "bis1500" and hoechst > 1_600_000_000:
                continue
            self.plan.addItem(name, key)
        i = self.plan.findData(alt)
        self.plan.setCurrentIndex(i if i >= 0 else 0)
        self.plan.blockSignals(False)

    def overview(self, message=""):
        self.plausch.stop()
        self.step = -1
        self.geraet_modus = bool(self.app.connected and self.app.device.geraete_kal_moeglich())
        self.plan.setVisible(not self.geraet_modus)
        self.kitrow.setVisible(not self.geraet_modus)   # beim Kalibrieren im Gerät (H4) rechnet das Gerät selbst
        self.kit_zeigen()
        self.plan_filtern()
        self.slotrow.setVisible(self.geraet_modus)
        self.mp_mode = False
        self.bild.hide()
        pc_modus = bool(self.app.connected and not kal_im_geraet(self.app.device))
        h4_mp = bool(self.app.connected and self.app.device.geraete_mp_h4())
        self.geraet_lauf = False
        self.mp_card.setVisible(self.geraet_modus or pc_modus or h4_mp)
        self.mp_slot.setVisible(self.geraet_modus)
        self.mp_slotlab.setVisible(self.geraet_modus)
        self.one.show()
        self.two.show()
        if self.geraet_modus:
            art = self.app.device.geraete_kal_art()
            # standardmaessig der zuletzt benutzte Platz der jeweiligen Art (jede Art hat ihren eigenen Platz)
            for wahl, spin in (("port", self.slot), ("messplatz", self.mp_slot)):
                letzter = self.app.device.geraete_kal_platz(wahl)
                if letzter is not None:
                    spin.setValue(letzter)
            pp, pm = self.app.device.geraete_kal_platz("port"), self.app.device.geraete_kal_platz("messplatz")
            aktiv = ("Stand: normale Kalibrierung " + (f"in Platz {pp}" if pp is not None else "noch nicht gemacht")
                     + ", Messplatz " + (f"in Platz {pm}" if pm is not None else "noch nicht gemacht") + ".")
            self.mp_text.setText(
                "\n\n".join(h + "\n" + t for h, t in EINFUEHRUNG[:3])
                + "\n\nSchraube das Messkabel an PORT 1. Dann geht es in drei Schritten: Klemmen offen, Klemmen "
                  "zusammen, 50-Ohm-Widerstand. Kalibriert wird immer der ganze Bereich des Geräts. Die Kalibrierung "
                  "kommt in den Speicherplatz, den du hier wählst. Nur dieser Platz wird überschrieben, deine normale "
                  "Kalibrierung und alle anderen Plätze bleiben erhalten. Wechselst du das Kabel, musst du den "
                  "Messplatz neu kalibrieren.\n\nBeim Messen schaltet SimpleVNA selbst um: Für Bauteile nimmt es "
                  "den Messplatz, für Antenne, Kabel und Filter die normale Kalibrierung.\n\n" + aktiv)
            self.mp_go.setEnabled(True)
            self.head.setText("Kalibrieren an den Anschlüssen des Geräts (mit dem Kalibriersatz)")
            self.text.setText(
                (message + "\n\n" if message else "")
                + f"Der {self.app.device.model()} rechnet die Kalibrierung selbst. SimpleVNA sagt dir Schritt für "
                "Schritt, was du anschließt, und stößt am Gerät den jeweiligen Schritt an. Das Gerät piept, wenn es "
                "zu messen beginnt, und ein zweites Mal, wenn es mit dem Schritt fertig ist. "
                "Bitte trotzdem warten, bis der Balken hier im Programm ganz durchgelaufen ist: Das Gerät braucht "
                "danach noch einen Moment, und wer zu früh weitermacht, bringt es durcheinander. "
                "Ein Schritt dauert bis zu 35 Sekunden. Kalibriert wird immer der ganze Bereich "
                "des Geräts mit der höchsten Punktzahl (beim SV4401A 50 kHz bis 4,4 GHz, 1001 Punkte), damit später "
                "keine Lücken entstehen.\n\nDie Kalibrierung kommt in den Speicherplatz, den du unten wählst. Nur "
                "dieser Platz wird überschrieben, die Messplatz-Kalibrierung und alle anderen Plätze bleiben erhalten. "
                "Beim Messen schaltet SimpleVNA selbst um: Antenne, Kabel und Filter nutzen diese Kalibrierung, "
                "Bauteile den Messplatz.")
            self.setup.show()
            self.wiring.hide()
            self.stop.hide()
            self.bar.setValue(0)
            self.go.setText("Kalibrieren starten")
            self.go.setEnabled(True)
            return
        if h4_mp:
            have = self.app.device.geraete_kal_platz("messplatz") is not None
            self.mp_text.setText(
                "\n\n".join(h + "\n" + t for h, t in EINFUEHRUNG[:3])
                + "\n\nSchraube das Messkabel an PORT 1. Dann geht es in drei Schritten: Klemmen offen, Klemmen "
                  "zusammen, 50-Ohm-Widerstand. Jeder Schritt dauert nur ein paar Sekunden. Der Messplatz gilt von "
                  "1 bis 30 MHz und kommt in den Speicherplatz 3 des Geräts. Deine Band-Kalibrierungen in den "
                  "Plätzen 0 bis 2 bleiben unberührt.\n\nBeim Messen schaltet SimpleVNA selbst um: Für Bauteile "
                  "nimmt es den Messplatz, für alles andere die passende Band-Kalibrierung. Wechselst du das Kabel, "
                  "musst du den Messplatz neu kalibrieren.\n\nStand: Messplatz "
                  + ("vorhanden." if have else "noch nicht gemacht."))
            self.mp_go.setEnabled(True)
        if self.app.connected and kal_im_geraet(self.app.device):
            self.head.setText("Dieses Gerät kalibrierst du am Gerät selbst")
            self.text.setText(
                (message + "\n\n" if message else "")
                + f"Der {self.app.device.model()} rechnet die Kalibrierung selbst und gibt dem Programm fertige Werte. "
                "Mach dort Load, Open und Short (für Filter auch Thru) über den ganzen Bereich, den du messen willst, "
                "und speichere sie am Gerät.\n\nAußerhalb dieses Bereichs liefert das Gerät keine Werte. "
                "Das Programm sagt dir dann Bescheid.")
            self.setup.hide()
            self.wiring.hide()
            self.stop.hide()
            self.bar.setValue(0)
            self.go.setText("Nur am Gerät möglich")
            self.go.setEnabled(False)
            return
        cal = self.app.cal
        if pc_modus:
            ser = self.app.device.serial
            vorhanden = {a: core.Calibration.load_safe(core.cal_path(ser, a)).valid for a in ("port", "messplatz")}
            self.mp_text.setText(
                "\n\n".join(h + "\n" + t for h, t in EINFUEHRUNG[:3])
                + "\n\nSchraube das Messkabel an PORT 1. Dann geht es in drei Schritten: Klemmen offen, Klemmen "
                  "zusammen, 50-Ohm-Widerstand. Der Frequenzbereich ist der, den du oben in der Auswahl "
                  "gewählt hast. Die Messplatz-Kalibrierung wird zusätzlich gespeichert, deine normale Kalibrierung "
                  "bleibt erhalten.\n\nBeim Messen schaltet SimpleVNA selbst um: Für Bauteile nimmt es den "
                  "Messplatz, für Antenne, Kabel und Filter die normale Kalibrierung. Wechselst du das Kabel, musst "
                  "du den Messplatz neu kalibrieren.\n\nStand: normale Kalibrierung "
                  + ("vorhanden" if vorhanden["port"] else "noch nicht gemacht") + ", Messplatz "
                  + ("vorhanden." if vorhanden["messplatz"] else "noch nicht gemacht."))
            self.mp_go.setEnabled(True)
        if cal.valid:
            self.head.setText("Kalibrierung ist vorhanden")
            what = "PORT 1 und PORT 2" if cal.two_port else "nur PORT 1"
            if cal.art == "messplatz":
                what = "den Messplatz (Messkabel mit Klemmen, nur PORT 1)"
            self.text.setText(message or f"Gültig für {what}, {fmt_freq(cal.freq[0])} bis {fmt_freq(cal.freq[-1])}.")
        else:
            self.head.setText("Noch nicht kalibriert")
            self.text.setText(message or "Du brauchst die Teile OFFEN, KURZSCHLUSS und DUMMYLOAD, "
                                         "für PORT 2 noch den Durchgang.")
        self.setup.show()
        self.wiring.hide()
        self.stop.hide()
        self.bar.setValue(0)
        self.go.setText("Neu kalibrieren" if cal.valid else "Kalibrieren starten")
        self.go.setEnabled(True)

    def count(self):
        if self.messplatz():
            return 3
        if self.geraet_modus:
            return 4 if self.two.isChecked() else 3
        return 5 if self.two.isChecked() else 3

    def show_step(self):
        self.plausch.stop()
        self.mp_card.hide()
        if self.messplatz():
            key, head, text = SCHRITTE[self.step]
            self.head.setText(f"Schritt {self.step + 1} von {self.count()}: {head}")
            self.text.setText(text + "\n\nDann auf „Messen“ drücken und warten, bis der Balken ganz durchgelaufen "
                                     "ist. Das Gerät piept zweimal, braucht danach aber noch einen Moment.")
            self.setup.hide()
            self.wiring.hide()
            self.bild.set(key)
            self.bild.show()
            self.stop.show()
            self.bar.setValue(0)
            self.go.setText("Messen")
            self.go.setEnabled(True)
            return
        _key, head, text = STEPS[self.sx()]
        self.bild.hide()
        self.head.setText(f"Schritt {self.step + 1} von {self.count()}: {head}")
        lang = ""
        if self.plan.currentData() in ("baender", "voll"):
            dauer = ("etwa 4 Minuten (am LiteVNA 64 gemessen, der letzte Schritt etwas länger)"
                     if self.plan.currentData() == "baender" else "mehrere Minuten")
            lang = (f"\n\nAchtung, dieser Schritt dauert lange: {dauer}. Prozentzahl und Balken zeigen, wie weit die "
                    "Messung ist. Solange der Balken vorangeht, funktioniert alles, auch wenn es sich so anfühlt, "
                    "als würde nichts passieren. Bitte nichts am Aufbau ändern, bis er ganz durch ist.")
        self.text.setText(text + lang + "\n\nDann auf „Messen“ drücken.")
        self.setup.hide()
        self.wiring.set(*{"open": ("OFFEN",), "short": ("KURZSCHLUSS",), "load": ("DUMMYLOAD",),
                          "isolation": ("DUMMYLOAD", "frei lassen"),
                          "through": ("Kabel zu PORT 2", "Kabel zu PORT 1")}[_key])
        self.wiring.show()
        self.stop.show()
        self.bar.setValue(0)
        self.go.setText("Messen")
        self.go.setEnabled(True)

    def next(self):
        if self.step < 0:
            if self.geraet_modus:
                # jede Art braucht ihren eigenen Platz, sonst wuerde die andere Kalibrierung ueberschrieben
                fremd = self.app.device.geraete_kal_platz("port" if self.mp_mode else "messplatz")
                if fremd is not None and fremd == (self.mp_slot if self.mp_mode else self.slot).value():
                    self.mp_mode = False
                    self.overview(f"⚠ Der Speicherplatz {fremd} gehört schon zur anderen Kalibrierung und würde "
                                  "überschrieben. Bitte einen anderen Platz wählen.")
                    return
            self.app.cancel()
            self.new = core.Calibration()
            self.app.device.doubt = 0
            self.step = 0
            self.show_step()
            return
        if self.geraet_modus or self.geraet_lauf:
            self.geraete_schritt()
            return
        key = STEPS[self.step][0]
        g = self.app.device.grenzen() if self.app.connected else None
        segments = core.plan_segments(self.plan.currentData(), g[1] if g else None)
        gesamt = sum(n for _a, _b, n in segments)
        self.go.setEnabled(False)
        self.go.setText("Misst …")
        if gesamt > 3000:   # lange Messung: etwas zum Lesen und Schmunzeln
            self.plausch.start()

        schritt = {"open": 1, "short": 2, "load": 3, "isolation": 3, "through": 4}.get(key, 0)

        def work(job):
            self.app.device.cal_step(schritt)
            freqs, values, extra = [], [], []
            fertig = 0
            for a, b, points in segments:
                got = core.sweep(self.app.device, a, b, points,
                                 lambda p, f=fertig, points=points: job.progress((f + p * points) / gesamt), job.cancelled)
                fertig += points
                if got is None:
                    return None
                freqs.append(got[0])
                values.append(got[2] if key in ("isolation", "through") else got[1])
                if key == "through":
                    extra.append(got[1])
            return (np.concatenate(freqs), np.concatenate(values),
                    np.concatenate(extra) if extra else None)

        self.app.run(work, self.measured, self.bar, self.show_step)

    def measured(self, data):
        self.plausch.stop()
        if data is None or self.step < 0:
            return
        if self.step == 0:
            self.new.device = self.app.device.serial
        elif self.new.device != self.app.device.serial:
            self.new = None
            self.overview("⚠ Während des Kalibrierens wurde der VNA gewechselt.")
            self.head.setText("Bitte noch einmal")
            return
        self.new.freq = data[0]
        setattr(self.new, STEPS[self.step][0], data[1])
        if data[2] is not None:
            self.new.thrurefl = data[2]
        if self.step == 2:
            problem = self.new.check()
            if problem:
                self.new = None
                self.overview("⚠ " + problem)
                self.head.setText("Bitte noch einmal")
                return
        self.step += 1
        if self.step < self.count():
            self.show_step()
            return
        self.app.device.cal_step(0)
        mp = self.messplatz()
        self.new.art = "messplatz" if mp else "port"
        self.new.std = dict(self.app.cal.std)
        self.new.kit = self.app.cal.kit
        self.app.cal = self.new
        self.new.save()
        self.app.update_status()
        self.overview("⚠ " + core.doubt_text(self.app.device.doubt, self.app.device.doubt_freqs) if self.app.device.doubt else "")
        self.head.setText("✔ Messplatz kalibriert" if mp else "✔ Fertig kalibriert")

    def abort(self):
        self.app.cancel()
        self.new = None
        try:
            self.app.device.cal_step(0)
        except Exception:
            pass
        self.overview()


def kal_im_geraet(dev):
    """True, wenn das Geraet die Kalibrierung selbst rechnet (fertige Werte), False bei PC-Kalibrierung."""
    return bool(getattr(dev, "kal_im_geraet", getattr(dev, "text_family", False)))


class Job(QtCore.QObject):
    """Messung im Hintergrund, damit das Fenster bedienbar bleibt."""

    step = QtCore.Signal(float)
    part = QtCore.Signal(object)
    done = QtCore.Signal(object, object)

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.stop = False
        self.thread = threading.Thread(target=self.main, daemon=True)

    def progress(self, p):
        self.step.emit(p)

    def cancelled(self):
        return self.stop

    def main(self):
        try:
            self.done.emit(self.work(self), None)
        except Exception as exc:  # Meldung in der Oberflaeche zeigen
            self.done.emit(None, exc)


class Main(QtWidgets.QMainWindow):
    def __init__(self, device=None, cal=None):
        super().__init__()
        self.setWindowTitle("SimpleVNA PC")
        self.setWindowIcon(logo.icon())
        self.setStyleSheet(T.stylesheet())
        self.device = device or core.Device()
        self.cal = cal if cal is not None else core.Calibration.load_safe()
        self.job = None
        self.connected = False
        self.flashing = False

        root = QtWidgets.QWidget()
        self.setCentralWidget(root)
        row = QtWidgets.QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        side = QtWidgets.QFrame()
        side.setObjectName("side")
        side.setFixedWidth(270)
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(14, 18, 14, 16)
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(12)
        mark = label()
        mark.setPixmap(logo.pixmap(46))
        names = QtWidgets.QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label(meta.NAME, "brand"))
        names.addWidget(label(f"Version {meta.VERSION} · {meta.CALL}", "sub"))
        head.addWidget(mark)
        head.addLayout(names, 1)
        sl.addLayout(head)
        sl.addSpacing(26)
        self.stack = QtWidgets.QStackedWidget()
        self.pages = [AntennaPage(self), CablePage(self), FilterPage(self), GuidePage(self), CalPage(self), BauPage(self), BauteilPage(self), ExpertPage(self),
                      DevicePage(self), LookPage(self), HelpPage(), AboutPage(), UpdatePage(self), GeraeteEinstellungenPage(self)]
        self.updates = self.pages[12]
        self.nav = QtWidgets.QButtonGroup(self)
        for i, (name, page) in enumerate(zip(
                ("Antenne prüfen", "Kabel prüfen", "Filter / Durchgang", "Assistenten", "Kalibrieren", "Bauen", "Bauteile", "Experte", "Gerät",
                 "Aussehen", "Verstehen", "Über SimpleVNA", "Firmware && Updates", "Gerät einstellen"), self.pages)):
            if isinstance(page, QtWidgets.QScrollArea):
                self.stack.addWidget(page)
            else:  # auf kleinen Bildschirmen rollen statt abschneiden
                area = QtWidgets.QScrollArea()
                area.setWidgetResizable(True)
                area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
                area.setWidget(page)
                self.stack.addWidget(area)
            b = button(name, lambda i=i: self.show_page(i), "nav", True)
            b.setIcon(chrome.icon(i))
            b.setIconSize(QtCore.QSize(20, 20))
            self.nav.addButton(b)   # Reihenfolge der Knoepfe = Reihenfolge der Seiten (viele Stellen zaehlen so)
        # Anzeige in Gruppen nach dem gemeinsamen Menuekonzept (gleiche Ordnung wie am Geraet):
        # jede Funktion steht an genau einer Stelle, Kalibrieren gehoert zu den Einstellungen
        # Antenne ist der Hauptpunkt (80 Prozent der Nutzer), steht ohne Gruppentitel ganz oben;
        # MESSEN ist alles, was nicht SWR und Resonanz der Antenne ist
        shown = ((None, (0,)), ("MESSEN", (1, 2, 6, 3)), ("EINSTELLUNGEN", (4, 8, 13, 9, 12)),
                 ("WERKZEUGE", (5, 7)), ("HILFE", (10, 11)))
        for group, members in shown:
            if group:
                head = QtWidgets.QHBoxLayout()
                head.setContentsMargins(0, 12, 0, 0)
                head.addWidget(label(group, "navgroup"))
                line = QtWidgets.QFrame()
                line.setObjectName("navline")
                line.setFixedHeight(1)
                head.addWidget(line, 1)
                sl.addLayout(head)
            for i in members:
                sl.addWidget(self.nav.buttons()[i])
        self.nav.buttons()[0].setChecked(True)
        self.nav.buttons()[13].setVisible(False)   # erst sichtbar mit LiteVNA 64 und Firmware ab V2.1
        sl.addStretch()
        self.hint = button("⬆ Neue Fassung verfügbar", lambda: self.nav.buttons()[12].click())
        self.hint.hide()
        sl.addWidget(self.hint)
        sl.addWidget(button("✉ Feedback senden", self.open_feedback))
        sl.addSpacing(6)
        self.updates.found.connect(self.hint.setVisible)
        # Anklicken fuehrt zur passenden Seite: Kalibrierung bzw. Geraet
        self.cal_state = klick_label(lambda: self.show_page(4), name="state", wrap=True)
        self.dev_state = klick_label(lambda: self.show_page(8), name="state", wrap=True)
        self.bestaetigt = False
        self.retry = button("Neu verbinden", lambda: self.connect_device())
        self.other = button("Anderes Gerät verbinden …", self.connect_other)
        sl.addWidget(self.cal_state)
        sl.addSpacing(6)
        sl.addWidget(self.dev_state)
        sl.addWidget(self.retry)
        sl.addWidget(self.other)
        # Seitenleiste rollt auf kleinen Bildschirmen (z. B. 1366x768), statt das Fenster zu sprengen
        side_area = QtWidgets.QScrollArea()
        side_area.setWidgetResizable(True)
        side_area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        side_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_area.setWidget(side)
        side_area.setFixedWidth(270)
        side.setFixedWidth(270)
        side.setMinimumHeight(0)
        row.addWidget(side_area)
        row.addWidget(self.stack, 1)
        self.update_status()
        self.seen = True  # beim Start verbindet main() selbst
        self.ticks = 0
        self.watcher = QtCore.QTimer(self)
        self.watcher.timeout.connect(self.watch)
        self.watcher.start(2000)

    def open_feedback(self):
        self.feedback = feedback.Dialog(self)
        self.feedback.show()

    def explain(self, key):
        title = {"antenne": "Antenne prüfen", "kabel": "Kabel prüfen", "filter": "Filter und Durchgang",
                 "experte": "Experte", "kalibrieren": "Kalibrieren"}[key]
        self.dialog = text_window(self, title, texts.PAGE[key])

    def apply_theme(self):
        self.setStyleSheet(T.stylesheet())
        self.update_status()
        for i, b in enumerate(self.nav.buttons()):
            b.setIcon(chrome.icon(i))
        for window in QtWidgets.QApplication.topLevelWidgets():
            if window.isVisible():
                chrome.title_bar(window)
        for page in self.pages[:3]:
            r = page.result
            if hasattr(r, "level"):
                r.verdict.setStyleSheet(f"font-size:{T.size + 7}pt; font-weight:700; color:{T.level(r.level)};")
            page.wiring.update()
        for w in self.findChildren(QtWidgets.QWidget):
            w.update()

    def kal_verlassen_fragen(self):
        """Während des Kalibrierens woandershin geklickt: nachfragen, True = wirklich wechseln."""
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle("Kalibrierung läuft")
        box.setText("Die Kalibrierung läuft noch.")
        box.setInformativeText(
            "Wenn du jetzt die Seite wechselst, wird sie abgebrochen und die bisher gemessenen Schritte gehen verloren. "
            "Das Messen dauert dann wieder von vorn.")
        bleiben = box.addButton("Hier bleiben", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Trotzdem wechseln und abbrechen", QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(bleiben)
        box.exec()
        return box.clickedButton() is not bleiben

    def show_page(self, i):
        if self.flashing:
            return
        if self.stack.currentIndex() == 4 and i != 4:
            cal = self.pages[4]
            if (cal.step >= 0 or cal.geraet_lauf) and not self.kal_verlassen_fragen():
                self.nav.buttons()[4].setChecked(True)   # Menüpunkt bleibt auf Kalibrieren
                return
        self.cancel()
        if self.stack.currentIndex() == 4:
            self.pages[4].abort()
        self.stack.setCurrentIndex(i)
        if i == 4 and self.pages[4].step < 0:
            self.pages[4].overview()  # richtet sich nach dem jetzt angeschlossenen Gerät
        if i == 8 and self.connected:
            self.pages[8].query(quiet=True)  # Zustand gleich beim Öffnen abfragen
        if self.pc_kal_anpassen():
            self.update_status()
        art = self.wunsch_kal()
        if art and self.device.geraete_kal_art() != art:
            # Bauteile: Messplatz-Kalibrierung, alles andere (Antenne, Kabel, Filter ...): normale Kalibrierung
            self.cal_state.setText("● Schalte Kalibrierung um …")
            self.run(lambda job: self.device.geraete_kal_umschalten(art), lambda _r: self.update_status(),
                     None, self.update_status)

    def geraete_grenzen_anwenden(self):
        """Frequenzfelder der Messseiten auf das begrenzen, was das verbundene Gerät kann (ohne Gerät: wie gebaut).
        Die Bau-Seite rechnet nur und bleibt frei. Die eigentliche Sperre sitzt in core (bereich_anpassen)."""
        grenzen = self.device.grenzen() if self.connected else None
        if grenzen == getattr(self, "_grenzen_jetzt", "x"):
            return
        self._grenzen_jetzt = grenzen
        for page in self.pages:
            if isinstance(page, BauPage):
                continue
            for sp in page.findChildren(QtWidgets.QDoubleSpinBox):
                if sp.suffix() != " MHz":
                    continue
                orig = sp.property("bereich_gebaut")
                if orig is None:
                    orig = (sp.minimum(), sp.maximum())
                    sp.setProperty("bereich_gebaut", orig)
                lo, hi = orig
                if grenzen is not None:
                    if lo > 0:  # 0 steht für „Bandmitte“ o. Ä. und bleibt
                        lo = min(max(lo, grenzen[0] / 1e6), hi)
                    hi = max(min(hi, grenzen[1] / 1e6), lo)
                sp.setRange(lo, hi)

    def update_status(self):
        self.geraete_grenzen_anwenden()
        ports = "PORT 1 + 2" if self.cal.two_port else "PORT 1"
        if self.cal.art == "messplatz":
            ports = "Messplatz"
        Wiring.geraet = "LiteVNA"
        if self.connected:
            e = self.device.erkennung
            if self.device.text_family and e is not None and len(e.kandidaten) == 1:
                Wiring.geraet = e.kandidaten[0].name.replace("Sysjoint ", "")
            else:
                Wiring.geraet = getattr(self.device.vna, "name", "") or "LiteVNA"
        if self.connected and kal_im_geraet(self.device):
            hinweis = getattr(self.device, "bereich_hinweis", "")
            if hinweis and "weiter reicht" in hinweis:  # auf das gekürzt, was die Hardware kann
                self.cal_state.setText("● Bereich auf das Gerät gekürzt")
                self.cal_state.setStyleSheet(f"color:{T.warn};")
                self.cal_state.setToolTip(hinweis)
            elif hinweis:   # die letzte Messung wurde auf den kalibrierten Bereich des Geräts gekürzt
                self.cal_state.setText("● Nur Teilbereich kalibriert")
                self.cal_state.setStyleSheet(f"color:{T.warn};")
                self.cal_state.setToolTip(hinweis + "\nAm Gerät den ganzen gewünschten Bereich kalibrieren.")
            elif self.device.geraete_kal_moeglich() and self.device.geraete_kal_art() == "":
                self.cal_state.setText("● Bitte über SimpleVNA kalibrieren")
                self.cal_state.setStyleSheet(f"color:{T.warn};")
                self.cal_state.setToolTip(
                    "Dieses Gerät wurde noch nicht mit SimpleVNA kalibriert. Was am Gerät vorher eingestellt oder "
                    "kalibriert wurde, kennt das Programm nicht. Nur eine Kalibrierung über „Kalibrieren“ stellt "
                    "sicher, dass die Messwerte stimmen.")
            else:
                kal_info = ""
                if self.device.geraete_kal_moeglich():
                    p, m = self.device.geraete_kal_platz("port"), self.device.geraete_kal_platz("messplatz")
                    kal_info = ("Normale Kalibrierung (Antenne, Kabel, Filter): "
                                + (f"Speicherplatz {p}" if p is not None else "noch nicht gemacht")
                                + "\nMessplatz (Bauteile mit Messkabel): "
                                + (f"Speicherplatz {m}" if m is not None else "noch nicht gemacht")
                                + "\nSimpleVNA schaltet beim Messen selbst auf die passende um.\n\n")
                    if self.device.geraete_kal_art() == "messplatz":
                        self.cal_state.setText("● Messplatz-Kalibrierung aktiv")
                    else:
                        self.cal_state.setText("● Normale Kalibrierung aktiv")
                elif self.device.geraete_mp_h4() and self.device.geraete_kal_art() == "messplatz":
                    self.cal_state.setText("● Messplatz-Kalibrierung aktiv")
                else:
                    self.cal_state.setText("● Kalibrierung am Gerät")
                self.cal_state.setStyleSheet(f"color:{T.accent};")
                e = self.device.erkennung
                if e is not None and e.profil is not None and e.profil.key == "sv4401a":
                    # der SV4401A verrät seinen kalibrierten Bereich nicht und liefert außerhalb falsche Zahlen
                    self.cal_state.setToolTip(kal_info +
                        "Dieses Gerät sagt nicht, in welchem Frequenzbereich es kalibriert ist. Außerhalb davon "
                        "liefert es falsche Werte, ohne das zu melden. Miss nur in dem Bereich, den du am Gerät "
                        "kalibriert hast (Anzeige oben am Gerät), oder kalibriere am Gerät 50 kHz bis 4,4 GHz.")
                else:
                    self.cal_state.setToolTip("")
        elif self.cal.phase_alt:
            self.cal_state.setText("● Bitte neu kalibrieren (neue Firmware)")
            self.cal_state.setStyleSheet(f"color:{T.warn};")
        elif self.cal.valid and not self.connected:
            self.cal_state.setText("● Kalibrierung gespeichert")
            self.cal_state.setStyleSheet(f"color:{T.dim};")
        elif self.cal.valid and self.cal.device and self.cal.device == self.device.serial:
            self.cal_state.setText(f"● Kalibriert ({ports})")
            self.cal_state.setStyleSheet(f"color:{T.accent};")
        elif self.cal.valid:
            self.cal_state.setText(f"● Kalibriert, Gerät unbekannt")
            self.cal_state.setStyleSheet(f"color:{T.warn};")
        else:
            self.cal_state.setText("● Nicht kalibriert")
            self.cal_state.setStyleSheet(f"color:{T.warn};")
        if self.connected and getattr(self, "_zustand_port", None) != self.device.port:
            # einmal pro Verbindung den Zustand fuer die Seite "Gerät" holen (leise, ohne Fehlerfenster)
            self._zustand_port = self.device.port
            QtCore.QTimer.singleShot(500, lambda: self.pages[8].query(quiet=True) if self.connected and not self.job else None)
            QtCore.QTimer.singleShot(900, self.geraeteseite_pruefen)
        elif not self.connected:
            self._zustand_port = None
            self.geraeteseite_pruefen()
        if self.connected:
            self.dev_state.setText(f"● {self.device_label()} ({self.device.port})")
            self.dev_state.setStyleSheet(f"color:{T.accent};")
        else:
            self.dev_state.setText("● Kein Gerät")
            self.dev_state.setStyleSheet(f"color:{T.bad};")
        self.retry.setVisible(not self.connected)
        try:
            anderes = bool(core.present_andere())
        except Exception:  # Anschlussliste nicht lesbar
            anderes = False
        self.other.setVisible(not self.connected and anderes)

    def geraeteseite_pruefen(self):
        """„Gerät einstellen“ gibt es nur mit LiteVNA 64 und SimpleVNA-Firmware ab V2.1."""
        from . import geraeteeinstellungen
        knopf = self.nav.buttons()[13]
        ok = False
        if self.connected and not self.job and not self.updates.locked:
            try:
                ok = geraeteeinstellungen.kann(self.device)
            except Exception:
                ok = False
        elif self.connected:
            ok = knopf.isVisible()
        if knopf.isVisible() and not ok:
            self.pages[13].zuruecksetzen()
            if self.stack.currentIndex() == 13:
                self.nav.buttons()[0].click()
        knopf.setVisible(ok)

    def device_label(self):
        """Wie das Gerät in der Seitenleiste heißt: Name, Sicherheit der Erkennung, Prüfstatus."""
        e = self.device.erkennung
        if e is None or not e.kandidaten:
            return "Gerät verbunden"
        if len(e.kandidaten) > 1:
            if all(p.protokoll == "v2" for p in e.kandidaten):
                return "NanoVNA V2 verbunden (Modell nicht sicher)"
            return "LiteVNA verbunden (Modell nicht sicher)"
        p = e.kandidaten[0]
        text = f"{p.name} verbunden"
        art = self.device.firmware_art()
        if art:
            text += {"simplevna": " · SimpleVNA-Firmware", "dipstick": " · DipStick-Firmware", "original": " · Original-Firmware"}[art]
        if not p.geprueft:
            text += " · Beta, noch nicht geprüft"
        return text

    # --- Hintergrundarbeit ----------------------------------------------
    def busy(self):
        return self.job is not None

    def cancel(self):
        if self.job:
            self.job.stop = True

    def run(self, work, done, bar=None, failed=None, preview=None, quiet=False):
        if self.updates.locked:  # der Anschluss gehoert gerade dem Flasher
            if failed:
                failed()
            return
        if self.job:  # das laufende Haeppchen zuerst beenden lassen
            self.job.stop = True
            QtCore.QTimer.singleShot(150, lambda: self.run(work, done, bar, failed, preview, quiet))
            return

        self.pc_kal_anpassen()

        def task(job):
            if not self.connected:
                self.device.connect()
                self.connected = True
                if core.cal_for(self.cal, self.device.serial) is not None:
                    raise core.OtherDevice()  # erst die richtige Kalibrierung laden
                self.pc_kal_anpassen()
            art = self.wunsch_kal()
            if art:  # vor jeder Messung die zur Seite passende Kalibrierung im Gerät einschalten
                self.device.geraete_kal_umschalten(art)
            return work(job)

        job = Job(task)
        self.job = job
        if bar:
            bar.setValue(0)
            job.step.connect(lambda p: bar.setValue(int(p * 1000)), Qt.ConnectionType.QueuedConnection)

        def finished(result, error):
            self.job = None
            if bar:
                bar.setValue(0)
            if isinstance(error, core.OtherDevice):
                self.switch_calibration()
                if failed:
                    failed()
                else:  # nur verbinden: jetzt noch einmal, mit der passenden Kalibrierung
                    self.run(work, done, bar, failed, preview, quiet)
                return
            if isinstance(error, core.NichtUnterstuetzt):  # nur diese Funktion fehlt, die Verbindung bleibt
                self.update_status()
                if failed:
                    failed()
                if not quiet:
                    self.problem(error)
                return
            if error is not None:
                self.connected = False
                self.device.close()
                self.update_status()
                if failed:
                    failed()
                if isinstance(error, core.BootloaderGeraet):   # keine Fehlermeldung: zur Firmware-Seite
                    self.bootloader_melden(self.device.port or "")
                    return
                if not quiet:
                    self.problem(error)
                return
            self.update_status()
            done(None if job.stop else result)

        if preview:
            job.part.connect(lambda d: None if job.stop or self.job is not job else preview(*d),
                             Qt.ConnectionType.QueuedConnection)
        job.done.connect(finished, Qt.ConnectionType.QueuedConnection)
        job.thread.start()

    def kal_deckt(self, start, stop):
        """True, wenn der Bereich kalibriert ist. Geraete mit eigener Kalibrierung (NanoVNA-Familie) melden
        einen unkalibrierten Bereich selbst beim Messen, die PC-Kalibrierung zaehlt dort nicht."""
        if self.connected and kal_im_geraet(self.device):
            return True
        return self.cal.covers(start, stop)

    def wunsch_kal(self):
        """Welche Geraete-Kalibrierung die aktuelle Seite braucht: "messplatz" (Bauteile), "port" (alles andere) oder
        "" (Kalibrierseite, kein Geraet mit gefuehrter Kalibrierung oder diese Art noch nicht gemacht)."""
        try:
            i = self.stack.currentIndex()
            if i == 4 or not self.connected:
                return ""
            art = "messplatz" if isinstance(self.pages[i], BauteilPage) else "port"
            if self.device.geraete_mp_h4():  # H4: Band-Kalibrierung waehlt das Programm selbst, nur Messplatz ist Zustand
                return "messplatz" if art == "messplatz" and self.device.geraete_kal_platz("messplatz") is not None else "port"
            if not self.device.geraete_kal_moeglich():
                return ""
            return art if self.device.geraete_kal_platz(art) is not None else ""
        except Exception:
            return ""

    def pc_wunsch(self):
        """Welche PC-Kalibrierung die aktuelle Seite braucht (Geraete ohne eigene Kalibrierung, z. B. LiteVNA):
        "messplatz" fuer Bauteile, "port" fuer alles andere, "" auf der Kalibrierseite."""
        try:
            i = self.stack.currentIndex()
            if i == 4 or not self.connected or kal_im_geraet(self.device):
                return ""
            return "messplatz" if isinstance(self.pages[i], BauteilPage) else "port"
        except Exception:
            return ""

    def pc_kal_anpassen(self):
        """Schaltet die geladene PC-Kalibrierung auf die um, die zur Seite passt (nur wenn es sie gibt).
        Gibt True zurueck, wenn umgeschaltet wurde."""
        art = self.pc_wunsch()
        serial = self.device.serial if self.connected else ""
        if not art or not serial or self.cal.art == art:
            return False
        new = core.Calibration.load_safe(core.cal_path(serial, art))
        if not new.valid or (new.device and new.device != serial):
            return False
        new.art = art
        self.cal = new
        return True

    def switch_calibration(self):
        new = core.cal_for(self.cal, self.device.serial)
        if new is None:
            return
        self.cal = new
        self.update_status()
        self.pages[4].overview()
        self.hinweis = ("Anderer VNA erkannt.\n\nFür dieses Gerät ist schon eine Kalibrierung gespeichert. Sie wurde "
                        "geladen." if new.valid else
                        "Anderer VNA erkannt.\n\nFür dieses Gerät gibt es noch keine Kalibrierung. Bitte unter "
                        "„Kalibrieren“ neu messen. Die Werte des anderen Geräts bleiben gespeichert.")
        QtWidgets.QMessageBox.information(self, "SimpleVNA PC", self.hinweis)

    def watch(self):
        """Merkt, wenn ein VNA abgezogen oder angesteckt wird."""
        if self.updates.locked or self.job:
            return
        found = core.present()
        self.ticks += 1
        if self.connected and self.device.text_family:  # Gerät der NanoVNA-Familie: nur das Abziehen merken
            if self.device.port not in core.present_andere():
                self.connected = False
                self.device.close()
                self.update_status()
            return
        if self.connected and self.device.port in found and not self.device.text_family and self.ticks % 2 == 0:
            if self.geraet_stumm():   # Anschluss ist noch da, das Geraet antwortet aber nicht mehr (zum Beispiel im Bootloader)
                self.connected = False
                self.device.close()
                self.update_status()
                self.boot_geprueft = set()
                return
        if self.connected and self.device.port not in found:
            self.connected = False
            self.device.close()
            self.update_status()
        elif self.connected and found[self.device.port] != self.device.serial:
            self.connected = False
            self.device.close()
            self.connect_device(quiet=True)
        elif not self.connected and found and (not self.seen or self.ticks % 3 == 0):
            self.connect_device(quiet=True)  # auch spaeter noch einmal versuchen
        if not self.connected and found:
            self.bootloader_pruefen(found)
        else:
            self.boot_geprueft = set()
        self.seen = bool(found)

    boot_geprueft = frozenset()
    stumm_zaehler = 0

    def geraet_stumm(self):
        """True, wenn das Geraet zweimal hintereinander nicht auf eine einfache Registerabfrage antwortet
        oder im Bootloader wartet (Kennung 0xFF)."""
        try:
            stumm = self.device._ask(bytes((0x10, 0xF3)), 1, 0.3)[0] == 0xFF
        except Exception:
            stumm = True
        self.stumm_zaehler = self.stumm_zaehler + 1 if stumm else 0
        return self.stumm_zaehler >= 2

    def bootloader_pruefen(self, found):
        """Ein VNA, der im Bootloader wartet (kein Messgeraet), wird erkannt: Programm springt zur Firmware-Seite."""
        neu = [p for p in found if p not in self.boot_geprueft]
        if not neu or self.ticks % 2:   # erst nach einem Moment, wenn das normale Verbinden durch ist
            return
        self.boot_geprueft = set(self.boot_geprueft) | set(neu)
        for port in neu:
            info = flasher._probe_v2(port)   # oeffnet den Anschluss kurz, aendert nichts am Geraet
            if info and info["mode"] == "bootloader":
                self.bootloader_melden(port)
                return

    def bootloader_melden(self, port):
        self.nav.buttons()[12].click()
        wo = f"an {port} " if port else ""
        self.updates.status.setText(
            f"Gerät {wo}wartet im Bootloader (schwarzer Bildschirm). Es ist bereit zum Aufspielen: "
            "oben den Haken setzen, dann die gewünschte Firmware aufspielen. Zurück zum Messen: Gerät aus- und wieder einschalten.")

    def connect_device(self, quiet=False):
        if self.updates.locked or self.job or self.connected:  # laeuft schon oder ist schon verbunden: nichts doppelt oeffnen
            if self.connected and not quiet:
                self.update_status()
            return
        self.dev_state.setText("Verbinde …")

        def read(_job):
            text = self.device.firmware_text()
            if T.uhr_sync:   # Uhr des Geräts auf PC-Zeit (nur SimpleVNA-Firmware, nur wenn sie abweicht)
                self.device.uhr_abgleichen(text)
            return text

        def got(text):
            if text is not None:
                self.updates.set_device(text)

        self.run(read, got, quiet=quiet)

    def connect_other(self):
        """Gerät der NanoVNA-Familie verbinden. Nur nach sicherer Erkennung oder nach Bestätigung durch den Nutzer."""
        if self.updates.locked or self.job:
            return
        if not core.present_andere():
            return
        self.dev_state.setText("Verbinde …")

        def task(job):
            self.device.connect(bestaetigt=self.bestaetigt)
            self.connected = True
            return ""

        # eigener Lauf, damit NeedsConfirm nicht als Fehlermeldung erscheint
        job = Job(task)
        self.job = job

        def finished(result, error):
            self.job = None
            if isinstance(error, core.NeedsConfirm):
                self.update_status()
                self.ask_confirm(error.erkennung)
                return
            if error is not None:
                self.connected = False
                self.device.close()
                self.update_status()
                self.problem(error)
                return
            self.bestaetigt = False
            self.update_status()
            self.hinweis = (f"{self.device_label()}.\n\nDas Gerät rechnet die Kalibrierung selbst. "
                            "Bitte am Gerät kalibrieren. Die Kalibrierung von SimpleVNA wird hier nicht verwendet.")
            QtWidgets.QMessageBox.information(self, "SimpleVNA PC", self.hinweis)

        job.done.connect(finished, Qt.ConnectionType.QueuedConnection)
        job.thread.start()

    def ask_confirm(self, erkennung):
        """Gerät nicht sicher erkannt: Nutzer muss es ausdrücklich bestätigen."""
        names = ", ".join(p.name for p in erkennung.kandidaten) or "unbekannt"
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("SimpleVNA PC")
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setText(f"Dieses Gerät konnte nicht sicher erkannt werden.\n\nMöglich: {names}.\n{erkennung.grund}\n\n"
                    "Diese Geräte sind noch nicht von uns geprüft (Beta). Verbinden ist nur lesend und ändert nichts "
                    "am Gerät. Trotzdem nur verbinden, wenn du sicher bist, welches Gerät es ist.")
        check = QtWidgets.QCheckBox("Ich bin sicher, dass es eines dieser Geräte ist")
        box.setCheckBox(check)
        ok = box.addButton("Verbinden", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Abbrechen", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        ok.setEnabled(False)
        check.toggled.connect(ok.setEnabled)
        box.exec()
        if box.clickedButton() is ok and check.isChecked():
            self.bestaetigt = True
            self.connect_other()

    def problem(self, error):
        text = str(error)
        if "PermissionError" in text or "Zugriff" in text or "could not open" in text:
            text = ("Der Anschluss ist belegt.\n\nIst NanoVNA-Saver noch geöffnet? "
                    "Bitte dort schließen und dann „Neu verbinden“ drücken.")
        self.last_error = text
        QtWidgets.QMessageBox.warning(self, "SimpleVNA PC", text)

    def closeEvent(self, event):
        if self.flashing:
            QtWidgets.QMessageBox.information(self, "SimpleVNA PC", "Die Firmware wird gerade geschrieben. Bitte warten.")
            event.ignore()
            return
        self.cancel()
        if self.job:
            self.job.thread.join(5)
        self.device.close()
        self.save_window()
        event.accept()

    def save_window(self):
        """Position, Groesse, Monitor und Vollbild-Zustand merken (gleich auf Windows, Linux und Mac)."""
        try:
            data = bytes(self.saveGeometry().toBase64()).decode("ascii")
            (core.data_dir() / "fenster.json").write_text(json.dumps({"geometry": data}), encoding="utf-8")
        except (OSError, ValueError):
            pass

    def restore_window(self):
        """Fenster wie beim letzten Schliessen oeffnen. Gibt False zurueck, wenn nichts gespeichert ist."""
        try:
            data = json.loads((core.data_dir() / "fenster.json").read_text(encoding="utf-8"))["geometry"]
            return bool(self.restoreGeometry(QtCore.QByteArray.fromBase64(data.encode("ascii"))))
        except (OSError, ValueError, KeyError, AttributeError):
            return False


class RadAusserFokus(QtCore.QObject):
    """Das Mausrad ändert Zahlenfelder und Auswahllisten nur noch, wenn man vorher hineingeklickt hat. Sonst verstellt
    man beim Scrollen über die Seite unbemerkt Werte."""

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Type.Wheel and isinstance(
                obj, (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)) and not obj.hasFocus():
            event.ignore()
            return True
        return False


def main():
    T.load()
    core.load_bands()
    advice.load_own()
    app = QtWidgets.QApplication(sys.argv)
    deutsch = QtCore.QLocale(QtCore.QLocale.German, QtCore.QLocale.Germany)
    deutsch.setNumberOptions(QtCore.QLocale.OmitGroupSeparator)
    QtCore.QLocale.setDefault(deutsch)
    app.setStyle("Fusion")
    rad = RadAusserFokus(app)
    app.installEventFilter(rad)
    app.setWindowIcon(logo.icon())
    if sys.platform == "win32":  # eigenes Symbol in der Taskleiste
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DO1ANB.EasyVNA")
    translator = QtCore.QTranslator(app)
    if translator.load("qtbase_de", QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    bars = chrome.TitleBars(app)
    app.installEventFilter(bars)
    window = Main()
    if window.restore_window():
        window.show()          # restoreGeometry stellt auch "maximiert" und den Monitor wieder her
    else:
        window.resize(1400, 860)
        window.showMaximized()
    QtCore.QTimer.singleShot(200, window.connect_device)
    # Nach einer Selbst-Aktualisierung (Linux/Pi/Mac): die alte Fassung erst entfernen, wenn die neue laeuft
    QtCore.QTimer.singleShot(5000, update.alte_fassung_aufraeumen)
    def start_check():
        if update.auto_enabled():
            window.updates.check(True)

    def first_hint():  # einmaliger Hinweis, bevor die erste Update-Pruefung losgeht
        from . import datenschutz
        box = QtWidgets.QMessageBox(window)
        box.setWindowTitle("Hinweis zum Start")
        box.setText("SimpleVNA schaut beim Start bei GitHub nach, ob es eine neue Fassung gibt. "
                    "Dabei sieht GitHub deine IP-Adresse. Es werden keine Messungen und keine "
                    "persönlichen Daten gesendet.\n\nDu kannst das jederzeit auf der Seite "
                    "\"Firmware && Updates\" abschalten.".replace("&&", "&"))
        ok = box.addButton("Verstanden", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        off = box.addButton("Abschalten", QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        more = box.addButton("Datenschutz lesen", QtWidgets.QMessageBox.ButtonRole.HelpRole)
        box.exec()
        if box.clickedButton() is more:
            text_window(window, "Datenschutz", datenschutz.TEXT)
            box.exec()
        if box.clickedButton() is off:
            update.set_auto(False)
        update.set_hint_seen()
        start_check()

    if update.hint_seen():
        QtCore.QTimer.singleShot(1500, start_check)
    else:
        QtCore.QTimer.singleShot(1200, first_hint)
    app.exec()
