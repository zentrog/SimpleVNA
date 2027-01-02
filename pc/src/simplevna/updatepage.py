"""Seite „Firmware & Updates“. GPL v3 oder neuer."""
from . import core as _core
from . import telemetrie
from .i18n import _t, _tk
import os
import re
import sys
import threading
import time
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from . import core, firmwarearchiv, flasher, geraete, meta, netz, sdkarte, update, usbtreiber
from .pages import _scroll, daten_sichern, daten_wiederherstellen
from .theme import T
from .widgets import Para, button, card, label

WINDOWS = sys.platform == "win32"
SELBST = WINDOWS or update.can_update_deb() or update.can_update_linux() or update.can_update_mac()  # alle Systeme (im Paket) installieren sich selbst neu


def bundled_firmware():
    """Mit dem Programm ausgelieferte Firmware: (Version, Pfad) oder None."""
    base = Path(getattr(sys, "_MEIPASS", _core.ober(Path(__file__).resolve(), 2) / "simplevna-build"))
    found = []
    for p in (base / "firmware").glob("*.bin"):
        m = update.FIRMWARE.fullmatch(p.name)
        if m:
            found.append((update.number(m.group(1)), m.group(1), p))
    return max(found)[1:] if found else None


class Task(QtCore.QObject):
    """Arbeit im Hintergrund mit Fortschritt, ohne Geraeteverbindung des Messprogramms."""

    step = QtCore.Signal(float)
    say = QtCore.Signal(str)
    manual = QtCore.Signal(bool)
    done = QtCore.Signal(object, object)

    def __init__(self, work):
        super().__init__()
        self.work, self.stop = work, False
        self.thread = threading.Thread(target=self.main, daemon=True)

    def main(self):
        try:
            self.done.emit(self.work(self), None)
        except Exception as exc:  # Meldung in der Oberflaeche zeigen
            self.done.emit(None, exc)


class UpdatePage(QtWidgets.QScrollArea):
    found = QtCore.Signal(bool)  # fuer den Hinweis in der Seitenleiste

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.release = None
        self.task = None
        self.locked = False  # True, solange der Anschluss dem Flasher gehoert
        self.device_fw = ""
        self.device_text = ""
        self.told = set()  # schon gemeldete Fassungen
        box = _scroll(self)
        box.addWidget(label(_t("Firmware & Updates"), "title"))
        # Statuskasten ganz oben: was ist installiert, was ist aktuell, was gibt es Neues
        self.statuskasten, sl = card(_t("Was ist installiert?"))
        self.statuskasten.setMaximumWidth(1100)
        self.versions = Para("")
        self.versions.setTextFormat(QtCore.Qt.TextFormat.RichText)
        sl.addWidget(self.versions)
        box.addWidget(self.statuskasten)

        box.addWidget(label(_t("Neue Fassungen"), "brand"))
        box.addWidget(label(_t('Gesucht wird auf github.com/{0}. Dabei erfährt GitHub deine Internetadresse. Geladen wird erst, wenn du darauf klickst.').format(meta.REPO), wrap=True))
        self.auto = QtWidgets.QCheckBox(_t("Beim Programmstart nach neuen Fassungen suchen"))
        self.auto.setChecked(update.auto_enabled())
        self.auto.toggled.connect(update.set_auto)
        box.addWidget(self.auto)
        row = QtWidgets.QHBoxLayout()
        self.btn_check = button(_t("Jetzt suchen"), lambda: self.check(False))
        self.btn_setup = button(_t("Programm aktualisieren") if SELBST else _t("Neue Version herunterladen"),
                                self.update_program)
        self.btn_diag = button(_t("Verbindung prüfen"), self.verbindung_pruefen)
        row.addWidget(self.btn_check)
        row.addWidget(self.btn_diag)
        row.addWidget(self.btn_setup)
        row.addStretch()
        box.addLayout(row)
        self.news = label(wrap=True)
        box.addWidget(self.news)

        box.addWidget(label(_t("Firmware auf das Gerät bringen"), "brand"))
        box.addWidget(label(
            _t("Nur für den Zeenko LiteVNA 64, NICHT für den LiteVNA 67 (er meldet sich am USB genauso und ist nicht zu unterscheiden). Andere VNA können dadurch unbrauchbar werden. "
            "Zurück zur Firmware des Herstellers kommst du jederzeit: Die Hersteller-Versionen 1.2, 1.3.07 und 1.4.10 lassen sich wieder aufspielen. "
            "Nach jedem Firmware-Wechsel musst du <b>einmal neu kalibrieren</b>: Die Kalibrierungen im Gerät werden abgelehnt, das ist Absicht und schützt vor falschen Werten. "
            "Akku vorher laden und während des Schreibens weder Kabel ziehen noch ausschalten."), wrap=True))
        self.lite_hinweis = label(wrap=True)
        self.lite_hinweis.hide()
        box.addWidget(self.lite_hinweis)
        self.sure = QtWidgets.QCheckBox(_t("Mein Gerät ist ein Zeenko LiteVNA 64 (kein 67) und ich habe den Hinweis gelesen"))
        self.sure.toggled.connect(self.refresh)
        box.addWidget(self.sure)
        row = QtWidgets.QHBoxLayout()
        self.btn_flash = button(_t("Firmware aufspielen"), self.flash)
        self.btn_search = button(_t("Gerät suchen"), self.search)
        self.btn_cancel = button(_t("Abbrechen"), self.cancel)
        for b in (self.btn_flash, self.btn_search, self.btn_cancel):
            row.addWidget(b)
        row.addStretch()
        box.addLayout(row)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setRange(0, 1000)
        box.addWidget(self.bar)
        self.status = label(wrap=True)
        box.addWidget(self.status)
        self.manual = label(
            _t("<b>Automatisch ging es nicht. So geht es von Hand:</b><ol>"
            "<li>Gerät <b>ausschalten</b>. Das USB-Kabel bleibt stecken.</li>"
            "<li>Den <b>Multifunktionstaster gedrückt halten</b> und dabei <b>einschalten</b>.</li>"
            "<li>Der Bildschirm bleibt <b>schwarz</b>. Das ist richtig so.</li></ol>"
            "Läuft gerade die Original-Firmware des Herstellers (ab 2026), geht es auch im Menü: "
            "<b>CONFIG, EXPERT SETTINGS, MORE, BOOTLOAD, RESET AND ENTER BOOT</b>. Die Original-Firmware reagiert nicht auf den Befehl vom PC.<br>"
            "Ich warte bis zu 2 Minuten und mache dann von selbst weiter."), "hilfe", wrap=True)
        self.manual.hide()
        box.addWidget(self.manual)
        frame, cl = card(_t("Firmware-Bibliothek"))
        cl.addWidget(Para(_t("Hier siehst du alle Firmware-Fassungen: die online bei GitHub (nach „Jetzt suchen“) und die bei dir "
                          "abgelegten. Jede Firmware, die du aufspielst oder hinzufügst, bleibt erhalten. So kannst du "
                          "jederzeit zu einer früheren Fassung zurück oder zwischen SimpleVNA, DipStick, der "
                          "Original-Firmware und anderen wechseln. SimpleVNA arbeitet auch mit der Firmware anderer Leute.")))
        self.bib = QtWidgets.QTreeWidget()
        self.bib.setHeaderLabels([_t("Firmware"), _t("Wo"), _t("Stand"), _tk("Größe", "Dateigröße"), _t("Notiz")])
        self.bib.setRootIsDecorated(False)
        _kopf = self.bib.header()
        for _sp in range(4):  # Spalten passen sich dem Inhalt an, die Notiz bekommt den Rest (sonst „Stand“ und „Größe“ abgeschnitten)
            _kopf.setSectionResizeMode(_sp, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        _kopf.setStretchLastSection(True)
        self.bib.setMinimumHeight(150)
        cl.addWidget(self.bib)
        self.bib_info = Para("")
        self.bib_info.setObjectName("hilfe")
        self.bib_info.hide()
        cl.addWidget(self.bib_info)
        self.bib.currentItemChanged.connect(lambda *_: self.bib_info_zeigen())
        row = QtWidgets.QHBoxLayout()
        self.btn_bib_add = button(_t("Datei hinzufügen …"), self.bib_hinzufuegen)
        self.btn_bib_flash = button(_t("Markierte Firmware aufspielen …"), self.bib_aufspielen)
        self.btn_bib_del = button(_t("Aus der Bibliothek entfernen"), self.bib_entfernen)
        self.btn_bib_dip = button(_t("DipStick-Fassungen suchen"), self.dipstick_suchen)
        self.fremd_online = []
        for b in (self.btn_bib_add, self.btn_bib_flash, self.btn_bib_del, self.btn_bib_dip):
            row.addWidget(b)
        row.addStretch()
        cl.addLayout(row)
        cl.addWidget(Para(_t("Fremde Firmware ist nicht von SimpleVNA geprüft. Das Programm kontrolliert nur, ob die Datei wie "
                          "ein Programm für dieses Gerät aussieht. Was darin steckt, liegt in der Verantwortung dessen, der "
                          "sie aufspielt. Aufspielen geht nur auf den LiteVNA 64 (nicht 67).")))
        box.addWidget(frame)
        sfr, sl = card(_t("Sichern"))
        sfr.setMaximumWidth(1000)
        sl.addWidget(Para(_t("Sichere, was sich sichern lässt, bevor du etwas änderst. Die Firmware im Gerät sichert das Programm "
                          "vor jedem Aufspielen von selbst, wenn es die SimpleVNA-Firmware ab V2.0 mit SD-Karte ist. Die "
                          "Original-Firmware des Herstellers lässt sich nicht aus dem Gerät lesen, ihre Dateien liegen aber "
                          "in der Bibliothek. Beim NanoVNA-H4 gibt es die Sicherung weiter unten.")))
        srow = QtWidgets.QHBoxLayout()
        self.btn_sich_fw = button(_t("Firmware aus dem Gerät sichern"), self.firmware_sichern)
        self.btn_sich_fw.setToolTip(_t("Legt die Firmware, die gerade im Gerät läuft, in der Bibliothek ab. "
                                    "Geht mit der SimpleVNA-Firmware ab V2.0 und eingelegter SD-Karte."))
        srow.addWidget(self.btn_sich_fw)
        srow.addWidget(button(_t("Meine Daten sichern …"), lambda: daten_sichern(self)))
        srow.addWidget(button(_t("Meine Daten wiederherstellen …"), lambda: daten_wiederherstellen(self)))
        srow.addStretch()
        sl.addLayout(srow)
        sl.addWidget(label(_t("„Meine Daten“ sind Kalibrierung, Aussehen, eigene Bänder und Bauteile in einer Datei."), "dim", wrap=True))
        box.addWidget(sfr)
        self.bib_fuellen()
        from .h4page import H4Box
        self.h4 = H4Box(self)
        self.h4_knopf = button(_t("NanoVNA-H4: Sicherung und Firmware anzeigen …"), self.h4_zeigen)
        box.addWidget(self.h4_knopf)
        box.addWidget(self.h4)
        self.h4_von_hand = False
        self.h4.setVisible(False)
        from .fv2box import FV2Box
        self.fv2 = FV2Box(self)
        self.fv2_knopf = button(_t("NanoVNA-F V2: Firmware ohne Taste aufspielen …"), self.fv2_zeigen)
        box.addWidget(self.fv2_knopf)
        box.addWidget(self.fv2)
        self.fv2_von_hand = False
        self.fv2.setVisible(False)
        box.addStretch()
        self.refresh()

    # ------------------------------------------------------------------
    # --- Firmware-Bibliothek ---
    @staticmethod
    def _marke(text, farbe):
        return (_t("<span style='color:{0}; font-weight:700; font-size:13pt;'>{1}</span>").format(farbe, text))

    def _status_html(self, neu_programm, neu_fw, setup, fw, alle):
        """Statuskasten: je Zeile Name, was installiert ist und eine gut sichtbare Marke (aktuell oder neu)."""
        gut, warn, dim = T.accent, T.warn, T.dim
        zeilen = []
        # Programm
        marke = (self._marke(_t('▲ NEU: {0}').format(setup[0]), warn) if neu_programm else self._marke(_t("✔ aktuell"), gut))
        extra = _t("Weiter unten „Neue Fassungen“.") if neu_programm else ""
        zeilen.append((_t("Programm (die Software am PC)"), _t('SimpleVNA {0}').format(meta.VERSION), marke, extra))
        # Firmware auf dem Geraet
        dev = self.device_fw
        h4v = h4mit = ""
        try:   # NanoVNA-H4 mit SimpleVNA-Firmware: eigene Versionszählung (V1.0, V1.1 ...), nicht die des LiteVNA 64
            if getattr(self.app, "connected", False) and self.app.device._ist_h4():
                from . import h4sicherung
                h4v = self.app.device.h4_firmware_version() or ""
                _p = h4sicherung.h4_firmware()
                h4mit = h4sicherung.bild_version(_p) if _p else ""
        except Exception:
            h4v = h4mit = ""
        if h4v:
            was = _t('SimpleVNA-Firmware für den NanoVNA-H4: V{0}').format(h4v)
            if h4mit and h4sicherung.neuer(h4mit, h4v):
                marke = self._marke(_t('▲ NEU: V{0}').format(h4mit), warn)
                extra = _t("Aufspielen: weiter unten bei „NanoVNA-H4: Sichern und Firmware“ (vorher wird alles gesichert).")
            else:
                marke, extra = self._marke(_t("✔ aktuell"), gut), ""
            alle = _t('V{0} (liegt dem Programm bei)').format(h4mit) if h4mit else alle
        elif not dev:
            was, marke, extra = _t("noch nicht gelesen"), self._marke(_t("? unbekannt"), dim), _t("Gerät verbinden oder „Gerät suchen“.")
        elif dev[:1].isdigit():
            was = _t('SimpleVNA-Firmware {0}').format(dev)
            if neu_fw:
                marke, extra = self._marke(_t('▲ NEU: {0}').format(fw[0]), warn), _t("Aufspielen: weiter unten bei „Firmware auf das Gerät bringen“.")
            else:
                marke, extra = self._marke(_t("✔ aktuell"), gut), ""
        else:
            kurz = " ".join(self.device_text.split())[:70]
            was = _t("Fremde Firmware") + (f": {kurz}" if kurz else "")
            marke = self._marke(_t("● nicht von SimpleVNA"), warn)
            extra = (_t("Das ist in Ordnung, das Programm misst auch damit. <b>So wechselst du zur SimpleVNA-Firmware:</b> "
                     "unten den Haken setzen und aufspielen. Die Original-Firmware kann das Programm nicht selbst in den "
                     "Bootloader schicken, deshalb von Hand: Gerät <b>ausschalten</b>, Multifunktionstaster <b>gedrückt halten</b> "
                     "und <b>einschalten</b> (Bildschirm bleibt schwarz). Oder im Menü: CONFIG, EXPERT SETTINGS, MORE, BOOTLOAD, "
                     "RESET AND ENTER BOOT. Das Programm erkennt das Gerät dann von selbst."))
        zeilen.append((_t("Firmware im Gerät (die Software im VNA)"), was, marke, extra))
        # Online
        zeilen.append((_t("Neueste SimpleVNA-Firmware online"), alle, "", ""))
        html = _t("<table cellspacing='0' cellpadding='5'>")
        for kopf, was, marke, extra in zeilen:
            html += (_t("<tr><td style='color:{0};'>{1}</td><td><b>{2}</b></td><td>{3}</td></tr>").format(dim, kopf, was, marke))
            if extra:
                html += _t("<tr><td></td><td colspan='2' style='color:{0};'>{1}</td></tr>").format(dim, extra)
        html += "</table>"
        html += (_t("<p style='color:{0};'>Programm und Firmware werden getrennt aktualisiert, jedes für sich. Die Firmware ist das, was im Gerät selbst läuft.</p>").format(dim))
        return html

    def _stand(self, version):
        """Wie sich eine SimpleVNA-Fassung zur Firmware auf dem Gerät verhält."""
        dev = self.device_fw if self.device_fw[:1].isdigit() else ""
        if not version or not dev:
            return ""
        if version == dev:
            return _t("● läuft am Gerät")
        return _t("neuer als am Gerät") if update.newer(version, dev) else _t("älter als am Gerät")

    def _verbunden(self):
        """Schlüssel der Geräteprofile, die zum angeschlossenen Gerät passen (leer: nichts angeschlossen oder unbekannt)."""
        try:
            if not getattr(self.app, "connected", False):
                return ()
            return tuple(p.key for p in self.app.device.erkennung.kandidaten)
        except Exception:
            return ()

    def passt(self, *schluessel):
        """Darf der Abschnitt für dieses Gerät bedient werden? Ja, wenn nichts Fremdes angeschlossen ist."""
        k = self._verbunden()
        return not k or any(x in k for x in schluessel)

    def _gesperrt_text(self, was):
        k = self._verbunden()
        namen = ", ".join(geraete.PROFIL[x].name for x in k if x in geraete.PROFIL) or "?"
        return _t('Angeschlossen ist: {0}. Die Firmware für {1} passt dazu nicht und kann hier nicht aufgespielt werden. Den passenden Abschnitt findest du weiter unten.').format(namen, was)

    def lite_pruefen(self):
        """Firmware für den LiteVNA 64 nur bedienbar, wenn kein anderes Gerät angeschlossen ist."""
        ok = self.passt("litevna64")
        for w in (self.sure, self.btn_flash, self.btn_bib_flash, self.btn_bib_dip, self.btn_bib_add, self.btn_bib_del):
            if not ok:
                w.setEnabled(False)
        if not ok:
            self.sure.setChecked(False)
        else:
            self.sure.setEnabled(True)
            self.btn_bib_add.setEnabled(True)
            self.btn_bib_flash.setEnabled(True)
            self.btn_bib_del.setEnabled(True)
            self.btn_bib_dip.setEnabled(self.task is None)
        self.lite_hinweis.setText(self._gesperrt_text(_t("den Zeenko LiteVNA 64")) if not ok else "")
        self.lite_hinweis.setVisible(not ok)

    def fv2_zeigen(self):
        self.fv2_von_hand = True
        self.fv2_pruefen()

    def fv2_pruefen(self):
        """Die F-V2-Box nur zeigen, wenn ein F V2 angeschlossen ist (oder du sie ausdrücklich öffnest)."""
        try:
            pro = getattr(self.app.device.erkennung, "profil", None)
            ist = bool(getattr(self.app, "connected", False) and pro is not None and pro.key == "nanovna_f_v2")
        except Exception:
            ist = False
        if ist and not getattr(self, "fv2_auto", False):
            self.fv2.sure.setChecked(True)   # das Gerät hat sich als F V2 gemeldet; die Firmware prüft es beim Aufspielen noch einmal selbst
        self.fv2_auto = ist
        zeigen = ist or (self.fv2_von_hand and self.passt("nanovna_f_v2"))
        self.fv2.setVisible(zeigen)
        self.fv2_knopf.setVisible(not zeigen and self.passt("nanovna_f_v2"))

    def h4_zeigen(self):
        self.h4_von_hand = True
        self.h4_pruefen()

    def h4_pruefen(self):
        """Die H4-Box nur zeigen, wenn ein H4 angeschlossen ist (oder du sie ausdrücklich öffnest)."""
        try:
            dev = self.app.device
            ist_h4 = bool(getattr(self.app, "connected", False) and dev is not None and dev._ist_h4())
        except Exception:
            ist_h4 = False
        zeigen = ist_h4 or (self.h4_von_hand and self.passt("nanovna_h4"))
        self.h4.setVisible(zeigen)
        self.h4_knopf.setVisible(not zeigen and self.passt("nanovna_h4"))
        if ist_h4:
            self.h4_neu_melden(dev)

    def h4_neu_melden(self, dev):
        """Einmal je Programmstart: Im H4 läuft eine ältere SimpleVNA-Firmware als die mitgelieferte."""
        try:
            from . import h4sicherung
            pfad = h4sicherung.h4_firmware()
            mit = h4sicherung.bild_version(pfad) if pfad else ""
            im_geraet = dev.h4_firmware_version()
        except Exception:
            return
        if mit and im_geraet and h4sicherung.neuer(mit, im_geraet) and ("h4", mit) not in self.told:
            self.told.add(("h4", mit))
            versuche = [0]

            def frage():
                if self.task or self.app.busy() or getattr(self.app, "_start_dialog", False) or QtWidgets.QApplication.activeModalWidget():
                    versuche[0] += 1
                    if versuche[0] < 40:   # ein anderes Fenster ist offen (zum Beispiel der Startdialog): später noch einmal
                        QtCore.QTimer.singleShot(2000, frage)
                    return
                if self.ask(_t('Für deinen NanoVNA-H4 gibt es neue SimpleVNA-Firmware V{0} (im Gerät läuft V{1}).').format(mit, im_geraet),
                            _t("Zur Firmware")):
                    self.app.nav.buttons()[self.app.pages.index(self.app.updates)].click()   # die Seite "Firmware & Updates" (nicht die letzte: dahinter liegt "Gerät einstellen")
            QtCore.QTimer.singleShot(1500, frage)

    def bib_fuellen(self):
        wahl = self.bib.currentItem()
        merke = (wahl.text(0), wahl.text(1)) if wahl else None
        self.bib.clear()
        gesehen = set()
        if self.release:
            for version, name in self.release.get("firmwares", []):
                gesehen.add(version)
                it = QtWidgets.QTreeWidgetItem([_t('SimpleVNA {0}').format(version), _t("GitHub (online)"), self._stand(version), "", name])
                it.setData(0, QtCore.Qt.ItemDataRole.UserRole, {"online": (version, name), "herkunft": "SimpleVNA",
                                                                   "version": version})
                self.bib.addTopLevelItem(it)
        for d in self.fremd_online:
            test = " (Test)" if d["test"] else ""
            it = QtWidgets.QTreeWidgetItem([_t('DipStick {0}{1}').format(d['version'], test), _t("GitHub, fremde Firmware"), _t("fremde Firmware"),
                                            f"{d['groesse'] / 1024:.0f} KB", f"{d['titel']} · {d['datum']}"])
            it.setData(0, QtCore.Qt.ItemDataRole.UserRole, {"fremd_online": d, "herkunft": "DipStick",
                                                               "version": d["version"]})
            self.bib.addTopLevelItem(it)
        local = bundled_firmware()
        if local and local[0] not in gesehen:
            gesehen.add(local[0])
            it = QtWidgets.QTreeWidgetItem([_t('SimpleVNA {0}').format(local[0]), _t("Mit dem Programm"), self._stand(local[0]), "", ""])
            it.setData(0, QtCore.Qt.ItemDataRole.UserRole, {"bundled": str(local[1]), "herkunft": "SimpleVNA",
                                                               "version": local[0]})
            self.bib.addTopLevelItem(it)
        for e in firmwarearchiv.laden():
            gr = f"{e.get('groesse', 0) / 1024:.0f} KB"
            stand = (self._stand(e.get("version")) if e.get("herkunft") in ("SimpleVNA", "Sicherung vom Gerät") and
                     "SimpleVNA" in e.get("notiz", "SimpleVNA") else _t("fremde Firmware"))
            if e.get("herkunft") == "Sicherung vom Gerät":
                stand = _t("Sicherung · ") + stand
            it = QtWidgets.QTreeWidgetItem([firmwarearchiv.titel(e), _t("Bibliothek (") + e.get("datum", "") + ")", stand, gr,
                                            e.get("notiz", "")])
            it.setData(0, QtCore.Qt.ItemDataRole.UserRole, e)
            self.bib.addTopLevelItem(it)
        for i in range(4):
            self.bib.resizeColumnToContents(i)
        for i in range(self.bib.topLevelItemCount()):
            it = self.bib.topLevelItem(i)
            tip = re.sub("<[^>]+>", "", self.firmware_beschreibung(it.data(0, QtCore.Qt.ItemDataRole.UserRole)))
            for c in range(5):
                it.setToolTip(c, tip)
        if merke:
            for i in range(self.bib.topLevelItemCount()):
                it = self.bib.topLevelItem(i)
                if (it.text(0), it.text(1)) == merke:
                    self.bib.setCurrentItem(it)

    @staticmethod
    def firmware_beschreibung(e):
        """Verstaendlicher Text zu einem Eintrag der Firmware-Bibliothek (leer, wenn nichts markiert)."""
        if not e:
            return _t("Markiere oben eine Firmware, dann steht hier, was sie ist und was dich erwartet.")
        her, ver = e.get("herkunft", ""), e.get("version") or ""
        if her == "SimpleVNA":
            return (_t('<b>SimpleVNA-Firmware {0}</b>: Die deutsche Firmware für den LiteVNA 64. Das Gerät zeigt deutsche Texte, und alle Funktionen des Programms laufen damit voll. Nach dem Aufspielen einmal neu kalibrieren. Du kannst jederzeit zurück zu einer anderen Fassung.').format(ver))
        if her == "DipStick":
            test = _t(" Das ist eine <b>Testfassung</b>, es kann noch Fehler geben.") if "test" in str(ver).lower() or e.get("fremd_online", {}).get("test") else ""
            return (_t('<b>DipStick {0}</b>: Firmware der Gemeinschaft (HamRadioDude) für den LiteVNA 64, mit englischen Menüs und vielen Zusatzfunktionen. Nicht von SimpleVNA, das Programm misst aber auch damit.').format(ver) + test +
                    _t(" Nach dem Aufspielen einmal neu kalibrieren."))
        if her.startswith("Zeenko"):
            return (_t('<b>Zeenko Original {0}</b>: Die Firmware des Herstellers, unverändert. Das Gerät ist dann wie ab Werk (Menüs englisch). Das Programm misst auch damit. Zeigt es sich nicht am PC, im Gerät unter CONFIG, EXPERT SETTINGS, CONNECTION „USB“ wählen. Nach dem Aufspielen einmal neu kalibrieren.').format(ver))
        if her == "Sicherung vom Gerät":
            return (_t("<b>Deine Sicherung</b>: Eine Kopie der Firmware, die auf deinem Gerät war. Damit kommst du genau dorthin zurück."))
        return (_t("<b>Fremde Firmware</b>: Eine Datei, die du selbst hinzugefügt hast. SimpleVNA prüft nur, ob sie wie ein Programm "
                "für dieses Gerät aussieht. Was darin steckt, liegt bei dir. Nach dem Aufspielen einmal neu kalibrieren."))

    def bib_info_zeigen(self):
        e = self.bib_auswahl()
        self.bib_info.setVisible(bool(e))   # ohne Auswahl kein leerer Kasten
        self.bib_info.setText(self.firmware_beschreibung(e) if e else "")

    def bib_auswahl(self):
        it = self.bib.currentItem()
        return it.data(0, QtCore.Qt.ItemDataRole.UserRole) if it else None

    def dipstick_suchen(self):
        """Fragt bei GitHub, welche DipStick-Fassungen es für den LiteVNA 64 gibt (erst nach deinem Klick)."""
        def done(result, error):
            if error is not None:
                self.status.setText(_t('Keine Verbindung zu GitHub: {0}').format(error))
                return
            self.fremd_online = result
            self.bib_fuellen()
            self.status.setText(_t('{0} DipStick-Fassungen gefunden.').format(len(result)) if result else
                                _t("Keine DipStick-Fassung für den LiteVNA 64 gefunden."))
        self.status.setText(_t("Suche DipStick bei GitHub (github.com/HamRadioDude/NanoVNA-DipStick) …"))
        self.start(lambda task: firmwarearchiv.suche_dipstick(), done)

    def bib_hinzufuegen(self):
        pfad, _ = QtWidgets.QFileDialog.getOpenFileName(self, _t("Firmware-Datei wählen"), "", "Firmware (*.bin);;Alle Dateien (*)")
        if not pfad:
            return
        try:
            e = firmwarearchiv.hinzufuegen(pfad)
        except (flasher.FlashError, OSError) as exc:
            QtWidgets.QMessageBox.warning(self, _t("Firmware-Bibliothek"), _t('Die Datei wurde nicht aufgenommen:\n\n{0}').format(exc))
            return
        self.bib_fuellen()
        self.status.setText(_t('✔ Abgelegt: {0} (nicht aufgespielt).').format(firmwarearchiv.titel(e)))

    def bib_entfernen(self):
        e = self.bib_auswahl()
        if e is None or e.get("online") or e.get("bundled"):
            self.status.setText(_t("Entfernen geht nur bei Einträgen aus der Bibliothek."))
            return
        if QtWidgets.QMessageBox.question(self, _t("Bibliothek"), _t('{0} aus der Bibliothek löschen?\n\nDie Datei geht dabei verloren.').format(firmwarearchiv.titel(e))) == QtWidgets.QMessageBox.StandardButton.Yes:
            firmwarearchiv.entfernen(e)
            self.bib_fuellen()

    def bib_aufspielen(self):
        e = self.bib_auswahl()
        if e is None:
            self.status.setText(_t("Bitte zuerst in der Liste eine Firmware auswählen."))
            return
        if not self.sure.isChecked():
            self.status.setText(_t("Bitte oben den Hinweis bestätigen: „Mein Gerät ist ein LiteVNA 64 …“."))
            return
        if e.get("fremd_online"):   # DipStick von GitHub: erst laden, dann wie jede fremde Firmware aufspielen
            d = e["fremd_online"]
            if not self.sure.isChecked():
                self.status.setText(_t("Bitte oben den Hinweis bestätigen: „Mein Gerät ist ein LiteVNA 64 …“."))
                return
            text = (_t('DipStick {0} von GitHub laden und auf das Gerät schreiben?\n\nQuelle: {1}\nGröße: {2:.0f} KB\n\nDas ist FREMDE Firmware der DipStick-Gemeinschaft, nicht von SimpleVNA und nicht von uns geprüft. Vom Hersteller gibt es keine Prüfsumme, die Datei wird nur auf Plausibilität geprüft und in deiner Bibliothek abgelegt. ').format(d['version'], d['url'], d['groesse'] / 1024)
                    + (_t("Diese Fassung ist ausdrücklich eine TEST-Fassung. ") if d["test"] else "") +
                    _t("Danach laufen die SimpleVNA-Menüs am Gerät nicht mehr, und die Kalibrierung muss neu gemacht werden. "
                    "Zurück zu SimpleVNA kommst du jederzeit aus dieser Bibliothek."))
            if QtWidgets.QMessageBox.warning(self, _t("Fremde Firmware laden und aufspielen"), text,
                                             QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                                             QtWidgets.QMessageBox.StandardButton.No) != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            self.flash(auswahl=e, fragen=False)
            return
        if e.get("online") or e.get("bundled"):   # SimpleVNA-Fassung von GitHub oder aus dem Programm
            self.flash(auswahl=e)
            return
        eigen = e.get("herkunft") != "SimpleVNA"
        text = (_t('{0} jetzt auf das Gerät schreiben?\n\nDas ist ').format(firmwarearchiv.titel(e)) +
                (_t("FREMDE Firmware, nicht von SimpleVNA und nicht von uns geprüft. Danach laufen die SimpleVNA-Menüs am Gerät "
                 "nicht mehr, und die Kalibrierung muss neu gemacht werden. Mit der SimpleVNA-Firmware aus dieser "
                 "Bibliothek kommst du wieder zurück.") if eigen else _t("eine frühere oder gleiche SimpleVNA-Fassung. "
                 "Die Kalibrierung muss danach neu gemacht werden.")))
        if QtWidgets.QMessageBox.warning(self, _t("Firmware aufspielen"), text,
                                         QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                                         QtWidgets.QMessageBox.StandardButton.No) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.flash(eintrag=e, fragen=False)

    def firmware_choice(self):
        """Neueste verfuegbare Firmware: (Version, Pfad oder None, wenn erst zu laden)."""
        local = bundled_firmware()
        online = self.release and self.release["firmware"]
        if online and (local is None or update.newer(online[0], local[0])):
            return online[0], None
        return local

    def refresh(self):
        fw = self.firmware_choice()
        setup = self.release and self.release["setup"]
        newer_program = bool(setup and update.newer(setup[0], meta.VERSION))
        newer_fw = bool(fw and self.device_fw[:1].isdigit() and update.newer(fw[0], self.device_fw))
        alle = ", ".join(v for v, _n in (self.release or {}).get("firmwares", [])) or _t("noch nicht gesucht („Jetzt suchen“)")
        self.versions.setText(self._status_html(newer_program, newer_fw, setup, fw, alle))
        if hasattr(self, "bib"):
            self.bib_fuellen()
        busy = self.task is not None
        self.btn_setup.setVisible(newer_program)
        self.btn_setup.setEnabled(not busy)
        self.btn_check.setEnabled(not busy)
        self.btn_search.setEnabled(not busy)
        self.btn_flash.setEnabled(not busy and fw is not None and self.sure.isChecked())
        self.btn_flash.setText(_t('Neueste SimpleVNA-Firmware aufspielen ({0})').format(fw[0]) if fw else _t("Neueste SimpleVNA-Firmware aufspielen"))
        self.btn_flash.setToolTip(_t("Spielt die neueste SimpleVNA-Firmware auf. Eine andere Fassung oder fremde Firmware "
                                  "wählst du in der Liste darunter."))
        self.btn_cancel.setVisible(busy and not self.app.flashing)
        self.bar.setVisible(busy)
        if hasattr(self, "lite_hinweis"):
            self.lite_pruefen()
        if hasattr(self, "h4"):
            self.h4.refresh()
            self.h4_pruefen()
        if hasattr(self, "fv2"):
            self.fv2.refresh()
            self.fv2_pruefen()
        self.found.emit(newer_program or newer_fw)
        if not busy and (newer_program or newer_fw):
            QtCore.QTimer.singleShot(0, self.notify)

    def notify(self):
        """Neue Fassung einmal je Programmstart deutlich melden."""
        if self.task or self.app.busy() or getattr(self.app, "_start_dialog", False) or QtWidgets.QApplication.activeModalWidget():
            QtCore.QTimer.singleShot(2000, self.notify)
            return
        setup = self.release and self.release["setup"]
        fw = self.firmware_choice()
        if setup and update.newer(setup[0], meta.VERSION) and ("programm", setup[0]) not in self.told:
            self.told.add(("programm", setup[0]))
            text = (_t("Jetzt aktualisieren? Das Programm startet danach von selbst neu.") if SELBST else
                    _t("Die Download-Seite öffnet sich im Browser."))
            if self.ask(_t('SimpleVNA {0} ist verfügbar (du hast {1}).\n\n{2}').format(setup[0], meta.VERSION, text),
                        _t("Jetzt aktualisieren") if SELBST else _t("Zur Download-Seite")):
                self.update_program(asked=True)
        elif fw and self.device_fw[:1].isdigit() and update.newer(fw[0], self.device_fw) \
                and ("firmware", fw[0]) not in self.told:
            self.told.add(("firmware", fw[0]))
            if self.ask(_t('Für dein Gerät gibt es Firmware {0} (auf dem Gerät: {1}).').format(fw[0], self.device_fw),
                        _t("Zur Firmware")):
                self.app.nav.buttons()[self.app.pages.index(self.app.updates)].click()   # die Seite "Firmware & Updates" (nicht die letzte: dahinter liegt "Gerät einstellen")

    def ask(self, text, yes):
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Information, _t("SimpleVNA: Update"), text, parent=self)
        go = box.addButton(yes, QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(_t("Später"), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        return box.clickedButton() is go

    def start(self, work, done, device=False):
        if self.task:
            return
        task = Task(work)
        self.task = task
        self.locked = device
        queued = QtCore.Qt.ConnectionType.QueuedConnection
        task.step.connect(lambda p: self.bar.setValue(int(p * 1000)), queued)
        task.say.connect(self.status.setText, queued)
        task.say.connect(lambda t: self.h4.meldung.setText(t), queued)
        task.manual.connect(self.manual.setVisible, queued)

        def finished(result, error):
            self.task = None
            self.locked = self.app.flashing = False
            self.bar.setValue(0)
            self.manual.hide()
            done(result, error)
            self.refresh()
            if device:  # der Flasher ist fertig: das Messprogramm verbindet sich selbst wieder
                self._wieder_verbinden(6)

        task.done.connect(finished, queued)
        self.refresh()
        task.thread.start()

    def _wieder_verbinden(self, versuche):
        """Nach dem Aufspielen meldet sich das Gerät erst nach einigen Sekunden am USB wieder:
        mehrmals nachfragen, bis es da ist (sonst bleibt der Statuskasten auf dem alten Stand)."""
        def versuch(rest):
            if self.app.connected or self.task is not None or rest <= 0:
                if self.app.connected:
                    self.refresh()
                return
            self.app.connect_device(quiet=True)
            QtCore.QTimer.singleShot(2500, lambda: versuch(rest - 1))
        QtCore.QTimer.singleShot(800, lambda: versuch(versuche))

    def cancel(self):
        if self.task and not self.app.flashing:
            self.task.stop = True

    def release_device(self):
        """Der Flasher braucht den Anschluss fuer sich."""
        if self.app.busy():
            self.status.setText(_t("Es läuft noch eine Messung. Bitte kurz warten und noch einmal klicken."))
            self.app.cancel()
            return False
        self.app.geraet_schliessen()
        self.app.connected = False
        self.app.update_status()
        return True

    # --- Suchen ---------------------------------------------------------
    def check(self, quiet):
        def done(result, error):
            if error is not None:
                if not quiet:
                    self.news.setText(netz.erklaere(error, update.HAND_LINK))
                return
            self.release = result
            if result is None:
                if not quiet:
                    self.news.setText(_t("Dort gibt es noch keine Veröffentlichung."))
                return
            setup, fw = result["setup"], self.firmware_choice()
            lines = []
            if setup and update.newer(setup[0], meta.VERSION):
                lines.append(_t('Neues Programm {0} verfügbar.').format(setup[0]))
            if fw and self.device_fw[:1].isdigit() and update.newer(fw[0], self.device_fw):
                lines.append(_t('Neue Firmware {0} für dein Gerät verfügbar.').format(fw[0]))
            text = "\n".join(lines) or _t("Programm ist auf dem neuesten Stand.")
            self.news.setText(text + (("\n\n" + result["notes"]) if lines and result["notes"] else ""))

        self.start(lambda task: update.check(), done)

    def verbindung_pruefen(self):
        """Kurzer Test der Internetverbindung fuer den Support: zeigt, was geht und was nicht (zum Kopieren)."""
        def done(result, error):
            self.news.setText(result if error is None else str(error))
            self.news.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)

        self.news.setText(_t("Prüfe die Verbindung …"))
        self.start(lambda task: netz.diagnose(), done)

    def showEvent(self, event):
        super().showEvent(event)
        self.h4_pruefen()
        self.fv2_pruefen()
        if not self.task and not self.app.connected and getattr(self.app, "seen", False):
            QtCore.QTimer.singleShot(0, lambda: self.app.connect_device(quiet=True))

    def search(self):
        if not self.release_device():
            return

        def done(info, error):
            if not info:
                self.status.setText(_t("Kein Gerät gefunden. Per USB anschließen (Datenkabel) und einschalten."))
                return
            if info.get("v2"):
                self.status.setText(_t('Gerät an {0}: {1}').format(info['port'], flasher.V2_TEXT))
                return
            if info["mode"] == "bootloader":
                self.status.setText(_t('Gerät an {0} im Bootloader, bereit zum Aufspielen.').format(info['port']))
                return
            self.set_device(info["text"])
            self.status.setText(_t('Gerät an {0} gefunden.').format(info['port']))

        self.start(lambda task: flasher.find(), done, device=True)

    def set_device(self, text):
        """Versionstext vom Geraet uebernehmen; fremde Firmware zaehlt als sehr alt."""
        number = flasher.firmware_number(text)
        self.device_text = text or ""
        self.device_fw = number or _t("andere (nicht SimpleVNA)")
        if "Bootloader" in self.status.text():   # alte Meldung, das Gerät ist ja wieder da
            self.status.setText("")
        self.refresh()

    # --- Programm -------------------------------------------------------
    def update_program(self, asked=False):
        release = self.release
        name = release["setup"][1]
        self.told.add(("programm", release["setup"][0]))
        if not SELBST:  # macOS und Linux ausserhalb des Pakets: Paket von Hand laden
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(f"https://github.com/{meta.REPO}/releases/latest"))
            return
        if not asked and QtWidgets.QMessageBox.question(
                self, _t("SimpleVNA"), _t('{0} laden und installieren?\nDas Programm wird dafür beendet.').format(name)
        ) != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        def done(path, error):
            if error is not None:
                self.status.setText(str(error))
                return
            # Pruefsumme wurde verglichen. Ohne Rueckfragen drueberinstallieren, das Setup startet neu.
            if sys.platform == "darwin":  # Mac: Paket austauschen, neu starten
                try:
                    update.install_mac(path)
                except (IOError, OSError) as exc:
                    self.status.setText(str(exc))
                    return
                self.app.geraet_schliessen()
                QtWidgets.QApplication.instance().quit()
                return
            if not WINDOWS:  # Linux: Paket austauschen und neu starten
                try:
                    exe = update.install_deb(path) if update.from_deb() else update.install_linux(path)
                except (IOError, OSError) as exc:
                    self.status.setText(str(exc))
                    return
                self.app.geraet_schliessen()
                os.execv(str(exe), [str(exe)])
            os.startfile(path, arguments=_t("/SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /NEUSTART=1"))
            QtWidgets.QApplication.instance().quit()

        self.start(lambda task: update.download(release, name, task.step.emit), done)

    # --- Firmware -------------------------------------------------------
    def flash(self, eintrag=None, fragen=True, auswahl=None):
        online_name = None
        fremd = None
        if auswahl is not None and auswahl.get("fremd_online"):   # DipStick von GitHub
            version, fremd = "", auswahl["fremd_online"]
            titel = _t('DipStick {0}').format(fremd['version'])
            path = None
        elif auswahl is not None:   # Fassung von GitHub oder aus dem Programm gewählt
            version = auswahl["version"]
            titel = _t('SimpleVNA {0}').format(version)
            if auswahl.get("online"):
                path, online_name = None, auswahl["online"][1]
            else:
                path = Path(auswahl["bundled"])
        elif eintrag is not None:
            version = eintrag.get("version") if eintrag.get("herkunft") == "SimpleVNA" else ""
            path = firmwarearchiv.pfad(eintrag)
            titel = firmwarearchiv.titel(eintrag)
        else:
            fw = self.firmware_choice()
            if fw is None:
                return
            version, path = fw
            titel = _t('Firmware {0}').format(version)
        if fragen and QtWidgets.QMessageBox.question(
                self, _t("Firmware aufspielen"), _t('{0} jetzt auf das Gerät schreiben?').format(titel)
        ) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.vor_dem_flashen(lambda: self._flash_los(fremd, online_name, path, version, titel, eintrag))

    def firmware_sichern(self):
        """Firmware aus dem Gerät in die Bibliothek sichern (nur SimpleVNA ab V2.0 mit SD-Karte)."""
        dev = self.app.device if self.app.connected else None
        try:
            nummer = (flasher.firmware_number(dev.firmware_text()) or "0") if dev is not None else "0"
            kann = dev is not None and sdkarte.kann(dev) and \
                tuple(int(x) for x in re.findall(r"\d+", nummer)[:2]) >= (2, 0)
        except Exception:
            kann = False
        if not kann:
            QtWidgets.QMessageBox.information(
                self, _t("Firmware sichern"),
                _t("Das geht nur mit verbundenem LiteVNA 64, der SimpleVNA-Firmware ab V2.0 und einer eingelegten SD-Karte. "
                "Die Original-Firmware lässt sich nicht aus dem Gerät lesen. Ihre Dateien (1.2, 1.3.07, 1.4.10) liegen "
                "schon in der Bibliothek."))
            return

        def tun(task):
            return firmwarearchiv.sicherung_vom_geraet(dev, task.step.emit, task.say.emit)

        def fertig(eintrag, fehler):
            if fehler is not None:
                QtWidgets.QMessageBox.warning(self, _t("Firmware sichern"), _t('Das hat nicht geklappt:\n{0}').format(fehler))
                return
            self.status.setText(_t('Gesichert: {0} (in der Bibliothek).').format(firmwarearchiv.titel(eintrag)))
            self.bib_fuellen()
        self.start(tun, fertig)

    def vor_dem_flashen(self, weiter):
        """Immer erst die Firmware sichern, die gerade im Gerät läuft (geht, wenn es SimpleVNA ab V2.0 ist)."""
        dev = self.app.device if self.app.connected else None
        fw = self.device_fw
        kann = False
        try:
            nummer = (flasher.firmware_number(dev.firmware_text()) or "0") if dev is not None else "0"
            kann = dev is not None and sdkarte.kann(dev) and \
                tuple(int(x) for x in re.findall(r"\d+", nummer)[:2]) >= (2, 0)
        except Exception:
            kann = False
        if not kann:
            if dev is None or not self.app.connected:
                weiter()   # Gerät nur im Bootloader: nichts zu sichern, Hinweis steht im Aufspiel-Text
                return
            a = QtWidgets.QMessageBox.warning(
                self, _t("Keine Sicherung möglich"),
                _t("Die Firmware, die gerade im Gerät läuft, lässt sich vom Programm nicht sichern (das kann nur die "
                "SimpleVNA-Firmware ab V2.0).\n\nHast du die Original-Firmware als Datei in der Bibliothek oder von "
                "Zeenko, kommst du über sie wieder zurück.\n\nTrotzdem fortfahren?"),
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No)
            if a == QtWidgets.QMessageBox.StandardButton.Yes:
                weiter()
            return

        def tun(task):
            return firmwarearchiv.sicherung_vom_geraet(dev, task.step.emit, task.say.emit)

        def fertig(eintrag, fehler):
            if fehler is not None:
                a = QtWidgets.QMessageBox.warning(
                    self, _t("Sicherung fehlgeschlagen"),
                    _t('Die Sicherung der Firmware im Gerät hat nicht geklappt:\n{0}\n\nOhne Sicherung fortfahren?').format(fehler),
                    QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                    QtWidgets.QMessageBox.StandardButton.No)
                if a == QtWidgets.QMessageBox.StandardButton.Yes:
                    weiter()
                return
            self.status.setText(_t('Gesichert: {0} (in der Bibliothek).').format(firmwarearchiv.titel(eintrag)))
            self.bib_fuellen()
            QtCore.QTimer.singleShot(200, weiter)
        self.start(tun, fertig)

    def _flash_los(self, fremd, online_name, path, version, titel, eintrag):
        # erst NACH der Frage freigeben: waehrend sie offen ist, verbindet sich das Programm sonst
        # wieder, belegt den Anschluss und der Schaltbefehl kommt nie beim Geraet an
        if not self.release_device():
            return
        release = self.release

        def work(task):
            file = path
            if fremd is not None:
                task.say.emit(_t("DipStick wird von GitHub geladen …"))
                geladen = firmwarearchiv.herunterladen_dipstick(fremd, task.step.emit)
                abgelegt = firmwarearchiv.hinzufuegen(geladen, "DipStick", fremd["version"],
                                                      _t('Quelle: {0} (ohne Prüfsumme des Herstellers)').format(fremd['url']))
                file = firmwarearchiv.pfad(abgelegt)
            elif file is None:
                task.say.emit(_t("Firmware wird geladen …"))
                file = update.download(release, online_name or release["firmware"][1], task.step.emit)
            if fremd is not None:
                image = firmwarearchiv.lesen(abgelegt)
            elif eintrag is not None:
                image = firmwarearchiv.lesen(eintrag)
            else:
                image = flasher.load_image(file)
                try:  # jede aufgespielte SimpleVNA-Fassung bleibt in der Bibliothek
                    firmwarearchiv.hinzufuegen(file, "SimpleVNA", version)
                except OSError:
                    pass
            task.say.emit(_t("Gerät wird gesucht …"))
            info, end = flasher.find(), time.monotonic() + 8
            while not info and flasher.ports() and time.monotonic() < end and not task.stop:
                time.sleep(0.5)  # Anschluss da, aber noch belegt
                info = flasher.find()
            if info and info.get("v2"):
                raise flasher.FlashError(flasher.V2_TEXT)
            for _versuch in range(2):
                if task.stop or not info or info["mode"] != "firmware":
                    break
                task.say.emit(_t("Gerät wird in den Bootloader geschaltet …"))
                flasher.enter_bootloader(info["port"])
                info = flasher.wait("bootloader", 15, lambda: task.stop) or flasher.find()
            if not task.stop and (not info or info["mode"] != "bootloader"):
                # Windows: fehlender Treiber (Update-Modus) oder abgeschalteter Anschluss selbst beheben, ohne den Nutzer zu bemuehen
                if usbtreiber.lite_reparieren(task.say.emit):
                    info = flasher.wait("bootloader", 20, lambda: task.stop) or flasher.find()
            if not task.stop and (not info or info["mode"] != "bootloader"):
                # nur wenn es vom PC aus nicht geklappt hat: Anleitung fuer den Handgriff
                task.manual.emit(True)
                task.say.emit(_t("Jetzt brauche ich deine Hilfe."))
                info = flasher.wait("bootloader", 120, lambda: task.stop)
                task.manual.emit(False)
            if task.stop:
                return _t("Abgebrochen. Es wurde nichts geschrieben.")
            if not info:
                raise flasher.FlashError(_t("Kein Gerät im Bootloader gefunden. Es wurde nichts geschrieben."))
            self.app.flashing = True  # ab hier nicht mehr abbrechen
            task.say.emit(_t("Firmware wird geschrieben. Kabel nicht ziehen, Gerät nicht ausschalten."))
            flasher.flash(info["port"], image, task.step.emit)
            task.say.emit(_t("Gerät startet neu …"))
            after, end = None, time.monotonic() + 60
            while time.monotonic() < end:  # direkt nach dem Start antwortet das Geraet noch nicht
                after = flasher.find("firmware")
                if after and (not version or flasher.firmware_number(after["text"]) == version):
                    break
                time.sleep(1)
            if not version:  # fremde Firmware: Version unbekannt, es genügt, dass sich das Gerät meldet
                return (after or {}).get("text", "") or _t("Geschrieben.")
            if not after or flasher.firmware_number(after["text"]) != version:
                raise flasher.FlashError(_t("Geschrieben, aber das Gerät meldet die neue Version noch nicht. Bitte "
                                         "aus- und einschalten, dann „Gerät suchen“."))
            return after["text"]

        def done(result, error):
            if error is not None:
                self.status.setText(f"⚠ {error}")
                telemetrie.ereignis(self.app, "aufspielen", ok=False, fehler=type(error).__name__,
                                    quelle="fremd" if fremd is not None or not version else "SimpleVNA", nach=str(version or ""))
                return
            if result.startswith("Abgebrochen"):
                self.status.setText(result)
                return
            telemetrie.ereignis(self.app, "aufspielen", ok=True,
                                quelle="fremd" if fremd is not None or not version else "SimpleVNA", nach=str(version or ""))
            self.set_device(result)
            self.bib_fuellen()
            self.status.setText(_t("✔ Fertig. Die neue Firmware läuft.") if result and result != _t("Geschrieben.") else
                                _t("✔ Geschrieben. Bitte aus- und wieder einschalten, dann „Gerät suchen“."))

        self.start(work, done, device=True)
