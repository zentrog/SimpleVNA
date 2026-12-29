"""Seiten Geraet, Aussehen und Erklaerungen."""
from .i18n import _t, _tk, DEZ
from . import telemetrie

import time

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from . import speichern

from . import meta, texts, tone
from .theme import PRESETS, ROLES, T
from .widgets import Para, button, card, label, spin


def daten_sichern(eltern):
    """Eigene Daten (Kalibrierung, Aussehen, Bänder, Bauteile) in eine ZIP-Datei sichern."""
    from . import sicherung
    name, _ = speichern.speichern_dialog(eltern, _t("Sicherung speichern"), "simplevna-sicherung.zip",
                                         "Sicherung (*.zip)")
    if not name:
        return
    try:
        n = sicherung.sichern(name)
    except OSError as exc:
        QtWidgets.QMessageBox.warning(eltern, _t("Sichern"), _t('Das hat nicht geklappt: {0}').format(exc))
        return
    QtWidgets.QMessageBox.information(eltern, _t("Sichern"), _t('Gesichert: {0} Dateien.').format(n))


def daten_wiederherstellen(eltern):
    from . import sicherung
    name, _ = speichern.oeffnen_dialog(eltern, _t("Sicherung öffnen"), "", "Sicherung (*.zip)")
    if not name:
        return
    antwort = QtWidgets.QMessageBox.question(
        eltern, _t("Wiederherstellen"), _t("Die gesicherten Daten ersetzen deine heutigen Einstellungen. "
        "Die heutigen werden vorher in vor-wiederherstellung.zip abgelegt. Weitermachen?"))
    if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    try:
        n = sicherung.wiederherstellen(name)
    except (ValueError, OSError) as exc:
        QtWidgets.QMessageBox.warning(eltern, _t("Wiederherstellen"), str(exc))
        return
    QtWidgets.QMessageBox.information(eltern, _t("Wiederherstellen"),
                                      _t('Eingespielt: {0} Dateien. Bitte SimpleVNA jetzt neu starten.').format(n))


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
        box.addWidget(label(_t("Verstehen"), "title"))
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
        box.addWidget(label(_t("Aussehen"), "title"))
        frame, cl = card(_t("Farbvorlagen"))
        row = QtWidgets.QHBoxLayout()
        for name in PRESETS:
            row.addWidget(button(_t(name), lambda name=name: self.preset(name)))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        frame, cl = card(_t("Eigene Farben"))
        cl.addWidget(label(_t("Auf ein Farbfeld klicken und eine Farbe aussuchen. Sie gilt sofort und bleibt "
                           "gespeichert."), "dim", wrap=True))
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
        frame, cl = card(_t("Schriftgröße"))
        row = QtWidgets.QHBoxLayout()
        self.size = spin(9, 18, T.size, " pt", 0, _t("Größe der Schrift im ganzen Programm"))
        self.size.valueChanged.connect(self.resize_font)
        row.addWidget(self.size)
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        box.addWidget(self.rl_card())
        box.addWidget(self.uhr_card())
        box.addWidget(self.ordner_card())
        box.addWidget(self.tone_card())
        box.addStretch()
        self.paint_swatches()

    def rl_card(self):
        frame, cl = card(_t("Rückflussdämpfung"))
        cl.addWidget(label(_t("Es ist dieselbe Messung, nur anders geschrieben. Ohne Haken steht 26 dB (mehr ist besser), "
                           "mit Haken steht −26 dB wie in anderer Messsoftware (tiefer ist besser)."), "dim", wrap=True))
        self.rl_box = QtWidgets.QCheckBox(_t("Mit Minuszeichen anzeigen"))
        self.rl_box.setChecked(bool(T.rl_minus))
        self.rl_box.toggled.connect(self.rl_gewaehlt)
        cl.addWidget(self.rl_box)
        return frame

    def uhr_card(self):
        frame, cl = card(_t("Uhr des Geräts"))
        cl.addWidget(label(_t("Beim Verbinden stellt das Programm die Uhr der SimpleVNA-Firmware auf die Zeit dieses "
                           "Computers, wenn sie fehlt oder um mehr als eine Minute abweicht. Die Uhr dient nur als "
                           "Zeitstempel für Dateien auf der SD-Karte. Andere Firmware wird nicht angefasst."), "dim", wrap=True))
        self.uhr_box = QtWidgets.QCheckBox(_t("Uhr beim Verbinden automatisch stellen"))
        self.uhr_box.setChecked(bool(T.uhr_sync))
        self.uhr_box.toggled.connect(self.uhr_gewaehlt)
        cl.addWidget(self.uhr_box)
        return frame

    def uhr_gewaehlt(self, an):
        T.uhr_sync = bool(an)
        T.save()

    def rl_gewaehlt(self, an):
        T.rl_minus = bool(an)
        T.save()

    def ordner_card(self):
        frame, cl = card(_t("Speicherort für Bilder, Messdaten und Protokolle"))
        cl.addWidget(label(_t("In diesen Ordner schlägt das Programm Bilder, Messdaten, Protokolle und gespeicherte "
                           "Kalibrierungen vor. Beim Speichern fragt es trotzdem jedes Mal nach dem Dateinamen, "
                           "und du kannst dort einen anderen Ordner wählen."), "dim", wrap=True))
        self.ordner_text = label("", wrap=True)
        cl.addWidget(self.ordner_text)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Ordner ändern …"), self.ordner_waehlen))
        row.addWidget(button(_t("Zurück zum Standard"), self.ordner_standard))
        row.addWidget(button(_t("Ordner öffnen"), self.ordner_oeffnen))
        row.addStretch()
        cl.addLayout(row)
        self.ordner_zeigen()
        return frame

    def ordner_zeigen(self):
        eigen = speichern.eigener_ordner()
        self.ordner_text.setText((eigen or speichern.standard_ordner()) + ("" if eigen else _t("   (Standard: Dokumente)")))

    def ordner_waehlen(self):
        pfad = QtWidgets.QFileDialog.getExistingDirectory(self, _t("Speicherort wählen"), speichern.ordner())
        if pfad:
            speichern.setze_ordner(pfad)
            self.ordner_zeigen()

    def ordner_standard(self):
        speichern.setze_ordner("")
        self.ordner_zeigen()

    def ordner_oeffnen(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(speichern.ordner()))

    def tone_card(self):
        frame, cl = card(_t("Piepton zum Abstimmen"))
        where = (_t("Wähle, wo der Ton herauskommt.") if tone.can_choose() else
                 _t("Der Ton kommt aus dem Standard-Lautsprecher des Systems.") if tone.available() else
                 _t("Kein Abspieler gefunden. Unter Linux wird pw-play, paplay oder aplay gebraucht."))
        cl.addWidget(label(_t('Hörst du beim Abstimmen nichts? Hier kannst du den Ton ausprobieren. {0}').format(where),
                           "dim", wrap=True))
        row = QtWidgets.QHBoxLayout()
        self.out = None
        if tone.can_choose():
            self.out = QtWidgets.QComboBox()
            self.out.setMinimumWidth(320)
            self.out.activated.connect(self.pick_output)
            row.addWidget(label(_t("Ausgabe:")))
            row.addWidget(self.out)
        test = button(_t("♪ Ton testen"), self.test_tone)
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
        self.out.addItem(_t('Standard des Systems ({0})').format(names.get(default, _t('unbekannt'))), "")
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
                note = _t("⚠ Diese Ausgabe ist im System stummgeschaltet. Bitte in den Toneinstellungen einschalten.")
        self.tone_note.setText(note or _t("Du solltest fünf Töne hören, von tief nach hoch: so klingt es, "
                               "wenn das SWR besser wird."))

    def paint_swatches(self):
        for role, b in self.swatches.items():
            b.setStyleSheet(_t('background:{0}; border:2px solid {1}; border-radius:6px;').format(getattr(T, role), T.text))

    def preset(self, name):
        T.use(name)
        self.changed()

    def pick(self, role):
        c = QtWidgets.QColorDialog.getColor(QtGui.QColor(getattr(T, role)), self, _t("Farbe wählen"))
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
        box.addWidget(label(_t("Gerät"), "title"))
        frame, cl = card(_t("Zustand"))
        self.info = label(_t("Noch nicht abgefragt."), "lead", wrap=True)
        cl.addWidget(self.info)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Gerät abfragen"), self.query))
        row.addWidget(button(_t("Neu verbinden"), app.connect_device))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        frame, cl = card(_t("Sendeleistung des Messsignals"))
        self.fr_leistung = frame
        cl.addWidget(Para(_t("Höhere Leistung gibt ruhigere Kurven bei Filtern mit "
                          "starker Sperrung. Für empfindliche Prüflinge eine niedrige Stufe wählen. Gilt, bis "
                          "das Gerät ausgeschaltet wird.")))
        row = QtWidgets.QHBoxLayout()
        self.power = QtWidgets.QComboBox()
        self.power.addItems([_t("Stufe 1 (schwach)"), _t("Stufe 2"), _t("Stufe 3"), _t("Stufe 4 (stark)")])
        self.power.setCurrentIndex(3)
        row.addWidget(self.power)
        row.addWidget(button(_t("Einstellen"), self.set_power))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        frame, cl = card(_t("Bildschirm des Geräts"))
        cl.addWidget(Para(_t("Holt ein Foto der SimpleVNA-Oberfläche vom Messgerät, zum Beispiel für eine Anleitung oder um "
                          "es jemandem zu zeigen.")))
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Bildschirm abholen"), self.screenshot))
        row.addWidget(button(_t("Bild speichern"), self.save))
        row.addStretch()
        cl.addLayout(row)
        self.screen = QtWidgets.QLabel()
        cl.addWidget(self.screen)
        box.addWidget(frame)
        frame, cl = card(_t("Rufzeichen im Gerät"))
        self.fr_besitzer = frame
        cl.addWidget(Para(_t("Ein Text (bis 50 Zeichen, zum Beispiel dein Rufzeichen) erscheint im Startbild und im Hauptmenü "
                          "des Geräts und bleibt nach dem Ausschalten erhalten. Beim NanoVNA-F V2 mit der "
                          "SimpleVNA-Firmware. Nur einfache Zeichen, keine Umlaute.")))
        row = QtWidgets.QHBoxLayout()
        self.besitzer = QtWidgets.QLineEdit()
        self.besitzer.setMaxLength(50)
        self.besitzer.setPlaceholderText(_t("zum Beispiel DO1ANB"))
        row.addWidget(self.besitzer, 1)
        row.addWidget(button(_t("Vom Gerät holen"), self.besitzer_holen))
        row.addWidget(button(_t("Aufs Gerät schreiben"), self.besitzer_schreiben))
        cl.addLayout(row)
        self.besitzer_hinweis = label("", "dim", wrap=True)
        cl.addWidget(self.besitzer_hinweis)
        box.addWidget(frame)
        frame, cl = card(_t("SD-Karte im Gerät"))
        self.fr_sd = frame
        cl.addWidget(Para(_t("Dateien auf der Speicherkarte des LiteVNA ansehen, auf den PC holen, draufladen (zum Beispiel "
                          "eine Firmware für „Update von SD“) und löschen. Das läuft über das USB-Kabel, am Gerät musst du "
                          "nichts umschalten. Während einer Übertragung misst das Gerät nicht. Geht mit der "
                          "SimpleVNA-Firmware ab V1.9.")))
        self.sd_tabelle = QtWidgets.QTreeWidget()
        self.sd_tabelle.setHeaderLabels([_t("Datei"), _tk("Größe", "Dateigröße"), _t("Name auf der Karte")])
        self.sd_tabelle.setRootIsDecorated(False)
        self.sd_tabelle.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.sd_tabelle.setMinimumHeight(220)
        self.sd_tabelle.setColumnWidth(0, 300)
        self.sd_tabelle.setColumnWidth(1, 110)
        cl.addWidget(self.sd_tabelle)
        self.sd_platz = label(_t("Noch nicht abgefragt."), "dim", wrap=True)
        cl.addWidget(self.sd_platz)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Liste holen"), self.sd_liste))
        row.addWidget(button(_t("Auf den PC holen …"), self.sd_holen))
        row.addWidget(button(_t("Datei auf die Karte …"), self.sd_senden))
        row.addWidget(button(_t("Löschen"), self.sd_loeschen))
        row.addStretch()
        cl.addLayout(row)
        self.sd_bar = QtWidgets.QProgressBar()
        self.sd_bar.setRange(0, 1000)
        self.sd_bar.setTextVisible(False)
        self.sd_bar.setFixedHeight(8)
        cl.addWidget(self.sd_bar)
        box.addWidget(frame)
        self.sd_dateien = []
        box.addStretch()
        self.sichtbarkeit()

    def sichtbarkeit(self):
        """Geräteabhängige Abschnitte nur zeigen (nicht ausgrauen), wenn das passende Gerät mit passender Firmware verbunden ist."""
        f = getattr(self.app, "fw_funktionen", {}) if getattr(self.app, "connected", False) else {}
        self.fr_leistung.setVisible(bool(f.get("leistung")))
        self.fr_besitzer.setVisible(bool(f.get("besitzer")))
        self.fr_sd.setVisible(bool(f.get("sd")))

    def query(self, quiet=False):
        def done(text):
            if text is not None:
                self.info.setText(text)

        self.app.run(lambda job: self.app.device.zustand_text(), done, quiet=quiet)

    def _besitzer_job(self, arbeit):
        from . import besitzer

        def work(job):
            if not besitzer.kann(self.app.device):
                raise besitzer.BesitzerFehler(_t("Das Rufzeichen im Gerät geht beim NanoVNA-F V2 mit der SimpleVNA-Firmware. "
                                              "Für andere Geräte folgt es."))
            return arbeit(besitzer)

        def done(text):
            if text is not None:
                self.besitzer.setText(text)
                self.besitzer_hinweis.setText(_t('Im Gerät steht: {0}').format(text) if text else _t("Im Gerät ist kein Text gespeichert."))

        self.app.run(work, done)

    def besitzer_holen(self):
        self._besitzer_job(lambda b: b.lesen(self.app.device))

    def besitzer_schreiben(self):
        text = self.besitzer.text()
        self._besitzer_job(lambda b: b.schreiben(self.app.device, text))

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
        name = _t("Geraetebild") + f"_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
        path, _ = speichern.speichern_dialog(self, _t("Bild speichern"), name, "PNG-Bild (*.png);;JPG-Bild (*.jpg *.jpeg)")
        if path:
            self.image.save(path)

    # --- SD-Karte im Gerät (sdkarte.py) ---
    def _sd_job(self, arbeit, fertig):
        """arbeit(job) im Hintergrund, erst nach der Prüfung, dass das Gerät die SD-Befehle kennt."""
        from . import sdkarte

        def work(job):
            if not sdkarte.kann(self.app.device):
                raise sdkarte.KartenFehler(_t("Die SD-Karte lässt sich so nur beim LiteVNA mit der SimpleVNA-Firmware "
                                           "ab V1.9 erreichen. Bitte die Firmware unter „Firmware & Updates“ aktualisieren."))
            return arbeit(job)

        self.app.run(work, lambda r: fertig(r) if r is not None else None, bar=self.sd_bar)

    @staticmethod
    def _groesse(n):
        if n >= 1024 ** 3:
            return f"{n / 1024 ** 3:.1f} GB".replace(".", DEZ)
        if n >= 1024 * 1024:
            return f"{n / 1048576:.1f} MB".replace(".", DEZ)
        if n >= 1024:
            return f"{n / 1024:.0f} KB"
        return _t('{0} Byte').format(n)

    def _sd_zeigen(self, ergebnis):
        dateien, frei, gesamt = ergebnis
        self.sd_dateien = dateien
        self.sd_tabelle.clear()
        for d in dateien:
            item = QtWidgets.QTreeWidgetItem([d.lang, self._groesse(d.groesse), d.name])
            item.setData(0, QtCore.Qt.ItemDataRole.UserRole, d.name)
            item.setTextAlignment(1, QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            self.sd_tabelle.addTopLevelItem(item)
        text = _t('{0} Dateien').format(len(dateien)) if len(dateien) != 1 else _t("1 Datei")
        if gesamt:
            text += _t(' · frei {0} von {1}').format(self._groesse((frei or 0) * 1024), self._groesse(gesamt * 1024)) if frei is not None \
                else _t(' · Karte {0}').format(self._groesse(gesamt * 1024))
        self.sd_platz.setText(text)

    def _sd_auswahl(self):
        namen = {i.data(0, QtCore.Qt.ItemDataRole.UserRole) for i in self.sd_tabelle.selectedItems()}
        return [d for d in self.sd_dateien if d.name in namen]

    def sd_liste(self):
        from . import sdkarte
        self._sd_job(lambda job: sdkarte.liste(self.app.device), self._sd_zeigen)

    def sd_holen(self):
        from . import sdkarte
        auswahl = self._sd_auswahl()
        if not auswahl:
            QtWidgets.QMessageBox.information(self, _t("SD-Karte"), _t("Bitte erst „Liste holen“ und eine oder mehrere Dateien auswählen."))
            return
        if len(auswahl) == 1:
            pfad, _ = speichern.speichern_dialog(self, _t("Datei speichern"), auswahl[0].lang, _t("Alle Dateien (*)"))
            if not pfad:
                return
            ziele = [(auswahl[0], pfad)]
        else:
            ordner = QtWidgets.QFileDialog.getExistingDirectory(self, _t("Ordner für die Dateien"))
            if not ordner:
                return
            from pathlib import Path
            ziele = [(d, str(Path(ordner) / d.lang)) for d in auswahl]

        def arbeit(job):
            from pathlib import Path
            gesamt = sum(d.groesse for d, _ in ziele) or 1
            schon = 0
            for d, pfad in ziele:
                daten = sdkarte.holen(self.app.device, d.name, d.groesse,
                                      lambda p, s=schon, g=d.groesse: job.progress((s + p * g) / gesamt))
                Path(pfad).write_bytes(daten)
                schon += d.groesse
            return len(ziele)

        self._sd_job(arbeit, lambda n: QtWidgets.QMessageBox.information(
            self, _t("SD-Karte"), _t('{0} Datei geholt und geprüft.').format(n) if n == 1 else _t('{0} Dateien geholt und geprüft.').format(n)))

    def sd_senden(self):
        from pathlib import Path
        from . import sdkarte
        pfad, _ = speichern.oeffnen_dialog(self, _t("Datei für die Karte"), "", _t("Alle Dateien (*)"))
        if not pfad:
            return
        daten = Path(pfad).read_bytes()
        if len(daten) > 15 * 1024 * 1024:
            QtWidgets.QMessageBox.warning(self, _t("SD-Karte"), _t("Die Datei ist zu groß (höchstens 15 MB über USB)."))
            return
        vorschlag = sdkarte.kurzname(Path(pfad).name, [d.name for d in self.sd_dateien])
        if Path(pfad).suffix.lower() == ".bin" and len(daten) < 400 * 1024:
            vorschlag = "UPDATE.BIN" if not any(d.name == "UPDATE.BIN" for d in self.sd_dateien) else vorschlag
        name, ok = QtWidgets.QInputDialog.getText(
            self, _t("Name auf der Karte"), _t("Das Gerät kennt nur kurze Namen: bis 8 Zeichen, Punkt, bis 3 Zeichen.\n"
            "Eine Firmware für „Update von SD“ kann jeden Namen mit .BIN haben."), text=vorschlag)
        name = name.strip().upper()
        if not ok or not name:
            return
        if any(d.name == name for d in self.sd_dateien):
            frage = QtWidgets.QMessageBox.question(self, _t("SD-Karte"), _t('{0} gibt es schon auf der Karte. Ersetzen?').format(name))
            if frage != QtWidgets.QMessageBox.StandardButton.Yes:
                return

        def arbeit(job):
            sdkarte.senden(self.app.device, daten, name, job.progress, job.cancelled)
            return sdkarte.liste(self.app.device)

        def fertig(ergebnis):
            self._sd_zeigen(ergebnis)
            QtWidgets.QMessageBox.information(self, _t("SD-Karte"), _t('{0} liegt auf der Karte und wurde zur Kontrolle zurückgelesen.').format(name))

        self._sd_job(arbeit, fertig)

    def sd_loeschen(self):
        from . import sdkarte
        auswahl = self._sd_auswahl()
        if not auswahl:
            QtWidgets.QMessageBox.information(self, _t("SD-Karte"), _t("Bitte erst „Liste holen“ und Dateien auswählen."))
            return
        namen = ", ".join(d.lang for d in auswahl[:5]) + (" …" if len(auswahl) > 5 else "")
        frage = QtWidgets.QMessageBox.question(self, _t("SD-Karte"), _t('Wirklich von der Karte löschen?\n\n{0}').format(namen))
        if frage != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        def arbeit(job):
            for d in auswahl:
                sdkarte.loeschen(self.app.device, d.name)
            return sdkarte.liste(self.app.device)

        self._sd_job(arbeit, self._sd_zeigen)


def _schmal(w):
    """Umbrechende Beschriftung darf schmaler werden als ihr laengstes Wort (Qt 5 meldet sonst eine zu grosse Mindestbreite,
    und die Seite laeuft auf kleinen Bildschirmen rechts ueber)."""
    w.setMinimumWidth(0)
    w.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Minimum)
    return w


class AboutPage(QtWidgets.QScrollArea):
    def __init__(self):
        super().__init__()
        box = _scroll(self)
        box.addWidget(label(_t("\u00dcber SimpleVNA"), "title"))
        marker = _t("<p><b>Grundlage dieses Programms</b></p>")
        vorn, _, hinten = meta.ABOUT.partition(marker)
        for html in (vorn, marker + hinten) if hinten else (vorn,):
            text = QtWidgets.QLabel(html)
            text.setWordWrap(True)
            text.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
            _schmal(text)
            box.addWidget(text)
            if html is vorn:
                spende = QtWidgets.QHBoxLayout()
                spende.addWidget(button(_t("Kaffeespende (freiwillig)"), self.spenden, "go"))
                spende.addWidget(label(_t("SimpleVNA bleibt kostenlos. Wenn es dir hilft und du mir einen Kaffee ausgeben "
                                       "magst, freue ich mich. Kein Muss, nichts im Programm hängt davon ab."),
                                       "dim", wrap=True), 1)
                box.addLayout(spende)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Haftungsausschluss lesen"), self.haftung))
        row.addStretch()
        box.addLayout(row)
        box.addWidget(label(_t("Anonyme Rückmeldung"), "section"))
        box.addWidget(label(_t("Wenn du zustimmst, meldet SimpleVNA anonym, welches Gerät du benutzt und ob Verbinden, "
                            "Kalibrieren und Firmware-Aufspielen geklappt haben, damit das Programm besser wird. Keine Namen, "
                            "keine Seriennummer, keine Messkurven. Ohne Haken wird nichts gesendet."), "dim", wrap=True))
        self.rueck = QtWidgets.QCheckBox(telemetrie.haken_text())
        self.rueck.setChecked(telemetrie.erlaubt())
        self.rueck.toggled.connect(telemetrie.setze)
        box.addWidget(self.rueck)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Was würde gesendet?"), self.rueck_vorschau))
        row.addWidget(button(_t("Meine probierten Geräte"), self.rueck_liste))
        row.addWidget(button(_t("Liste löschen"), self.rueck_loeschen))
        row.addStretch()
        box.addLayout(row)
        box.addWidget(label(_t("Eigene Daten sichern"), "section"))
        box.addWidget(label(_t("Kalibrierung, Aussehen, eigene Bänder und deine Bauteile in einer Datei sichern, zum "
                            "Beispiel für einen neuen Rechner. Das geht zwischen Windows, Linux, Raspberry Pi und Mac."),
                            "dim", wrap=True))
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Sichern ..."), self.sichern))
        row.addWidget(button(_t("Wiederherstellen ..."), self.wiederherstellen))
        row.addStretch()
        box.addLayout(row)
        box.addStretch()

    def spenden(self):
        import webbrowser
        from . import meta
        webbrowser.open(meta.SPENDE_URL)

    def sichern(self):
        daten_sichern(self)

    def wiederherstellen(self):
        daten_wiederherstellen(self)

    def haftung(self):
        from . import haftung
        from .widgets import text_window
        self._haftung = text_window(self, _t("Haftungsausschluss"), haftung.TEXT)

    def rueck_vorschau(self):
        from .widgets import text_window
        self._rv = text_window(self, _t("Was würde gesendet?"), telemetrie.vorschau(self.window()))

    def rueck_liste(self):
        from .widgets import text_window
        self._rl = text_window(self, _t("Meine probierten Geräte"), telemetrie.liste_text())

    def rueck_loeschen(self):
        telemetrie.vergessen()
