"""Abschnitt „NanoVNA-H4“ auf der Seite Firmware & Updates: Sichern, Zurückspielen, SimpleVNA-Firmware. GPL v3 oder neuer."""
from .i18n import _t
import os
import subprocess
import sys

from PySide6 import QtCore, QtGui, QtWidgets

from . import h4quellen, h4sicherung as h4, haftung
from .widgets import button, label

HANDGRIFF = (_t("Das Gerät hat sich nicht von selbst umgeschaltet. So geht es von Hand: Gerät ausschalten, den "
             "Mittelknopf (Jog-Schalter) gedrückt halten und dabei einschalten. Der Bildschirm bleibt dunkel, "
             "das ist richtig so. Ich warte bis zu 2 Minuten."))


def _name(p, info):
    return _t('{0}  ·  {1}  ·  Gerät {2}').format(info.get('datum', '?'), info.get('firmware') or _t('Firmware unbekannt'), h4.kennung_hash(info.get('chip_kennung', '')))


class H4Box(QtWidgets.QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(label(_t("NanoVNA-H4: Sichern und Firmware"), "brand"))
        box.addWidget(label(
            _t("Der H4 hat einen Update-Modus (DFU). Darüber liest SimpleVNA den ganzen Speicher des Geräts, "
            "also deine Original-Firmware samt Werkskalibrierung, und legt ihn als Sicherung auf deinem Rechner ab. "
            "Mit der Sicherung kommst du jederzeit zurück, auch von der SimpleVNA-Firmware. "
            "Die Sicherung gehört zu genau diesem Gerät und lässt sich nur auf ihm zurückspielen. "
            "Sie verlässt deinen Rechner nie. Bewahre sie gut auf, am besten auch auf einem Stick."), wrap=True))
        self.stand = label(wrap=True)   # Firmware im Gerät gegen die mitgelieferte
        box.addWidget(self.stand)
        self.sure = QtWidgets.QCheckBox(_t("Mein Gerät ist ein NanoVNA-H4 (nicht ein anderes Gerät)"))
        self.sure.toggled.connect(self.refresh)
        box.addWidget(self.sure)
        row = QtWidgets.QHBoxLayout()
        self.btn_backup = button(_t("Sicherung anlegen"), self.backup)
        self.btn_flash = button(_t("SimpleVNA-Firmware aufspielen"), self.flash)
        row.addWidget(self.btn_backup)
        row.addWidget(self.btn_flash)
        row.addStretch()
        box.addLayout(row)
        box.addWidget(label(_t("Vorhandene Sicherungen"), "brand"))
        self.liste = QtWidgets.QListWidget()
        self.liste.setMaximumHeight(120)
        self.liste.itemSelectionChanged.connect(self.refresh)
        box.addWidget(self.liste)
        row = QtWidgets.QHBoxLayout()
        self.btn_restore = button(_t("Ausgewählte zurückspielen"), self.restore)
        self.btn_folder = button(_t("Ordner öffnen"), self.open_folder)
        row.addWidget(self.btn_restore)
        row.addWidget(self.btn_folder)
        row.addStretch()
        box.addLayout(row)
        box.addWidget(label(_t("Firmware anderer Entwickler"), "brand"))
        box.addWidget(label(_t("Neben SimpleVNA gibt es für den H4 die Firmware von DiSlord (NanoVNA-D) und von hugen79 (NanoVNA-H, "
                               "in den Ausführungen MS, SI und ZK; welche zu deinem Gerät passt, hängt von dessen Bauteilen ab). "
                               "Sie ist nicht von SimpleVNA geprüft: SimpleVNA kontrolliert nur, ob die Datei wie eine H4-Firmware aussieht. "
                               "Vor dem Aufspielen sichert SimpleVNA immer den ganzen Speicher des Geräts; mit dieser Sicherung kommst du zurück.")
                               + " " + haftung.FREMDE_FIRMWARE, wrap=True))
        self.fw = QtWidgets.QListWidget()
        self.fw.setMaximumHeight(110)
        self.fw.itemSelectionChanged.connect(self.refresh)
        box.addWidget(self.fw)
        row = QtWidgets.QHBoxLayout()
        self.btn_fw_flash = button(_t("Ausgewählte aufspielen"), self.flash_fremd)
        self.btn_fw_add = button(_t("Datei hinzufügen …"), self.fw_hinzufuegen)
        self.btn_fw_suche = button(_t("Fassungen bei GitHub suchen"), self.fw_suchen)
        for w in (self.btn_fw_flash, self.btn_fw_add, self.btn_fw_suche):
            row.addWidget(w)
        row.addStretch()
        box.addLayout(row)
        self.treffer = []
        self.treffer_liste = QtWidgets.QListWidget()
        self.treffer_liste.setMaximumHeight(100)
        self.treffer_liste.setVisible(False)
        self.treffer_liste.itemSelectionChanged.connect(self.refresh)
        box.addWidget(self.treffer_liste)
        self.btn_fw_laden = button(_t("Ausgewählte laden und in die Liste legen"), self.fw_laden)
        self.btn_fw_laden.setVisible(False)
        box.addWidget(self.btn_fw_laden)
        self.fw_eintraege = []
        self.meldung = label(wrap=True)   # spiegelt die Statuszeile der Seite, damit sie hier sichtbar ist
        box.addWidget(self.meldung)
        self.hilfe = label("", "hilfe", wrap=True)
        self.hilfe.hide()
        box.addWidget(self.hilfe)
        self.reload()

    # ------------------------------------------------------------------
    def reload(self):
        try:
            self.fw_eintraege = h4quellen.bibliothek()
        except OSError:
            self.fw_eintraege = []
        self.fw.blockSignals(True)
        self.fw.clear()
        for e in self.fw_eintraege:
            art = {"SimpleVNA": "SimpleVNA", "DiSlord": "DiSlord", "unbekannt": _t("Unbekannte Firmware")}[e["art"]]
            self.fw.addItem(_t('{0} · {1} · {2:.0f} KB · {3} · Prüfsumme {4}').format(art, e["name"], e["groesse"] / 1024, e["datum"], e["sha8"]))
        self.fw.blockSignals(False)
        self.liste.clear()
        try:
            for p, info in h4.liste():
                item = QtWidgets.QListWidgetItem(_name(p, info))
                item.setData(QtCore.Qt.ItemDataRole.UserRole, str(p))
                self.liste.addItem(item)
        except OSError:
            pass
        self.refresh()

    def stand_text(self):
        """Satz zum Stand der SimpleVNA-Firmware im angeschlossenen H4 gegen die mitgelieferte (leer, wenn nichts zu sagen ist)."""
        app = self.page.app
        if not getattr(app, "connected", False):
            return ""
        try:
            dev = app.device
            if not dev._ist_h4():
                return ""
            art, im_geraet = dev.firmware_art(), dev.h4_firmware_version()
        except Exception:
            return ""
        mit = h4.bild_version(h4.h4_firmware()) if h4.h4_firmware() else ""
        if art != "simplevna" or not mit:
            return ""
        if not im_geraet:
            return _t('Im Gerät läuft SimpleVNA-Firmware, ihre Version ließ sich nicht lesen. Mitgeliefert ist V{0}.').format(mit)
        if h4.neuer(mit, im_geraet):
            return _t('<b>Neue H4-Firmware:</b> im Gerät läuft V{0}, mitgeliefert ist V{1}. Zum Aufspielen unten Haken setzen und '
                      '„SimpleVNA-Firmware aufspielen“ klicken (vorher wird alles gesichert).').format(im_geraet, mit)
        return _t('Die Firmware im Gerät (V{0}) ist aktuell.').format(im_geraet)

    def refresh(self):
        self.stand.setText(self.stand_text())
        self.stand.setVisible(bool(self.stand.text()))
        busy = self.page.task is not None
        ok = self.sure.isChecked() and not busy
        self.btn_backup.setEnabled(ok)
        self.btn_flash.setEnabled(ok and h4.h4_firmware() is not None)
        self.btn_restore.setEnabled(ok and bool(self.liste.selectedItems()))
        self.btn_fw_flash.setEnabled(ok and self.fw.currentRow() >= 0)
        self.btn_fw_add.setEnabled(not busy)
        self.btn_fw_suche.setEnabled(not busy)
        self.btn_fw_laden.setEnabled(not busy and self.treffer_liste.currentRow() >= 0)

    def open_folder(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(h4.ordner())))

    def _say(self, text):
        self.page.status.setText(text)
        self.meldung.setText(text)

    # --- gemeinsame Vorarbeit (laeuft im Hintergrund) -------------------
    @staticmethod
    def _in_dfu(task, erwarte_h4=True):
        """Gibt nach Erfolg zurueck: (Firmware-Art vorher, Versionstext). Wirft SicherungsFehler."""
        art, text = "", ""
        if not h4.dfu_geraete():
            ports = h4.h4_ports()
            if ports:
                text = h4.h4_info(ports[0])
                if not (h4.ist_h4(text) or "SimpleVNA H4" in text):
                    raise h4.SicherungsFehler(_t("Das angeschlossene Gerät meldet sich nicht als NanoVNA-H4. "
                                              "Es wurde nichts geändert."))
                art = h4.firmware_art(text)
                task.say.emit(_t("Gerät wird in den Update-Modus geschaltet …"))
                h4.in_dfu_schalten(ports[0])
                h4.warte_dfu(20, lambda: task.stop)
            if not h4.dfu_geraete() and not task.stop:
                task.say.emit(HANDGRIFF)
                h4.warte_dfu(120, lambda: task.stop)
        if task.stop:
            raise h4.SicherungsFehler(_t("Abgebrochen. Es wurde nichts geschrieben."))
        if not h4.dfu_geraete():
            raise h4.SicherungsFehler(_t("Kein Gerät im Update-Modus gefunden.\n") + h4.TREIBER_HILFE)
        return art, text

    def _fertig_fehler(self, error):
        self._say(f"⚠ {error}")
        if isinstance(error, h4.SicherungsFehler) and "dfu-util" in str(error):
            self.hilfe.setText(_t("dfu-util fehlt. Es gehört zum Paket. Wenn du von Hand installierst: dfu-util "
                               "(dfu-util.sourceforge.net) installieren oder den Pfad in SIMPLEVNA_DFU_UTIL setzen."))
            self.hilfe.show()

    # --- Aktionen ---------------------------------------------------------
    def backup(self):
        if not self.page.release_device():
            return

        def work(task):
            art, text = self._in_dfu(task)
            ziel = h4.sichern(firmware=art or "H4", fortschritt=task.say.emit)
            task.say.emit(_t("Sicherung fertig. Das Gerät startet wieder ..."))
            h4.verlassen()
            return ziel

        def done(ziel, error):
            self.hilfe.hide()
            if error is not None:
                self._fertig_fehler(error)
                return
            self.reload()
            self._say(_t('✔ Sicherung gespeichert: {0}\nDas Gerät startet wieder normal.').format(ziel))

        self.page.start(work, done, device=True)

    def flash(self):
        fw = h4.h4_firmware()
        if fw is None:
            return
        if QtWidgets.QMessageBox.question(
                self, _t("SimpleVNA-Firmware aufspielen"),
                _t("Zuerst legt SimpleVNA eine Sicherung deiner jetzigen Firmware an, dann wird die deutsche "
                "SimpleVNA-Firmware aufgespielt. Die Werkskalibrierung bleibt erhalten. Mit der Sicherung kommst "
                "du jederzeit zurück.\n\nJetzt starten?")) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        if not self.page.release_device():
            return

        def work(task):
            art, text = self._in_dfu(task)
            ziel = h4.sichern(firmware=art or "H4", fortschritt=task.say.emit)   # ohne Sicherung wird nie geschrieben
            task.say.emit(_t("Sicherung ist fertig. Firmware wird geschrieben. Kabel nicht ziehen."))
            self.page.app.flashing = True
            h4.aufspielen(fw, task.say.emit)
            return ziel

        def done(ziel, error):
            self.hilfe.hide()
            try:   # anonyme Rückmeldung (nur wenn der Nutzer zugestimmt hat), darf nie stören
                from . import telemetrie
                nach = h4.bild_version(fw) or ""
                if error is not None:
                    telemetrie.ereignis(self.page.app, "aufspielen", ok=False, fehler=type(error).__name__,
                                        quelle="SimpleVNA", nach=str(nach))
                else:
                    telemetrie.ereignis(self.page.app, "aufspielen", ok=True, quelle="SimpleVNA", nach=str(nach))
            except Exception:
                pass
            if error is not None:
                self._fertig_fehler(error)
                return
            self.reload()
            self._say(_t('✔ Fertig. Die SimpleVNA-Firmware läuft. Deine alte Firmware ist gesichert: {0}').format(ziel))

        self.page.start(work, done, device=True)

    # --- Firmware anderer Entwickler --------------------------------------
    def fw_hinzufuegen(self):
        pfad, _ = QtWidgets.QFileDialog.getOpenFileName(self, _t("Firmware-Datei wählen"), str(h4quellen.ordner()), "Firmware (*.bin);;Alle Dateien (*)")
        if not pfad:
            return
        try:
            h4quellen.ablegen(pfad)
        except (OSError, h4quellen.H4QuellenFehler) as exc:
            self._say(f"⚠ {exc}")
            return
        self.reload()
        self._say(_t("✔ In die Liste gelegt. Aufgespielt wird erst mit „Ausgewählte aufspielen“."))

    def fw_suchen(self):
        def done(result, error):
            if error is not None:
                self._say(_t('Keine Verbindung zu GitHub: {0}').format(error))
                return
            self.treffer = result
            self.treffer_liste.clear()
            for e in result:
                var = f" {e['variante']}" if e["variante"] else ""
                self.treffer_liste.addItem(_t('{0} {1}{2} · {3:.0f} KB · {4}').format(e["quelle"], e["version"], var, e["groesse"] / 1024, e["datum"]))
            self.treffer_liste.setVisible(bool(result))
            self.btn_fw_laden.setVisible(bool(result))
            self._say(_t('{0} Fassungen gefunden.').format(len(result)) if result else _t("Nichts gefunden."))
            self.refresh()

        self._say(_t("Suche bei GitHub (DiSlord/NanoVNA-D und hugen79/NanoVNA-H) …"))
        self.page.start(lambda task: h4quellen.suche(), done)

    def fw_laden(self):
        i = self.treffer_liste.currentRow()
        if not 0 <= i < len(self.treffer):
            return
        e = self.treffer[i]

        def work(task):
            return h4quellen.laden(e, task.step.emit)

        def done(ziel, error):
            if error is not None:
                self._say(f"⚠ {error}")
                return
            self.reload()
            self._say(_t('✔ Geladen und in die Liste gelegt: {0}. Aufgespielt wird erst mit „Ausgewählte aufspielen“.').format(ziel.name))

        self.page.start(work, done)

    def flash_fremd(self):
        i = self.fw.currentRow()
        if not 0 <= i < len(self.fw_eintraege):
            return
        e = self.fw_eintraege[i]
        try:
            h4quellen.pruefen_bild(e["pfad"].read_bytes())
        except (OSError, h4quellen.H4QuellenFehler) as exc:
            self._say(f"⚠ {exc}")
            return
        if QtWidgets.QMessageBox.warning(
                self, _t("Fremde Firmware aufspielen"),
                haftung.FREMDE_FIRMWARE + "\n\n" + _t('{0} auf den NanoVNA-H4 schreiben?\n\nDas ist keine SimpleVNA-Firmware und nicht von uns geprüft. Zuerst legt SimpleVNA eine Sicherung deiner jetzigen Firmware an; ohne Sicherung wird nie geschrieben. '
                   'Danach laufen die SimpleVNA-Menüs am Gerät nicht mehr. Mit der Sicherung kommst du jederzeit zurück. '
                   'Passt eine Ausführung nicht zu deinem Gerät, spielst du die Sicherung zurück.').format(e["name"]),
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        if not self.page.release_device():
            return

        def work(task):
            art, text = self._in_dfu(task)
            ziel = h4.sichern(firmware=art or "H4", fortschritt=task.say.emit)
            task.say.emit(_t("Sicherung ist fertig. Firmware wird geschrieben. Kabel nicht ziehen."))
            self.page.app.flashing = True
            h4.aufspielen(e["pfad"], task.say.emit)
            return ziel

        def done(ziel, error):
            self.hilfe.hide()
            if error is not None:
                self._fertig_fehler(error)
                return
            self.reload()
            self._say(_t('✔ Fertig. Die Firmware läuft. Deine alte Firmware ist gesichert: {0}').format(ziel))

        self.page.start(work, done, device=True)

    def restore(self):
        items = self.liste.selectedItems()
        if not items:
            return
        ordner = items[0].data(QtCore.Qt.ItemDataRole.UserRole)
        try:
            info = h4.pruefen(ordner)
        except h4.SicherungsFehler as exc:
            self._say(f"⚠ {exc}")
            return
        if QtWidgets.QMessageBox.question(
                self, _t("Sicherung zurückspielen"),
                _t('Die Sicherung vom {0} ({1}) wird zurückgespielt. Die jetzige Firmware auf dem Gerät wird dabei ersetzt. Gerät nicht trennen.\n\nJetzt zurückspielen?').format(info.get('datum', '?'), info.get('firmware') or _t('Firmware unbekannt'))) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        if not self.page.release_device():
            return

        def work(task):
            self._in_dfu(task)
            self.page.app.flashing = True
            return h4.wiederherstellen(ordner, fortschritt=task.say.emit)

        def done(result, error):
            self.hilfe.hide()
            if error is not None:
                self._fertig_fehler(error)
                return
            self._say(_t("✔ Fertig. Die gesicherte Firmware läuft wieder auf dem Gerät."))

        self.page.start(work, done, device=True)
