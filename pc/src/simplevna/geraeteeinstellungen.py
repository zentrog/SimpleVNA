"""Seite "Gerät einstellen": Einstellungen und Werkzeuge des LiteVNA 64 am PC bedienen. GPL v3 oder neuer.

Nur sichtbar, wenn ein LiteVNA 64 mit SimpleVNA-Firmware ab V2.1 verbunden ist (Konsolenbefehle get/set).
Beim Öffnen kommt eine Warnung. Gefährliches (SD formatieren, Werkseinstellung) fragt zusätzlich nach.
"""
from .i18n import _t
import datetime
import re

from PySide6 import QtCore, QtWidgets

from . import core, sdkarte
from .widgets import Para, Zahlenfeld, button, card, label

MIN_FIRMWARE = (2, 1)

THEMES = [_t("SimpleVNA (Standard, früher „DT“)"), _t("Nacht"), _t("Tag"), _t("Phosphor"), _t("Farbsicher")]
CHOICES = (  # Name am Gerät, Titel, Auswahl (Wert, Text), Erklärung
    ("theme", _t("Farbschema"), [(i, t) for i, t in enumerate(THEMES)], _t("Die Farben der Oberfläche am Gerät.")),
    ("eco", _t("Energie"), [(0, _t("Normal")), (1, "Eco")], _t("Eco: weniger Takt und höchstens 25 % Helligkeit, schont den Akku.")),
    ("screen", _t("Anzeige"), [(0, _t("Anschlüsse oben")), (1, _t("Gedreht"))],
     _t("Gedreht, wenn das Bild am Gerät auf dem Kopf steht.")),
    ("jog", _t("Tasterrichtung"), [(0, _t("Normal")), (1, _t("Umgekehrt"))], _t("Vertauscht links und rechts beim Drehknopf.")),
    ("z0", _t("Referenz"), [(50, "50 Ω"), (75, "75 Ω")],
     _t("75 Ω für Fernseh-Koax und 75-Ω-Antennen. Kalibriert wird weiterhin mit 50-Ω-Abschluss.")),
    ("itu", _t("ITU-Region"), [(1, _t("Region 1 (Europa, Afrika)")), (2, _t("Region 2 (Amerika)")), (3, _t("Region 3 (Asien, Pazifik)"))],
     _t("Bestimmt die Bandgrenzen und Ziele in der Antennenprüfung.")),
    ("rl", _t("Rückflussdämpfung"), [(0, _t("positiv (26 dB)")), (1, _t("mit Minus (−26 dB)"))],
     _t("Dieselbe Messung, nur anders geschrieben.")),
)
KEEP = ("KB", "P2R", "FLSH")  # Dateien, die "SD aufräumen" nie anfasst: Kalibrierungen und Firmware-Sicherungen


def kann(dev):
    """LiteVNA 64 mit SimpleVNA-Firmware ab V2.1?"""
    if dev is None or dev.vna is None or getattr(dev, "text_family", False):
        return False
    try:
        v = sdkarte.firmware_version(dev.firmware_text())
    except Exception:
        return False
    return bool(v and v >= MIN_FIRMWARE)


def lesen(dev):
    """get -> dict mit Zahlen."""
    with sdkarte._Sitzung(dev) as s:
        text = s.zeile("get", timeout=4)
    werte = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", text)}
    if "theme" not in werte:
        raise sdkarte.KartenFehler(_t("Das Gerät kennt den Befehl „get“ nicht. Bitte die Firmware V2.1 oder neuer aufspielen."))
    return werte


def ausstattung(dev):
    """RAM des Geräts in KB (96 oder 224) oder None, wenn die Firmware den Befehl „ram“ nicht kennt."""
    try:
        with sdkarte._Sitzung(dev) as s:
            text = s.zeile("ram", timeout=3)
    except Exception:
        return None
    m = re.search(r"RAM (\d+) KB", text)
    return int(m.group(1)) if m else None


def ausstattung_text(kb):
    if kb is None:
        return _t("Ausstattung: unbekannt (zeigt sich nach dem Update auf die neueste SimpleVNA-Firmware).")
    if kb >= 224:
        return _t("Ausstattung: Vollausstattung (224 KB Arbeitsspeicher). Auch künftige Zusatzfunktionen laufen hier.")
    return _t("Ausstattung: Grundausstattung (96 KB Arbeitsspeicher). Alles Wichtige geht, einzelne Zusatzfunktionen brauchen mehr Speicher.")


def setzen(dev, name, wert):
    with sdkarte._Sitzung(dev) as s:
        text = s.zeile(_t('set {0} {1}').format(name, int(wert)), timeout=4)
    if "error" in text:
        raise sdkarte.KartenFehler(_t("Das Gerät hat den Wert abgelehnt."))
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", text)}


def eigen_lesen(dev):
    """Eigener Bereich des Geräts: (Start Hz, Ende Hz); (0, 0) = keiner."""
    with sdkarte._Sitzung(dev) as s:
        text = s.zeile("own", timeout=4)
    m = re.search(r"own=(\d+)-(\d+)", text)
    if not m:
        raise sdkarte.KartenFehler(_t("Das Gerät kennt den Befehl „own“ nicht. Bitte die Firmware V2.1 oder neuer aufspielen."))
    return int(m.group(1)), int(m.group(2))


def eigen_setzen(dev, lo_hz, hi_hz):
    """Eigenen Bereich setzen; (0, 0) entfernt ihn."""
    with sdkarte._Sitzung(dev) as s:
        text = s.zeile(_t("own 0") if not lo_hz else _t('own {0} {1}').format(int(lo_hz), int(hi_hz)), timeout=4)
    if "error" in text:
        raise sdkarte.KartenFehler(_t("Das Gerät hat den Bereich abgelehnt (ab 50 kHz, Ende über Start, nicht über der "
                                   "Grenze des Geräts)."))
    m = re.search(r"own=(\d+)-(\d+)", text)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def uhr_stellen(dev):
    jetzt = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sdkarte._Sitzung(dev) as s:
        text = s.zeile(_t('time {0}').format(jetzt), timeout=4)
    if "error" in text:
        raise sdkarte.KartenFehler(_t("Das Gerät hat die Uhrzeit nicht angenommen."))
    return jetzt


def aufraeumen_liste(dateien):
    """Dateien, die „SD aufräumen“ löscht: Bilder (BILDnnnn.BMP) und Messungen (MESSnnnn.S1P/S2P)."""
    ziel = []
    for d in dateien:
        n = d.name.upper()
        if re.fullmatch(r"BILD\d{4}\.BMP", n) or re.fullmatch(r"MESS\d{4}\.S[12]P", n):
            ziel.append(d)
    return ziel


class GeraeteEinstellungenPage(QtWidgets.QScrollArea):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.freigegeben = False
        self.felder = {}
        self.laden = False
        self.setWidgetResizable(True)
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        inner = QtWidgets.QWidget()
        self.setWidget(inner)
        box = QtWidgets.QVBoxLayout(inner)
        box.setContentsMargins(24, 18, 24, 18)
        box.setSpacing(14)
        box.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetMinimumSize)
        box.addWidget(label(_t("Gerät einstellen"), "title"))
        frame, cl = card(_t("Achtung"))
        cl.addWidget(Para(_t("Hier änderst du Einstellungen im Messgerät selbst, nicht im Programm. Das gilt sofort und bleibt "
                          "nach dem Ausschalten erhalten. Einiges davon (SD-Karte formatieren, Einstellungen löschen) löscht Daten. "
                          "Ändere nur, was du verstehst.")))
        box.addWidget(frame)
        self.status = label("", "lead", wrap=True)
        box.addWidget(self.status)

        frame, cl = card(_t("Einstellungen des Geräts"))
        cl.addWidget(Para(_t("Dieselben Punkte wie im Menü „Einstellungen“ am Gerät. Das Programm liest beim Öffnen den "
                          "aktuellen Stand vom Gerät.")))
        helle = QtWidgets.QHBoxLayout()
        helle.addWidget(label(_t("Helligkeit")))
        self.helle = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.helle.setRange(1, 20)   # Schritte zu 5 Prozent
        self.helle.setPageStep(1)
        self.helle_text = label("")
        self.helle.valueChanged.connect(lambda v: self.helle_text.setText(f"{v * 5} %"))
        self.helle.sliderReleased.connect(lambda: self.senden("bright", self.helle.value() * 5))
        helle.addWidget(self.helle, 1)
        helle.addWidget(self.helle_text)
        cl.addLayout(helle)
        for name, titel, auswahl, hilfe in CHOICES:
            zeile = QtWidgets.QHBoxLayout()
            zeile.addWidget(label(titel))
            combo = QtWidgets.QComboBox()
            for wert, text in auswahl:
                combo.addItem(text, wert)
            combo.activated.connect(lambda _i, n=name, c=combo: self.senden(n, c.currentData()))
            self.felder[name] = combo
            zeile.addStretch()
            zeile.addWidget(combo)
            cl.addLayout(zeile)
            cl.addWidget(Para(hilfe))
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(button(_t("Uhr des Geräts jetzt auf PC-Zeit stellen"), self.uhr))
        zeile.addWidget(button(_t("Neu einlesen"), self.einlesen))
        zeile.addStretch()
        cl.addLayout(zeile)
        box.addWidget(frame)

        frame, cl = card(_t("Eigener Bereich des Geräts"))
        cl.addWidget(Para(_t("Das Gerät hat in seiner Bandliste einen eigenen Bereich („Eigener Bereich“). Hier trägst du ihn "
                          "bequem ein, statt ihn am Gerät zu tippen. Nach dem Schicken erscheint er am Gerät in der "
                          "Bandliste und muss dort einmal kalibriert werden.")))
        zeile = QtWidgets.QHBoxLayout()
        self.eigen_lo = Zahlenfeld()
        self.eigen_hi = Zahlenfeld()
        for sp in (self.eigen_lo, self.eigen_hi):
            sp.setDecimals(3)
            sp.setRange(0.05, 6300.0)
            sp.setSuffix(_t(" MHz"))
            sp.setValue(7.0 if sp is self.eigen_lo else 7.2)
        zeile.addWidget(label(_t("Von")))
        zeile.addWidget(self.eigen_lo)
        zeile.addWidget(label(_t("bis")))
        zeile.addWidget(self.eigen_hi)
        zeile.addStretch()
        cl.addLayout(zeile)
        zeile = QtWidgets.QHBoxLayout()
        self.eigen_wahl = QtWidgets.QComboBox()
        self.eigen_wahl.addItem(_t("Aus der Bandliste übernehmen …"), None)
        for name, lo, hi, _w in core.BANDS:
            self.eigen_wahl.addItem(_t('{0} ({1:g} bis {2:g} MHz)').format(name, lo, hi), (lo, hi))
        self.eigen_wahl.activated.connect(self.eigen_uebernehmen)
        zeile.addWidget(self.eigen_wahl)
        zeile.addStretch()
        cl.addLayout(zeile)
        self.eigen_info = label("", "lead", wrap=True)
        cl.addWidget(self.eigen_info)
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(button(_t("Aufs Gerät schicken"), self.eigen_schicken))
        zeile.addWidget(button(_t("Vom Gerät lesen"), self.eigen_holen))
        zeile.addWidget(button(_t("Bereich am Gerät entfernen"), self.eigen_entfernen))
        zeile.addStretch()
        cl.addLayout(zeile)
        box.addWidget(frame)

        frame, cl = card(_t("SD-Karte im Gerät"))
        cl.addWidget(Para(_t("„Aufräumen“ löscht alle Bilder und Messdateien, die das Gerät gespeichert hat. Kalibrierungen und "
                          "Firmware-Sicherungen bleiben.")))
        self.sd_info = label("", "lead", wrap=True)
        cl.addWidget(self.sd_info)
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(button(_t("SD aufräumen"), self.aufraeumen))
        zeile.addWidget(button(_t("Kalibrierungen auf der Karte anzeigen"), self.kalibrierungen))
        zeile.addWidget(button(_t("Firmware auf die Karte sichern"), self.firmware_sichern))
        zeile.addStretch()
        cl.addLayout(zeile)
        box.addWidget(frame)

        frame, cl = card(_t("Experten: unwiderruflich"))
        cl.addWidget(Para(_t("Beides ist nicht rückgängig zu machen. Die Firmware selbst bleibt immer im Gerät, "
                          "sie wird dabei nicht gelöscht oder zurückgesetzt. Vorher am besten die Kalibrierungen sichern.")))
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(button(_t("SD-Karte formatieren …"), self.formatieren))
        zeile.addWidget(button(_t("Einstellungen und Kalibrierungen löschen …"), self.werkseinstellung))
        zeile.addStretch()
        cl.addLayout(zeile)
        box.addWidget(frame)
        box.addStretch()

    # --- Warnung beim Öffnen ---
    def showEvent(self, e):
        super().showEvent(e)
        if not self.freigegeben:
            QtCore.QTimer.singleShot(0, self.warnung)

    def warnung(self):
        if self.freigegeben or not self.isVisible() or not kann(self.app.device):
            return   # ohne passendes Gerät gibt es nichts einzustellen und nichts zu warnen
        antwort = QtWidgets.QMessageBox.warning(
            self, _t("Gerät einstellen"),
            _t("Du änderst jetzt Einstellungen im Messgerät selbst.\n\nDas ist nichts zum Ausprobieren: "
            "Manches löscht Daten auf der SD-Karte oder setzt das Gerät zurück.\n\nWeitermachen?"),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No)
        if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
            self.app.nav.buttons()[0].click()
            return
        self.freigegeben = True
        self.einlesen()

    def zuruecksetzen(self):
        """Beim Trennen oder Gerätewechsel: nächste Öffnung fragt wieder."""
        self.freigegeben = False

    def _pruefen(self):
        if not kann(self.app.device):
            raise sdkarte.KartenFehler(_t("Dazu braucht es ein LiteVNA 64 mit der SimpleVNA-Firmware V2.1 oder neuer."))

    def _lauf(self, arbeit, fertig, text=None):
        if text:
            self.status.setText(text)

        def work(job):
            self._pruefen()
            return arbeit(job)

        def done(r):
            if r is not None:
                fertig(r)
        self.app.run(work, done)

    # --- Einstellungen ---
    def einlesen(self):
        def beides(r):
            self.zeigen(r[0])
            self._eigen_zeigen(r[1])
            self.status.setText(self.status.text() + " " + ausstattung_text(r[2]))
        self._lauf(lambda job: (lesen(self.app.device), eigen_lesen(self.app.device), ausstattung(self.app.device)), beides, _t("Lese das Gerät …"))

    def zeigen(self, w):
        self.laden = True
        try:
            self.helle.setValue(max(1, min(20, round(w.get("bright", 100) / 5))))
            for name, combo in self.felder.items():
                i = combo.findData(w.get(name))
                if i >= 0:
                    combo.setCurrentIndex(i)
        finally:
            self.laden = False
        self.status.setText(_t("Gelesen vom Gerät."))

    def senden(self, name, wert):
        if self.laden:
            return
        self._lauf(lambda job: setzen(self.app.device, name, wert), self.zeigen, _t("Sende an das Gerät …"))

    def uhr(self):
        self._lauf(lambda job: uhr_stellen(self.app.device),
                   lambda t: self.status.setText(_t('Uhr des Geräts gestellt auf {0}.').format(t)), _t("Stelle die Uhr …"))

    # --- Eigener Bereich ---
    def eigen_uebernehmen(self, _i):
        wert = self.eigen_wahl.currentData()
        if wert:
            self.eigen_lo.setValue(wert[0])
            self.eigen_hi.setValue(wert[1])

    def _eigen_zeigen(self, r):
        lo, hi = r
        if not lo:
            self.eigen_info.setText(_t("Am Gerät ist kein eigener Bereich eingetragen."))
            return
        self.eigen_lo.setValue(lo / 1e6)
        self.eigen_hi.setValue(hi / 1e6)
        self.eigen_info.setText(_t('Am Gerät eingetragen: {0:g} bis {1:g} MHz.').format(lo / 1e6, hi / 1e6))

    def eigen_holen(self):
        self._lauf(lambda job: eigen_lesen(self.app.device), self._eigen_zeigen, _t("Lese den Bereich …"))

    def eigen_schicken(self):
        lo, hi = round(self.eigen_lo.value() * 1e6), round(self.eigen_hi.value() * 1e6)
        if hi <= lo:
            self.eigen_info.setText(_t("Das Ende muss über dem Start liegen."))
            return
        self._lauf(lambda job: eigen_setzen(self.app.device, lo, hi), self._eigen_zeigen, _t("Schicke den Bereich …"))

    def eigen_entfernen(self):
        self._lauf(lambda job: eigen_setzen(self.app.device, 0, 0), self._eigen_zeigen, _t("Entferne den Bereich …"))

    # --- SD-Karte ---
    def aufraeumen(self):
        def planen(job):
            dateien, _f, _g = sdkarte.liste(self.app.device)
            return aufraeumen_liste(dateien)

        def fragen(ziel):
            if not ziel:
                self.sd_info.setText(_t("Nichts zu löschen: keine Bilder oder Messdateien auf der Karte."))
                return
            a = QtWidgets.QMessageBox.question(
                self, _t("SD aufräumen"),
                _t('{0} Dateien (Bilder und Messdateien) von der Karte löschen?\n\nKalibrierungen und Firmware-Sicherungen bleiben. Das lässt sich nicht rückgängig machen.').format(len(ziel)))
            if a != QtWidgets.QMessageBox.StandardButton.Yes:
                return

            def loeschen(job):
                for n, d in enumerate(ziel):
                    sdkarte.loeschen(self.app.device, d.name)
                    job.progress((n + 1) / len(ziel))
                return len(ziel)
            self._lauf(loeschen, lambda n: self.sd_info.setText(_t('{0} Dateien gelöscht.').format(n)), _t("Lösche …"))
        self._lauf(planen, fragen, _t("Suche Dateien …"))

    def kalibrierungen(self):
        def zeigen(erg):
            dateien = erg[0]
            kal = sorted(d.name for d in dateien if d.name.upper().startswith(("KB", "P2R")) and d.name.upper().endswith(".CAL"))
            if not kal:
                self.sd_info.setText(_t("Keine Kalibrierdateien auf der Karte."))
                return
            self.sd_info.setText(_t('{0} Kalibrierdateien: ').format(len(kal)) + ", ".join(kal[:40]) + (" …" if len(kal) > 40 else ""))
        self._lauf(lambda job: sdkarte.liste(self.app.device), zeigen, _t("Lese die Karte …"))

    def firmware_sichern(self):
        def tun(job):
            with sdkarte._Sitzung(self.app.device) as s:
                return s.zeile("fwdump", timeout=120)
        self._lauf(tun, lambda t: self.sd_info.setText(_t("Firmware gesichert: ") + (re.search(r"FLSH\d+\.BIN", t).group(0)
                   if re.search(r"FLSH\d+\.BIN", t) else _t("siehe SD-Karte"))), _t("Sichere die Firmware (dauert etwas) …"))

    def formatieren(self):
        a = QtWidgets.QMessageBox.warning(
            self, _t("SD-Karte formatieren"),
            _t("Wirklich die SD-Karte im Gerät formatieren?\n\nAlles darauf geht verloren: Bilder, Messdateien, "
            "Kalibrierungen, Firmware-Sicherungen. Das lässt sich nicht rückgängig machen."),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No)
        if a != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        def tun(job):
            with sdkarte._Sitzung(self.app.device) as s:
                return s.zeile(_t("sdformat yes"), timeout=180)
        self._lauf(tun, lambda t: self.sd_info.setText(_t("Karte formatiert.") if "error" not in t else
                                                       _t("Das Formatieren hat nicht geklappt.")), _t("Formatiere … nicht abziehen"))

    def werkseinstellung(self):
        a = QtWidgets.QMessageBox.warning(
            self, _t("Einstellungen und Kalibrierungen löschen"),
            _t("Wirklich alle Einstellungen und alle Kalibrierungen im Gerät löschen?\n\nDie Firmware bleibt unverändert im "
            "Gerät, es ist KEIN Zurücksetzen auf den Zustand beim Kauf. Danach musst du das Gerät neu kalibrieren und "
            "die Einstellungen neu wählen. Das lässt sich nicht rückgängig machen."),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No)
        if a != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        def tun(job):
            with sdkarte._Sitzung(self.app.device) as s:
                return s.zeile("erase", timeout=30)
        self._lauf(tun, lambda t: self.status.setText(_t("Einstellungen und Kalibrierungen im Gerät sind gelöscht, die Firmware ist "
                                                      "unverändert. Bitte aus- und wieder einschalten und neu verbinden.")), _t("Lösche …"))
