"""Seite "Bauen": Bau-Assistent fuer Mantelwellensperre, Unun, Filter. Reine Rechnung und Grafik, auf allen
Systemen (Windows, Linux, Raspberry Pi, Mac) gleich."""
from .i18n import _t

from pathlib import Path

from PySide6 import QtCore, QtGui, QtSvg, QtWidgets
from . import speichern
from PySide6.QtCore import Qt

from . import baudaten as D
from . import baueinfuehrung as E
from . import baurechner as R
from . import baurezepte as Z
from .cables import CABLES
from .pages import _scroll
from .theme import T
from .widgets import Para, button, card, label, spin, text_window


HINWEISE = {
    "streng": (_t("Normal reicht es, wenn die Sperre den Mantelstrom mit mindestens 1500 Ω bremst. Setze den Haken, wenn "
               "du trotzdem Störungen hast oder mit viel Leistung sendest (über 100 W). Dann wird mit 5000 Ω gerechnet. "
               "Das braucht mehr Windungen oder mehr Ringe.")),
    "last": (_t("Der Widerstand der Antenne am Kabelende, wenn du ihn kennst (zum Beispiel 50 Ω bei einem normalen Dipol). "
             "Die Sperre sollte dann mindestens zehnmal so viel bremsen. Weißt du ihn nicht, lass 0 stehen.")),
    "draht": (_t("Das ist der Draht, mit dem du den Ring bewickelst: ein einzelner Kupferdraht mit Isolierung, zum Beispiel "
              "Lackdraht oder Schaltlitze oder Teflondraht. Gemessen wird die ganze Dicke samt Isolierung. Es ist kein "
              "Koaxkabel und kein Lautsprecherkabel. Typisch: Lackdraht 1,0 mm hat etwa 1,1 mm außen, Schaltlitze mit "
              "1,5 mm² etwa 2,8 mm. Weißt du es nicht, miss mit einem Messschieber.")),
    "ring": _t("Die Nummer steht auf dem Ring oder in der Beschreibung des Händlers (zum Beispiel FT-240 für 61 mm Außendurchmesser)."),
    "mat": _t("Die Sorte des Ferrits. Sie steht auf dem Ring oder im Datenblatt. Material 43 ist ein guter Allrounder für Kurzwelle."),
    "kabel": _t("Das Koaxkabel, das später durch den Ring geführt wird. Wichtig ist, dass es durch das Loch passt."),
    "baender": _t("Hake alle Bänder an, auf denen du später senden willst (80 m, 40 m und so weiter)."),
    "fc": _t("Ab dieser Frequenz wird es leiser: Höhere Töne werden zurückgehalten. Wähle sie knapp über deinem höchsten Band."),
    "stufen": _t("Wie viele Bauteile hintereinander (nur ungerade Zahlen: 3, 5, 7 oder 9). Mehr Stufen sperren steiler, brauchen aber mehr Bauteile. 5 ist ein guter Anfang."),
    "typ": _t("Butterworth ist glatt und einfach. Tschebyscheff trennt steiler, ist aber im Durchlass etwas wellig."),
    "f0": _t("Die Mitte des Bandes, das durchgelassen werden soll (zum Beispiel 7,1 MHz für das 40-m-Band)."),
    "bw": _t("Wie breit das Band ist, das durchgelassen wird. Je schmaler, desto schwerer zu bauen."),
    "stack": _t("Mehrere gleiche Ringe übereinander gelegt wirken fast wie ein größerer Ring und bremsen stärker."),
    "leistung": _t("Die Leistung, mit der du senden willst. Mehr Leistung heißt mehr Wärme im Ring und höhere Spannung."),
}


class SvgBild(QtWidgets.QLabel):
    """Zeigt ein SVG scharf (auch auf hochaufloesenden Bildschirmen)."""

    def __init__(self, svg):
        super().__init__()
        r = QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode("utf-8")))
        size = r.defaultSize()
        ratio = max(1.0, self.devicePixelRatioF())
        pm = QtGui.QPixmap(int(size.width() * ratio), int(size.height() * ratio))
        pm.setDevicePixelRatio(ratio)
        pm.fill(Qt.GlobalColor.transparent)
        p = QtGui.QPainter(pm)
        r.render(p, QtCore.QRectF(0, 0, size.width(), size.height()))
        p.end()
        self.setPixmap(pm)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.setStyleSheet("background:transparent;")


def _leeren(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            _leeren(item.layout())


class BauPage(QtWidgets.QScrollArea):
    def __init__(self, app=None):
        super().__init__()
        self.app = app
        self.plan = None
        box = _scroll(self)
        box.addWidget(label(_t("Bauen"), "title"))
        box.addWidget(label(_t("Sag, was du bauen willst und was du hast. Das Programm rechnet, ob es geht, und gibt "
                            "dir ein Rezept zum Abhaken."), "dim", wrap=True))
        warn = Para(Z.HAFTUNG)
        warn.setObjectName("hilfe")
        box.addWidget(warn)

        self.tabs = QtWidgets.QTabWidget()
        box.addWidget(self.tabs)
        t1 = self._seite(_t("1  Verstehen"))
        t2 = self._seite(_t("2  Planen"))
        t3 = self._seite(_t("3  Geht das?"))
        t4 = self._seite(_t("4  Bauen"))
        t5 = self._seite(_t("5  Nachmessen"))

        frame, cl = card(_t("Erst mal: Was brauche ich eigentlich?"))
        for frage, antwort in E.WELCHES_TEIL:
            cl.addWidget(Para("<b>" + frage + "</b>"))
            cl.addWidget(Para("→  " + antwort))
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Wörter erklärt (Balun, SWR, dB …)"), self.woerter))
        row.addStretch()
        cl.addLayout(row)
        t1.addWidget(frame)
        t1.addLayout(self._weiter(_t("Weiter: Planen"), 1))
        t1.addStretch()

        frame, cl = card(_t("1. Was willst du bauen?"))
        self.ziel = QtWidgets.QComboBox()
        self.ziel.addItems(Z.ZIELE)
        cl.addWidget(self.ziel)
        t1.insertWidget(0, frame)

        self.einf_frame, self.einf = card(_t("Erst mal verstehen"))
        t1.insertWidget(1, self.einf_frame)

        frame, cl = card(_t("2. Was hast du?"))
        self.form = QtWidgets.QGridLayout()
        cl.addLayout(self.form)
        self.rows = {}
        self.ring = QtWidgets.QComboBox()
        self.ring.addItems(R.rings())
        self.ring.setCurrentText("FT-240")
        self.mat = QtWidgets.QComboBox()
        for m in R.materials():
            voll = D.MATERIAL_NAMEN.get(m, m)
            self.mat.addItem(voll.split(" (")[0] + (" (" + voll.split(" (")[1][:28] + "…)" if " (" in voll else ""), m)
            self.mat.setItemData(self.mat.count() - 1, voll, Qt.ItemDataRole.ToolTipRole)
        self.mat.setCurrentIndex(self.mat.findData("43"))
        self.stack = spin(1, 6, 1, _t(" Ring(e)"), 0, _t("Wie viele gleiche Ringe übereinander"))
        self.kabel = QtWidgets.QComboBox()
        self.kabel.addItems(list(CABLES))
        i = next((i for i, n in enumerate(CABLES) if "58" in n), 0)
        self.kabel.setCurrentIndex(i)
        self.streng = QtWidgets.QCheckBox(_t("Extra stark sperren"))
        self.last = spin(0, 5000, 0, " Ω", 0, _t("Widerstand der Last (0 = egal)"))
        self.leistung = spin(1, 2000, 100, " W", 0)
        self.draht = spin(0.3, 4.0, 1.2, " mm", 1, _t("Dicke des Drahts mit Isolierung"))
        self.fc = spin(0.5, 200, 30, _t(" MHz"), 1)
        self.stufen = spin(3, 9, 5, _t(" Stufen"), 0, _t("Mehr Stufen = steiler, aber mehr Bauteile (nur ungerade)"))
        self.stufen.setSingleStep(2)
        self.typ = QtWidgets.QComboBox()
        self.typ.addItem(_t("Butterworth (glatt)"), "butter")
        self.typ.addItem(_t("Tschebyscheff (steiler, etwas wellig)"), "cheby")
        self.f0 = spin(0.5, 200, 7.1, _t(" MHz"), 2)
        self.bw = spin(0.05, 50, 1.0, _t(" MHz"), 2)
        self.baender = {}
        bandbox = QtWidgets.QGridLayout()
        bandbox.setContentsMargins(0, 0, 0, 0)
        for k, b in enumerate(D.BANDGRENZEN):
            c = QtWidgets.QCheckBox(b)
            c.setChecked(b in ("80 m", "40 m", "20 m"))
            c.toggled.connect(self.rechnen)
            self.baender[b] = c
            bandbox.addWidget(c, k // 4, k % 4)
        bandbox.setColumnStretch(4, 1)
        for combo in (self.ring, self.mat, self.kabel, self.typ, self.ziel):
            combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(18)
        self.bandwidget = QtWidgets.QWidget()
        self.bandwidget.setLayout(bandbox)
        zeilen = [("ring", _t("Ringkern"), self.ring), ("mat", _t("Material"), self.mat), ("stack", _t("Ringe gestapelt"), self.stack),
                  ("kabel", _t("Kabel"), self.kabel), ("streng", "", self.streng), ("last", _t("Widerstand der Antenne (optional)"), self.last),
                  ("baender", _t("Bänder"), self.bandwidget), ("leistung", _t("Sendeleistung"), self.leistung),
                  ("draht", _t("Wickeldraht (Dicke mit Isolierung)"), self.draht), ("fc", _t("Grenzfrequenz"), self.fc),
                  ("stufen", _t("Stufen"), self.stufen), ("typ", _t("Art"), self.typ), ("f0", _t("Mittenfrequenz"), self.f0),
                  ("bw", _t("Bandbreite"), self.bw)]
        for r, (key, text, w) in enumerate(zeilen):
            lab = label(text)
            self.form.addWidget(lab, r, 0, Qt.AlignmentFlag.AlignTop)
            anzeige = w
            if key in HINWEISE:                     # Erklaerung direkt unter dem Feld
                anzeige = QtWidgets.QWidget()
                v = QtWidgets.QVBoxLayout(anzeige)
                v.setContentsMargins(0, 0, 0, 0)
                v.setSpacing(4)
                v.addWidget(w)
                hint = Para(HINWEISE[key])
                hint.setObjectName("sub")
                v.addWidget(hint)
            self.form.addWidget(anzeige, r, 1)
            self.rows[key] = (lab, anzeige)
            for sig in (getattr(w, "valueChanged", None), getattr(w, "currentIndexChanged", None),
                        getattr(w, "toggled", None)):
                if sig is not None and key != "baender":
                    sig.connect(self.rechnen)
        self.form.setColumnStretch(1, 1)
        t2.addWidget(frame)
        t2.addLayout(self._weiter(_t("Berechnen und weiter"), 2))
        t2.addStretch()

        self.out = QtWidgets.QVBoxLayout()
        self.out.setSpacing(14)
        t3.addLayout(self.out)
        t3.addLayout(self._weiter(_t("Weiter: Bauen"), 3))
        t3.addStretch()
        self.out_bau = QtWidgets.QVBoxLayout()
        self.out_bau.setSpacing(14)
        t4.addLayout(self.out_bau)
        t4.addLayout(self._weiter(_t("Weiter: Nachmessen"), 4))
        t4.addStretch()
        self.out_messen = QtWidgets.QVBoxLayout()
        self.out_messen.setSpacing(14)
        t5.addLayout(self.out_messen)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(button(_t("Rezept als Textdatei speichern"), self.speichern))
        if app is not None:
            row.addWidget(button(_t("Zum Messen (Assistenten)"), lambda: app.show_page(3)))
        row.addStretch()
        t5.addLayout(row)
        t5.addWidget(Para(Z.DURCHSCHNITT))
        t5.addWidget(Para(Z.BEZUG))
        t5.addStretch()
        self.tabs.currentChanged.connect(self._reiter)
        self._reiter(0)
        self.ziel.currentIndexChanged.connect(self.umschalten)
        self.umschalten()

    def _seite(self, titel):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(14)
        self.tabs.addTab(w, titel)
        return lay

    def _weiter(self, text, ziel):
        row = QtWidgets.QHBoxLayout()
        row.addStretch()
        row.addWidget(button(text + "  →", lambda: self.tabs.setCurrentIndex(ziel), "go"))
        return row

    def _reiter(self, i):
        if i >= 2 and self.plan is None:
            self.rechnen()
        # nur der gerade sichtbare Reiter bestimmt die Hoehe, sonst bleibt unten viel Leerraum
        Policy = QtWidgets.QSizePolicy.Policy
        for k in range(self.tabs.count()):
            self.tabs.widget(k).setSizePolicy(Policy.Preferred, Policy.Preferred if k == i else Policy.Ignored)
        self.tabs.updateGeometry()

    # welche Eingaben zu welchem Ziel gehoeren
    SICHTBAR = {
        0: ("ring", "mat", "stack", "kabel", "streng", "last", "baender"),
        1: ("ring", "mat", "stack", "baender", "leistung", "draht"),
        2: ("ring", "mat", "stack", "baender", "leistung", "draht"),
        3: ("ring", "mat", "stack", "baender", "leistung", "draht"),
        4: ("ring", "mat", "stack", "baender", "leistung", "draht"),
        5: ("leistung", "fc", "stufen", "typ"),
        6: ("leistung", "f0", "bw", "stufen", "typ"),
    }

    def umschalten(self):
        zeigen = self.SICHTBAR[self.ziel.currentIndex()]
        while self.einf.count() > 1:          # Eintrag 0 ist die Ueberschrift der Karte
            w = self.einf.takeAt(1).widget()
            if w is not None:
                w.deleteLater()
        self.einf_frame.findChild(QtWidgets.QLabel).setText(_t("Erst mal verstehen: ") + self.ziel.currentText())
        for kopf, text in E.EINFUEHRUNG[self.ziel.currentIndex()]:
            self.einf.addWidget(label(kopf, "section"))
            self.einf.addWidget(Para(text))
        if self.ziel.currentIndex() in (5, 6):
            self.stufen.blockSignals(True)
            self.stufen.setValue(5 if self.ziel.currentIndex() == 5 else 3)
            self.stufen.blockSignals(False)
        for key, (lab, w) in self.rows.items():
            lab.setVisible(key in zeigen)
            w.setVisible(key in zeigen)
        self.rechnen()

    def woerter(self):
        text = "\n\n".join(f"{a}\n   {b}" for a, b in E.WOERTER)
        self._fenster = text_window(self, _t("Wörter erklärt"), text)

    def _baender(self):
        return [b for b, c in self.baender.items() if c.isChecked()]

    def _ungerade(self):
        """Filter gibt es nur mit ungerader Stufenzahl (50 Ohm auf beiden Seiten)."""
        v = int(self.stufen.value())
        if v % 2 == 0:
            self.stufen.blockSignals(True)
            self.stufen.setValue(v + 1 if v < self.stufen.maximum() else v - 1)
            self.stufen.blockSignals(False)

    def berechnen(self):
        i = self.ziel.currentIndex()
        if i in (5, 6):
            self._ungerade()
        ring, mat, stack = self.ring.currentText(), self.mat.currentData(), int(self.stack.value())
        if i == 0:
            return Z.plan_drossel(ring, mat, stack, CABLES[self.kabel.currentText()].od, self._baender(),
                                  5000.0 if self.streng.isChecked() else 1500.0,
                                  self.last.value() or None, self.kabel.currentText())
        p, d = self.leistung.value(), self.draht.value()
        if i == 1:
            return Z.plan_unun4(ring, mat, stack, self._baender(), p, d)
        if i == 2:
            return Z.plan_unun9(ring, mat, stack, self._baender(), p, d)
        if i in (3, 4):
            return Z.plan_efhw(49 if i == 3 else 64, ring, mat, stack, self._baender(), p, d)
        typ = self.typ.currentData()
        if i == 5:
            return Z.plan_filter("tiefpass", self.fc.value() * 1e6, int(self.stufen.value()), typ, p)
        return Z.plan_filter("bandpass", None, int(self.stufen.value()), typ, p, self.f0.value() * 1e6,
                             self.bw.value() * 1e6)

    def rechnen(self, *_):
        try:
            self.plan = Z.eindeutschen(self.berechnen())
        except Exception as e:  # nie abstuerzen: dem Benutzer sagen, was nicht ging
            self.plan = Z.Plan(self.ziel.currentText(), 2, _t('Das lässt sich so nicht berechnen ({0}).').format(e))
        self.zeigen(self.plan)

    def zeigen(self, p):
        _leeren(self.out)
        _leeren(self.out_bau)
        _leeren(self.out_messen)
        # jedes Bild nur einmal: was schon in einem Schritt steht, kommt nicht noch einmal als eigenes Bild
        im_schritt = {s.bild for s in p.schritte if s.bild}
        bilder = [b for b in p.bilder if b not in im_schritt]
        frame, cl = card(_t("3. Geht das?"))
        farbe = T.level(p.ampel)
        urteil = label("●  " + p.kurz, "lead", wrap=True)
        urteil.setStyleSheet(f"color:{farbe}; font-weight:700;")
        cl.addWidget(urteil)
        if p.erklaerung:
            cl.addWidget(Para(p.erklaerung))
        for a, b in p.zahlen:
            cl.addWidget(Para(f"<b>{a}:</b> {b}"))
        for bild in bilder[:1]:
            cl.addWidget(SvgBild(bild))
        if p.alternativen:
            cl.addWidget(label(_t("Das ginge stattdessen:"), "section"))
            for a in p.alternativen:
                cl.addWidget(Para("•  " + a))
        for w in p.warnungen:
            x = Para("⚠  " + w)
            x.setStyleSheet(f"color:{T.warn};")
            cl.addWidget(x)
        self.out.addWidget(frame)
        if not p.schritte:
            self.out_bau.addWidget(Para(_t("Hier steht der Bauplan, sobald das Ergebnis im Reiter „Geht das?“ passt.")))
            self.out_messen.addWidget(Para(_t("Hier steht, wie du nachmisst, sobald es einen Bauplan gibt.")))
            return
        if p.liste:
            frame, cl = card(_t("4. Das brauchst du"))
            for a in p.liste:
                cl.addWidget(QtWidgets.QCheckBox(a))
            self.out_bau.addWidget(frame)
        frame, cl = card(_t("5. So baust du es"))
        for i, s in enumerate(p.schritte, 1):
            cb = QtWidgets.QCheckBox(_t('Schritt {0}: {1}').format(i, s.titel))
            cb.setStyleSheet("font-weight:700;")
            cl.addWidget(cb)
            cl.addWidget(Para(s.text))
            if s.bild:
                cl.addWidget(SvgBild(s.bild))
            if s.warum:
                w = Para(_t("Warum?  ") + s.warum)
                w.setObjectName("sub")
                cl.addWidget(w)
            if s.schief:
                w = Para(s.schief)
                w.setStyleSheet(f"color:{T.warn};")
                cl.addWidget(w)
            cl.addSpacing(8)
        self.out_bau.addWidget(frame)
        if p.messen:
            frame, cl = card(_t("6. Nachmessen"))
            for a in p.messen:
                cl.addWidget(Para("•  " + a))
            self.out_messen.addWidget(frame)
        for bild in bilder[1:]:
            frame, cl = card(_t("Bild"))
            cl.addWidget(SvgBild(bild))
            self.out_messen.addWidget(frame)

    def speichern(self):
        if self.plan is None:
            return
        name, _ = speichern.speichern_dialog(self, _t("Rezept speichern"), "Bau-Rezept.txt",
                                                         "Text (*.txt)")
        if name:
            Path(name).write_text(Z.als_text(self.plan), encoding="utf-8")
