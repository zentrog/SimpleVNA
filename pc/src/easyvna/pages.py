"""Seiten Geraet, Aussehen und Erklaerungen."""

import time

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from . import speichern

from . import meta, texts, tone
from .theme import PRESETS, ROLES, T
from .widgets import Para, button, card, label, spin


def _scroll(page):
    page.setWidgetResizable(True)
    page.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    inner = QtWidgets.QWidget()
    page.setWidget(inner)
    box = QtWidgets.QVBoxLayout(inner)
    box.setContentsMargins(24, 18, 24, 18)
    box.setSpacing(14)
    box.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetMinimumSize)
    return box


class HelpPage(QtWidgets.QScrollArea):
    def __init__(self):
        super().__init__()
        box = _scroll(self)
        box.addWidget(label("Verstehen", "title"))
        for head, text in texts.BASICS:
            frame, cl = card(head)
            for line in text.split("\n"):  # je Zeile ein Feld, sonst schneidet Qt lange Bloecke ab
                if line:
                    cl.addWidget(Para(line))
                else:
                    cl.addSpacing(10)
            box.addWidget(frame)
        box.addStretch()


class LookPage(QtWidgets.QScrollArea):
    def __init__(self, app):
        super().__init__()
        self.app = app
        box = _scroll(self)
        box.addWidget(label("Aussehen", "title"))
        frame, cl = card("Farbvorlagen")
        row = QtWidgets.QHBoxLayout()
        for name in PRESETS:
            row.addWidget(button(name, lambda name=name: self.preset(name)))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        frame, cl = card("Eigene Farben")
        cl.addWidget(label("Auf ein Farbfeld klicken und eine Farbe aussuchen. Sie gilt sofort und bleibt "
                           "gespeichert.", "dim", wrap=True))
        grid = QtWidgets.QGridLayout()
        self.swatches = {}
        for i, (role, name) in enumerate(ROLES):
            b = button("", lambda role=role: self.pick(role))
            b.setFixedSize(60, 30)
            self.swatches[role] = b
            grid.addWidget(b, i // 2, (i % 2) * 2)
            grid.addWidget(label(name), i // 2, (i % 2) * 2 + 1)
        grid.setColumnStretch(4, 1)
        cl.addLayout(grid)
        box.addWidget(frame)
        frame, cl = card("Schriftgröße")
        row = QtWidgets.QHBoxLayout()
        self.size = spin(9, 18, T.size, " pt", 0, "Größe der Schrift im ganzen Programm")
        self.size.valueChanged.connect(self.resize_font)
        row.addWidget(self.size)
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        box.addWidget(self.ordner_card())
        box.addWidget(self.tone_card())
        box.addStretch()
        self.paint_swatches()

    def ordner_card(self):
        frame, cl = card("Speicherort für Bilder, Messdaten und Protokolle")
        cl.addWidget(label("In diesen Ordner schlägt das Programm Bilder, Messdaten, Protokolle und gespeicherte "
                           "Kalibrierungen vor. Beim Speichern fragt es trotzdem jedes Mal nach dem Dateinamen, "
                           "und du kannst dort einen anderen Ordner wählen.", "dim", wrap=True))
        self.ordner_text = label("", wrap=True)
        cl.addWidget(self.ordner_text)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button("Ordner ändern …", self.ordner_waehlen))
        row.addWidget(button("Zurück zum Standard", self.ordner_standard))
        row.addWidget(button("Ordner öffnen", self.ordner_oeffnen))
        row.addStretch()
        cl.addLayout(row)
        self.ordner_zeigen()
        return frame

    def ordner_zeigen(self):
        eigen = speichern.eigener_ordner()
        self.ordner_text.setText((eigen or speichern.standard_ordner()) + ("" if eigen else "   (Standard: Dokumente)"))

    def ordner_waehlen(self):
        pfad = QtWidgets.QFileDialog.getExistingDirectory(self, "Speicherort wählen", speichern.ordner())
        if pfad:
            speichern.setze_ordner(pfad)
            self.ordner_zeigen()

    def ordner_standard(self):
        speichern.setze_ordner("")
        self.ordner_zeigen()

    def ordner_oeffnen(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(speichern.ordner()))

    def tone_card(self):
        frame, cl = card("Piepton zum Abstimmen")
        where = ("Wähle, wo der Ton herauskommt." if tone.can_choose() else
                 "Der Ton kommt aus dem Standard-Lautsprecher des Systems." if tone.available() else
                 "Kein Abspieler gefunden. Unter Linux wird pw-play, paplay oder aplay gebraucht.")
        cl.addWidget(label(f"Hörst du beim Abstimmen nichts? Hier kannst du den Ton ausprobieren. {where}",
                           "dim", wrap=True))
        row = QtWidgets.QHBoxLayout()
        self.out = None
        if tone.can_choose():
            self.out = QtWidgets.QComboBox()
            self.out.setMinimumWidth(320)
            self.out.activated.connect(self.pick_output)
            row.addWidget(label("Ausgabe:"))
            row.addWidget(self.out)
        test = button("♪ Ton testen", self.test_tone)
        test.setEnabled(tone.available())
        row.addWidget(test)
        row.addStretch()
        cl.addLayout(row)
        self.tone_note = label("", "dim", wrap=True)
        cl.addWidget(self.tone_note)
        return frame

    def showEvent(self, event):
        super().showEvent(event)
        if self.out is not None:
            self.fill_outputs()

    def fill_outputs(self):
        """Liste frisch holen: Kopfhörer oder USB-Lautsprecher können inzwischen dazugekommen sein."""
        self.outs = tone.outputs()
        default = tone.default_output()
        names = {o["name"]: o["text"] for o in self.outs}
        self.out.clear()
        self.out.addItem(f"Standard des Systems ({names.get(default, 'unbekannt')})", "")
        for o in self.outs:
            self.out.addItem(o["text"] + ("  (stumm)" if o["mute"] else ""), o["name"])
        i = self.out.findData(tone.output())
        self.out.setCurrentIndex(max(i, 0))

    def pick_output(self):
        tone.set_output(self.out.currentData())
        self.test_tone()

    def test_tone(self):
        tone.test()
        note = ""
        if self.out is not None:
            name = self.out.currentData() or tone.default_output()
            if any(o["name"] == name and o["mute"] for o in self.outs):
                note = "⚠ Diese Ausgabe ist im System stummgeschaltet. Bitte in den Toneinstellungen einschalten."
        self.tone_note.setText(note or "Du solltest fünf Töne hören, von tief nach hoch: so klingt es, "
                               "wenn das SWR besser wird.")

    def paint_swatches(self):
        for role, b in self.swatches.items():
            b.setStyleSheet(f"background:{getattr(T, role)}; border:2px solid {T.text}; border-radius:6px;")

    def preset(self, name):
        T.use(name)
        self.changed()

    def pick(self, role):
        c = QtWidgets.QColorDialog.getColor(QtGui.QColor(getattr(T, role)), self, "Farbe wählen")
        if c.isValid():
            setattr(T, role, c.name())
            self.changed()

    def resize_font(self, v):
        T.size = int(v)
        self.changed()

    def changed(self):
        T.save()
        self.paint_swatches()
        self.app.apply_theme()


class DevicePage(QtWidgets.QScrollArea):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.image = None
        box = _scroll(self)
        box.addWidget(label("Gerät", "title"))
        frame, cl = card("Zustand")
        self.info = label("Noch nicht abgefragt.", "lead", wrap=True)
        cl.addWidget(self.info)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button("Gerät abfragen", self.query))
        row.addWidget(button("Neu verbinden", app.connect_device))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        frame, cl = card("Sendeleistung des Messsignals")
        cl.addWidget(Para("Höhere Leistung gibt ruhigere Kurven bei Filtern mit "
                          "starker Sperrung. Für empfindliche Prüflinge eine niedrige Stufe wählen. Gilt, bis "
                          "das Gerät ausgeschaltet wird."))
        row = QtWidgets.QHBoxLayout()
        self.power = QtWidgets.QComboBox()
        self.power.addItems(["Stufe 1 (schwach)", "Stufe 2", "Stufe 3", "Stufe 4 (stark)"])
        self.power.setCurrentIndex(3)
        row.addWidget(self.power)
        row.addWidget(button("Einstellen", self.set_power))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        frame, cl = card("Bildschirm des Geräts")
        cl.addWidget(Para("Holt ein Foto der SimpleVNA-Oberfläche vom Messgerät, zum Beispiel für eine Anleitung oder um "
                          "es jemandem zu zeigen."))
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button("Bildschirm abholen", self.screenshot))
        row.addWidget(button("Bild speichern", self.save))
        row.addStretch()
        cl.addLayout(row)
        self.screen = QtWidgets.QLabel()
        cl.addWidget(self.screen)
        box.addWidget(frame)
        box.addStretch()

    def query(self, quiet=False):
        def done(text):
            if text is not None:
                self.info.setText(text)

        self.app.run(lambda job: self.app.device.zustand_text(), done, quiet=quiet)

    def set_power(self):
        value = self.power.currentIndex()
        self.app.run(lambda job: self.app.device.vna._set_register(0x42, value, 1), lambda _r: None)

    def screenshot(self):
        def done(shot):
            if shot is None:
                return
            width, height, raw = shot
            pixels = np.frombuffer(raw, ">u2").astype(np.uint16)
            img = QtGui.QImage(pixels.tobytes(), width, height, width * 2, QtGui.QImage.Format.Format_RGB16)
            self.image = img.copy()
            self.screen.setPixmap(QtGui.QPixmap.fromImage(self.image))

        self.app.run(lambda job: self.app.device.screenshot(), done)

    def save(self):
        if self.image is None:
            return
        name = f"Geraetebild_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
        path, _ = speichern.speichern_dialog(self, "Bild speichern", name, "PNG-Bild (*.png);;JPG-Bild (*.jpg *.jpeg)")
        if path:
            self.image.save(path)


class AboutPage(QtWidgets.QScrollArea):
    def __init__(self):
        super().__init__()
        box = _scroll(self)
        box.addWidget(label("\u00dcber SimpleVNA", "title"))
        marker = "<p><b>Grundlage dieses Programms</b></p>"
        vorn, _, hinten = meta.ABOUT.partition(marker)
        for html in (vorn, marker + hinten) if hinten else (vorn,):
            text = QtWidgets.QLabel(html)
            text.setWordWrap(True)
            text.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
            box.addWidget(text)
            if html is vorn:
                spende = QtWidgets.QHBoxLayout()
                spende.addWidget(button("Kaffeespende (freiwillig)", self.spenden, "go"))
                spende.addWidget(label("SimpleVNA bleibt kostenlos. Wenn es dir hilft und du mir einen Kaffee ausgeben "
                                       "magst, freue ich mich. Kein Muss, nichts im Programm hängt davon ab.",
                                       "dim", wrap=True), 1)
                box.addLayout(spende)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button("Haftungsausschluss lesen", self.haftung))
        row.addStretch()
        box.addLayout(row)
        box.addWidget(label("Eigene Daten sichern", "section"))
        box.addWidget(label("Kalibrierung, Aussehen, eigene Bänder und deine Bauteile in einer Datei sichern, zum "
                            "Beispiel für einen neuen Rechner. Das geht zwischen Windows, Linux, Raspberry Pi und Mac.",
                            "dim", wrap=True))
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button("Sichern ...", self.sichern))
        row.addWidget(button("Wiederherstellen ...", self.wiederherstellen))
        row.addStretch()
        box.addLayout(row)
        box.addStretch()

    def spenden(self):
        import webbrowser
        from . import meta
        webbrowser.open(meta.SPENDE_URL)

    def sichern(self):
        from . import sicherung
        name, _ = speichern.speichern_dialog(self, "Sicherung speichern", "simplevna-sicherung.zip",
                                                        "Sicherung (*.zip)")
        if not name:
            return
        try:
            n = sicherung.sichern(name)
        except OSError as exc:
            QtWidgets.QMessageBox.warning(self, "Sichern", f"Das hat nicht geklappt: {exc}")
            return
        QtWidgets.QMessageBox.information(self, "Sichern", f"Gesichert: {n} Dateien.")

    def wiederherstellen(self):
        from . import sicherung
        name, _ = speichern.oeffnen_dialog(self, "Sicherung öffnen", "", "Sicherung (*.zip)")
        if not name:
            return
        antwort = QtWidgets.QMessageBox.question(
            self, "Wiederherstellen", "Die gesicherten Daten ersetzen deine heutigen Einstellungen. "
            "Die heutigen werden vorher in vor-wiederherstellung.zip abgelegt. Weitermachen?")
        if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            n = sicherung.wiederherstellen(name)
        except (ValueError, OSError) as exc:
            QtWidgets.QMessageBox.warning(self, "Wiederherstellen", str(exc))
            return
        QtWidgets.QMessageBox.information(self, "Wiederherstellen",
                                          f"Eingespielt: {n} Dateien. Bitte SimpleVNA jetzt neu starten.")

    def haftung(self):
        from . import haftung
        from .widgets import text_window
        self._haftung = text_window(self, "Haftungsausschluss", haftung.TEXT)
