"""Abschnitt „NanoVNA-F V2“ auf der Seite Firmware & Updates: SimpleVNA-Firmware ohne Taste aufspielen. GPL v3 oder neuer."""
from .i18n import _t
from pathlib import Path

from PySide6 import QtWidgets

from . import firmwarearchiv, fv2update, haftung
from .widgets import button, label


class FV2Box(QtWidgets.QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(label(_t("NanoVNA-F V2: Firmware aufspielen"), "brand"))
        box.addWidget(label(
            _t("Läuft auf deinem F V2 schon die SimpleVNA-Firmware, spielt SimpleVNA eine neue Fassung über das USB-Kabel auf: "
               "ohne Taste, ohne Laufwerk und ohne Zusatzgerät. Das Gerät legt die Datei im eigenen Update-Laufwerk ab und "
               "startet neu; der Hersteller-Lader übernimmt sie. Der Lader selbst wird nie verändert. Bei einem Abbruch "
               "bleibt die alte Firmware unverändert. "
               "Mit der Firmware des Herstellers geht das Aufspielen weiter nur mit gedrückter Mitteltaste beim Einschalten."), wrap=True))
        box.addWidget(label(_t("Wichtig vor dem ersten Aufspielen von SimpleVNA: Von der Hersteller-Firmware kann SimpleVNA keine Sicherung anlegen, sie gibt ihren Speicher nicht heraus. Lade dir deshalb vorher die Original-Firmware deines Geräts selbst von der Quelle des Herstellers herunter und hebe die Datei gut auf. Mit ihr kommst du später zurück: hier „Firmware-Datei wählen und aufspielen …“ und die Original-Datei auswählen (läuft SimpleVNA nicht mehr, geht es wie beim ersten Mal mit der Mitteltaste)."), wrap=True))
        self.sure = QtWidgets.QCheckBox(_t("Mein Gerät ist ein NanoVNA-F V2, Hardware Rev. D (nicht Rev. C, nicht ein anderes Gerät)"))
        self.sure.toggled.connect(self.refresh)
        box.addWidget(self.sure)
        box.addWidget(label(_t("Firmware-Dateien für deinen F V2"), "brand"))
        self.bib = QtWidgets.QListWidget()
        self.bib.setMaximumHeight(130)
        self.bib.currentRowChanged.connect(self.vorschau)
        box.addWidget(self.bib)
        self.info = label(wrap=True)
        box.addWidget(self.info)
        row = QtWidgets.QHBoxLayout()
        self.btn_los = button(_t("Ausgewählte aufspielen"), self.bib_aufspielen)
        self.btn = button(_t("Datei hinzufügen und aufspielen …"), self.aufspielen)
        self.btn_zurueck = button(_t("Zur letzten Sicherung zurück"), self.zurueck)
        row.addWidget(self.btn_los)
        row.addWidget(self.btn)
        row.addWidget(self.btn_zurueck)
        row.addStretch()
        box.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.btn_sich = button(_t("Firmware aus dem Gerät sichern"), self.sichern)
        self.btn_ordner = button(_t("Ordner öffnen"), self.ordner_oeffnen)
        row.addWidget(self.btn_sich)
        row.addWidget(self.btn_ordner)
        row.addStretch()
        box.addLayout(row)
        box.addWidget(label(_t("Weitere Quellen"), "brand"))
        row = QtWidgets.QHBoxLayout()
        self.btn_sv = button(_t("SimpleVNA-Fassungen bei GitHub suchen"), self.sv_suchen)
        self.btn_suche = button(_t("DipStick-Fassungen bei GitHub suchen"), self.dip_suchen)
        self.btn_herst = button(_t("Seite des Herstellers (Original-Firmware)"), self.hersteller)
        self.btn_forum = button(_t("Forum der Nutzer"), self.forum)
        for w in (self.btn_sv, self.btn_suche, self.btn_herst, self.btn_forum):
            row.addWidget(w)
        row.addStretch()
        box.addLayout(row)
        self.liste = QtWidgets.QListWidget()
        self.liste.setMaximumHeight(100)
        self.liste.setVisible(False)
        box.addWidget(self.liste)
        row = QtWidgets.QHBoxLayout()
        self.btn_laden = button(_t("Ausgewählte laden und in die Liste legen"), self.laden)
        self.btn_laden.setVisible(False)
        row.addWidget(self.btn_laden)
        row.addStretch()
        box.addLayout(row)
        self.dip = []          # Treffer der Suche: ("dip", Eintrag) oder ("sv", Eintrag)
        self.meldung = label(wrap=True)
        box.addWidget(self.meldung)
        self.bib_eintraege = []
        self.refresh()

    def refresh(self):
        frei = self.page.task is None
        ok = self.sure.isChecked() and frei
        sel = self.bib.currentRow() >= 0
        self.btn.setEnabled(ok)
        self.btn_sich.setEnabled(ok)
        self.btn_los.setEnabled(ok and sel)
        self.btn_zurueck.setEnabled(ok and fv2update.letzte_sicherung() is not None)
        for w in (self.btn_sv, self.btn_suche):
            w.setEnabled(frei)
        self.btn_laden.setEnabled(frei and self.liste.currentRow() >= 0)
        self.bib_neu()

    def bib_neu(self):
        """Liste der abgelegten Firmware-Dateien neu aufbauen (Auswahl bleibt, wenn möglich)."""
        alt = self.bib_eintraege[self.bib.currentRow()]["pfad"] if 0 <= self.bib.currentRow() < len(self.bib_eintraege) else None
        fv2update.mitgeliefert_ablegen()
        neu = fv2update.bibliothek()
        if [e["pfad"] for e in neu] == [e["pfad"] for e in self.bib_eintraege]:
            return
        self.bib_eintraege = neu
        self.bib.blockSignals(True)
        self.bib.clear()
        for e in neu:
            self.bib.addItem(self.titel(e))
        self.bib.blockSignals(False)
        for i, e in enumerate(neu):
            if e["pfad"] == alt:
                self.bib.setCurrentRow(i)
        self.vorschau()

    def titel(self, e):
        art = {"SimpleVNA": "SimpleVNA", "DipStick": "DipStick", "Hersteller": _t("Original des Herstellers"), "unbekannt": _t("Unbekannte Firmware")}[e["art"]]
        v = f" {e['version']}" if e["version"] else ""
        if e.get("rev"):
            v += _t(" (Rev. {0})").format(e["rev"])
        sich = _t(" · Sicherung aus dem Gerät") if e["sicherung"] else ""
        return f"{art}{v} · {e['groesse'] / 1024:.0f} KB · {e['datum']}{sich}"

    def vorschau(self, *_):
        i = self.bib.currentRow()
        if not 0 <= i < len(self.bib_eintraege):
            self.info.setText(_t("Wähle eine Datei aus der Liste, dann siehst du hier, was sie ist."))
            self.btn_los.setEnabled(False)
            return
        e = self.bib_eintraege[i]
        text = _t('Datei: {0}  ·  Prüfsumme (Anfang): {1}').format(e["name"], e["sha8"])
        if e["art"] == "SimpleVNA":
            text += "\n" + (_t("SimpleVNA: Mit ihr kannst du später wieder ohne Taste aufspielen.") if e["ohne_taste"]
                            else _t("Eine ältere SimpleVNA-Fassung: Sie kennt das Aufspielen über USB noch nicht. Zurück geht es danach nur mit der Mitteltaste beim Einschalten."))
        else:
            text += "\n" + haftung.FREMDE_FIRMWARE + " " + _t("Fremde Firmware: Sie kennt den Aufspielbefehl nicht. Zurück zu SimpleVNA oder zu einer Sicherung geht es danach nur mit der Mitteltaste beim Einschalten (Datei in update.bin umbenennen und auf das erscheinende Laufwerk kopieren).")
        self.info.setText(text)
        self.btn_los.setEnabled(self.sure.isChecked() and self.page.task is None)

    def hersteller(self):
        from PySide6 import QtCore, QtGui
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(fv2update.HERSTELLER_SEITE))

    def forum(self):
        from PySide6 import QtCore, QtGui
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(fv2update.FORUM_SEITE))

    def bib_aufspielen(self):
        i = self.bib.currentRow()
        if not 0 <= i < len(self.bib_eintraege):
            return
        e = self.bib_eintraege[i]
        self._abspielen(e)

    def zurueck(self):
        e = fv2update.letzte_sicherung()
        if e is None:
            self._say(_t("Es gibt noch keine Sicherung aus dem Gerät."))
            return
        self._abspielen(e, _t('Zur Sicherung vom {0} zurückkehren ({1})?\n\nVorher sichert SimpleVNA die jetzige Firmware aus dem Gerät, soweit sie das kann. Danach startet das Gerät neu. Kabel nicht ziehen, bis es sich wieder meldet.').format(e["datum"], self.titel(e)))

    def _abspielen(self, e, text=None):
        try:
            image = e["pfad"].read_bytes()
            fv2update.pruefen(image)
        except (OSError, fv2update.FV2Fehler) as exc:
            self._say(f"⚠ {exc}")
            return
        fremd = e["art"] != "SimpleVNA"
        if fremd and not text:
            text = (haftung.FREMDE_FIRMWARE + "\n\n" + _t('{0} auf den F V2 schreiben?\n\nDas ist keine SimpleVNA-Firmware. Vorher sichert SimpleVNA die jetzige Firmware aus dem Gerät, soweit sie das kann. Danach laufen die SimpleVNA-Menüs am Gerät nicht mehr. '
                       'Zurück geht es dann nur noch mit der Mitteltaste beim Einschalten.').format(self.titel(e)))
        self._schreiben(image, self.titel(e), fremd, text=text)

    def _say(self, text):
        self.page.status.setText(text)
        self.meldung.setText(text)

    def ordner_oeffnen(self):
        from PySide6 import QtCore, QtGui
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(fv2update.ordner())))

    def sichern(self):
        port = getattr(self.page.app.device, "port", "")
        if not port:
            self._say(_t("⚠ Das Gerät ist nicht verbunden. Bitte zuerst verbinden."))
            return
        if not self.page.release_device():
            return

        def work(task):
            return fv2update.sichern(port, task.step.emit)

        def done(pfad, error):
            self._say(f"⚠ {error}" if error is not None else _t('✔ Gesichert: {0}').format(pfad))
            self.bib_neu()

        self.page.start(work, done, device=True)

    def aufspielen(self):
        pfad, _ = QtWidgets.QFileDialog.getOpenFileName(self, _t("Firmware-Datei wählen"), str(fv2update.ordner()), "Firmware (*.bin);;Alle Dateien (*)")
        if not pfad:
            return
        try:
            ziel = fv2update.ablegen(pfad)   # Kopie in die Liste: so bleibt sie für später erhalten
        except (OSError, fv2update.FV2Fehler) as exc:
            self._say(f"⚠ {exc}")
            return
        self.bib_neu()
        for i, e in enumerate(self.bib_eintraege):
            if e["pfad"] == ziel:
                self.bib.setCurrentRow(i)
                self._abspielen(e)
                return

    def _schreiben(self, image, name, fremd, text=None):
        port = getattr(self.page.app.device, "port", "")
        if not port:
            self._say(_t("⚠ Das Gerät ist nicht verbunden. Bitte zuerst verbinden."))
            return
        frage = text or _t('{0} jetzt auf den NanoVNA-F V2 schreiben?\n\nVorher sichert SimpleVNA die jetzige Firmware aus dem Gerät. Danach startet das Gerät neu. Kabel nicht ziehen, bis es sich wieder meldet.').format(name)
        if QtWidgets.QMessageBox.question(self, _t("Firmware aufspielen"), frage) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        if not self.page.release_device():
            return

        def work(task):
            self.page.app.flashing = True
            return fv2update.aufspielen(port, image, task.step.emit, task.say.emit, lambda: task.stop, fremd)

        def done(result, error):
            self.bib_neu()
            if error is not None:
                self._say(f"⚠ {error}")
                return
            bauzeit, sicherung = result
            kopf = (_t('✔ Fertig. Das Gerät meldet sich mit: {0}').format(bauzeit) if fremd
                    else _t('✔ Fertig. Die neue Firmware läuft (Bauzeit {0}).').format(bauzeit))
            self._say(kopf + " " +
                      (_t('Die vorherige Firmware ist gesichert: {0}').format(sicherung) if sicherung
                       else _t("Die vorherige Firmware konnte nicht gesichert werden (die alte Fassung kennt das noch nicht).")))

        self.page.start(work, done, device=True)

    # --- Weitere Quellen: SimpleVNA und DipStick bei GitHub ---------------------------
    def _treffer(self, treffer, kopf):
        self.dip = treffer
        self.liste.clear()
        for art, e in treffer:
            if art == "dip":
                self.liste.addItem(_t('DipStick {0}{1} · {2:.0f} KB · {3}').format(e["version"], _t(" (Test)") if e["test"] else "", e["groesse"] / 1024, e["datum"]))
            else:
                self.liste.addItem(_t('SimpleVNA {0} (Veröffentlichung bei GitHub)').format(e[0]))
        self.liste.setVisible(bool(treffer))
        self.btn_laden.setVisible(bool(treffer))
        self._say(kopf)
        self.refresh()

    def sv_suchen(self):
        def done(result, error):
            if error is not None:
                self._say(_t('Keine Verbindung zu GitHub: {0}').format(error))
                return
            self._treffer([("sv", e) for e in result],
                          _t('{0} SimpleVNA-Fassungen für den F V2 gefunden.').format(len(result)) if result
                          else _t("In der neuesten Veröffentlichung von SimpleVNA liegt noch keine Firmware für den F V2."))

        self._say(_t("Suche die SimpleVNA-Veröffentlichung bei GitHub …"))
        self.page.start(lambda task: fv2update.suche_simplevna(), done)

    def dip_suchen(self):
        def done(result, error):
            if error is not None:
                self._say(_t('Keine Verbindung zu GitHub: {0}').format(error))
                return
            self._treffer([("dip", e) for e in result],
                          _t('{0} DipStick-Fassungen für den F V2 gefunden.').format(len(result)) if result else _t("Keine DipStick-Fassung für den F V2 gefunden."))

        self._say(_t("Suche DipStick bei GitHub (github.com/HamRadioDude/NanoVNA-DipStick) …"))
        self.page.start(lambda task: firmwarearchiv.suche_dipstick(firmwarearchiv.DIPSTICK_DATEI_FV2), done)

    def laden(self):
        """Ausgewählten Treffer laden und in die Liste legen (aufgespielt wird erst mit „Ausgewählte aufspielen“)."""
        row = self.liste.currentRow()
        if row < 0 or row >= len(self.dip):
            self._say(_t("Bitte zuerst in der Liste eine Fassung auswählen."))
            return
        art, e = self.dip[row]

        def work(task):
            if art == "sv":
                return fv2update.laden_simplevna(e, task.step.emit)
            datei = firmwarearchiv.herunterladen_dipstick(e, task.step.emit)
            fv2update.pruefen(datei.read_bytes())
            return fv2update.ablegen(datei, e["name"])

        def geladen(ziel, error):
            if error is not None:
                self._say(f"⚠ {error}")
                return
            self.bib_neu()
            for i, d in enumerate(self.bib_eintraege):
                if d["pfad"] == ziel:
                    self.bib.setCurrentRow(i)
            self._say(_t('✔ Geladen und in die Liste gelegt: {0}. Mit „Ausgewählte aufspielen“ schreibst du sie auf das Gerät.').format(ziel.name))

        self.page.start(work, geladen)
