"""Selbstheilung der USB-Treiber des LiteVNA 64 unter Windows, ohne dass der Nutzer etwas tun muss.

Zwei Fehler, die beim Firmware-Aufspielen vorkamen:
1. Das Geraet steht im Update-Modus (ROM-DFU des AT32, USB 2E3C:DF11) und Windows hat keinen Treiber dafuer
   ("Unbekanntes USB-Geraet", Fehler 28). Abhilfe: der mitgelieferte WinUSB-Treiber (simplevna-dfu-lite.inf) wird
   mit treiber-binden-lite.ps1 eingerichtet und an das Geraet gebunden.
2. Der Bootloader-Anschluss (USB 04B4:0008) ist in Windows abgeschaltet (Fehler 22), etwa nach einer Neustart-Schleife
   des Geraets. Abhilfe: wieder einschalten.

Beides braucht Administratorrechte; Windows fragt dafuer einmal um Erlaubnis. Linux, Raspberry Pi und Mac brauchen keinen
Treiber (dort genuegen udev-Regeln bzw. die Systemtreiber, siehe docs/INSTALLATION.md) und liefern hier immer [].
"""
from __future__ import annotations

import base64
import os
import subprocess
import sys
from pathlib import Path

from .i18n import _t

DFU_KENNUNG = "VID_2E3C&PID_DF11"          # ROM-DFU des Artery AT32F403A (LiteVNA 64)
BOOTLOADER_KENNUNG = "VID_04B4&PID_0008"   # Bootloader-Anschluss (seriell) des LiteVNA 64
WINUSB_DIENSTE = ("winusb", "libusbk", "libusb0")


def _flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _abfrage():
    """Liest alle gerade angesteckten Geraete mit diesen Kennungen per WMI (geht auch unter Windows 7 ohne Get-PnpDevice).
    Gibt Zeilen 'InstanzID|Fehlercode|Treiberdienst' zurueck."""
    ps = ("Get-WmiObject Win32_PnPEntity | Where-Object { $_.DeviceID -match '%s|%s' } | "
          "ForEach-Object { $_.DeviceID + '|' + $_.ConfigManagerErrorCode + '|' + $_.Service }") % (
              DFU_KENNUNG.replace("&", "&"), BOOTLOADER_KENNUNG)
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=30,
                       creationflags=_flags())
    return r.stdout.decode("utf-8", "replace").splitlines()


def bewerten(zeilen):
    """Aus den Zeilen von _abfrage() die noetigen Schritte machen: Liste von (Art, InstanzID).
    Art 'aktivieren': Anschluss ist abgeschaltet (Fehler 22). Art 'treiber': Update-Modus-Geraet ohne WinUSB-Treiber."""
    schritte = []
    for z in zeilen:
        teile = z.strip().split("|")
        if len(teile) < 2 or not teile[0]:
            continue
        kennung, code = teile[0], teile[1].strip()
        dienst = teile[2].strip().lower() if len(teile) > 2 else ""
        if DFU_KENNUNG in kennung.upper():
            if code not in ("", "0") or dienst not in WINUSB_DIENSTE:
                schritte.append(("treiber", kennung))
        elif BOOTLOADER_KENNUNG in kennung.upper() and code == "22":
            schritte.append(("aktivieren", kennung))
        elif BOOTLOADER_KENNUNG in kennung.upper() and code not in ("", "0", "22") and kennung.upper().startswith("PORTS\\"):
            schritte.append(("aktivieren", kennung))
    return schritte


def treiberordner():
    """Ordner mit den mitgelieferten Treiberdateien: im Programmordner, sonst im Quellbaum."""
    from .core import ober
    kandidaten = [Path(sys.executable).resolve().parent / "treiber",
                  ober(Path(__file__).resolve(), 2) / "simplevna-build" / "treiber-win7" / "ausgabe"]
    for k in kandidaten:
        if (k / "treiber-binden-lite.ps1").exists() and (k / "simplevna-dfu-lite.cat").exists():
            return k
    return None


def _skript(schritte, ordner):
    teile = []
    for art, kennung in schritte:
        if art == "aktivieren":
            k = kennung.replace("'", "''")
            teile.append("pnputil /enable-device '%s' | Out-Null" % k)
    if any(art == "treiber" for art, _ in schritte) and ordner is not None:
        teile.append("& '%s'" % (Path(ordner) / "treiber-binden-lite.ps1"))
    return "; ".join(teile)


def _als_administrator(skript):
    """Fuehrt das Skript mit Administratorrechten aus (Windows fragt einmal um Erlaubnis). True, wenn es lief."""
    kodiert = base64.b64encode(skript.encode("utf-16-le")).decode()
    befehl = ("Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
              "-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','%s'" % kodiert)
    try:
        return subprocess.run(["powershell", "-NoProfile", "-Command", befehl], timeout=180, capture_output=True,
                              creationflags=_flags()).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def lite_pruefen():
    """Schritte, die fuer den LiteVNA 64 noetig sind (leer = alles in Ordnung oder kein Windows)."""
    if sys.platform != "win32":
        return []
    try:
        return bewerten(_abfrage())
    except (OSError, subprocess.SubprocessError):
        return []


def lite_reparieren(meldung=lambda t: None):
    """Findet und behebt die Treiberfehler (siehe Modultext). Gibt die Liste der ausgefuehrten Schritte zurueck."""
    schritte = lite_pruefen()
    if not schritte:
        return []
    ordner = treiberordner()
    if any(a == "treiber" for a, _ in schritte):
        meldung(_t("Das Gerät im Update-Modus hat noch keinen Treiber. SimpleVNA richtet ihn jetzt ein (Windows fragt einmal um Erlaubnis)."))
    else:
        meldung(_t("Der Anschluss des Geräts war in Windows abgeschaltet. SimpleVNA schaltet ihn wieder ein."))
    skript = _skript(schritte, ordner)
    if not skript or not _als_administrator(skript):
        return []
    return schritte
