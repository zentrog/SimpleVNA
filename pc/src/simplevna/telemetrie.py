"""Anonyme Geräte- und Programmrückmeldung. GPL v3 oder neuer.

Zweck: sehen, welche Messgeräte mit SimpleVNA probiert werden und ob Verbinden, Kalibrieren und Aufspielen geklappt haben.
Gesendet wird nur, wenn der Nutzer im Startdialog (oder später in den Einstellungen) zugestimmt hat. Es gibt keine Nutzerkennung,
keine Seriennummer, keine Messkurven, keine Freitexte. Jedes gleiche Ereignis wird höchstens einmal gesendet (lokale Liste
"schon gemeldet"), deshalb braucht der Server nichts, um Nutzer wiederzuerkennen.

Die lokale Liste "Geräte, die ich probiert habe" wird immer geführt und nie gesendet, ohne dass der Nutzer zugestimmt hat.
Texte, Feldliste und Datenschutz: docs/DATENSCHUTZ.md (Abschnitt "Anonyme Geräte- und Programmdaten").
"""
import hashlib
import json
import platform
import threading
import time

from . import core, meta, netz
from .i18n import _t

URL = "https://do1anb.de/simplevna/telemetrie.php"
_AN = "rueckmeldung.txt"                 # "an" oder "aus"; fehlt die Datei, ist noch nicht entschieden
_LISTE = "geraete_probiert.json"         # lokale Liste, wird nie gesendet
_GESENDET = "rueckmeldung_gesendet.json"  # Prüfsummen schon gemeldeter Ereignisse (gegen Doppelmeldungen)
_lock = threading.Lock()


# ---------------------------------------------------------------- Zustimmung

def _datei(name):
    return core.data_dir() / name


def entschieden():
    """Hat der Nutzer die Frage schon beantwortet (Installer oder Startdialog)?"""
    try:
        return _datei(_AN).read_text(encoding="utf-8").strip().lower() in ("an", "aus")
    except OSError:
        return False


def erlaubt():
    try:
        return _datei(_AN).read_text(encoding="utf-8").strip().lower() == "an"
    except OSError:
        return False


def setze(an):
    try:
        _datei(_AN).write_text("an" if an else "aus", encoding="utf-8")
    except OSError:
        pass


# ---------------------------------------------------------------- Daten sammeln

def _runden(x, stellen=3):
    try:
        return float(f"{float(x):.{stellen}g}")
    except (TypeError, ValueError):
        return None


def grunddaten():
    """Programm und System. Nichts, was einen Menschen kennzeichnet."""
    try:
        from PySide6 import QtCore
        qt = QtCore.qVersion()
    except Exception:
        try:
            from PySide2 import QtCore
            qt = QtCore.qVersion()
        except Exception:
            qt = ""
    from . import i18n
    return {"programm": "SimpleVNA", "version": meta.VERSION,
            "variante": "classic" if qt.startswith("5") else "normal",
            "sprache": i18n.LANG, "system": platform.system(), "systemversion": platform.release(),
            "architektur": platform.machine(), "python": platform.python_version(), "qt": qt}


def geraet(app):
    """Modell, USB-Kennung, Firmware. Nie die Seriennummer, auch keine Prüfsumme davon."""
    d = {}
    try:
        dev = app.device
        d["modell"] = type(dev.vna).__name__ if dev.vna is not None else ""
        usb = getattr(app, "_tele_usb", None)   # im Arbeitsfaden beim Verbinden gelesen (die USB-Liste fragt den Treiber)
        if usb:
            d["usb"] = usb
        fw = getattr(app, "_tele_fw", "")
        if not fw:
            try:
                fw = str(app.updates.device_fw or "")[:80]
                import re
                if not re.fullmatch(r"V?\d+(\.\d+){0,3}", fw):   # nur echte Versionsnummern, keine (uebersetzten) Beschreibungstexte
                    fw = ""
            except Exception:
                fw = ""
        if fw:
            d["firmware"] = fw
        try:
            d["firmware_art"] = dev.firmware_art()
        except Exception:
            pass
        try:
            erk = getattr(dev, "erkennung", None)
            prof = getattr(erk, "profil", None)
            if prof is not None:
                d["profil"] = prof.key
        except Exception:
            pass
        ident = getattr(app, "_tele_register", None)   # im Arbeitsfaden beim Verbinden gelesen, nie hier im Fenster-Faden
        if ident:
            d["register"] = {str(k): str(v)[:40] for k, v in list(ident.items())[:12]}
    except Exception:
        pass
    return d


def kal_kennzahlen(cal):
    """Kennzahlen einer fertigen Kalibrierung (keine Kurven): Art, Bereich, Punkte, Güte der Normale."""
    import numpy as np
    k = {"kal_art": getattr(cal, "art", ""), "kit": "eigenes Set" if getattr(cal, "kit", "") else "Standard",
         "gueltig": bool(cal.valid), "zwei_port": bool(cal.two_port)}
    try:
        f = cal.freq
        if f is not None and len(f):
            k["punkte"] = int(len(f))
            k["von_hz"] = int(f[0])
            k["bis_hz"] = int(f[-1])
            for name in ("open", "short", "load"):
                v = getattr(cal, name, None)
                if v is not None and len(v) == len(f):
                    a = np.abs(np.asarray(v))
                    k[name + "_median"] = _runden(np.median(a))
                    k[name + "_streuung"] = _runden(np.std(a))
            try:
                k["pruefung"] = str(cal.check() or "")[:120]
            except Exception:
                pass
    except Exception:
        pass
    return k


# ---------------------------------------------------------------- Ereignisse

def _lade(name, standard):
    try:
        return json.loads(_datei(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return standard


def _speichere(name, daten):
    try:
        _datei(name).write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def _schluessel(satz):
    roh = json.dumps({k: v for k, v in satz.items() if k not in ("zeit",)}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(roh.encode("utf-8")).hexdigest()[:16]


def ereignis(app, art, **felder):
    """Ein Ereignis (verbinden, kalibrierung, aufspielen, fehler). Läuft nie im Weg: jeder Fehler wird verschluckt."""
    try:
        satz = {"ereignis": art}
        satz.update(geraet(app))
        satz.update(felder)
        satz.update(grunddaten())
        schl = _schluessel(satz)
        with _lock:
            liste = _lade(_LISTE, {})
            e = liste.get(schl) or {"erste": time.strftime("%Y-%m-%d"), "anzahl": 0, "daten": satz}
            e["letzte"] = time.strftime("%Y-%m-%d")
            e["anzahl"] += 1
            liste[schl] = e
            if len(liste) > 500:   # klein halten
                for alt in sorted(liste, key=lambda x: liste[x]["letzte"])[:100]:
                    del liste[alt]
            _speichere(_LISTE, liste)
            if not erlaubt():
                return
            gesendet = _lade(_GESENDET, [])
            if schl in gesendet:
                return
        threading.Thread(target=_sende, args=(schl, satz), daemon=True).start()
    except Exception:
        pass


def _sende(schl, satz):
    try:
        req = netz.urllib.request.Request(URL, json.dumps(satz, ensure_ascii=False).encode("utf-8"),
                                          {"Content-Type": "application/json", "User-Agent": "SimpleVNA/" + meta.VERSION})
        with netz.urlopen(req, timeout=15) as r:
            ok = json.load(r).get("ok")
        if ok:
            with _lock:
                gesendet = _lade(_GESENDET, [])
                gesendet.append(schl)
                _speichere(_GESENDET, gesendet[-2000:])
    except Exception:
        pass   # kein Netz, kein Server: still weiter, beim nächsten gleichen Ereignis wird es noch einmal versucht


# ---------------------------------------------------------------- Anzeige

def liste_text():
    """Lokale Liste "Geräte, die ich probiert habe" als lesbarer Text."""
    liste = _lade(_LISTE, {})
    zeilen = []
    for e in sorted(liste.values(), key=lambda x: x.get("letzte", ""), reverse=True):
        d = e.get("daten", {})
        if d.get("ereignis") not in ("verbinden", "kalibrierung", "aufspielen", "unbekannt"):
            continue
        ok = d.get("ok")
        zeilen.append("{0}  {1}  {2}  {3}  {4}  ({5}x)".format(
            e.get("letzte", ""), d.get("modell") or d.get("usb") or "?", d.get("firmware", ""), d.get("ereignis", ""),
            "" if ok is None else ("ok" if ok else _t("Fehler")), e.get("anzahl", 1)))
    return "\n".join(zeilen) or _t("Noch kein Gerät probiert.")


def vorschau(app=None):
    """Genau das, was gesendet würde (ein Beispielsatz aus Programm und Gerät) plus die Feldbeschreibung."""
    satz = {"ereignis": "verbinden"}
    if app is not None:
        satz.update(geraet(app))
    satz["ok"] = True
    satz.update(grunddaten())
    text = json.dumps(satz, ensure_ascii=False, indent=1)
    return (_t("Beispiel für einen Datensatz (so sieht ein Ereignis aus):") + "\n" + text + "\n\n" +
            _t("Weitere Ereignisse: Kalibrierung (Art, Bereich, Punktzahl, gültig ja/nein, grobe Kennzahlen der Normale), "
               "Aufspielen einer Firmware (von/nach, Erfolg), Fehlerklasse beim Verbinden.") + "\n\n" +
            _t("Nie gesendet: Seriennummer, Rufzeichen, Name, E-Mail, Texte, Messkurven, Dateien, Pfade, Rechnername."))


def vergessen():
    """Lokale Listen löschen (die Entscheidung bleibt)."""
    for n in (_LISTE, _GESENDET):
        try:
            _datei(n).unlink()
        except OSError:
            pass


# ---------------------------------------------------------------- Dialog (ein Haken, vorgewählt, abwählbar)

def haken_text():
    return _t("Anonyme Geräte- und Programmdaten senden (empfohlen)")


def erklaerung():
    return _t("Damit SimpleVNA besser und genauer wird, kann es anonym melden, welches Gerät du benutzt und ob Verbinden, Kalibrieren und Firmware-Aufspielen geklappt haben. Keine Seriennummer, keine Namen, keine Messkurven. Mit \"Verstanden\" bestätigst du deine Auswahl; du kannst das Häkchen wegnehmen und es jederzeit unter \"Über SimpleVNA\" ändern.")
