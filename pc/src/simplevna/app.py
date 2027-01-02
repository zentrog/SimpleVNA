"""SimpleVNA PC - Antenne, Kabel, Filter messen, ohne VNA-Vorwissen."""
from .i18n import _t

import ctypes
import json
import os
import sys
import threading
import time

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from . import speichern
from PySide6.QtCore import Qt

from . import advice, cables, chrome, core, flasher, i18n, logo, meta, sprachwahl, texts, update
from .baupage import BauPage
from .bauteilpage import BauteilPage
from .expert import ExpertPage
from .guidepage import GuidePage
from .messplatzpage import Anschluss, EINFUEHRUNG, SCHRITTE
from .geraeteeinstellungen import GeraeteEinstellungenPage
from .pages import AboutPage, DevicePage, HelpPage, LookPage
from . import feedback, telemetrie, tone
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

    _t("""Bild: was wird wo angeschlossen.""")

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
        for n, (name, what) in enumerate(((_t("PORT 1"), self.port1), (_t("PORT 2"), self.port2))):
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
        self.verdict.setStyleSheet(_t('font-size:{0}pt; font-weight:700; color:{1};').format(T.size + 7, T.level(level)))
        self.empty_layout(self.grid)
        self.empty_layout(self.steps)
        if steps:
            title = label(_t("Das kannst du tun"), "section")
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
            self.zurueck = button(_t("← Zurück zur Gesamtansicht"), back)
            self.zurueck.setVisible(False)
            self.grid.addWidget(self.zurueck)
            self.grid.addSpacing(6)
        zeilen = []

        def link(k, text, farbe):   # ganze Zeile anklickbar, ohne Unterstreichung
            return _t("<a href='{0}' style='text-decoration:none;color:{1}'>{2}</a>").format(k, farbe, text)

        for k, (name, swr, hz, zusatz) in enumerate(rows):
            if swr is None:
                zeilen.append(_t("<tr><td style='padding:3px 12px 3px 0'>{0}</td><td colspan='3' style='color:{1}'>{2}</td></tr>").format(link(k, '<b>' + name + '</b>', T.text), T.dim, zusatz))
                continue
            stufe = 0 if swr <= 2 else 1 if swr <= 3 else 2
            voll = max(1, min(5, round(5 - (min(swr, 3.0) - 1) * 2)))
            quadrate = "■" * voll + _t("<span style='color:%s'>%s</span>") % (T.line, "■" * (5 - voll))
            zeilen.append(_t("<tr><td style='padding:3px 12px 3px 0'>{0}</td><td style='letter-spacing:2px'>{1}</td><td style='padding-left:12px'>{2}</td><td style='padding-left:12px'>{3}</td></tr>").format(link(k, '<b>' + name + '</b>', T.text), link(k, quadrate, T.level(stufe)), link(k, '<b>' + core.swr_text(swr) + '</b>', T.text), link(k, fmt_freq(hz) + zusatz, T.dim)))
        tab = label(_t("<table cellspacing='0'>") + "".join(zeilen) + "</table>", wrap=True)
        tab.setTextFormat(Qt.TextFormat.RichText)
        tab.setOpenExternalLinks(False)
        if pick is not None:
            tab.linkActivated.connect(lambda h: pick(int(h)))
            tab.setToolTip(_t("Klicken zeigt nur dieses Band im Diagramm"))
        self.grid.addWidget(tab)
        self.grid.addSpacing(10)
        self.grid.addWidget(label(hint, wrap=True))

    def reset(self):
        self.show_result(_t("So gehts"), 0, [], self.intro)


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
        head.addWidget(button(_t("Was passiert hier?"), lambda: app.explain(self.key)))
        head.addSpacing(84)   # rechts oben schweben die Sprachflaggen: dort darf kein Knopf liegen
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
        self.go = button(_t("Messen"), self.toggle_once, "go")
        self.live = button(_t("Dauermessen"), self.toggle_live, checkable=True)
        self.btn_image = button(_t("Bild speichern"), self.save_image)
        self.btn_file = button(_t("Messdaten speichern"), self.save_data)
        self.btn_report = button(_t("Protokoll speichern"), self.save_report)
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
        for text, value in ((_t("Von"), lo), (_t("bis"), hi)):
            sp = Zahlenfeld()
            sp.setRange(0.5, 6300)
            sp.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
            sp.setDecimals(3)
            sp.setSuffix(_t(" MHz"))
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
            self.note.setText(_t("Die obere Frequenz muss über der unteren liegen."))
            self.live.setChecked(False)
            return
        if not self.app.kal_deckt(start, stop):
            self.note.setText(_t("⚠ Für diesen Bereich ist nicht kalibriert – die Werte sind nur grobe Anhaltspunkte. "
                              "Links auf „Kalibrieren“ gehen."))
        else:
            self.note.setText("")
        self.note.setStyleSheet(f"color:{T.warn};")
        self.go.setText(_t("Abbrechen"))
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
        self.go.setText(_t("Messen"))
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
        self.go.setText(_t("Messen"))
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
        name = _t("Messung") + f"_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
        path, _ = speichern.speichern_dialog(self, _t("Bild speichern"), name, "PNG-Bild (*.png);;JPG-Bild (*.jpg *.jpeg)")
        if path:
            self.grab().save(path)

    def save_report(self):
        from . import protokoll
        last = getattr(self.result, "last", None)
        if not self.data or not last:
            return
        verdict, _level, rows, hint, steps = last
        name = _t("Protokoll") + f"_{time.strftime('%Y-%m-%d_%H-%M-%S')}.html"
        path, _ = speichern.speichern_dialog(self, _t("Protokoll speichern"), name, "Webseite (*.html)")
        if not path:
            return
        buf = QtCore.QBuffer()
        buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        self.chart.grab().save(buf, "PNG")
        try:
            geraet = self.app.device.firmware_text() if self.app.connected else ""
            e = self.app.device.erkennung if self.app.connected else None
            if geraet and e is not None and len(e.kandidaten) == 1 and e.kandidaten[0].name not in geraet:
                geraet = _t('{0}, Firmware {1}').format(e.kandidaten[0].name, geraet)
        except Exception:
            geraet = ""
        cal = self.app.cal_state.text().lstrip("●? ").strip()
        text = protokoll.erzeuge(self.title, meta.VERSION, geraet, cal, verdict, rows, hint, steps, bytes(buf.data()))
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            QtWidgets.QMessageBox.warning(self, _t("Protokoll"), _t('Das hat nicht geklappt: {0}').format(exc))

    def save_data(self):
        two = isinstance(self, FilterPage)
        ext = "s2p" if two else "s1p"
        name = _t('Messung_{0}.{1}').format(time.strftime('%Y-%m-%d_%H-%M-%S'), ext)
        path, _ = speichern.speichern_dialog(self, _t("Messdaten speichern"), name, _t('Touchstone (*.{0})').format(ext))
        if path:
            f, s11, s21 = self.data
            core.touchstone(path, f, s11, s21 if two else None)


class AntennaPage(Page):
    key = "antenne"
    title = _t("Antenne prüfen")
    steps = (
             _t("1.  Ist die Antenne noch am Funkgerät? Dann das Antennenkabel vom Funkgerät abziehen und das Funkgerät "
             "AUSSCHALTEN (am besten Akku oder Netzteil ab), sodass es nicht senden kann. Sendeleistung zerstört das Messgerät sofort.\n"
             "2.  Das Antennenkabel an PORT 1 des Messgeräts schrauben (das ist der Anschluss, der auch beim Kalibrieren benutzt wurde).\n"
             "3.  Dein Band anklicken, deine Antennenart wählen und unten auf „Messen“ drücken.\n")
             )
    ports = (_t("Antennenkabel → Antenne"),)
    intro = (_t("Wähle dein Band und drücke „Messen“. Danach steht hier in ganzen Sätzen, ob du senden kannst, "
             "auf welcher Frequenz die Antenne am besten arbeitet und ob du sie länger oder kürzer machen "
             "musst.\n\nDas Stehwellenverhältnis (SWR) sagt, wie gut die Antenne passt: 1 ist ideal, bis 2 "
             "ist gut, ab 3 solltest du nicht mit voller Leistung senden.\n\nDie LoRa-Bänder gelten auch für Meshtastic und "
             "MeshCore. Über 900 MHz (WLAN, 23 cm) muss das Messgerät bis 6,3 GHz kalibriert sein."))

    def __init__(self, app):
        super().__init__(app)
        self.band = 0
        self.view = 0
        self.memory = None
        self.chipbox = None
        self.build_bands()
        self.zuleitung_zeile()
        self.free, self.boxes = self.range_row(1.0, 60.0)
        self.free.hide()
        self.save_own_btn = button(_t("Als eigenes Band speichern"), self.save_own)
        self.save_own_btn.setToolTip(_t("Gibt dem Bereich einen Namen. Er steht danach als Knopf oben in der Bandliste."))
        self.free.layout().addWidget(self.save_own_btn)
        self.del_own = button(_t("Dieses eigene Band löschen"), self.delete_own)
        self.options.addWidget(self.del_own)
        self.del_own.hide()
        self.mehr = QtWidgets.QWidget()   # Antennenart, Wunschfrequenz, Länge: erst auf Wunsch, damit „Messen“ gleich zu sehen ist
        self.mehr_l = QtWidgets.QVBoxLayout(self.mehr)
        self.mehr_l.setContentsMargins(0, 0, 0, 0)
        self.mehr.hide()
        self.mehr_knopf = button(_t("Genauere Tipps: Antennenart, Wunschfrequenz, Länge angeben …"), self.mehr_umschalten)
        self.options.addWidget(self.mehr_knopf, 0, Qt.AlignmentFlag.AlignLeft)
        self.options.addWidget(self.mehr)
        row = QtWidgets.QHBoxLayout()
        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(list(advice.ANTENNAS))
        self.kind_new = button(_t("Eigene Antennenart …"), self.new_kind)
        self.kind_new.setToolTip(_t("Eine Antennenart anlegen, die in der Liste fehlt. Sie bleibt gespeichert."))
        self.kind_edit = button(_t("Bearbeiten"), lambda: self.new_kind(True))
        self.kind_edit.hide()
        self.kind_info = label("")
        self.kind_info.setWordWrap(True)
        self.kind_info.hide()
        self.kind_del = button(_t("Löschen"), self.delete_kind)
        self.kind_del.setToolTip(_t("Diese selbst angelegte Antennenart wieder entfernen."))
        self.kind_del.hide()
        self.goal = Zahlenfeld()
        self.goal.setRange(0, 6300)
        self.goal.setDecimals(3)
        self.goal.setSuffix(_t(" MHz"))
        self.goal.setSpecialValueText(_t("Bandmitte"))
        self.length = Zahlenfeld()
        self.goal.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.length.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.length.setRange(0, 200)
        self.length.setDecimals(2)
        self.length.setSuffix(" m")
        self.length.setSpecialValueText(_t("unbekannt"))
        for text, widget in ((_t("Antennenart"), self.kind), (_t("Wunschfrequenz"), self.goal),
                             (_t("Heutige Länge (gesamt)"), self.length)):
            if widget is self.length:
                row.addStretch()
                self.mehr_l.addLayout(row)
                row = QtWidgets.QHBoxLayout()
            row.addWidget(label(text))
            row.addWidget(widget)
            if widget is self.kind:
                row.addWidget(self.kind_new)
                row.addWidget(self.kind_edit)
                row.addWidget(self.kind_del)
            row.addSpacing(16)
        row.addStretch()
        self.mehr_l.addLayout(row)
        self.mehr_l.addWidget(self.kind_info)
        self.kind.currentIndexChanged.connect(lambda _=0: self.kind_info_zeigen())
        for changed in (self.kind.currentIndexChanged, self.goal.valueChanged, self.length.valueChanged):
            changed.connect(lambda _=0: self.data and not self.tone_on and self.redraw())
        self.keep = button(_t("Kurve merken"), self.remember, checkable=True)
        self.views.addWidget(self.keep)
        self.chips(["SWR", _t("Rückflussdämpfung"), _t("Impedanz")], self.set_view, self.views)
        self.tone_on = False
        self.tone = button(_t("♪ Abstimmen mit Piepton"), self.toggle_tone, checkable=True)
        self.tone.setToolTip(_t("Der PC piept: je höher der Ton, desto besser das SWR auf deiner Wunschfrequenz."))
        self.tone.setVisible(tone.available())
        row.insertWidget(row.count() - 1, self.tone)  # oben, damit man ihn ohne Scrollen sieht
        self.all = button(_t("Alle Bänder prüfen"), self.all_bands, checkable=True)
        self.all.setToolTip(_t("Misst alle Bänder nacheinander und zeigt dir auf einen Blick, wo die Antenne passt."))
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(self.all)
        zeile.addWidget(label(_t("Misst alle Bänder nacheinander und zeigt, auf welchen die Antenne passt."), "dim"))
        zeile.addStretch()
        self.options.insertLayout(1, zeile)   # gleich unter den Bändern

    def zuleitung_zeile(self):
        """Wie hängt die Antenne am Messgerät? Ein langes Kabel macht das SWR schöner, als die Antenne ist."""
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(label(_t("Antenne hängt")))
        self.anschl = QtWidgets.QComboBox()
        self.anschl.addItems([_t("Bitte wählen …"), _t("direkt am Messgerät (oder Kalibrierung am Kabelende)"),
                              _t("über eine Zuleitung (Kabel) – herausrechnen"), _t("über eine Zuleitung – ignorieren")])
        self.zl_kabel = QtWidgets.QComboBox()
        self.zl_kabel.addItems(cables.with_loss())
        self.zl_laenge = Zahlenfeld()
        self.zl_laenge.setRange(0, 200)
        self.zl_laenge.setDecimals(1)
        self.zl_laenge.setSuffix(" m")
        self.zl_laenge.setValue(10.0)
        self.zl_lab = label(_t("Kabel und Länge"))
        self.zl_mess = button(_t("Länge messen"), self.zl_laenge_messen)
        self.zl_mess.setToolTip(_t("Misst mit angeschlossener Antenne, wie lang das gewählte Kabel bis zur Antenne ist."))
        for w in (self.anschl, self.zl_lab, self.zl_kabel, self.zl_laenge, self.zl_mess):
            zeile.addWidget(w)
        zeile.addStretch()
        self.anschl.currentIndexChanged.connect(lambda _=0: self.zuleitung_zeigen())
        for sig in (self.zl_kabel.currentIndexChanged, self.zl_laenge.valueChanged):
            sig.connect(lambda _=0: self.data and not self.tone_on and self.neu_rechnen())
        self.options.insertLayout(0, zeile)
        self.roh = None
        self.zuleitung_zeigen()

    def zuleitung_zeigen(self):
        raus = self.anschl.currentIndex() == 2
        for w in (self.zl_lab, self.zl_kabel, self.zl_laenge, self.zl_mess):
            w.setVisible(raus)
        if self.data is not None:
            self.neu_rechnen()

    def zl_laenge_messen(self):
        """Kabellänge bis zur Antenne bei angeschlossener Antenne: stärkster Rückläufer der Impulsantwort."""
        if self.app.busy():
            return
        k = cables.CABLES.get(self.zl_kabel.currentText())
        if k is None:
            return
        cal = self.app.cal
        self.note.setText(_t("Länge wird gemessen … das dauert etwa eine halbe Minute."))
        self.note.setStyleSheet(f"color:{T.dim};")

        def work(job):
            got = core.sweep(self.app.device, 500_000, 900_000_000, 1801, job.progress, job.cancelled)
            if got is None:
                return None
            f, s11, _s21 = got
            if cal.covers(f[0], f[-1]):
                s11, _ = cal.apply(f, s11, _s21)
            return core.zuleitung_laenge(f, s11, k.vf)

        def done(res):
            if res is None:
                return
            laenge, hoehe = res
            if laenge is None:
                self.note.setText(_t("Das Kabelende ist nicht sicher zu finden: Die Antenne passt auf fast allen Frequenzen zu gut. "
                                  "Schraube die Antenne ab und nutze „Kabel prüfen“, oder trage die Länge von Hand ein."))
                self.note.setStyleSheet(f"color:{T.warn};")
                return
            self.zl_laenge.setValue(round(laenge, 1))
            self.note.setText(_t("Das Kabel ist etwa {0} m lang (Rückläufer {1} %, Kabeltyp {2}). Stimmt das ungefähr mit dem Kabel überein? "
                              "Wenn nicht, trage die Länge von Hand ein.").format(num(laenge, 1), num(hoehe * 100, 0), self.zl_kabel.currentText()))
            self.note.setStyleSheet(f"color:{T.dim};")

        self.app.run(work, done, self.bar, None)

    def zl_korrigiert(self, f, s11):
        """Kabel (Verlust und Laufzeit) aus der Messung herausrechnen: Reflexion an der Antenne selbst."""
        k = cables.CABLES.get(self.zl_kabel.currentText())
        L = self.zl_laenge.value()
        if k is None or L <= 0:
            return s11, 0.0
        f = np.asarray(f, float)
        a_db = np.array([cables.loss(k.loss, max(x / 1e6, 0.1), L) for x in f])
        beta = 2 * np.pi * f / (299792458.0 * k.vf)
        out = np.asarray(s11) * 10 ** (a_db / 10) * np.exp(2j * beta * L)
        mag = np.abs(out)
        out = np.where(mag > 0.99, out / np.maximum(mag, 1e-9) * 0.99, out)   # Rauschen darf nicht über 1 laufen
        return out, float(np.median(a_db))

    def neu_rechnen(self):
        """Aus der rohen Messung mit der aktuellen Zuleitungswahl die Anzeige neu bilden."""
        if self.roh is None:
            return
        f, s11, s21 = self.roh
        if self.anschl.currentIndex() == 2:
            s11, med = self.zl_korrigiert(f, s11)
            self.zl_text = _t("Das Kabel ({0}, {1} m) ist herausgerechnet: etwa {2} dB Verlust je Weg.").format(
                self.zl_kabel.currentText(), num(self.zl_laenge.value(), 1), num(med, 1))
        else:
            self.zl_text = ""
        self.data = (f, s11, s21)
        self.redraw()
        if self.zl_text:
            self.note.setText(self.zl_text)
            self.note.setStyleSheet(f"color:{T.dim};")

    def finished(self, data):
        if data is not None:
            self.roh = data
            if self.anschl.currentIndex() == 2:
                f, s11, s21 = data
                data = (f, self.zl_korrigiert(f, s11)[0], s21)
        super().finished(data)
        if data is not None and self.anschl.currentIndex() == 2 and True:
            self.neu_rechnen()

    def frage_offen(self):
        """True, wenn noch nicht gewählt ist, wie die Antenne hängt (dann wird nicht gemessen)."""
        if self.anschl.currentIndex() != 0:
            return False
        self.note.setText(_t("Bitte oben wählen: Hängt die Antenne direkt am Messgerät oder über eine Zuleitung?"))
        self.note.setStyleSheet(f"color:{T.warn};")
        self.live.setChecked(False)
        return True

    def measure(self):
        if self.frage_offen():
            return
        super().measure()

    def mehr_umschalten(self):
        offen = not self.mehr.isVisible()
        self.mehr.setVisible(offen)
        self.mehr_knopf.setText(_t("Weniger Optionen") if offen
                                else _t("Genauere Tipps: Antennenart, Wunschfrequenz, Länge angeben …"))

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
        names = [b[0] for b in core.BANDS] + [_t("Frei")]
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
        self.kind_info.setText((_t("Angaben zu dieser Antenne:\n") + text) if text else "")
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
            self.note.setText(_t("Die obere Frequenz muss über der unteren liegen."))
            return
        name, ok = QtWidgets.QInputDialog.getText(self, _t("Eigenes Band"), _t('Name für {0:g} bis {1:g} MHz:').format(a, b))
        name = name.strip()
        if not ok or not name:
            return
        if name in [x[0] for x in core.BANDS] or name == _t("Frei"):
            self.note.setText(_t('Den Namen „{0}“ gibt es schon. Bitte einen anderen nehmen.').format(name))
            return
        core.add_band(name, a, b)
        idx = len(core.BANDS) - 1
        self.build_bands(idx)
        self.set_band(idx)
        self.note.setText(_t('„{0}“ ist gespeichert und steht jetzt in der Bandliste.').format(name))

    def delete_own(self):
        if not core.FEST <= self.band < len(core.BANDS):
            return
        name = core.BANDS[self.band][0]
        core.remove_band(name)
        self.build_bands(0)
        self.set_band(0)
        self.note.setText(_t('„{0}“ ist gelöscht.').format(name))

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
            self.note.setText(_t("Es läuft noch eine Messung. Bitte erst beenden."))
            return
        if self.frage_offen():
            self.tone.setChecked(False)
            return
        self.tone_on = True
        target = self.target()
        calibrated = self.app.kal_deckt(target * 0.999, target * 1.001)
        self.note.setText("" if calibrated else _t("⚠ Hier ist nicht kalibriert – der Ton zeigt nur grob die Richtung."))
        self.note.setStyleSheet(f"color:{T.warn};")
        self.tone.setText(_t("■ Ton beenden"))
        self.result.show_result(_t("Ton läuft …"), 0, [], _t('Gemessen wird nur auf {0} MHz. Je höher der Ton, desto besser.\n\nSo kannst du an der Antenne schrauben, ohne auf den Bildschirm zu schauen. Eine andere Frequenz stellst du oben unter „Wunschfrequenz“ ein.').format(num(target / 1e6, 3)))
        self.tone_step()

    def tone_step(self):
        if not self.tone_on:
            return
        target = self.target()  # neu lesen: die Wunschfrequenz darf sich aendern

        korr = self.anschl.currentIndex() == 2

        def work(job):
            got = core.sweep(self.app.device, target * 0.999, target * 1.001, 5, None, job.cancelled)
            if got is None:
                return None
            f, s11, s21 = got
            if self.app.cal.covers(f[0], f[-1]):
                s11, s21 = self.app.cal.apply(f, s11, s21)
            if korr:
                s11 = self.zl_korrigiert(f, s11)[0]
            return float(core.swr(s11[2]))

        def done(s):
            if s is None or not self.tone_on:
                self.stop_tone()
                return
            self.result.verdict.setText(_t('SWR {0}').format(core.swr_text(s)))
            self.result.verdict.setStyleSheet(_t('font-size:{0}pt; font-weight:800; color:{1};').format(T.size + 24, T.level(0 if s <= 2 else 1 if s <= 3 else 2)))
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
        self.tone.setText(_t("♪ Abstimmen mit Piepton"))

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
        if self.frage_offen():
            self.all.setChecked(False)
            return
        korr = self.anschl.currentIndex() == 2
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
                if korr:
                    a = self.zl_korrigiert(f, a)[0]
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
            text = (_t("Im ganzen Band gut: ") + (", ".join(good) or "keines") + _t("\nIn einem Teil gut: ")
                    + (", ".join(part) or "keines") + _t("\nNur mit Antennentuner: ") + (", ".join(tuner) or "keines"))
            if skip:
                text += _t("\nNicht gemessen: ") + ", ".join(skip)
            text += _t("\n\nDie Zahl ist das beste SWR im Band, daneben steht die Frequenz, bei der es auftritt.")
            uebersicht = []
            for name, lo, hi, ok, teil, grund, hz, _f, _s in rows:
                if lo is None:
                    uebersicht.append((name, None, 0, _t("nicht gemessen: ") + grund))
                    continue
                zusatz = (_t(" · nur Teil gemessen") if teil else "") + ("" if ok else _t(" · nicht kalibriert"))
                uebersicht.append((name, lo, hz, zusatz))
            stufe = 0 if good else 1 if (part or tuner) else 2
            self.result.show_overview(_t("Alle Bänder geprüft"), stufe, uebersicht, text,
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
                self.chart.set(xs, [("SWR", ys, "accent")], (1, top), _t("SWR je Band, über 10 abgeschnitten (tiefer ist besser)"),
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
        self.keep.setText(_t("Gemerkte Kurve löschen") if self.memory else _t("Kurve merken"))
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
        self.keep.setText(_t("Kurve merken"))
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
            self.chart.set(f, curves, (1, top), _t("SWR (tiefer ist besser)"), band, 2.0)
        elif self.view == 1:
            rl = -20 * np.log10(np.maximum(np.abs(s11), 1e-4))
            top = float(np.ceil((np.nanmax(rl) + 2) / 10) * 10)
            if T.rl_minus:   # gleiche Messung, nur mit Minuszeichen geschrieben (Einstellung unter Aussehen)
                self.chart.set(f, [(_t("Rückflussdämpfung"), -rl, "accent")], (-top, 0), _t("dB (tiefer ist besser)"), band, -9.54)
            else:
                self.chart.set(f, [(_t("Rückflussdämpfung"), rl, "accent")], (0, top), _t("dB (mehr ist besser)"), band, 9.54)
        else:
            z = core.impedance(s11)
            lim = float(min(500, max(100, np.nanpercentile(np.abs(z), 95))))
            self.chart.set(f, [(_t("R (Wirkanteil)"), z.real, "accent"), (_t("X (Blindanteil)"), z.imag, "blue")],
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
            meaning += (_t('\n\nVergleich mit vorher: bestes SWR {0} → {1}, Resonanz um {2} MHz verschoben.').format(num(float(old), 2), num(float(new), 2), num(float(shift), 3)))
        self.result.show_result(verdict, level, rows, meaning, steps)
        if self.live.isChecked():
            self.big_swr(f, s11, band, goal, level)

    def big_swr(self, f, s11, band, goal, level):
        """Dauermessen: das SWR als riesige Zahl, auf der Wunschfrequenz oder am besten Punkt im Band."""
        s = core.swr(s11)
        if goal:
            value = float(np.interp(goal, f, s))
            where = _t('bei {0} MHz').format(num(goal / 1e6, 3))
        else:
            inside = (f >= band[0]) & (f <= band[1]) if band else np.ones(len(f), bool)
            part = s[inside] if inside.any() else s
            value = float(np.nanmin(part))
            where = _t("bester Wert im Band")
        v = self.result.verdict
        v.setText(_t('SWR {0}\n{1}').format(core.swr_text(value), where))
        v.setStyleSheet(_t('font-size:{0}pt; font-weight:800; color:{1};').format(T.size + 56, T.level(0 if value <= 2 else 1 if value <= 3 else 2)))


class CablePage(Page):
    key = "kabel"
    title = _t("Kabel prüfen")
    steps = (
             _t("1.  Ein Ende des Kabels an PORT 1 schrauben. Am anderen Ende darf nichts angeschlossen sein.\n"
             "2.  Den Kabeltyp wählen (steht oft auf dem Kabelmantel).\n"
             "3.  Unten auf „Messen“ drücken. Die Messung dauert etwa 25 Sekunden.\n")
             )
    ports = (_t("Kabel → fernes Ende offen"),)
    intro = (_t("Hier misst du, wie lang ein Kabel ist, oder findest heraus, in welcher Entfernung es "
             "unterbrochen oder kurzgeschlossen ist. Das funktioniert bis etwa 170 Meter (bei Schaumkabeln weiter).\n\nDas Messgerät "
             "schickt ein Signal hinein und misst, wie lange das Echo vom Ende braucht."))

    def __init__(self, app):
        super().__init__(app)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(label(_t("Kabeltyp")))
        self.combo = QtWidgets.QComboBox()
        for name, vf in core.CABLES:
            self.combo.addItem(f"{name}  (VF {num(vf, 2)})", vf)
        self.combo.currentIndexChanged.connect(lambda _=0: self.data and self.redraw())
        row.addWidget(self.combo)
        row.addStretch()
        self.options.addLayout(row)
        # Kabeltyp bestimmen: echte Länge mit dem Maßband, daraus Verkürzungsfaktor und Dämpfung
        typ = QtWidgets.QHBoxLayout()
        typ.addWidget(label(_t("Kabeltyp unbekannt? Echte Länge (Maßband)")))
        self.real_len = Zahlenfeld()
        self.real_len.setRange(0, 170)
        self.real_len.setDecimals(2)
        self.real_len.setSuffix(" m")
        self._real_faktor = 1.0
        self.real_len.setSpecialValueText(_t("unbekannt"))
        self.real_len.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        typ.addWidget(self.real_len)
        self.real_einheit = QtWidgets.QComboBox()
        self.real_einheit.addItem(_t("Meter"), 1.0)
        self.real_einheit.addItem(_t("Zentimeter"), 0.01)
        self.real_einheit.setToolTip(_t("Einheit für die echte Länge. Zentimeter für kurze Kabel, zum Beispiel ein Messkabel."))
        self.real_einheit.currentIndexChanged.connect(self._einheit_gewechselt)
        typ.addWidget(self.real_einheit)
        typ.addWidget(label(_t("Außendurchmesser")))
        self.real_od = QtWidgets.QComboBox()
        for text, mm in ((_t("weiß ich nicht"), 0), (_t("etwa 3 mm (sehr dünn)"), 3), (_t("etwa 5 mm (dünn)"), 5),
                         (_t("etwa 7 mm"), 7), (_t("etwa 10 mm (dick)"), 10), (_t("etwa 12 mm oder mehr (sehr dick)"), 12.5)):
            self.real_od.addItem(text, mm)
        self.real_od.setToolTip(_t("Grob schätzen reicht: Ein Bleistift ist etwa 7 mm dick, ein Finger etwa 15 mm."))
        typ.addWidget(self.real_od)
        self.guess = button(_t("Kabeltyp bestimmen (experimentell)"), self.guess_type)
        self.guess.setToolTip(_t("EXPERIMENTELL: Aus der echten Länge und der Messung wird der Kabeltyp geschätzt. Das ist eine Tendenz und kein bewiesener Fakt."))
        typ.addWidget(self.guess)
        typ.addStretch()
        self.options.addLayout(typ)
        self.wackel = button(_t("Wackeltest"), self.toggle_wackel, checkable=True)
        self.wackel.setToolTip(_t("Misst dauernd. Dabei das Kabel bewegen und an den Steckern rütteln. Springt der Wert, ist es "
                               "eine Tendenz zu einem Wackelkontakt."))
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
            self.guess_info.setText(_t("Bitte zuerst messen: Kabel an PORT 1, ferner Ende offen, unten auf „Messen“."))
            self.guess_info.show()
            return
        if self.real_laenge_m() <= 0:
            self.guess_info.setText(_t("Bitte oben die echte Länge des Kabels mit dem Maßband eintragen, vom Stecker bis zum offenen Ende."))
            self.guess_info.show()
            return
        f, s11, _ = self.data
        r = core.kabeltyp_raten(f, s11, self.combo.currentData(), self.real_laenge_m(), self.real_od.currentData() or None)
        if r is None:
            self.guess_info.setText(_t("Ich finde in der Messung kein deutliches Kabelende. Ferne Ende offen lassen und noch einmal messen."))
            self.guess_info.show()
            return
        vf, loss_m, f_mhz, top = r
        text = _t("EXPERIMENTELL: nur eine Schätzung, kein bewiesener Fakt.\n")
        text += _t('Gemessener Verkürzungsfaktor: {0}.').format(num(vf, 2))
        if loss_m is not None:
            text += _t(' Dämpfung bei {0} MHz: {1} dB je 100 m.').format(num(f_mhz, 0), num(loss_m * 100, 1))
        text += _t("\nAm besten passt:\n") + "\n".join(f"  {n + 1}. {name} (VF {num(v, 2)})" for n, (name, v, _s) in enumerate(top))
        if not self.real_od.currentData():
            text += _t("\nTipp: Trage auch den Außendurchmesser ein (Lineal oder Schieblehre), dann wird die Schätzung sicherer.")
        text += (_t("\nDas ist eine Schätzung. Mehrere Kabel haben fast die gleichen Werte, und ob es ein 50- oder 75-Ohm-Kabel ist, "
                 "lässt sich so nicht erkennen. Schau auf den Aufdruck am Mantel und miss den Durchmesser, wenn du es "
                 "genau wissen willst."))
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
            self.note.setText(_t("Wackeltest läuft: Bewege das Kabel jetzt vorsichtig, biege es und rüttle an den Steckern. "
                              "Das ferne Ende offen lassen oder einen Dummyload anschließen."))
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
        self.chart.set(np.arange(len(y), dtype=float), [(_t("Reflexion"), y * 100, "accent")], (lo * 100, hi * 100),
                       _t("Reflexion in %"), xfmt=lambda v: f"{int(v)}")
        self.result.show_result(verdict, level, rows,
                                _t("Bewege das Kabel, biege es und rüttle an den Steckern, während der Test läuft. "
                                "Springt die Kurve dabei, ist das eine Tendenz zu einem Wackelkontakt, und kein bewiesener Fakt. "
                                "Zum Beenden den Knopf Wackeltest noch einmal drücken."),
                                [_t("Stecker nachziehen und die Messung wiederholen."),
                                 _t("Springt es nur an einem Ende, den Stecker dort neu anlöten oder tauschen.")] if level else [])

    def redraw(self):
        if self.wackel.isChecked():
            return self.redraw_wackel()
        f, s11, _ = self.data
        dist, h, verdict, level, rows, hint = core.cable_report(f, s11, self.combo.currentData(), self.combo.currentText().split('  (')[0])
        found = dist[int(np.argmax(h))]
        show = max(5.0, min(float(found) * 1.6, float(dist[-1])))
        n = int(np.searchsorted(dist, show))
        self.chart.set(dist[:n], [(_t("Reflexion"), h[:n] * 100, "accent")],
                       (0, max(20.0, float(h[:n].max()) * 115)), _t("Reflexion in %"),
                       xfmt=lambda v: f"{num(v)} m")
        todo = [_t("Stimmt die Länge mit dem echten Kabel überein? Wenn die Stelle viel näher liegt, ist das Kabel "
                "dort geknickt, gequetscht oder gebrochen."),
                _t("Stecker am nahen und fernen Ende prüfen – das sind die häufigsten Fehlerstellen."),
                _t("Ist die Dämpfung deutlich höher als im Datenblatt, ist oft Wasser im Kabel: austauschen.")]
        self.result.show_result(verdict, level, rows, hint, todo)


class FilterPage(Page):
    key = "filter"
    title = _t("Filter und Durchgang messen")
    steps = (
             _t("1.  Den Eingang des Teils, das du prüfen willst, an PORT 1 anschließen und den Ausgang an PORT 2.\n"
             "2.  Den Frequenzbereich wählen, in dem du etwas wissen willst.\n"
             "3.  Unten auf „Messen“ drücken.\n")
             )
    ports = (_t("Eingang Prüfling"), _t("Ausgang Prüfling"))
    intro = (_t("Hier siehst du, wie viel Signal durch ein Filter, ein Kabel oder ein Dämpfungsglied "
             "hindurchkommt.\n\n0 Dezibel (dB) heißt: alles kommt an. −3 dB heißt: die Hälfte der "
             "Leistung kommt an. −20 dB heißt: nur noch ein Hundertstel."))

    def __init__(self, app):
        super().__init__(app)
        self.presets = [(_t("Kurzwelle"), 1, 60), (_t("2-Meter-Band"), 100, 200), (_t("70-Zentimeter-Band"), 380, 500),
                        (_t("Alles bis 900 MHz"), 1, 900)]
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
            self.note.setText(_t("⚠ Der Durchgang ist nicht kalibriert. Unter „Kalibrieren“ die Variante "
                              "mit PORT 2 wählen."))

    def live_chart(self, f, _s11, s21):
        db = 20 * np.log10(np.maximum(np.abs(s21), 1e-6))
        low = float(max(-90, np.floor((np.nanmin(db) - 5) / 10) * 10))
        top = float(max(5, np.ceil((np.nanmax(db) + 3) / 5) * 5))
        self.chart.set(f, [(_t("Durchgang"), db, "accent")], (low, top), "dB")

    def redraw(self):
        f, _s11, s21 = self.data
        _db, verdict, level, rows = core.filter_report(f, s21)
        self.live_chart(f, None, s21)
        self.result.show_result(verdict, level, rows, _t("Mit der Maus über die Kurve fahren, um Werte abzulesen."))


STEPS = [
    ("open", _t("OFFEN anschließen"), _t("Schraube das Teil mit der Aufschrift „OPEN“ an PORT 1. Innen ist der Anschluss "
     "offen, es zeigt dem Gerät: hier kommt alles zurück.\n\nWozu: Das Gerät lernt, wie sich ein Anschluss verhält, an dem nichts hängt. "
     "Das ist einer von drei Vergleichswerten.")),
    ("short", _t("KURZSCHLUSS anschließen"), _t("Schraube das Teil „SHORT“ an PORT 1. Es verbindet den Innenleiter "
     "mit dem Schirm.\n\nWozu: Das ist das Gegenstück zu „offen“. Mit beiden zusammen weiß das Gerät, wo die Grenzen der Messung liegen.")),
    ("load", _t("DUMMYLOAD anschließen"), _t("Schraube den Dummyload („LOAD“, ein Abschluss mit 50 Ohm) an PORT 1. "
     "Er schluckt das Signal vollständig.\n\nWozu: So lernt das Gerät, wie ein perfekt angepasster Anschluss aussieht, also ohne Reflexion.")),
    ("isolation", _t("Dummyload bleibt dran"),
     _t("Der Dummyload bleibt an PORT 1. An PORT 2 nichts anschließen (oder einen zweiten Dummyload).\n\nWozu: Das Gerät misst, wie viel Signal "
        "ungewollt von einem Anschluss zum anderen „überspricht“, damit es das später abziehen kann.")),
    ("through", _t("DURCHGANG anschließen"), _t("PORT 1 und PORT 2 mit dem Kabel oder Verbinder verbinden.\n\nWozu: Das Gerät lernt, "
     "wie viel Signal ohne Bauteil dazwischen von einem Anschluss zum anderen ankommt. Danach kannst du Filter und Kabel zwischen den Anschlüssen messen.")),
]


PLAN_TEXT = {
    "funk": _t("Für Kurzwelle, CB, 6 m, 2 m und 70 cm. Dauert am kürzesten und reicht für fast alle Antennen- und Kabelmessungen."),
    "bis1500": _t("Für NanoVNA-H und H4, die nur bis 1,5 GHz messen. Deckt alles bis 23 cm ab."),
    "voll": _t("Misst bis 6,3 GHz, zum Beispiel für WLAN 5 GHz. Dauert deutlich länger, weil der Bereich so groß ist."),
    "baender": _t("Misst um jedes Band (auch deine eigenen) besonders fein, dazwischen grob. Liefert die genauesten Werte. "
               "ACHTUNG, DAUERT LANGE. Dafür kalibrierst du nur einmal und kannst danach jedes Band messen. "
               "Zeit mitbringen, am besten mit einer Tasse Kaffee. Währenddessen gibt es etwas zu lesen und zu spielen."),
}


def _minuten(sek):
    if sek < 90:
        return _t("{0} Sekunden").format(int(round(sek / 5.0) * 5) or 5)
    m = int(round(sek / 60.0))
    return _t("1 Minute") if m <= 1 else _t("{0} Minuten").format(m)


def zeit_satz(device, key, zwei_ports):
    """Geschätzte Dauer der Kalibrierung für genau das angeschlossene Gerät (aus gelernter Messzeit je Punkt)."""
    pz = core.punktzeit(device) if device is not None else None
    if not pz:
        return _t("Wie lange das an deinem Gerät dauert, zeigt dir das Programm nach der ersten Messung.")
    segs = core.band_plan() if key == "baender" else core.CAL_PLANS[key][1]
    punkte = sum(p for *_x, p in segs)
    schritt = punkte * pz
    n = 5 if zwei_ports else 3
    return _t("An deinem Gerät dauert jeder Schritt etwa {0}, alles zusammen mit {1} Schritten etwa {2} (geschätzt).").format(
        _minuten(schritt), n, _minuten(schritt * n))


class PlanWahl(QtWidgets.QWidget):
    """Kalibrierbereich als anklickbare Karten mit Erklärung (statt Auswahlliste). Gleiche Bedienung wie QComboBox."""

    def __init__(self):
        super().__init__()
        self._lay = QtWidgets.QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._group = QtWidgets.QButtonGroup(self)
        self._items = []   # (key, Radio, Rahmen)
        head = label(_t("Welchen Bereich möchtest du kalibrieren? Die Kalibrierung gilt nur für den gemessenen Bereich, "
                     "und sie braucht man nur einmal."))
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
        radio.setToolTip(hilfe_html(PLAN_TEXT.get(key, "")))
        fl.addWidget(radio)
        info = label(PLAN_TEXT.get(key, ""))
        self._infos = getattr(self, "_infos", {})
        self._infos[key] = (info, radio)
        info.setWordWrap(True)
        info.setContentsMargins(24, 0, 0, 0)
        fl.addWidget(info)
        self._group.addButton(radio)
        self._lay.addWidget(frame)
        self._items.append((key, radio, frame))
        if len(self._items) == 1:
            radio.setChecked(True)

    def setZeiten(self, texte):
        for key, (info, radio) in getattr(self, "_infos", {}).items():
            voll = PLAN_TEXT.get(key, "") + " " + texte.get(key, "")
            info.setText(voll.strip())
            radio.setToolTip(hilfe_html(voll.strip()))
            info.updateGeometry()
            if info.parentWidget() is not None and info.parentWidget().layout() is not None:
                info.parentWidget().layout().invalidate()   # die Karte muss die neue Zeilenzahl neu ausmessen
        self._lay.invalidate()
        self.updateGeometry()

    def clear(self):
        self._infos = {}
        for _k, radio, frame in self._items:
            self._group.removeButton(radio)
            self._lay.removeWidget(frame)
            frame.hide()
            frame.setParent(None)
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


def hilfe_html(text, breite=460):
    """Hilfetext als großes, umgebrochenes Fenster (normale Tooltips sind winzig und laufen als eine Zeile)."""
    from html import escape
    return ("<table width='%d'><tr><td style='font-size:13pt; line-height:150%%'>%s</td></tr></table>"
            % (breite, escape(text).replace("\n", "<br>")))


class KnopfUebersetzer(QtCore.QTranslator):
    """Deutsche Texte für die Standardknöpfe von Qt-Dialogen, falls keine Qt-Übersetzung gefunden wird."""
    TEXTE = {"Yes": "&Ja", "&Yes": "&Ja", "No": "&Nein", "&No": "&Nein", "OK": "OK", "Cancel": "Abbrechen",
             "&Cancel": "Abbrechen", "Close": "Schließen", "&Close": "Schließen", "Abort": "Abbrechen",
             "Retry": "Wiederholen", "Ignore": "Ignorieren", "Save": "Speichern", "&Save": "&Speichern",
             "Open": "Öffnen", "&Open": "&Öffnen", "Discard": "Verwerfen", "Apply": "Übernehmen",
             "Help": "Hilfe", "Yes to All": "Ja für alle", "No to All": "Nein für alle", "Reset": "Zurücksetzen"}

    def translate(self, context, source, disambiguation=None, n=-1):
        if context in ("QPlatformTheme", "QDialogButtonBox", "QMessageBox", "QFileDialog"):
            return self.TEXTE.get(source, "")
        return ""

    def isEmpty(self):
        return False


class CalPage(QtWidgets.QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.step = -1
        self.new = None
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setSpacing(14)
        outer.addWidget(label(_t("Kalibrieren"), "title"))
        outer.addWidget(label(_t("Einmal kalibrieren, dann merkt sich das Programm das Ergebnis. Neu kalibrieren, "
                              "wenn du Kabel oder Adapter an den Ports wechselst."), "dim", wrap=True))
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
        self.plausch = Wartebereich()
        mitte = QtWidgets.QHBoxLayout()   # Port-Bilder links, Zeichnung und Spruch rechts daneben (kein Scrollen noetig)
        links = QtWidgets.QVBoxLayout()
        self.wiring = Wiring("")
        links.addWidget(self.wiring)
        self.bild = Anschluss()
        self.bild.hide()
        links.addWidget(self.bild)
        mitte.addLayout(links, 1)
        mitte.addWidget(self.plausch.kopf, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(mitte)
        self.setup = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(self.setup)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(label(_t("Wozu kalibrieren? Jedes Messgerät und jedes Kabel verfälscht die Messung ein kleines bisschen. Beim Kalibrieren "
                           "misst das Gerät ein paar Teile, deren Verhalten bekannt ist (offen, Kurzschluss, 50 Ohm). Daraus lernt es, was es "
                           "von jeder Messung abziehen muss. Danach stimmen die Werte. Du machst das einmal und wiederholst es nur, wenn du "
                           "Kabel oder Adapter an den Anschlüssen wechselst."), "dim", wrap=True))
        sl.addSpacing(8)
        self.one = QtWidgets.QRadioButton(_t("Nur PORT 1 – für Antennen und Kabel"))
        self.two = QtWidgets.QRadioButton(_t("PORT 1 und PORT 2 – zusätzlich für Filter und Durchgang"))
        self.two.setChecked(True)
        self.one.toggled.connect(lambda _c: self.zeiten_aktualisieren())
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
        sr.addWidget(label(_t("Speicherplatz im Gerät für diese Kalibrierung:")))
        self.slot = QtWidgets.QSpinBox()
        self.slot.setRange(0, 17)  # der SV4401A hat die Plaetze 0 bis 17
        sr.addWidget(self.slot)
        sr.addStretch()
        sl.addWidget(self.slotrow)
        self.archivrow = QtWidgets.QWidget()   # gespeicherte normale Kalibrierungen (je Bereich) wieder verwenden
        ar = QtWidgets.QHBoxLayout(self.archivrow)
        ar.setContentsMargins(0, 10, 0, 0)
        ar.addWidget(label(_t("Gespeicherte Kalibrierungen:")))
        self.archivbox = QtWidgets.QComboBox()
        ar.addWidget(self.archivbox, 1)
        self.archivgo = button(_t("Verwenden"), self.archiv_verwenden)
        ar.addWidget(self.archivgo)
        sl.addWidget(self.archivrow)
        self.archivrow.hide()
        box.addWidget(self.setup)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        box.addWidget(self.bar)
        self.bar.valueChanged.connect(self.plausch.fortschritt)
        box.addWidget(self.plausch)
        box.addStretch()
        row = QtWidgets.QHBoxLayout()
        self.go = button(_t("Kalibrieren starten"), self.next, "go")
        self.stop = button(_t("Abbrechen"), self.abort)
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
        self.mp_head = label(_t("Messplatz – Messkabel mit Klemmen kalibrieren"), "big", wrap=True)
        mb.addWidget(self.mp_head)
        self.mp_text = label(wrap=True)
        mb.addWidget(self.mp_text)
        mrow = QtWidgets.QHBoxLayout()
        self.mp_slotlab = label(_t("Speicherplatz im Gerät für den Messplatz:"))
        mrow.addWidget(self.mp_slotlab)
        self.mp_slot = QtWidgets.QSpinBox()
        self.mp_slot.setRange(0, 17)
        self.mp_slot.setValue(1)
        mrow.addWidget(self.mp_slot)
        mrow.addSpacing(20)
        self.mp_go = button(_t("Messplatz kalibrieren"), self.mp_start, "go")
        mrow.addWidget(self.mp_go)
        mrow.addStretch()
        mb.addLayout(mrow)
        self.mp_card.hide()
        self.mp_toggle = button(_t("Bauteile mit Messkabel messen? Messplatz kalibrieren …"), self.mp_umschalten)
        self.mp_toggle.hide()
        self.mp_offen = False
        outer.addWidget(self.mp_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(self.mp_card)
        # Kalibrierset: Welche Offen-/Kurzschluss-/Last-Teile hast du benutzt? (nur bei Kalibrierung im Programm)
        self.kitrow = QtWidgets.QWidget()
        kl = QtWidgets.QHBoxLayout(self.kitrow)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.addWidget(label(_t("Kalibrierset:")))
        self.kitbox = QtWidgets.QComboBox()
        for _n in [kalibriersets.STANDARD] + list(kalibriersets.SETS) + [kalibriersets.EIGENE]:
            self.kitbox.addItem(_t(_n), _n)
        self.kitbox.setToolTip(_t("Wähle hier das Set, mit dem du kalibrierst. Das Programm rechnet dann mit den genauen "
                               "Werten deiner Teile. Ohne Auswahl rechnet es mit idealen Teilen."))
        self.kitbox.activated.connect(self.kit_gewaehlt)
        kl.addWidget(self.kitbox)
        self.kitinfo = label("", "dim", wrap=True)
        kl.addWidget(self.kitinfo, 1)
        outer.addWidget(self.kitrow)
        adv = QtWidgets.QHBoxLayout()
        self.datei_knoepfe = []
        adv.addWidget(label(_t("Für Fortgeschrittene:"), "dim"))
        for text, slot in ((_t("Eigene Werte der Kalibrierteile"), self.standards), (_t("Kalibrierung in Datei speichern"), self.save_file),
                           (_t("Kalibrierung aus Datei laden"), self.load_file), (_t("Kalibrierung löschen"), self.delete)):
            b = button(text, slot)
            adv.addWidget(b)
            if slot != self.standards:   # Datei speichern/laden/loeschen betrifft die Kalibrierung des PC-Programms
                self.datei_knoepfe.append(b)
        adv.addStretch()
        adv.addWidget(button(_t("Was passiert hier?"), lambda: app.explain("kalibrieren")))
        outer.addLayout(adv)
        self._tipps()
        self.geraet_modus = False
        self.overview()

    def _tipps(self):
        """Hilfetexte beim Darüberfahren mit der Maus, locker und in einfachen Worten: was ist das, wozu, was passiert."""
        T = {
            self.one: _t("Hier misst du nur an einem Anschluss, an PORT 1. Das reicht, wenn du eine Antenne oder ein Kabel prüfen willst. "
                      "Du brauchst dafür drei Teile aus deinem Kalibrierset: OFFEN (OPEN), KURZSCHLUSS (SHORT) und den Abschluss mit "
                      "50 Ohm (LOAD). Alle drei schraubst du nacheinander an PORT 1. Das geht am schnellsten."),
            self.two: _t("Wähle das, wenn du auch etwas messen willst, das zwischen zwei Anschlüssen liegt, zum Beispiel einen Filter, einen "
                      "Verstärker oder ein Kabel, bei dem Signal von einem Ende zum anderen läuft. Dann kommen zwei Schritte dazu: der "
                      "Abschluss bleibt an PORT 1 und danach verbindest du PORT 1 mit PORT 2. Es dauert etwas länger, aber du kannst danach alles messen."),
            self.slot: _t("Dein Gerät kann mehrere Kalibrierungen merken, jede auf einer Nummer, so wie Plätze in einem Regal. "
                       "Diese Zahl sagt, auf welchen Platz die neue Kalibrierung kommt. Wenn du nicht weißt, was du nehmen sollst, lass die Zahl einfach so."),
            self.go: _t("Hier geht es los. Das Programm führt dich danach Schritt für Schritt: Es sagt dir immer, welches Teil du als Nächstes an "
                     "welchen Anschluss schraubst, und misst dann von selbst. Das Ganze dauert nur wenige Minuten."),
            self.stop: _t("Hier brichst du die Kalibrierung ab. Nichts geht kaputt: Deine bisherige Kalibrierung bleibt so, wie sie war."),
            self.mp_toggle: _t("Das brauchst du nur, wenn du Bauteile nicht direkt am Gerät misst, sondern mit einem eigenen Messkabel mit kleinen "
                            "Klemmen. Dann soll die Kalibrierung erst am Ende dieses Kabels beginnen. Wenn du nur Antennen und Kabel misst, kannst du das ignorieren."),
            self.mp_go: _t("Hier kalibrierst du so, dass die Messung am Ende deines Messkabels beginnt. Danach hältst du ein Bauteil mit den Klemmen "
                        "an und liest den Wert ab."),
            self.mp_slot: _t("Dein Gerät kann mehrere Kalibrierungen merken, jede auf einer Nummer. Diese Zahl sagt, wo die Messplatz-Kalibrierung abgelegt wird. "
                          "Im Zweifel einfach so lassen."),
            self.kitbox: _t("Die drei Kalibrierteile (OFFEN, KURZSCHLUSS, Abschluss) sind in Wirklichkeit nie ganz perfekt. Manche Sets liefern "
                         "genaue Werte ihrer Teile mit. Wenn du so ein Set hast, such es hier aus: Dann rechnet das Programm mit den echten Werten "
                         "und misst etwas genauer. Wenn nicht, lass „Das mitgelieferte Set“ stehen. Das reicht für den Anfang völlig."),
        }
        for b in self.findChildren(QtWidgets.QPushButton):
            t = b.text()
            if t == _t("Eigene Werte der Kalibrierteile"):
                T[b] = _t("Nur für Fortgeschrittene: Wenn dir der Hersteller deiner Kalibrierteile genaue Messwerte mitgegeben hat, trägst du sie hier ein. "
                       "Als Anfänger brauchst du das nicht.")
            elif t == _t("Kalibrierung in Datei speichern"):
                T[b] = _t("Legt deine aktuelle Kalibrierung als Datei ab, zum Beispiel als Sicherung. Du kannst sie später wieder laden, "
                       "ohne alles noch einmal anzuschrauben.")
            elif t == _t("Kalibrierung aus Datei laden"):
                T[b] = _t("Holt eine Kalibrierung zurück, die du vorher gespeichert hast. Achtung: Sie passt nur zu dem Gerät und den Kabeln, mit denen sie gemacht wurde.")
            elif t == _t("Kalibrierung löschen"):
                T[b] = _t("Löscht die gespeicherte Kalibrierung. Danach misst das Programm ohne Kalibrierung, die Werte sind dann ungenauer, "
                       "bis du neu kalibrierst.")
            elif t == _t("Was passiert hier?"):
                T[b] = _t("Erklärt dir in einfachen Worten, was Kalibrieren ist und wozu man es braucht.")
        for w, text in T.items():
            w.setToolTip(hilfe_html(text))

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
        self.go.setText(_t("Bitte warten, bis der Balken ganz durchgelaufen ist …"))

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
        self.go.setText(_t("Schließe ab …"))
        platz, mp = self.slot.value(), self.messplatz()
        self.app.run(lambda job: self.app.device.geraete_cal_fertig(
            platz, "messplatz" if mp else "port", ohne_thru=mp), self.geraete_fertig, None, self.overview)

    def geraete_fertig(self, result):
        words, platz = result
        self.app.update_status()
        if self.messplatz():
            self.overview(_t('Fertig. Das Gerät ist jetzt am Kabelende kalibriert und hat es im Speicherplatz {0} abgelegt. Klemme dein Bauteil an die Klemmen und miss.').format(platz))
            self.head.setText(_t("✔ Messplatz kalibriert"))
            return
        self.overview(_t("Das Gerät hat die Kalibrierung übernommen (") + ", ".join(sorted(words)) + ")"
                      + (_t(' und im Speicherplatz {0} abgelegt.').format(platz) if platz is not None else "."))
        self.head.setText(_t("✔ Fertig kalibriert"))

    def kit_zeigen(self):
        """Auswahlfeld des Kalibriersets passend zur geladenen Kalibrierung einstellen."""
        name = self.app.cal.kit or kalibriersets.STANDARD
        name = {"Own values": kalibriersets.EIGENE, "The supplied set (ideal values)": kalibriersets.STANDARD}.get(name, name)  # alt: englisch gespeichert
        if self.kitbox.findData(name) < 0:
            name = kalibriersets.EIGENE
        self.kitbox.blockSignals(True)
        self.kitbox.setCurrentIndex(self.kitbox.findData(name))
        self.kitbox.blockSignals(False)
        self.kitinfo.setText(kalibriersets.beschreibung(name))

    def kit_gewaehlt(self, _i=0):
        name = self.kitbox.currentData() or self.kitbox.currentText()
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
        self.overview(_t("Kalibrierset „") + name + _t("“ ist eingestellt.")
                      + (_t(" Schon gemessene Kalibrierwerte werden damit neu verrechnet.") if cal.valid else ""))

    NAMES = {"load_r": _t("Dummyload: Widerstand (Ω)"), "load_l_nh": _t("Dummyload: Induktivität (nH)"),
             "load_c_pf": _t("Dummyload: Kapazität (pF)"), "open_c_ff": _t("Offen: Streukapazität (fF)"),
             "open_ps": _t("Offen: Laufzeit (ps)"), "short_l_ph": _t("Kurzschluss: Induktivität (pH)"),
             "short_ps": _t("Kurzschluss: Laufzeit (ps)")}

    def standards(self):
        d = QtWidgets.QDialog(self)
        d.setWindowTitle(_t("Eigene Werte der Kalibrierteile"))
        form = QtWidgets.QFormLayout(d)
        form.addRow(label(_t("Nur ändern, wenn für deine Teile genaue Werte bekannt sind. Die Vorgaben bedeuten "
                          "„ideale Teile“ und passen für den Amateurfunk auf Kurzwelle."), wrap=True))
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
            self.overview(_t("Werte übernommen."))

    def save_file(self):
        if not self.app.cal.valid:
            self.overview(_t("Es gibt noch nichts zu speichern."))
            return
        path, _ = speichern.speichern_dialog(self, _t("Kalibrierung speichern"), "kalibrierung.npz",
                                                        _t("Kalibrierung (*.npz)"))
        if path:
            self.app.cal.save(path)

    def load_file(self):
        path, _ = speichern.oeffnen_dialog(
            self, _t("Kalibrierung laden"), "", _t("Kalibrierung (*.npz *.cal);;Alle Dateien (*)"))
        if not path:
            return
        try:
            cal = core.Calibration.load_file(path)
            if cal.phase_alt:
                raise ValueError(_t("Diese Kalibrierung stammt aus der Zeit vor der Phasenkorrektur (Programm bis 1.12) "
                                 "und passt nicht mehr zur neuen Messung. Bitte unter „Kalibrieren“ neu messen."))
            if not cal.valid:
                raise ValueError(_t("Die Datei enthält keine vollständige Kalibrierung."))
        except Exception as exc:  # fremde Dateien koennen beliebig kaputt sein
            self.overview(_t('⚠ Laden fehlgeschlagen: {0}').format(exc))
            QtWidgets.QMessageBox.warning(self, _t("Kalibrierung laden"), _t('Laden fehlgeschlagen:\n\n{0}').format(exc))
            return
        here = self.app.device.serial if self.app.connected else ""
        if here and cal.device and cal.device != here:
            answer = QtWidgets.QMessageBox.question(
                self, _t("Kalibrierung laden"),
                _t("Diese Kalibrierung stammt von einem anderen VNA. Die Messwerte können dadurch falsch werden.\n\n"
                "Trotzdem für das angeschlossene Gerät verwenden?"))
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        if here:
            cal.device = here
        self.app.cal = cal
        cal.save()
        self.app.update_status()
        self.overview(_t("Kalibrierung aus Datei geladen."))

    def delete(self):
        answer = QtWidgets.QMessageBox.question(self, _t("Kalibrierung löschen"),
                                                _t("Die gespeicherte Kalibrierung wirklich löschen?"))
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
        self.zeiten_aktualisieren()

    def zeiten_aktualisieren(self):
        dev = self.app.device if self.app.connected else None
        zwei = self.two.isChecked()
        self.plan.setZeiten({k: zeit_satz(dev, k, zwei) for k, *_r in self.plan._items})

    def overview(self, message=""):
        self.plausch.stop()
        self.step = -1
        self.geraet_modus = bool(self.app.connected and self.app.device.geraete_kal_moeglich())
        self.plan.setVisible(not self.geraet_modus)
        self.kitrow.setVisible(not self.geraet_modus)   # beim Kalibrieren im Gerät (H4) rechnet das Gerät selbst
        self.kit_zeigen()
        self.plan_filtern()
        self.slotrow.setVisible(self.geraet_modus)
        for b in self.datei_knoepfe:   # das Geraet merkt seine Kalibrierungen selbst in Plaetzen: Datei-Knoepfe ergeben dort keinen Sinn
            b.setVisible(not self.geraet_modus)
        self.mp_mode = False
        self.bild.hide()
        pc_modus = bool(self.app.connected and not kal_im_geraet(self.app.device))
        h4_mp = bool(self.app.connected and self.app.device.geraete_mp_h4())
        self.geraet_lauf = False
        self.mp_moeglich = bool(self.geraet_modus or pc_modus or h4_mp)
        self.mp_offen = False
        self.mp_toggle.setVisible(self.mp_moeglich)
        self.mp_card.setVisible(False)   # der Messplatz ist nur für Bauteile mit Messkabel: erst auf Wunsch zeigen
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
            aktiv = (_t("Stand: normale Kalibrierung ") + (_t('in Platz {0}').format(pp) if pp is not None else _t("noch nicht gemacht"))
                     + _t(", Messplatz ") + (_t('in Platz {0}').format(pm) if pm is not None else _t("noch nicht gemacht")) + ".")
            self.mp_text.setText(
                "\n\n".join(h + "\n" + t for h, t in EINFUEHRUNG[:3])
                + _t("\n\nSchraube das Messkabel an PORT 1. Dann geht es in drei Schritten: Klemmen offen, Klemmen "
                  "zusammen, 50-Ohm-Widerstand. Kalibriert wird immer der ganze Bereich des Geräts. Die Kalibrierung "
                  "kommt in den Speicherplatz, den du hier wählst. Nur dieser Platz wird überschrieben, deine normale "
                  "Kalibrierung und alle anderen Plätze bleiben erhalten. Wechselst du das Kabel, musst du den "
                  "Messplatz neu kalibrieren.\n\nBeim Messen schaltet SimpleVNA selbst um: Für Bauteile nimmt es "
                  "den Messplatz, für Antenne, Kabel und Filter die normale Kalibrierung.\n\n") + aktiv)
            self.mp_go.setEnabled(True)
            self.head.setText(_t("Kalibrieren an den Anschlüssen des Geräts (mit dem Kalibriersatz)"))
            self.text.setText(
                (message + "\n\n" if message else "")
                + _t('Der {0} rechnet die Kalibrierung selbst. SimpleVNA sagt dir Schritt für Schritt, was du anschließt, und stößt am Gerät den jeweiligen Schritt an. Das Gerät piept, wenn es zu messen beginnt, und ein zweites Mal, wenn es mit dem Schritt fertig ist. Bitte trotzdem warten, bis der Balken hier im Programm ganz durchgelaufen ist: Das Gerät braucht danach noch einen Moment, und wer zu früh weitermacht, bringt es durcheinander. Ein Schritt dauert bis zu 35 Sekunden. Kalibriert wird immer der ganze Bereich des Geräts mit der höchsten Punktzahl (beim SV4401A 50 kHz bis 4,4 GHz, 1001 Punkte), damit später keine Lücken entstehen.\n\nDie Kalibrierung kommt in den Speicherplatz, den du unten wählst. Nur dieser Platz wird überschrieben, die Messplatz-Kalibrierung und alle anderen Plätze bleiben erhalten. Beim Messen schaltet SimpleVNA selbst um: Antenne, Kabel und Filter nutzen diese Kalibrierung, Bauteile den Messplatz.').format(self.app.device.model()))
            self.setup.show()
            self.wiring.hide()
            self.stop.hide()
            self.bar.setValue(0)
            self.go.setText(_t("Kalibrieren starten"))
            self.go.setEnabled(True)
            return
        if h4_mp:
            have = self.app.device.geraete_kal_platz("messplatz") is not None
            self.mp_text.setText(
                "\n\n".join(h + "\n" + t for h, t in EINFUEHRUNG[:3])
                + _t("\n\nSchraube das Messkabel an PORT 1. Dann geht es in drei Schritten: Klemmen offen, Klemmen "
                  "zusammen, 50-Ohm-Widerstand. Jeder Schritt dauert nur ein paar Sekunden. Der Messplatz gilt von "
                  "1 bis 30 MHz und kommt in den Speicherplatz 3 des Geräts. Deine Band-Kalibrierungen in den "
                  "Plätzen 0 bis 2 bleiben unberührt.\n\nBeim Messen schaltet SimpleVNA selbst um: Für Bauteile "
                  "nimmt es den Messplatz, für alles andere die passende Band-Kalibrierung. Wechselst du das Kabel, "
                  "musst du den Messplatz neu kalibrieren.\n\nStand: Messplatz ")
                  + ("vorhanden." if have else _t("noch nicht gemacht.")))
            self.mp_go.setEnabled(True)
        if self.app.connected and kal_im_geraet(self.app.device):
            self.head.setText(_t("Dieses Gerät kalibrierst du am Gerät selbst"))
            self.text.setText(
                (message + "\n\n" if message else "")
                + _t('Der {0} rechnet die Kalibrierung selbst und gibt dem Programm fertige Werte. Mach dort Load, Open und Short (für Filter auch Thru) über den ganzen Bereich, den du messen willst, und speichere sie am Gerät.\n\nAußerhalb dieses Bereichs liefert das Gerät keine Werte. Das Programm sagt dir dann Bescheid.').format(self.app.device.model()))
            self.setup.hide()
            self.wiring.hide()
            self.stop.hide()
            self.bar.setValue(0)
            self.go.setText(_t("Nur am Gerät möglich"))
            self.go.setEnabled(False)
            return
        cal = self.app.cal
        if pc_modus:
            ser = self.app.device.serial
            vorhanden = {a: core.Calibration.load_safe(core.cal_path(ser, a)).valid for a in ("port", "messplatz")}
            self.mp_text.setText(
                "\n\n".join(h + "\n" + t for h, t in EINFUEHRUNG[:3])
                + _t("\n\nSchraube das Messkabel an PORT 1. Dann geht es in drei Schritten: Klemmen offen, Klemmen "
                  "zusammen, 50-Ohm-Widerstand. Der Frequenzbereich ist der, den du oben in der Auswahl "
                  "gewählt hast. Die Messplatz-Kalibrierung wird zusätzlich gespeichert, deine normale Kalibrierung "
                  "bleibt erhalten.\n\nBeim Messen schaltet SimpleVNA selbst um: Für Bauteile nimmt es den "
                  "Messplatz, für Antenne, Kabel und Filter die normale Kalibrierung. Wechselst du das Kabel, musst "
                  "du den Messplatz neu kalibrieren.\n\nStand: normale Kalibrierung ")
                  + ("vorhanden" if vorhanden["port"] else _t("noch nicht gemacht")) + _t(", Messplatz ")
                  + ("vorhanden." if vorhanden["messplatz"] else _t("noch nicht gemacht.")))
            self.mp_go.setEnabled(True)
        if cal.valid:
            self.head.setText(_t("Kalibrierung vorhanden – du kannst messen"))
            what = _t("PORT 1 und PORT 2") if cal.two_port else _t("nur PORT 1")
            if cal.art == "messplatz":
                what = _t("den Messplatz (Messkabel mit Klemmen, nur PORT 1)")
            standard = _t('Gültig für {0}, {1} bis {2}.').format(what, fmt_freq(cal.freq[0]), fmt_freq(cal.freq[-1]))
            if pc_modus:
                self.archiv_fuellen(ser)   # beide gespeicherten Kalibrierungen zeigen, mit Datum: das Programm schaltet beim Messen selbst um
                standard = self._gespeicherte(ser) or standard
            self.text.setText(message or standard)
        else:
            self.head.setText(_t("Noch nicht kalibriert"))
            self.text.setText(message or _t("Du brauchst die Teile OFFEN, KURZSCHLUSS und DUMMYLOAD, "
                                         "für PORT 2 noch den Durchgang."))
        self.setup.show()
        self.wiring.hide()
        self.stop.hide()
        self.bar.setValue(0)
        self.go.setText(_t("Neu kalibrieren") if cal.valid else _t("Kalibrieren starten"))
        self.go.setObjectName("" if cal.valid else "go")   # ist sie gut, soll der Neustart nicht einladend leuchten
        self.go.style().unpolish(self.go)
        self.go.style().polish(self.go)
        self.go.setEnabled(True)

    def archiv_fuellen(self, ser):
        """Liste der gespeicherten normalen Kalibrierungen dieses Geraets (leer: Auswahl bleibt verborgen)."""
        import datetime
        self.archivbox.clear()
        try:
            for pfad, c in core.cal_archiv(ser):
                datum = datetime.datetime.fromtimestamp(pfad.stat().st_mtime).strftime("%d.%m.%Y %H:%M")
                ports = _t("PORT 1 + 2") if c.two_port else _t("PORT 1")
                self.archivbox.addItem(_t('{0} bis {1}, {2}, vom {3}').format(fmt_freq(c.freq[0]), fmt_freq(c.freq[-1]), ports, datum), str(pfad))
        except Exception:
            self.archivbox.clear()
        self.archivrow.setVisible(self.archivbox.count() > 0)

    def archiv_verwenden(self):
        pfad = self.archivbox.currentData()
        if not pfad:
            return
        import shutil
        c = core.Calibration.load_safe(pfad)
        if not c.valid:
            return
        try:
            shutil.copyfile(pfad, core.cal_path())
            if c.device:
                shutil.copyfile(pfad, core.cal_path(c.device))
        except OSError:
            pass
        c.art = "port"
        self.app.cal = c
        self.app.update_status()
        self.overview()

    def _gespeicherte(self, ser):
        """Alle gespeicherten Kalibrierungen dieses Geraets mit Bereich und Datum (leer, wenn keine)."""
        import datetime
        zeilen = []
        for art, name in (("port", _t("Normal (Antenne, Kabel, Filter)")), ("messplatz", _t("Messplatz (Bauteile mit Messkabel)"))):
            try:
                pfad = core.cal_path(ser, art)
                c = core.Calibration.load_safe(pfad)
                if not c.valid:
                    zeilen.append(_t('{0}: noch nicht gemacht').format(name))
                    continue
                datum = datetime.datetime.fromtimestamp(pfad.stat().st_mtime).strftime("%d.%m.%Y %H:%M")
                ports = _t("PORT 1 + 2") if c.two_port and art == "port" else _t("PORT 1")
                zeilen.append(_t('{0}: {1}, {2} bis {3}, vom {4}').format(name, ports, fmt_freq(c.freq[0]), fmt_freq(c.freq[-1]), datum))
            except Exception:
                continue
        if not zeilen:
            return ""
        return "\n".join(zeilen) + "\n" + _t("Beim Messen nimmt SimpleVNA selbst die passende.")

    def mp_umschalten(self):
        self.mp_offen = not self.mp_offen
        self.mp_card.setVisible(self.mp_offen)
        self.mp_toggle.setText(_t("Messplatz ausblenden") if self.mp_offen
                               else _t("Bauteile mit Messkabel messen? Messplatz kalibrieren …"))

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
            self.head.setText(_t('Schritt {0} von {1}: {2}').format(self.step + 1, self.count(), head))
            self.text.setText(text + _t("\n\nDann auf „Messen“ drücken und warten, bis der Balken ganz durchgelaufen "
                                     "ist. Das Gerät piept zweimal, braucht danach aber noch einen Moment."))
            self.setup.hide()
            self.wiring.hide()
            self.bild.set(key)
            self.bild.show()
            self.stop.show()
            self.bar.setValue(0)
            self.go.setText(_t("Messen"))
            self.go.setEnabled(True)
            return
        _key, head, text = STEPS[self.sx()]
        self.bild.hide()
        self.head.setText(_t('Schritt {0} von {1}: {2}').format(self.step + 1, self.count(), head))
        lang = ""
        if self.plan.currentData() in ("baender", "voll"):
            dauer = _t("mehrere Minuten, die Restzeit steht unter dem Balken")
            lang = (_t('\n\nAchtung, dieser Schritt dauert lange: {0}. Prozentzahl und Balken zeigen, wie weit die Messung ist. Solange der Balken vorangeht, funktioniert alles, auch wenn es sich so anfühlt, als würde nichts passieren. Bitte nichts am Aufbau ändern, bis er ganz durch ist.').format(dauer))
        if _key == "load" and self.two.isChecked():
            text += _t("\n\nDanach misst das Programm gleich noch das Übersprechen zu PORT 2. Dafür musst du nichts umstecken, "
                       "lass PORT 2 einfach frei.")
        self.text.setText(text + lang + _t("\n\nDann auf „Messen“ drücken."))
        self.setup.hide()
        self.wiring.set(*{"open": ("OFFEN",), "short": ("KURZSCHLUSS",), "load": ("DUMMYLOAD",),
                          "isolation": ("DUMMYLOAD", _t("frei lassen")),
                          "through": (_t("Kabel zu PORT 2"), _t("Kabel zu PORT 1"))}[_key])
        self.wiring.show()
        self.stop.show()
        self.bar.setValue(0)
        self.go.setText(_t("Messen"))
        self.go.setEnabled(True)

    def next(self):
        if self.step < 0:
            if self.geraet_modus:
                # jede Art braucht ihren eigenen Platz, sonst wuerde die andere Kalibrierung ueberschrieben
                fremd = self.app.device.geraete_kal_platz("port" if self.mp_mode else "messplatz")
                if fremd is not None and fremd == (self.mp_slot if self.mp_mode else self.slot).value():
                    self.mp_mode = False
                    self.overview(_t('⚠ Der Speicherplatz {0} gehört schon zur anderen Kalibrierung und würde überschrieben. Bitte einen anderen Platz wählen.').format(fremd))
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
        self.go.setText(_t("Misst …"))
        if gesamt > 300:   # Messung dauert etwas (auch bei den kurzen Plänen): etwas zum Lesen und Schmunzeln
            self.plausch.start()

        schritt = {"open": 1, "short": 2, "load": 3, "isolation": 3, "through": 4}.get(key, 0)

        erster = self.step == 0

        def work(job):
            if erster:   # H4: erst die passende Tabelle der Taktquelle finden, dann kalibrieren
                self.app.device.h4_chip_abgleichen(job.cancelled)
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
            self.overview(_t("⚠ Während des Kalibrierens wurde der VNA gewechselt."))
            self.head.setText(_t("Bitte noch einmal"))
            return
        self.new.freq = data[0]
        setattr(self.new, STEPS[self.step][0], data[1])
        if data[2] is not None:
            self.new.thrurefl = data[2]
        if self.step == 2:
            problem = self.new.check()
            if not problem and not getattr(self, "_verdacht_gemeldet", False):
                problem = self.new.verdacht_defekt()   # nur einmal: beim zweiten Versuch gilt die Messung
                self._verdacht_gemeldet = bool(problem)
            elif not problem:
                self._verdacht_gemeldet = False
            if problem:
                self.new = None
                self.overview("⚠ " + problem)
                self.head.setText(_t("Bitte noch einmal"))
                return
        self.step += 1
        if self.step < self.count():
            self.show_step()
            if STEPS[self.step][0] == "isolation":
                # am Aufbau aendert sich nichts: gleich weitermessen, ohne zweiten Klick
                QtCore.QTimer.singleShot(200, self.next)
                return
            if self.step == 1 and self.app.device.h4_chip_meldung:
                self.text.setText(self.app.device.h4_chip_meldung + "\n\n" + self.text.text())
            return
        self.app.device.cal_step(0)
        mp = self.messplatz()
        self.new.art = "messplatz" if mp else "port"
        self.new.std = dict(self.app.cal.std)
        self.new.kit = self.app.cal.kit
        self.app.cal = self.new
        self.new.save()
        telemetrie.ereignis(self.app, "kalibrierung", ok=True, **telemetrie.kal_kennzahlen(self.new))
        self.app.update_status()
        self.overview("⚠ " + core.doubt_text(self.app.device.doubt, self.app.device.doubt_freqs) if self.app.device.doubt else "")
        self.head.setText(_t("✔ Messplatz kalibriert") if mp else _t("✔ Fertig kalibriert"))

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
            ergebnis = (self.work(self), None)
        except Exception as exc:  # Meldung in der Oberflaeche zeigen
            ergebnis = (None, exc)
        try:
            self.done.emit(*ergebnis)
        except RuntimeError:  # Fenster ist inzwischen geschlossen: niemand wartet mehr auf das Ergebnis
            pass


class Main(QtWidgets.QMainWindow):
    def __init__(self, device=None, cal=None):
        super().__init__()
        self.setWindowTitle(_t("SimpleVNA PC"))
        self.setWindowIcon(logo.icon())
        self.setStyleSheet(T.stylesheet())
        self.device = device or core.Device()
        self.cal = cal if cal is not None else core.Calibration.load_safe()
        self.job = None
        self.connected = False
        self.flashing = False

        root = QtWidgets.QWidget()
        self.setCentralWidget(root)
        self.flaggen = sprachwahl.Flaggen(self, root)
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
        names.addWidget(label(_t('Version {0} · {1}').format(meta.VERSION, meta.CALL), "sub"))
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
                (_t("Antenne prüfen"), _t("Kabel prüfen"), _t("Filter / Durchgang"), _t("Assistenten"), _t("Kalibrieren"), _t("Bauen"), _t("Bauteile"), _t("Experte"), _t("Gerät"),
                 _t("Aussehen"), _t("Verstehen"), _t("Über SimpleVNA"), _t("Firmware && Updates"), _t("Gerät einstellen")), self.pages)):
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
        shown = ((None, (0,)), (_t("MESSEN"), (1, 2, 6, 3)), (_t("EINSTELLUNGEN"), (4, 8, 13, 9, 12)),
                 (_t("WERKZEUGE"), (5, 7)), (_t("HILFE"), (10, 11)))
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
        self.hint = button(_t("⬆ Neue Fassung verfügbar"), lambda: self.nav.buttons()[12].click())
        self.hint.hide()
        sl.addWidget(self.hint)
        sl.addWidget(button(_t("✉ Feedback senden"), self.open_feedback))
        sl.addSpacing(6)
        self.updates.found.connect(self.hint.setVisible)
        # Anklicken fuehrt zur passenden Seite: Kalibrierung bzw. Geraet
        self.cal_state = klick_label(lambda: self.show_page(4), name="state", wrap=True)
        self.dev_state = klick_label(lambda: self.show_page(8), name="state", wrap=True)
        self.bestaetigt = False
        self.retry = button(_t("Neu verbinden"), lambda: self.connect_device())
        self.other = button(_t("Anderes Gerät verbinden …"), self.connect_other)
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
        self.watch_da.connect(self.watch_anwenden, QtCore.Qt.ConnectionType.QueuedConnection)
        self.watcher.start(2000)

    def open_feedback(self):
        self.feedback = feedback.Dialog(self)
        self.feedback.show()

    def explain(self, key):
        title = {"antenne": _t("Antenne prüfen"), "kabel": _t("Kabel prüfen"), "filter": _t("Filter und Durchgang"),
                 "experte": _t("Experte"), "kalibrieren": _t("Kalibrieren")}[key]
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
                r.verdict.setStyleSheet(_t('font-size:{0}pt; font-weight:700; color:{1};').format(T.size + 7, T.level(r.level)))
            page.wiring.update()
        for w in self.findChildren(QtWidgets.QWidget):
            w.update()

    def kal_verlassen_fragen(self):
        """Während des Kalibrierens woandershin geklickt: nachfragen, True = wirklich wechseln."""
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle(_t("Kalibrierung läuft"))
        box.setText(_t("Die Kalibrierung läuft noch."))
        box.setInformativeText(
            _t("Wenn du jetzt die Seite wechselst, wird sie abgebrochen und die bisher gemessenen Schritte gehen verloren. "
            "Das Messen dauert dann wieder von vorn."))
        bleiben = box.addButton(_t("Hier bleiben"), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(_t("Trotzdem wechseln und abbrechen"), QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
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
            self.cal_state.setText(_t("● Schalte Kalibrierung um …"))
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
        for _seite in getattr(self, "pages", []):   # Seiten mit geräteabhängigen Teilen blenden sie je nach Gerät ein oder aus
            if hasattr(_seite, "sichtbarkeit"):
                _seite.sichtbarkeit()
        try:   # Die Kalibrierseite richtet sich nach dem Gerät: ändert sich Verbindung oder Gerät, neu aufbauen (nur wenn sie ruht)
            _sig = (bool(self.connected), getattr(getattr(self.device.erkennung, "profil", None), "key", None))
            if _sig != getattr(self, "_kal_sig", None) and len(getattr(self, "pages", [])) > 4:
                self._kal_sig = _sig
                if self.pages[4].step < 0:
                    self.pages[4].overview()
        except Exception:
            pass
        ports = _t("PORT 1 + 2") if self.cal.two_port else _t("PORT 1")
        if self.cal.art == "messplatz":
            ports = _t("Messplatz")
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
                self.cal_state.setText(_t("● Bereich auf das Gerät gekürzt"))
                self.cal_state.setStyleSheet(f"color:{T.warn};")
                self.cal_state.setToolTip(hinweis)
            elif hinweis:   # die letzte Messung wurde auf den kalibrierten Bereich des Geräts gekürzt
                self.cal_state.setText(_t("● Nur Teilbereich kalibriert"))
                self.cal_state.setStyleSheet(f"color:{T.warn};")
                self.cal_state.setToolTip(hinweis + _t("\nAm Gerät den ganzen gewünschten Bereich kalibrieren."))
            elif self.device.geraete_kal_moeglich() and self.device.geraete_kal_art() == "":
                self.cal_state.setText(_t("● Bitte über SimpleVNA kalibrieren"))
                self.cal_state.setStyleSheet(f"color:{T.warn};")
                self.cal_state.setToolTip(
                    _t("Dieses Gerät wurde noch nicht mit SimpleVNA kalibriert. Was am Gerät vorher eingestellt oder "
                    "kalibriert wurde, kennt das Programm nicht. Nur eine Kalibrierung über „Kalibrieren“ stellt "
                    "sicher, dass die Messwerte stimmen."))
            else:
                kal_info = ""
                if self.device.geraete_kal_moeglich():
                    p, m = self.device.geraete_kal_platz("port"), self.device.geraete_kal_platz("messplatz")
                    kal_info = (_t("Normale Kalibrierung (Antenne, Kabel, Filter): ")
                                + (_t('Speicherplatz {0}').format(p) if p is not None else _t("noch nicht gemacht"))
                                + _t("\nMessplatz (Bauteile mit Messkabel): ")
                                + (_t('Speicherplatz {0}').format(m) if m is not None else _t("noch nicht gemacht"))
                                + _t("\nSimpleVNA schaltet beim Messen selbst auf die passende um.\n\n"))
                    if self.device.geraete_kal_art() == "messplatz":
                        self.cal_state.setText(_t("● Messplatz-Kalibrierung aktiv"))
                    else:
                        self.cal_state.setText(_t("● Normale Kalibrierung aktiv"))
                elif self.device.geraete_mp_h4() and self.device.geraete_kal_art() == "messplatz":
                    self.cal_state.setText(_t("● Messplatz-Kalibrierung aktiv"))
                else:
                    self.cal_state.setText(_t("● Kalibrierung am Gerät"))
                self.cal_state.setStyleSheet(f"color:{T.accent};")
                e = self.device.erkennung
                if e is not None and e.profil is not None and e.profil.key == "sv4401a":
                    # der SV4401A verrät seinen kalibrierten Bereich nicht und liefert außerhalb falsche Zahlen
                    self.cal_state.setToolTip(kal_info +
                        _t("Dieses Gerät sagt nicht, in welchem Frequenzbereich es kalibriert ist. Außerhalb davon "
                        "liefert es falsche Werte, ohne das zu melden. Miss nur in dem Bereich, den du am Gerät "
                        "kalibriert hast (Anzeige oben am Gerät), oder kalibriere am Gerät 50 kHz bis 4,4 GHz."))
                else:
                    self.cal_state.setToolTip("")
        elif self.cal.phase_alt:
            self.cal_state.setText(_t("● Bitte neu kalibrieren (neue Firmware)"))
            self.cal_state.setStyleSheet(f"color:{T.warn};")
        elif self.cal.valid and not self.connected:
            self.cal_state.setText(_t("● Kalibrierung gespeichert"))
            self.cal_state.setStyleSheet(f"color:{T.dim};")
        elif self.cal.valid and self.cal.device and self.cal.device == self.device.serial:
            self.cal_state.setText(_t('● Kalibriert ({0})').format(ports))
            self.cal_state.setStyleSheet(f"color:{T.accent};")
        elif self.cal.valid and self.cal.device and self.device.serial:
            self.cal_state.setText(_t("● Kalibrierung von einem anderen Gerät, bitte neu kalibrieren"))
            self.cal_state.setStyleSheet(f"color:{T.warn};")
        elif self.cal.valid:
            self.cal_state.setText(_t('● Kalibriert, Gerät unbekannt').format())
            self.cal_state.setStyleSheet(f"color:{T.warn};")
        else:
            self.cal_state.setText(_t("● Nicht kalibriert"))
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
            self.dev_state.setText(_t("● Kein Gerät"))
            self.dev_state.setStyleSheet(f"color:{T.bad};")
        self.retry.setVisible(not self.connected)
        anderes = bool(getattr(self, "_andere_zuletzt", False))   # vom Wachfaden, nie hier den Treiber fragen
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
            return _t("Gerät verbunden")
        if len(e.kandidaten) > 1:
            if all(p.protokoll == "v2" for p in e.kandidaten):
                return _t("NanoVNA V2 verbunden (Modell nicht sicher)")
            return _t("LiteVNA verbunden (Modell nicht sicher)")
        p = e.kandidaten[0]
        text = _t('{0} verbunden').format(p.name)
        art = self.device.firmware_art()
        if art:
            text += {"simplevna": _t(" · SimpleVNA-Firmware"), "dipstick": _t(" · DipStick-Firmware"), "original": _t(" · Original-Firmware")}[art]
        if not p.geprueft:
            text += _t(" · Beta, noch nicht geprüft")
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
                self._fw_funktionen_lesen()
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
                self._schliessen_nebenher()
                self.update_status()
                if failed:
                    failed()
                if isinstance(error, (core.BootloaderGeraet, core.AnschlussBelegt)):
                    telemetrie.ereignis(self, "verbinden", ok=False, fehler=type(error).__name__)
                if isinstance(error, core.BootloaderGeraet):   # keine Fehlermeldung: zur Firmware-Seite
                    self.bootloader_melden(self.device.port or "")
                    return
                if isinstance(error, core.AnschlussBelegt):
                    self.belegt_melden(error)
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
        self.hinweis = (_t("Anderer VNA erkannt.\n\nFür dieses Gerät ist schon eine Kalibrierung gespeichert. Sie wurde "
                        "geladen.") if new.valid else
                        _t("Anderer VNA erkannt.\n\nFür dieses Gerät gibt es noch keine Kalibrierung. Bitte unter "
                        "„Kalibrieren“ neu messen. Die Werte des anderen Geräts bleiben gespeichert."))
        QtWidgets.QMessageBox.information(self, _t("SimpleVNA PC"), self.hinweis)

    watch_da = QtCore.Signal(object, object, object, object)
    _watch_laeuft = False

    def watch(self):
        """Merkt, wenn ein VNA abgezogen oder angesteckt wird.

        Alles, was den USB-Treiber anfasst (Anschlussliste, Anfrage an das Gerät, Bootloader-Prüfung), läuft in einem
        eigenen Faden: Hängt der Treiber, bleibt nur dieser Faden stehen, nie das Fenster."""
        if self.updates.locked or self.job or self._watch_laeuft:
            return
        self.ticks += 1
        text_fam = bool(self.connected and self.device.text_family)
        stumm_fragen = bool(self.connected and not self.device.text_family and self.ticks % 2 == 0)
        boot_suchen = bool(not self.connected and self.ticks % 2 == 0)
        self._watch_laeuft = True

        def messen():
            try:
                found = core.present()
                andere = core.present_andere()
                stumm = None
                if stumm_fragen and self.device.port in found:
                    stumm = self.geraet_stumm()
                boot = self.bootloader_suchen(found) if boot_suchen and found else None
                self.watch_da.emit(found, andere, stumm, boot)
            except Exception:
                self.watch_da.emit(None, None, None, None)

        threading.Thread(target=messen, daemon=True).start()

    def geraet_schliessen(self, wartezeit=3.0):
        """Gerät schließen, aber höchstens `wartezeit` Sekunden warten: bleibt der USB-Treiber stehen, darf das Fenster nicht mit."""
        t = threading.Thread(target=self.device.close, daemon=True)
        t.start()
        t.join(wartezeit)

    def _schliessen_nebenher(self):
        """Gerät schließen, ohne das Fenster zu blockieren, falls der USB-Treiber dabei stehen bleibt."""
        threading.Thread(target=self.device.close, daemon=True).start()

    def watch_anwenden(self, found, andere, stumm, boot):
        self._watch_laeuft = False
        if found is None:
            return
        self._andere_zuletzt = bool(andere)
        if self.updates.locked or self.job:
            return
        if self.connected and self.device.text_family:  # Gerät der NanoVNA-Familie: nur das Abziehen merken
            if andere is not None and self.device.port not in andere:
                self.connected = False
                self._schliessen_nebenher()
                self.update_status()
            return
        if stumm:   # Anschluss ist noch da, das Geraet antwortet aber nicht mehr (zum Beispiel im Bootloader)
            self.connected = False
            self._schliessen_nebenher()
            self.update_status()
            self.boot_geprueft = set()
            return
        if self.connected and self.device.port not in found:
            self.connected = False
            self._schliessen_nebenher()
            self.update_status()
        elif self.connected and found[self.device.port] != self.device.serial:
            self.connected = False
            self._schliessen_nebenher()
            self.connect_device(quiet=True)
        elif not self.connected and found and (not self.seen or self.ticks % 3 == 0):
            self.connect_device(quiet=True)  # auch spaeter noch einmal versuchen
        if not self.connected and found:
            if boot:
                self.bootloader_melden(boot)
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

    def bootloader_suchen(self, found):
        """Ein VNA, der im Bootloader wartet (kein Messgeraet), wird erkannt (läuft im Wachfaden, öffnet nur kurz)."""
        neu = [p for p in found if p not in self.boot_geprueft]
        if not neu:
            return None
        self.boot_geprueft = set(self.boot_geprueft) | set(neu)
        for port in neu:
            info = flasher._probe_v2(port)   # oeffnet den Anschluss kurz, aendert nichts am Geraet
            if info and info["mode"] == "bootloader":
                return port
        return None

    def bootloader_melden(self, port):
        self.nav.buttons()[12].click()
        wo = f"an {port} " if port else ""
        self.updates.status.setText(
            _t('Gerät {0}wartet im Bootloader (schwarzer Bildschirm). Es ist bereit zum Aufspielen: oben den Haken setzen, dann die gewünschte Firmware aufspielen. Zurück zum Messen: Gerät aus- und wieder einschalten.').format(wo))

    def _fw_funktionen_lesen(self):
        """Im Arbeitsfaden: welche geräteabhängigen Funktionen das verbundene Gerät kann (steuert, was die Seite "Gerät" zeigt)."""
        f = {"sd": False, "besitzer": False, "leistung": False}
        try:
            from . import besitzer, sdkarte
            dev = self.device
            f["sd"] = bool(sdkarte.kann(dev))
            f["besitzer"] = bool(besitzer.kann(dev) and not dev._ist_h4())   # die H4-Firmware (V1.x) hat keinen "owner"-Befehl
            f["leistung"] = bool(dev.vna is not None and not getattr(dev, "text_family", False))
        except Exception:
            pass
        self.fw_funktionen = f

    def connect_device(self, quiet=False):
        if self.updates.locked or self.job or self.connected:  # laeuft schon oder ist schon verbunden: nichts doppelt oeffnen
            if self.connected and not quiet:
                self.update_status()
            return
        self.dev_state.setText(_t("Verbinde …"))

        def read(_job):
            text = self.device.firmware_text()
            if T.uhr_sync:   # Uhr des Geräts auf PC-Zeit (nur SimpleVNA-Firmware, nur wenn sie abweicht)
                self.device.uhr_abgleichen(text)
            self._fw_funktionen_lesen()
            try:   # nur die Versionsnummer der Firmware (nicht den ganzen Info-Text) für die anonyme Rückmeldung
                nr = flasher.firmware_number(text)
                self._tele_fw = ("V" + nr) if nr else ""
                h4 = self.device.h4_firmware_version()   # H4 mit SimpleVNA-Firmware: eigene Versionszeile
                if h4:
                    self._tele_fw = "V" + h4
            except Exception:
                self._tele_fw = ""
            try:   # Hardware-Register für die anonyme Rückmeldung, hier im Arbeitsfaden (nie während einer Messung)
                self._tele_register = self.device.identity()
            except Exception:
                self._tele_register = None
            try:   # USB-Kennung (Hersteller:Produkt) des Anschlusses, ebenfalls hier und nicht im Fenster-Faden
                from serial.tools import list_ports
                self._tele_usb = None
                for p in list_ports.comports():
                    if p.device == self.device.port:
                        vid, pid = core.usb_id(p)
                        if vid is not None:
                            self._tele_usb = "%04X:%04X" % (vid, pid)
            except Exception:
                self._tele_usb = None
            return text

        def got(text):
            if text is not None:
                self.updates.set_device(text)
                telemetrie.ereignis(self, "verbinden", ok=True)
                # Die Kalibrierseite richtet sich nach dem Gerät (Kalibrieren im Gerät, Messplatz). Wurde sie vor dem
                # Verbinden geöffnet, zeigte sie sonst die Ansicht ohne Gerät, bis man sie neu öffnet.
                try:
                    if self.pages[4].step < 0:
                        self.pages[4].overview()
                except Exception:
                    pass

        self.run(read, got, quiet=quiet)

    def belegt_melden(self, error):
        """Gerät ist da, aber belegt. Unter Windows macht das Programm den Anschluss selbst frei (wie Kabel abziehen und
        anstecken), ohne dass jemand etwas klicken muss; nur wenn das nicht klappt, kommt eine Meldung."""
        if getattr(self, "_reset_laeuft", False) or time.monotonic() - getattr(self, "_reset_zeit", -999) < 60:
            return   # laeuft schon oder gerade erst versucht: nicht im Kreis drehen
        self._reset_zeit = time.monotonic()
        if sys.platform != "win32" or not getattr(error, "port", ""):
            box = QtWidgets.QMessageBox(self)
            box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
            box.setWindowTitle("SimpleVNA")
            box.setText(str(error))
            box.addButton(_t("Später"), QtWidgets.QMessageBox.ButtonRole.RejectRole)
            box.exec()
            return
        self._reset_laeuft = True
        self.dev_state.setText(_t("Anschluss wird freigemacht …"))
        ergebnis = {}
        port = error.port

        def arbeit():   # im Hintergrund: das Fenster bleibt bedienbar
            try:
                ergebnis["ok"] = core.anschluss_zuruecksetzen(port)
            except Exception:
                ergebnis["ok"] = False
        threading.Thread(target=arbeit, daemon=True).start()
        timer = QtCore.QTimer(self)

        def pruefen():
            if "ok" not in ergebnis:
                return
            timer.stop()
            self._reset_laeuft = False
            if ergebnis["ok"]:
                self.connect_device(quiet=True)
            else:
                self.update_status()
                QtWidgets.QMessageBox.information(self, "SimpleVNA", _t("Der Anschluss ließ sich nicht freimachen (oder die Erlaubnis wurde abgelehnt). "
                                               "Bitte das USB-Kabel am Gerät kurz abziehen und wieder anstecken."))
        timer.timeout.connect(pruefen)
        timer.start(200)

    def connect_other(self):
        """Gerät der NanoVNA-Familie verbinden. Nur nach sicherer Erkennung oder nach Bestätigung durch den Nutzer."""
        if self.updates.locked or self.job:
            return
        self.dev_state.setText(_t("Verbinde …"))

        def task(job):
            if not core.present_andere():   # die USB-Liste fragt den Treiber: nie im Fenster-Faden
                raise core.GeraetWeg()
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
            if isinstance(error, core.GeraetWeg):
                self.update_status()
                return
            if error is not None:
                self.connected = False
                self._schliessen_nebenher()
                self.update_status()
                self.problem(error)
                return
            self.bestaetigt = False
            self.update_status()
            self.hinweis = (_t('{0}.\n\nDas Gerät rechnet die Kalibrierung selbst. Bitte am Gerät kalibrieren. Die Kalibrierung von SimpleVNA wird hier nicht verwendet.').format(self.device_label()))
            QtWidgets.QMessageBox.information(self, _t("SimpleVNA PC"), self.hinweis)

        job.done.connect(finished, Qt.ConnectionType.QueuedConnection)
        job.thread.start()

    def ask_confirm(self, erkennung):
        """Gerät nicht sicher erkannt: Nutzer muss es ausdrücklich bestätigen."""
        names = ", ".join(p.name for p in erkennung.kandidaten) or _t("unbekannt")
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle(_t("SimpleVNA PC"))
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setText(_t('Dieses Gerät konnte nicht sicher erkannt werden.\n\nMöglich: {0}.\n{1}\n\nDiese Geräte sind noch nicht von uns geprüft (Beta). Verbinden ist nur lesend und ändert nichts am Gerät. Trotzdem nur verbinden, wenn du sicher bist, welches Gerät es ist.').format(names, erkennung.grund))
        check = QtWidgets.QCheckBox(_t("Ich bin sicher, dass es eines dieser Geräte ist"))
        box.setCheckBox(check)
        ok = box.addButton(_t("Verbinden"), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(_t("Abbrechen"), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        ok.setEnabled(False)
        check.toggled.connect(ok.setEnabled)
        telemetrie.ereignis(self, "unbekannt", ok=False, kandidaten=names[:120])
        box.exec()
        if box.clickedButton() is ok and check.isChecked():
            self.bestaetigt = True
            self.connect_other()

    def problem(self, error):
        text = str(error)
        if "PermissionError" in text or "Zugriff" in text or "could not open" in text:
            text = (_t("Der Anschluss ist belegt.\n\nIst NanoVNA-Saver noch geöffnet? "
                    "Bitte dort schließen und dann „Neu verbinden“ drücken."))
        self.last_error = text
        QtWidgets.QMessageBox.warning(self, _t("SimpleVNA PC"), text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "flaggen"):
            self.flaggen.positioniere()

    def showEvent(self, event):
        super().showEvent(event)
        self.flaggen.positioniere()

    def closeEvent(self, event):
        if self.flashing:
            QtWidgets.QMessageBox.information(self, _t("SimpleVNA PC"), _t("Die Firmware wird gerade geschrieben. Bitte warten."))
            event.ignore()
            return
        self.cancel()
        if self.job:
            self.job.thread.join(5)
        # Gerät im Hintergrund schließen: bleibt der USB-Treiber dabei stehen, darf das Fenster nicht mit hängen
        # (sonst schließt es sich erst, wenn man das Kabel zieht)
        t = threading.Thread(target=self.device.close, daemon=True)
        t.start()
        t.join(2)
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


def haenger_waechter(app):
    """Schreibt auf, wo das Programm haengt (Fenster reagiert > 8 s nicht): Datei haenger.log im Programmordner der Daten.
    Hilft bei Meldungen 'SimpleVNA haengt'. Kostet nichts: ein Ticker im Fenster und ein Wachfaden."""
    import faulthandler
    import threading
    stand = {"t": time.monotonic(), "gemeldet": False}
    ticker = QtCore.QTimer(app)
    ticker.timeout.connect(lambda: stand.update(t=time.monotonic(), gemeldet=False))
    ticker.start(1000)
    app._ticker = ticker

    def wache():
        while True:
            time.sleep(2)
            if time.monotonic() - stand["t"] > 8 and not stand["gemeldet"]:
                stand["gemeldet"] = True
                try:
                    with open(core.data_dir() / "haenger.log", "a", encoding="utf-8") as f:
                        f.write("\n=== Fenster reagiert nicht mehr, %s ===\n" % time.strftime("%d.%m.%Y %H:%M:%S"))
                        f.flush()
                        faulthandler.dump_traceback(file=f, all_threads=True)
                except Exception:
                    pass
    threading.Thread(target=wache, daemon=True).start()


def _qt_uebersetzungen():
    """Ordner der Qt-Uebersetzungen (Qt 6 und, fuer die Windows-7-Fassung, Qt 5)."""
    info = QtCore.QLibraryInfo
    if hasattr(info, "path"):
        return info.path(info.LibraryPath.TranslationsPath)
    return info.location(info.TranslationsPath)


_QT5 = QtCore.qVersion().startswith("5.")   # Windows 7/8 (Classic-Fassung)


class ZoomFenster(QtWidgets.QGraphicsView):
    """Verkleinerte Darstellung fuer Qt 5 (Windows 7/8): Qt 5 zeichnet bei einem Skalierungsfaktor unter 1 ungestreckt und
    schneidet ab. Darum liegt das Hauptfenster hier in einer Ansicht, die es gleichmaessig verkleinert; es hat dann
    die Groesse Bildschirm / Faktor und passt ohne Scrollen auf kleine Bildschirme (1024 x 768, 1366 x 768)."""

    def __init__(self, haupt, faktor):
        super().__init__()
        self.haupt, self.faktor = haupt, faktor
        self.setScene(QtWidgets.QGraphicsScene(self))
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QtWidgets.QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.TextAntialiasing
                            | QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        self.setBackgroundBrush(QtGui.QColor(T.bg))
        self.setTransform(QtGui.QTransform.fromScale(faktor, faktor))
        self.setWindowTitle(haupt.windowTitle())
        self.setWindowIcon(haupt.windowIcon())
        self.proxy = self.scene().addWidget(haupt, Qt.WindowType.Widget)
        haupt.show()
        QtWidgets.QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        """Meldungen und Dialoge des Hauptfensters liegen ebenfalls in der Ansicht (verkleinert): in die Mitte setzen."""
        if event.type() == QtCore.QEvent.Type.Show and isinstance(obj, QtWidgets.QWidget) and obj.isWindow():
            p = obj.graphicsProxyWidget()
            if p is not None and p is not self.proxy:
                QtCore.QTimer.singleShot(0, lambda p=p: self._mitte(p))
        return False

    def _mitte(self, p):
        try:
            # keine blaue "Qt"-Titelleiste: Rahmen im Programmstil (dunkel, Akzentlinie) statt der Windows-Dekoration
            p.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
            w = p.widget()
            if w is not None:
                w.setObjectName("meldung")
                w.setStyleSheet(f"#meldung {{ border:2px solid {T.accent}; border-radius:10px; }}")
            r = self.scene().sceneRect()
            b = p.boundingRect()
            p.setPos(max(0.0, r.width() / 2 - b.width() / 2), max(0.0, r.height() / 2 - b.height() / 2))
        except RuntimeError:   # Dialog schon wieder weg
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w, h = self.viewport().width() / self.faktor, self.viewport().height() / self.faktor
        self.scene().setSceneRect(0, 0, w, h)
        self.haupt.resize(int(w), int(h))

    def closeEvent(self, e):
        if self.haupt.close():
            e.accept()
        else:
            e.ignore()


_FAKTOR_DATEI = "ui_faktor.json"


def _faktor_lesen():
    try:
        d = json.loads((core.data_dir() / _FAKTOR_DATEI).read_text(encoding="utf-8"))
        return float(d["f"]), str(d["bildschirm"])
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


def _faktor_berechnen(w, h):
    """Gleichmaessiger Skalierungsfaktor fuer die ganze Oberflaeche nach der Groesse des Hauptbildschirms (Qt-Einheiten, die
    Windows-Skalierung ist schon eingerechnet). Das Layout braucht mindestens etwa 1560 x 860: kleinere Bildschirme
    verkleinern alles gleichmaessig (nichts wird abgeschnitten, kein waagerechtes Scrollen), sehr grosse (ab etwa
    2400 x 1350: 4K bei 100 %, 8K, 86 Zoll) vergroessern es. Dazwischen bleibt alles wie es ist."""
    klein = min(w / 1560.0, h / 860.0)
    f = klein if klein < 1 else max(1.0, min(w / 2400.0, h / 1350.0))
    f = max(0.55, min(f, 4.0))
    if f >= 1.0:
        return 1.0 if f < 1.15 else round(f, 2)   # kleine Vergroesserungen lohnen den Neustart nicht
    return 1.0 if f > 0.97 else round(f, 2)


def faktor_vor_start():
    """Vor dem Erzeugen der Anwendung: den zuletzt gemessenen Faktor setzen (Qt liest ihn nur beim Start)."""
    if os.environ.get("QT_SCALE_FACTOR") or os.environ.get("SIMPLEVNA_KEINE_SKALIERUNG"):
        return
    f, _ = _faktor_lesen()
    if f and f < 1.0 and _QT5:
        os.environ["SIMPLEVNA_ZOOM"] = str(f)   # Qt 5 kann nicht unter 1 skalieren: das Fenster zoomt selbst (ZoomFenster)
    elif f and f != 1.0:
        os.environ["QT_SCALE_FACTOR"] = str(f)
        os.environ["SIMPLEVNA_FAKTOR"] = str(f)


def faktor_pruefen(app):
    """Nach dem Start: stimmt der Faktor noch zum Bildschirm? Wenn nicht (erster Start, anderer Monitor), wird er gemerkt und
    das Programm startet einmal neu, damit er gilt. Gibt True zurueck, wenn ein Neustart laeuft."""
    if os.environ.get("QT_SCALE_FACTOR") and not os.environ.get("SIMPLEVNA_FAKTOR"):
        return False   # vom Anwender selbst gesetzt
    if os.environ.get("SIMPLEVNA_KEINE_SKALIERUNG"):
        return False
    try:
        aktuell = float(os.environ.get("SIMPLEVNA_FAKTOR", "1"))
        g = app.primaryScreen().availableGeometry()
        w, h = g.width() * aktuell, g.height() * aktuell   # Groesse ohne unseren Faktor
        neu = _faktor_berechnen(w, h)
        schluessel = "%dx%d" % (round(w), round(h))
        alt, alt_schl = _faktor_lesen()
        if alt != neu or alt_schl != schluessel:
            (core.data_dir() / _FAKTOR_DATEI).write_text(json.dumps({"f": neu, "bildschirm": schluessel}), encoding="utf-8")
        if _QT5 and aktuell == 1.0:
            if neu < 1.0:
                os.environ["SIMPLEVNA_ZOOM"] = str(neu)   # gilt sofort, kein Neustart noetig
                return False
            os.environ.pop("SIMPLEVNA_ZOOM", None)
        if abs(neu - aktuell) > 0.04 and "--skalneu" not in sys.argv:
            orig = getattr(sys, "orig_argv", None) or [sys.executable] + sys.argv[1:]
            QtCore.QProcess.startDetached(sys.executable, [a for a in orig[1:] if a not in ("--neustart", "--skalneu")] + ["--neustart", "--skalneu"])
            return True
    except Exception:
        pass
    return False


def main():
    T.load()
    core.load_bands()
    advice.load_own()
    faktor_vor_start()
    if QtCore.qVersion().startswith("5."):   # Windows 7/8 (Qt 5): ohne diese Schalter zeichnet QT_SCALE_FACTOR nur einen Teil des Fensters
        QtCore.QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QtCore.QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QtWidgets.QApplication(sys.argv)
    core.GUI_FADEN = threading.get_ident()
    if faktor_pruefen(app):
        return
    # Nur ein SimpleVNA gleichzeitig: ein zweites würde um das Gerät streiten und beide hängen lassen.
    sperre = QtCore.QLockFile(str(core.data_dir() / "simplevna.lock"))
    sperre.setStaleLockTime(0)   # nur eine Sperre eines beendeten Programms gilt als verwaist
    # nach einem Neustart (Sprachwechsel) kann das alte Programm noch kurz laufen: dann warten statt abweisen
    if not sperre.tryLock(15000 if "--neustart" in sys.argv else 100):
        QtWidgets.QMessageBox.information(None, "SimpleVNA", _t("SimpleVNA läuft schon (vielleicht als Fenster, das du nicht siehst). "
                                 "Bitte dieses Programm benutzen oder das andere zuerst schließen. Hängt es, im Task-Manager „SimpleVNA“ beenden."))
        return
    app._sperre = sperre
    haenger_waechter(app)
    deutsch = (QtCore.QLocale(QtCore.QLocale.English, QtCore.QLocale.UnitedStates) if i18n.ist_englisch()
               else QtCore.QLocale(QtCore.QLocale.German, QtCore.QLocale.Germany))
    deutsch.setNumberOptions(QtCore.QLocale.OmitGroupSeparator)
    QtCore.QLocale.setDefault(deutsch)
    app.setStyle("Fusion")
    rad = RadAusserFokus(app)
    app.installEventFilter(rad)
    app.setWindowIcon(logo.icon())
    if sys.platform == "win32":  # eigenes Symbol in der Taskleiste
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(_t("DO1ANB.SimpleVNA"))
    translator = QtCore.QTranslator(app)
    if not i18n.ist_englisch():
        if translator.load("qtbase_de", _qt_uebersetzungen()):
            app.installTranslator(translator)
        else:   # Linux/Pi/Mac ohne Qt-Übersetzungsdateien: Standardknöpfe selbst auf Deutsch (sonst "Yes/No")
            app.installTranslator(KnopfUebersetzer(app))
    bars = chrome.TitleBars(app)
    app.installEventFilter(bars)
    window = Main()
    zoom = float(os.environ.get("SIMPLEVNA_ZOOM") or 0)
    if _QT5 and 0 < zoom < 1:
        host = ZoomFenster(window, zoom)
        app._zoomfenster = host
        host.showMaximized()
    elif window.restore_window():
        window.show()          # restoreGeometry stellt auch "maximiert" und den Monitor wieder her
    else:
        window.resize(1400, 860)
        window.showMaximized()
    if os.environ.get("SIMPLEVNA_DIAG"):   # nur zur Fehlersuche (Darstellung): schreibt Bildschirm- und Skalierungswerte in eine Datei
        def _diag():
            sc = app.primaryScreen()
            f = app.font()
            mh = window.minimumSizeHint()
            zeilen = ["qt=%s" % QtCore.qVersion(), "QT_SCALE_FACTOR=%s" % os.environ.get("QT_SCALE_FACTOR"),
                      "dpr=%s" % sc.devicePixelRatio(), "logdpi=%s/%s" % (sc.logicalDotsPerInchX(), sc.logicalDotsPerInchY()),
                      "physdpi=%s" % sc.physicalDotsPerInch(), "geom=%s" % (sc.geometry().getRect(),),
                      "avail=%s" % (sc.availableGeometry().getRect(),), "window=%s" % (window.geometry().getRect(),),
                      "minsize=%dx%d" % (mh.width(), mh.height()),
                      "font=%s pt=%s px=%s" % (f.family(), f.pointSizeF(), f.pixelSize()),
                      "fontmetrics_h=%s" % app.fontMetrics().height(), "style=%s" % app.style().objectName(),
                      "platform=%s" % app.platformName()]
            (core.data_dir() / "diag.txt").write_text("\n".join(zeilen), encoding="utf-8")
            (getattr(app, "_zoomfenster", None) or window).grab().save(str(core.data_dir() / "diag_grab.png"))
        QtCore.QTimer.singleShot(4000, _diag)
    QtCore.QTimer.singleShot(200, window.connect_device)
    # Nach einer Selbst-Aktualisierung (Linux/Pi/Mac): die alte Fassung erst entfernen, wenn die neue laeuft
    QtCore.QTimer.singleShot(5000, update.alte_fassung_aufraeumen)
    def start_check():
        if update.auto_enabled():
            window.updates.check(True)

    def first_hint():  # einmaliger Hinweis, bevor die erste Update-Pruefung losgeht
        from . import datenschutz
        box = QtWidgets.QMessageBox(window)
        box.setWindowTitle(_t("Hinweis zum Start"))
        cb = None
        if not telemetrie.entschieden():   # fragt der Installer schon (Windows), kommt der Haken hier nicht noch einmal
            cb = QtWidgets.QCheckBox(telemetrie.haken_text())
            cb.setChecked(True)   # vorgewählt; die Zustimmung ist der Klick auf "Verstanden"
            cb.setStyleSheet("QCheckBox{margin-top:8px}")
            box.setCheckBox(cb)
            box.setInformativeText(telemetrie.erklaerung())
        box.setText(_t("SimpleVNA schaut beim Start bei GitHub nach, ob es eine neue Fassung gibt. "
                    "Dabei sieht GitHub deine IP-Adresse. Es werden keine Messungen und keine "
                    "persönlichen Daten gesendet.\n\nDu kannst das jederzeit auf der Seite "
                    "\"Firmware && Updates\" abschalten.").replace("&&", "&"))
        window._start_dialog = True   # andere Meldungen (zum Beispiel Firmware-Hinweis) warten, bis dieser Dialog zu ist
        ok = box.addButton(_t("Verstanden"), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        off = box.addButton(_t("Abschalten"), QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        more = box.addButton(_t("Datenschutz lesen"), QtWidgets.QMessageBox.ButtonRole.HelpRole)
        box.exec()
        if box.clickedButton() is more:
            text_window(window, _t("Datenschutz"), datenschutz.TEXT)
            box.exec()
        if box.clickedButton() is off:
            update.set_auto(False)
        if cb is not None:
            telemetrie.setze(cb.isChecked())
        window._start_dialog = False
        update.set_hint_seen()
        start_check()

    def rueck_hint():   # wer von einer älteren Fassung kommt: die Frage einmal nachholen (nur der Haken, sonst nichts)
        from . import datenschutz
        box = QtWidgets.QMessageBox(window)
        box.setWindowTitle(_t("Neu: Anonyme Rückmeldung"))
        box.setText(_t("Neu in dieser Fassung: SimpleVNA kann anonym melden, welches Gerät du benutzt und ob Verbinden, "
                    "Kalibrieren und Firmware-Aufspielen geklappt haben. Das hilft, das Programm genauer zu machen. "
                    "Es werden keine Namen, keine Seriennummer und keine Messkurven gesendet. Du kannst es jederzeit in den "
                    "Einstellungen ausschalten."))
        cb = QtWidgets.QCheckBox(telemetrie.haken_text())
        cb.setChecked(True)
        box.setCheckBox(cb)
        window._start_dialog = True
        box.addButton(_t("OK"), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        more = box.addButton(_t("Datenschutz lesen"), QtWidgets.QMessageBox.ButtonRole.HelpRole)
        box.exec()
        if box.clickedButton() is more:
            text_window(window, _t("Datenschutz"), datenschutz.TEXT)
            box.exec()
        window._start_dialog = False
        telemetrie.setze(cb.isChecked())

    if update.hint_seen():
        QtCore.QTimer.singleShot(1500, start_check)
        if not telemetrie.entschieden():
            QtCore.QTimer.singleShot(2500, rueck_hint)
    else:
        QtCore.QTimer.singleShot(1200, first_hint)
    app.exec()
