"""Sprache des Programms: Deutsch oder Englisch. Ohne eigene Wahl richtet sie sich nach dem System (nicht deutsch = Englisch).

Alle sichtbaren Texte stehen im Code auf Deutsch und laufen durch _t(). Bei Englisch kommt der Text aus
lang_en.EN (Schluessel = deutscher Originaltext). Fehlt ein Eintrag, bleibt der deutsche Text stehen.
Die Sprache gilt ab dem naechsten Start (Flaggen oben rechts speichern sie und starten das Programm neu)."""

import os
import sys
from pathlib import Path

_NAME = "sprache.txt"


def _datei() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    neu = Path(base) / "SimpleVNA" / _NAME
    alt = Path(base) / "EasyVNA" / _NAME   # bis 1.19 hiess der Ordner EasyVNA: die Sprachwahl von dort uebernehmen
    if not neu.exists() and alt.is_file():
        try:
            neu.parent.mkdir(parents=True, exist_ok=True)
            neu.write_bytes(alt.read_bytes())
        except OSError:
            return alt
    return neu


def _system() -> str:
    """Ohne eigene Wahl: Deutsch bei deutschem System, sonst Englisch (C/POSIX oder unbekannt bleibt Deutsch)."""
    try:
        from PySide6.QtCore import QLocale
        name = QLocale.system().name().lower()
    except Exception:
        return "de"
    if name.startswith("de") or name in ("", "c", "posix"):
        return "de"
    return "en"


def _lese() -> str:
    env = os.environ.get("SIMPLEVNA_LANG", "").strip().lower()
    if env in ("de", "en"):
        return env
    try:
        s = _datei().read_text(encoding="utf-8").strip().lower()
        return s if s in ("de", "en") else _system()
    except OSError:
        return _system()


LANG = _lese()
DEZ = "," if LANG == "de" else "."   # Dezimalzeichen der Anzeige
EN: dict = {}
if LANG == "en":
    from .lang_en import EN  # noqa: F401

_fehlend: set = set()


def _t(s: str) -> str:
    """Text in der gewaehlten Sprache."""
    if LANG == "de":
        return s
    r = EN.get(s)
    if r is None:
        if os.environ.get("SIMPLEVNA_LANG_DEBUG") and s not in _fehlend:
            _fehlend.add(s)
            print("FEHLT:", repr(s), file=sys.stderr)
        return s
    return r


def ist_englisch() -> bool:
    return LANG == "en"


def setze(lang: str) -> None:
    """Sprache fuer den naechsten Start merken."""
    d = _datei()
    d.parent.mkdir(parents=True, exist_ok=True)
    d.write_text("en" if lang == "en" else "de", encoding="utf-8")


def _tk(de: str, schluessel: str) -> str:
    """Wie _t, aber fuer ein deutsches Wort mit anderer Bedeutung: deutsch bleibt `de`, englisch kommt aus `schluessel`."""
    return de if LANG == "de" else _t(schluessel)
