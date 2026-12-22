"""Seite "Bauteile": Aufdruck und Farbringe lesen (ohne Messgeraet) und Kondensator, Spule, Widerstand pruefen.
Gleich auf Windows, Linux, Raspberry Pi und Mac."""
from .i18n import _t

from PySide6 import QtWidgets
from PySide6.QtCore import Qt

from . import bauteile as B
from . import core
from .pages import _scroll
from .theme import T
from .widgets import Para, button, card, label, spin

GRENZEN = (
    _t("<b>Was dieses Messgerät kann und was nicht:</b><br>"
    "• <b>Kondensator:</b> gut von etwa 5 pF bis 10 nF. Kleiner als 2 pF verfälscht schon die Zuleitung. "
    "Große Elkos (µF) und ihren Verlustwiderstand (ESR) misst du besser mit einem LCR-Messgerät.<br>"
    "• <b>Spule:</b> gut von etwa 50 nH bis 100 µH. Sehr große Spulen (mH) liegen schon unterhalb des Messbereichs.<br>"
    "• <b>Widerstand:</b> genau zwischen etwa 5 Ω und 500 Ω. Darüber misst das Gerät bis zu einigen tausend Ω noch (wie am Fußpunkt eines Dipols), aber nur als Richtwert, umso ungenauer je höher. Für einen genauen Wert lieber ein Multimeter nehmen.<br>"
    "• Das Teil muss <b>direkt am Messanschluss (PORT 1)</b> sitzen, mit möglichst kurzen Anschlüssen, "
    "und das Gerät muss mit diesem Aufbau kalibriert sein. Jeder Zentimeter Draht zählt.<br>"
    "• <b>Wert und Eigenresonanz sind unterschiedlich genau:</b> Kapazität, Induktivität und Widerstand stimmen mit "
    "Messplatz auf ein bis wenige Prozent. Die <b>Eigenresonanz</b> hängt dagegen stark von der Länge der Anschlüsse "
    "und der Lage der Klemmen ab (im Test sprang sie bei demselben Kondensator von 160 auf 61 MHz, nur weil die Klemme "
    "etwas anders saß). Mit Kabel und Klemmen ist sie deshalb nur ein grober Hinweis. Genauer wird sie, wenn das "
    "Teil direkt an PORT 1 sitzt.<br>"
    "• Das Ergebnis ist eine <b>Einschätzung</b>, kein Prüfprotokoll. Bei Zweifeln mit einem zweiten Gerät gegenprüfen."))

TYPEN = ((_t("Kondensator"), "c"), (_t("Spule"), "l"), (_t("Widerstand"), "r"))


class BauteilPage(QtWidgets.QScrollArea):
    def __init__(self, app=None):
        super().__init__()
        self.app = app
        box = _scroll(self)
        box.addWidget(label(_t("Bauteile"), "title"))
        box.addWidget(label(_t("Erst lesen, was draufsteht, dann messen, ob es stimmt und wofür das Teil taugt."),
                            "dim", wrap=True))

        # ---- Rechner ohne Messgeraet
        frame, cl = card(_t("Was steht da drauf? (ohne Messgerät)"))
        cl.addWidget(Para(_t("<b>Farbringe beim Widerstand</b>: Wähle, wie viele Ringe dein Widerstand hat, und die "
                          "Farben von links nach rechts. Links ist der Ring, der näher an einem Ende sitzt. Der "
                          "Toleranzring (meist Gold oder Silber) ist der letzte und steht etwas abgesetzt am rechten Ende.")))
        row = QtWidgets.QHBoxLayout()
        self.anzahl = QtWidgets.QComboBox()
        self.anzahl.addItems([_t("4 Ringe"), _t("5 Ringe"), _t("6 Ringe")])
        self.anzahl.currentIndexChanged.connect(self.ringe_anzahl)
        row.addWidget(label(_t("Ringe")))
        row.addWidget(self.anzahl)
        row.addStretch()
        cl.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.ring = []
        for i in range(6):
            cb = QtWidgets.QComboBox()
            cb.addItems(B.FARBEN)
            cb.currentIndexChanged.connect(self.ringe_lesen)
            self.ring.append(cb)
            row.addWidget(cb)
        row.addStretch()
        cl.addLayout(row)
        self.ring_antwort = label("", "section", wrap=True)
        cl.addWidget(self.ring_antwort)
        cl.addWidget(Para(_t("<i>Warum so?</i> Die ersten Ringe sind die Ziffern, danach kommt der Faktor (wie viele "
                          "Nullen), dann die Toleranz, also wie weit der Wert danebenliegen darf.")))
        box.addWidget(frame)
        self.ringe_anzahl()

        frame, cl = card(_t("Zahlencode lesen (Kondensator, SMD-Widerstand, Spule)"))
        row = QtWidgets.QHBoxLayout()
        self.code_typ = QtWidgets.QComboBox()
        self.code_typ.addItems([_t("Kondensator (104, 4n7, 47p ...)"), _t("SMD-Widerstand (103, 4R7, 01C ...)"),
                                _t("Spule (101, 4R7 ...)")])
        self.code = QtWidgets.QLineEdit()
        self.code.setPlaceholderText(_t("Aufdruck eintippen"))
        self.code.textChanged.connect(self.code_lesen)
        self.code_typ.currentIndexChanged.connect(self.code_lesen)
        row.addWidget(self.code_typ)
        row.addStretch()
        cl.addLayout(row)
        cl.addWidget(self.code)
        self.code_antwort = label("", "section", wrap=True)
        cl.addWidget(self.code_antwort)
        self.code_hinweis = Para("")
        cl.addWidget(self.code_hinweis)
        box.addWidget(frame)

        # ---- Messung
        frame, cl = card(_t("Bauteil messen und prüfen"))
        cl.addWidget(Para(_t("1. Gerät mit diesem Aufbau kalibrieren (Seite Kalibrieren; bei Messkabel mit Klemmen den Block „Messplatz“ nehmen, SimpleVNA schaltet hier dann selbst darauf um).<br>"
                          "2. Das Bauteil mit möglichst kurzen Anschlüssen direkt an PORT 1 stecken oder einlöten.<br>"
                          "3. Art wählen, wenn du den Aufdruck kennst, ihn eintippen, und auf Messen drücken.")))
        row = QtWidgets.QHBoxLayout()
        self.typ = QtWidgets.QComboBox()
        for name, key in TYPEN:
            self.typ.addItem(name, key)
        self.soll = QtWidgets.QLineEdit()
        self.soll.setPlaceholderText(_t("Aufdruck (freiwillig), z. B. 104, 4n7, 101, 220"))
        self.tol = spin(0.5, 50, 20, _t(" % Toleranz"), 1, _t("Wie weit der Wert danebenliegen darf"))
        row.addWidget(label(_t("Art")))
        row.addWidget(self.typ)
        row.addWidget(self.tol)
        row.addStretch()
        cl.addLayout(row)
        cl.addWidget(self.soll)
        row = QtWidgets.QHBoxLayout()
        row = QtWidgets.QHBoxLayout()
        self.go = button(_t("Messen"), self.messen, "go")
        row.addWidget(self.go)
        row.addStretch()
        cl.addLayout(row)
        self.bar = QtWidgets.QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        cl.addWidget(self.bar)
        self.urteil = label("", "title", wrap=True)
        cl.addWidget(self.urteil)
        self.zeilen = Para("")
        cl.addWidget(self.zeilen)
        self.hinweise = Para("")
        cl.addWidget(self.hinweise)
        row = QtWidgets.QHBoxLayout()
        self.name = QtWidgets.QLineEdit()
        self.name.setPlaceholderText(_t("Name zum Merken, z. B. Kondensator rot 104"))
        self.merk = button(_t("In meine Bauteile speichern"), self.speichern)
        self.merk.setEnabled(False)
        row.addWidget(self.name, 1)
        row.addWidget(self.merk)
        cl.addLayout(row)
        self.letzte = None
        box.addWidget(frame)

        frame, cl = card(_t("Meine Bauteile"))
        self.liste = QtWidgets.QListWidget()
        self.liste.setMinimumHeight(120)
        cl.addWidget(self.liste)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Ausgewähltes löschen"), self.loeschen))
        row.addStretch()
        cl.addLayout(row)
        box.addWidget(frame)
        self.liste_fuellen()

        grenzen = Para(GRENZEN)
        grenzen.setObjectName("hilfe")
        box.addWidget(grenzen)
        box.addStretch()

    # ---- Farbringe
    def ringe_anzahl(self):
        n = 4 + self.anzahl.currentIndex()
        for i, cb in enumerate(self.ring):
            cb.setVisible(i < n)
        vorgabe = {4: (_t("gelb"), _t("violett"), _t("rot"), _t("gold")), 5: (_t("braun"), _t("schwarz"), _t("schwarz"), _t("rot"), _t("braun")),
                   6: (_t("braun"), _t("schwarz"), _t("schwarz"), _t("rot"), _t("braun"), _t("rot"))}[n]
        for cb, farbe in zip(self.ring, vorgabe):
            cb.blockSignals(True)
            cb.setCurrentText(farbe)
            cb.blockSignals(False)
        self.ringe_lesen()

    def ringe_lesen(self):
        n = 4 + self.anzahl.currentIndex()
        try:
            self.ring_antwort.setText(B.farbringe_text([cb.currentText() for cb in self.ring[:n]]))
        except ValueError as exc:
            self.ring_antwort.setText(str(exc))

    # ---- Zahlencode
    def code_lesen(self):
        text = self.code.text()
        self.code_hinweis.setText("")
        if not text.strip():
            self.code_antwort.setText("")
            return
        try:
            k = self.code_typ.currentIndex()
            if k == 0:
                farad, tol, hinweis, _ = B.kondensatorcode(text)
                self.code_antwort.setText(B.fmt_c(farad) + (_t(', Toleranz {0}').format(tol) if tol else ""))
            elif k == 1:
                ohm, hinweis = B.smd_widerstand(text)
                self.code_antwort.setText(B.fmt_r(ohm))
            else:
                henry, hinweis = B.spulencode(text)
                self.code_antwort.setText(B.fmt_l(henry))
            self.code_hinweis.setText(hinweis)
        except ValueError as exc:
            self.code_antwort.setText(str(exc))

    # ---- Bibliothek
    def liste_fuellen(self):
        self.liste.clear()
        for e in B.bibliothek():
            item = QtWidgets.QListWidgetItem(B.eintrag_text(e))
            item.setData(0x0100, e["name"])
            self.liste.addItem(item)
        if not self.liste.count():
            self.liste.addItem(_t("Noch nichts gespeichert. Miss ein Bauteil und gib ihm einen Namen."))
            self.liste.item(0).setFlags(self.liste.item(0).flags() & ~Qt.ItemFlag.ItemIsSelectable)

    def speichern(self):
        if not self.letzte:
            return
        key, erg, soll = self.letzte
        try:
            B.merken(self.name.text(), key, erg, soll)
        except ValueError as exc:
            self.hinweise.setText(str(exc))
            return
        self.name.clear()
        self.liste_fuellen()

    def loeschen(self):
        item = self.liste.currentItem()
        name = item.data(0x0100) if item else None
        if name:
            B.vergessen(name)
            self.liste_fuellen()

    # ---- Messung
    def sollwert(self, key):
        text = self.soll.text().strip()
        if not text:
            return None
        if key == "c":
            return B.kondensatorcode(text)[0]
        if key == "l":
            return B.spulencode(text)[0]
        try:
            return B.smd_widerstand(text)[0]
        except ValueError:
            return float(text.replace(",", "."))

    def messen(self):
        if self.app is None or self.app.busy():
            return
        key = self.typ.currentData()
        try:
            soll = self.sollwert(key)
        except ValueError as exc:
            self.urteil.setText(_t("Aufdruck nicht lesbar"))
            self.zeilen.setText(str(exc))
            self.hinweise.setText("")
            return
        tol = self.tol.value()
        cal = self.app.cal
        self.go.setEnabled(False)

        def work(job):
            got = core.sweep(self.app.device, 1e6, 300e6, 300, None, job.cancelled)
            if got is None:
                return None
            f, a, b = got
            if getattr(self.app.device, "kal_im_geraet", getattr(self.app.device, "text_family", False)):
                # Geraete mit eigener Kalibrierung (NanoVNA-Familie) liefern die Werte schon kalibriert und
                # kuerzen den Bereich selbst auf den kalibrierten Platz (z. B. Messplatz 1 bis 30 MHz).
                # Ist gar nichts kalibriert, meldet core.sweep das mit einem Fehler.
                hinweis = getattr(self.app.device, "bereich_hinweis", "") or ""
            else:
                hinweis = ""
                if not cal.covers(f[0], f[-1]):
                    return ("kalibrieren", None)
                f, a, b = f, *cal.apply(f, a, b)
            pruef = {"c": B.pruefe_kondensator, "l": B.pruefe_spule, "r": B.pruefe_widerstand}[key]
            erg = pruef(f, a, soll, tol)
            if hinweis:
                erg["hinweise"] = [hinweis] + list(erg.get("hinweise", []))
            return ("ok", erg)

        def done(res):
            self.go.setEnabled(True)
            if not res:
                return
            art, erg = res
            if art == "kalibrieren":
                self.urteil.setText(_t("Bitte zuerst kalibrieren"))
                self.zeilen.setText(_t("Für dieses Bauteil braucht das Gerät eine Kalibrierung von 1 bis 300 MHz "
                                    "mit dem Aufbau, an dem du misst."))
                self.hinweise.setText("")
                return
            self.letzte = (key, erg, self.soll.text())
            self.merk.setEnabled(erg.get("wert") is not None)
            self.urteil.setText(erg["urteil"])
            self.urteil.setStyleSheet(f"color:{T.level(erg['stufe'])};")
            self.zeilen.setText("<br>".join(f"<b>{a}:</b> {b}" for a, b in erg["zeilen"]))
            self.hinweise.setText("<br><br>".join(erg["hinweise"]))

        self.app.run(work, done, self.bar, lambda: self.go.setEnabled(True))
