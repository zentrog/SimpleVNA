"""Unterhaltung waehrend langer Kalibriermessungen: Prozent und Restzeit, Sprueche, Zeichnungen, Galgenmaennchen."""
from .i18n import _t
import math
import random
import time

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from .theme import T

SPRUECHE = [
    _t("Warum dauert das so lange? Je mehr Messpunkte, desto genauer wird später jede Messung. Und es sind ziemlich viele Punkte."),
    _t("Dein VNA misst gerade Punkt für Punkt: Frequenz einstellen, Signal raus, Antwort messen, nächster Punkt. Tausende Male."),
    _t("Damit du nie wieder fürs Kalibrieren anstehen musst, macht SimpleVNA alle kleinen Bandbereiche in einem Rutsch. Einmal leiden, immer Ruhe."),
    _t("Um jedes Band wird besonders fein gemessen, dazwischen grob. So sind 80 m und 2 m gleich scharf, ohne dass es ewig dauert."),
    _t("Während der Balken läuft, passiert wirklich etwas. Es sieht nur so aus, als würde der VNA Urlaub machen."),
    _t("Warum nimmt der Funkamateur einen Dummyload mit in den Urlaub? Damit er auch dort mal alles schlucken kann."),
    _t("Kabel in Ruhe lassen! Wer jetzt am Aufbau wackelt, kalibriert das Wackeln gleich mit."),
    _t("Ein SWR von 1,0 ist wie ein Einhorn. Alle reden davon, keiner hat eins gesehen."),
    _t("Kleiner Trost: Kalibrieren musst du nur einmal. Danach darfst du messen, bis dir die Antenne wehtut."),
    _t("Treffen sich zwei Wellen im Koaxkabel. Sagt die eine: „Du reflektierst mich.“ Sagt die andere: „Du bist so anpassungsfähig.“"),
    _t("Hol dir einen Kaffee. Wenn du wiederkommst, ist der Schritt wahrscheinlich fast fertig."),
    _t("Eine Antenne hat manchmal nur ein winziges Fenster, in dem sie gut passt. Das wollen wir nicht zwischen zwei Messpunkten verlieren."),
    _t("Was sagt der Funkamateur zum Kurzschluss? „Du bist mir zu direkt.“"),
    _t("Die Mühe lohnt sich: Nach dieser Kalibrierung misst du jedes Band fein, ohne je wieder zu kalibrieren (außer bei neuem Kabel)."),
    _t("Ein Open ist ein Anschluss, der nichts will. Ein Short will alles. Ein Load will genau 50 Ohm. Du siehst: Auch Bauteile haben Charakter."),
    _t("Warum ist der Funkamateur nie allein? Er hat immer ein paar Oberwellen dabei."),
    _t("Das Dummyload wird beim Messen übrigens nicht heiß. Es tut nur so, als würde es schwitzen."),
    _t("Ohne Kalibrierung misst dein VNA auch das Kabel, den Stecker und die Laune des Tages mit. Mit Kalibrierung nur noch das, was du wissen willst."),
    _t("20 Minuten klingt lang. Dein Antennenbau dauert länger, und danach weißt du wenigstens, ob sie funktioniert."),
    _t("Was macht ein Funker im Fitnessstudio? Er trainiert seine Bandbreite."),
    _t("Das Gerät sendet gerade sehr leise. Die Nachbarn merken nichts, nicht mal der mit dem Plasmafernseher."),
    _t("Ein Kondensator geht zum Arzt. Sagt der Arzt: „Sie sind ja ganz aufgeladen!“ Sagt der Kondensator: „Ich bin eben spannend.“"),
    _t("Dein Kalibriersatz (Open, Short, Load) ist das Maßband des VNA. Ohne sauberes Maßband wird jeder Schrank krumm."),
    _t("Warum sind die Spulen so ruhig? Sie haben eine hohe Induktivität. Sie lassen sich nicht so schnell aus der Ruhe bringen."),
    _t("Leichte Dehnübung gefällig? Schultern kreisen, Nacken lockern. Der VNA schafft das hier auch ohne dich."),
    _t("Praxistipp: Steckverbindungen vor dem Kalibrieren kurz mit Isopropanol und einem fusselfreien Tuch säubern. Dreck am Stecker misst immer mit."),
    _t("Es gibt nur zwei Sorten Funker: die, die ihre Antenne messen, und die, die glauben, sie sei gut."),
    _t("Ein Stehwellenverhältnis ist wie eine Beziehung: Je besser die Anpassung, desto weniger wird reflektiert."),
    _t("Fast fertig ist relativ. Einstein hat das wahrscheinlich auch beim Kalibrieren gemerkt."),
    _t("Gleich geht es weiter mit dem nächsten Anschluss. Leg das nächste Teil schon mal bereit, dann sparst du Zeit."),
    _t("Keine Panik beim Rauschen am Anfang des Balkens. Das ist nur der VNA, der sich einsingt."),
    _t("Frage an die Experten: Ein Funker steht an der Kreuzung bei Rot. Warum ist er entspannt? Er ist auf Empfang."),
    _t("Gutes Messen ist wie gutes Kochen: Vorbereitung dauert, das Ergebnis ist in Sekunden da."),
    _t("Das Dummyload gehört zu den wenigen Dingen im Funk, die immer das tun, was man von ihnen erwartet."),
    _t("Das ist der Moment, in dem alle ihre Schraubenschlüssel suchen. Tipp: Von Hand festziehen reicht, nicht zu fest."),
    _t("Wusstest du? Die Welle braucht für einen Meter Koax rund 5 Nanosekunden. Und trotzdem dauert der Balken so lange. Verrückt."),
    _t("Je länger du hier wartest, desto weniger musst du später nachmessen. Das nennt man Zeitsparen auf Umwegen."),
]

# Ratewoerter: nur Grossbuchstaben A-Z, in der Oberflaechensprache
WOERTER = [_t("ANTENNE"),
           _t("KOAXKABEL"),
           _t("DUMMYLOAD"),
           _t("RESONANZ"),
           _t("DIPOL"),
           _t("BALUN"),
           _t("KURZSCHLUSS"),
           _t("SENDEMAST"),
           _t("WELLENLAENGE"),
           _t("STEHWELLE"),
           _t("ERDUNG"),
           _t("MANTELWELLE"),
           _t("FREQUENZ"),
           _t("IMPEDANZ"),
           _t("OSZILLATOR"),
           _t("FILTER"),
           _t("KONDENSATOR"),
           _t("SPULE"),
           _t("KALIBRIEREN"),
           _t("BANDBREITE"),
           _t("REFLEXION"),
           _t("OBERWELLE"),
           _t("SMITHDIAGRAMM"),
           _t("KURZWELLE"),
           _t("VERSTAERKER"),
           _t("YAGI"),
           _t("RUNDFUNK"),
           _t("WIDERSTAND"),
           _t("STECKER"),
           _t("ABSTIMMUNG")]


class Zeichnung(QtWidgets.QWidget):
    """Kleine lustige Strichzeichnungen, wechseln mit den Sprüchen."""
    ANZAHL = 5

    def __init__(self):
        super().__init__()
        self.nr = 0
        self.setMinimumHeight(135)

    def zeige(self, nr):
        self.nr = nr % self.ANZAHL
        self.update()

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        # gedachte Zeichenflaeche 200 x 125 (y von -52 bis 73): Figur und Text passen immer hinein
        s = min(self.width() / 200, self.height() / 125)
        p.translate(self.width() / 2, self.height() / 2 - 10 * s)
        p.scale(s, s)
        stift = QtGui.QPen(QtGui.QColor(T.accent), 2.6)
        stift.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(stift)
        p.setBrush(Qt.BrushStyle.NoBrush)
        getattr(self, f"_z{self.nr}")(p)

    def _gesicht(self, p, x, y, r, froh=True):
        p.drawEllipse(QtCore.QPointF(x, y), r, r)
        p.setBrush(QtGui.QColor(T.accent))
        p.drawEllipse(QtCore.QPointF(x - r * .35, y - r * .2), 1.6, 1.6)
        p.drawEllipse(QtCore.QPointF(x + r * .35, y - r * .2), 1.6, 1.6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        rect = QtCore.QRectF(x - r * .5, y - r * .3, r, r * .9)
        p.drawArc(rect, (200 if froh else 20) * 16, 140 * 16)

    def _text(self, p, x, y, t, groesse=7):
        f = p.font()
        f.setPointSizeF(groesse)
        p.setFont(f)
        # Text bricht in bis zu zwei Zeilen um, damit er nie abgeschnitten wird
        flags = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        p.drawText(QtCore.QRectF(x - 95, y, 190, 26), flags, t)

    def _z0(self, p):   # Antenne mit Gesicht
        p.drawLine(0, 30, 0, -10)
        p.drawLine(-14, 30, 14, 30)
        self._gesicht(p, 0, -26, 14)
        for r in (24, 34):
            p.drawArc(QtCore.QRectF(-r, -26 - r, 2 * r, 2 * r), 25 * 16, 40 * 16)
            p.drawArc(QtCore.QRectF(-r, -26 - r, 2 * r, 2 * r), 115 * 16, 40 * 16)
        self._text(p, 0, 38, _t("Ich bin eine Antenne und ich freue mich auf die Messung"))

    def _z1(self, p):   # Dummyload schwitzt
        p.drawRoundedRect(QtCore.QRectF(-35, -22, 70, 46), 6, 6)
        self._gesicht(p, 0, -6, 11, False)
        self._text(p, 0, 12, "50 Ω")
        p.drawLine(-35, 0, -55, 0)
        for dx, dy in ((-30, -34), (28, -32), (36, -40)):
            p.drawEllipse(QtCore.QRectF(dx, dy, 3, 5))
        self._text(p, 0, 34, _t("*schluck* ... ich nehm alles, was kommt"))

    def _z2(self, p):   # Welle mit Sonnenbrille
        pfad = QtGui.QPainterPath()
        pfad.moveTo(-95, 20)
        for x in range(-95, 96, 2):
            pfad.lineTo(x, 20 + 18 * math.sin(x / 8))
        p.drawPath(pfad)
        p.drawEllipse(QtCore.QPointF(0, -8), 22, 22)
        p.setBrush(QtGui.QColor(T.accent))
        p.drawRect(QtCore.QRectF(-15, -16, 12, 7))
        p.drawRect(QtCore.QRectF(3, -16, 12, 7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QtCore.QRectF(-10, -8, 20, 14), 200 * 16, 140 * 16)
        self._text(p, 0, 40, _t("SWR 1,0 – entspannt wie eine Welle am Strand"))

    def _z3(self, p):   # Kabel-Schnecke
        pfad = QtGui.QPainterPath()
        for i in range(0, 540, 6):
            a = math.radians(i)
            r = 2 + i * 0.045
            x, y = -25 + r * math.cos(a), -2 + r * math.sin(a)
            if i == 0:
                pfad.moveTo(x, y)
            else:
                pfad.lineTo(x, y)
        p.drawPath(pfad)
        p.drawLine(-20, 22, 55, 22)
        p.drawLine(55, 22, 60, 8)
        p.drawLine(60, 8, 58, -2)
        p.drawLine(60, 8, 68, 0)
        p.drawEllipse(QtCore.QPointF(58, -4), 1.6, 1.6)
        p.drawEllipse(QtCore.QPointF(68, -2), 1.6, 1.6)
        self._text(p, 0, 34, _t("Nicht langsam, sondern gründlich!"))

    def _z4(self, p):   # Kaffee
        p.drawRoundedRect(QtCore.QRectF(-22, -4, 40, 36), 5, 5)
        p.drawArc(QtCore.QRectF(12, 4, 22, 18), -90 * 16, 180 * 16)
        for x in (-10, 0, 10):
            pfad = QtGui.QPainterPath()
            pfad.moveTo(x, -8)
            for k in range(0, 31):
                pfad.lineTo(x + 3 * math.sin(k / 3), -8 - k)
            p.drawPath(pfad)
        self._text(p, 0, 36, _t("Kaffeepause! Der VNA schafft das allein."))


class Galgen(QtWidgets.QWidget):
    FEHLER = 7

    def __init__(self):
        super().__init__()
        self.fehler = 0
        self.setFixedSize(150, 150)

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(QtGui.QPen(QtGui.QColor(T.accent), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        f = self.fehler
        if f >= 1:
            p.drawLine(15, 140, 135, 140)
            p.drawLine(40, 140, 40, 12)
            p.drawLine(40, 12, 100, 12)
            p.drawLine(100, 12, 100, 28)
        if f >= 2:
            p.drawEllipse(QtCore.QPointF(100, 38), 10, 10)
        if f >= 3:
            p.drawLine(100, 48, 100, 90)
        if f >= 4:
            p.drawLine(100, 56, 84, 76)
        if f >= 5:
            p.drawLine(100, 56, 116, 76)
        if f >= 6:
            p.drawLine(100, 90, 86, 116)
        if f >= 7:
            p.drawLine(100, 90, 114, 116)


class Galgenspiel(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        lay = QtWidgets.QHBoxLayout(self)
        self.galgen = Galgen()
        lay.addWidget(self.galgen)
        rechts = QtWidgets.QVBoxLayout()
        kopf = QtWidgets.QLabel(_t("Galgenmännchen für die Wartezeit"))
        f = kopf.font()
        f.setBold(True)
        kopf.setFont(f)
        rechts.addWidget(kopf)
        self.wort_label = QtWidgets.QLabel()
        f = QtGui.QFont("Consolas")
        f.setStyleHint(QtGui.QFont.StyleHint.Monospace)
        f.setPointSize(22)
        f.setBold(True)
        self.wort_label.setFont(f)
        rechts.addWidget(self.wort_label)
        self.status = QtWidgets.QLabel()
        rechts.addWidget(self.status)
        gitter = QtWidgets.QGridLayout()
        gitter.setSpacing(3)
        self.tasten = {}
        for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            b = QtWidgets.QPushButton(c)
            # ohne Innenabstand und passend zur Schrift, sonst bleibt vom Buchstaben nur ein Strich
            b.setStyleSheet("padding: 0px; min-width: 0px;")
            hoehe = b.fontMetrics().height() + 12
            b.setFixedSize(int(hoehe * 1.15), hoehe)
            b.clicked.connect(lambda _=False, c=c: self.raten(c))
            gitter.addWidget(b, i // 13, i % 13)
            self.tasten[c] = b
        gitter.setColumnStretch(13, 1)   # Tasten bleiben dicht beieinander statt auseinandergezogen
        rechts.addLayout(gitter)
        neu = QtWidgets.QPushButton(_t("Neues Wort"))
        neu.clicked.connect(self.neu)
        rechts.addWidget(neu, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addLayout(rechts, 1)
        self.neu()

    def neu(self):
        self.wort = random.choice(WOERTER)
        self.getippt = set()
        self.galgen.fehler = 0
        for b in self.tasten.values():
            b.setEnabled(True)
        self.status.setText(_t("Rate das Wort aus der Funkwelt. 7 Fehler und der Funker hängt."))
        self.aktualisieren()

    def aktualisieren(self):
        self.wort_label.setText(" ".join(c if c in self.getippt else "_" for c in self.wort))
        self.galgen.update()

    def raten(self, c):
        if self.galgen.fehler >= Galgen.FEHLER or all(x in self.getippt for x in self.wort):
            return
        self.getippt.add(c)
        self.tasten[c].setEnabled(False)
        if c not in self.wort:
            self.galgen.fehler += 1
        self.aktualisieren()
        if all(x in self.getippt for x in self.wort):
            self.status.setText(_t("Gewonnen! Die Antenne ist gerettet."))
            self._ende()
        elif self.galgen.fehler >= Galgen.FEHLER:
            self.status.setText(_t('Verloren. Das Wort war {0}. Neues Spiel?').format(self.wort))
            self.getippt.update(self.wort)
            self.aktualisieren()
            self._ende()

    def _ende(self):
        for b in self.tasten.values():
            b.setEnabled(False)


class DreiGewinnt(QtWidgets.QWidget):
    """Drei gewinnt (X und O) gegen den Rechner. Du bist X und fängst an."""
    LINIEN = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))

    def __init__(self):
        super().__init__()
        lay = QtWidgets.QVBoxLayout(self)
        kopf = QtWidgets.QLabel(_t("Drei gewinnt gegen den Rechner"))
        f = kopf.font()
        f.setBold(True)
        kopf.setFont(f)
        lay.addWidget(kopf)
        gitter = QtWidgets.QGridLayout()
        gitter.setSpacing(4)
        self.felder = []
        for i in range(9):
            b = QtWidgets.QPushButton("")
            b.setFixedSize(54, 54)
            ff = b.font()
            ff.setPointSize(20)
            ff.setBold(True)
            b.setFont(ff)
            b.clicked.connect(lambda _=False, i=i: self.zug(i))
            gitter.addWidget(b, i // 3, i % 3)
            self.felder.append(b)
        lay.addLayout(gitter)
        self.status = QtWidgets.QLabel()
        lay.addWidget(self.status)
        neu = QtWidgets.QPushButton(_t("Neues Spiel"))
        neu.clicked.connect(self.neu)
        lay.addWidget(neu, 0, Qt.AlignmentFlag.AlignLeft)
        self.neu()

    def neu(self):
        self.brett = [""] * 9
        self.aus = False
        for b in self.felder:
            b.setText("")
            b.setEnabled(True)
            b.setStyleSheet("")
        self.status.setText(_t("Du bist X und fängst an."))

    def sieger(self):
        for a, b, c in self.LINIEN:
            if self.brett[a] and self.brett[a] == self.brett[b] == self.brett[c]:
                return self.brett[a]
        return "-" if all(self.brett) else ""

    def setze(self, i, zeichen):
        self.brett[i] = zeichen
        self.felder[i].setText(zeichen)
        self.felder[i].setEnabled(False)

    def zug(self, i):
        if self.aus or self.brett[i]:
            return
        self.setze(i, "X")
        if not self._pruefen():
            self.setze(self._rechner(), "O")
            self._pruefen()

    def _gewinnlinie(self):
        for a, b, c in self.LINIEN:
            if self.brett[a] and self.brett[a] == self.brett[b] == self.brett[c]:
                return (a, b, c)
        return ()

    def _pruefen(self):
        s = self.sieger()
        if not s:
            return False
        self.aus = True
        for b in self.felder:
            b.setEnabled(False)
        for i in self._gewinnlinie():
            self.felder[i].setStyleSheet(_t('background:{0}; color:#000;').format(T.accent))
        if s == "X":
            text = random.choice([
                _t("GEWONNEN! 🎉 Du hast den Rechner geschlagen. Das gibt einen Extra-Punkt auf der SWR-Skala!"),
                _t("Gewonnen! Der Rechner murmelt etwas von „Zufall“. Wir wissen es besser."),
                _t("Sieg! Du bist offiziell besser als ein Dummyload im Kopfrechnen."),
                _t("Gewonnen! Beim nächsten Mal lässt er dich vielleicht nicht so leicht davonkommen.")])
        elif s == "O":
            text = _t("Der Rechner gewinnt. Revanche? Der Balken läuft ja noch.")
        else:
            text = _t("Unentschieden. Respekt, beide gut.")
        self.status.setText(text)
        self.status.setWordWrap(True)
        return True

    def _rechner(self):
        frei = [i for i in range(9) if not self.brett[i]]
        for zeichen in ("O", "X"):   # erst selbst gewinnen, dann verhindern
            for a, b, c in self.LINIEN:
                reihe = [self.brett[a], self.brett[b], self.brett[c]]
                if reihe.count(zeichen) == 2 and reihe.count("") == 1:
                    return (a, b, c)[reihe.index("")]
        # nicht ganz unschlagbar: manchmal ein Zufallszug, damit es Spass macht
        if 4 in frei and random.random() < 0.8:
            return 4
        ecken = [i for i in (0, 2, 6, 8) if i in frei]
        if ecken and random.random() < 0.6:
            return random.choice(ecken)
        return random.choice(frei)


class Wartebereich(QtWidgets.QWidget):
    """Prozent, Restzeit, Sprüche, Zeichnungen und Galgenmännchen. start()/stop() wie bei einem Timer."""

    def __init__(self):
        super().__init__()
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        self.zahl = QtWidgets.QLabel("0 %")
        f = self.zahl.font()
        f.setPointSize(26)
        f.setBold(True)
        self.zahl.setFont(f)
        self.zahl.setStyleSheet(f"color:{T.accent};")
        oben = QtWidgets.QHBoxLayout()   # Zahl und Spruch links, Zeichnung rechts daneben: spart Hoehe, damit nichts gescrollt werden muss
        links = QtWidgets.QVBoxLayout()
        links.addWidget(self.zahl)
        self.spruch = QtWidgets.QLabel()
        self.spruch.setWordWrap(True)
        self.spruch.setMinimumHeight(56)
        f = self.spruch.font()
        f.setPointSize(16)
        self.spruch.setFont(f)
        self._fx = QtWidgets.QGraphicsOpacityEffect(self.spruch)
        self._fx.setOpacity(0.0)
        self.spruch.setGraphicsEffect(self._fx)
        links.addWidget(self.spruch)
        links.addStretch()
        oben.addLayout(links, 1)
        self.bild = Zeichnung()
        self.bild.setMinimumWidth(240)
        oben.addWidget(self.bild)
        lay.addLayout(oben)
        self.spiel = Galgenspiel()
        self.ttt = DreiGewinnt()
        spiele = QtWidgets.QHBoxLayout()
        spiele.addWidget(self.spiel, 3)
        spiele.addWidget(self.ttt, 1)
        lay.addLayout(spiele)
        self._anim = QtCore.QPropertyAnimation(self._fx, b"opacity", self)
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._naechster)
        self._i = 0
        self._t0 = 0.0
        self._reihenfolge = []
        self.hide()

    def start(self):
        self._t0 = time.monotonic()
        self.zahl.setText("0 %")
        self._reihenfolge = list(range(len(SPRUECHE)))
        random.shuffle(self._reihenfolge)
        self._reihenfolge.remove(0)
        self._reihenfolge.insert(0, 0)   # zuerst die Erklaerung warum es dauert
        self._i = 0
        self.show()
        self._naechster()
        self._timer.start(15000)

    def stop(self):
        self._timer.stop()
        self._anim.stop()
        self.hide()

    def fortschritt(self, wert):
        """Balkenwert 0 bis 1000."""
        if not self.isVisible():
            return
        p = wert / 10.0
        text = f"{p:.0f} %"
        if p >= 3:
            rest = (time.monotonic() - self._t0) * (100 - p) / p
            text += _t('   ·   noch etwa {0} Min').format(max(1, round(rest / 60))) if rest >= 45 else _t("   ·   gleich fertig")
        self.zahl.setText(text)

    def _naechster(self):
        n = self._reihenfolge[self._i % len(self._reihenfolge)]
        self.spruch.setText(SPRUECHE[n])
        self.bild.zeige(self._i)
        self._i += 1
        self._anim.stop()
        self._anim.setKeyValueAt(0.0, 0.0)
        self._anim.setKeyValueAt(0.08, 1.0)
        self._anim.setKeyValueAt(0.9, 1.0)
        self._anim.setKeyValueAt(1.0, 0.0)
        self._anim.setDuration(14500)
        self._anim.start()
