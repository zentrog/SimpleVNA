"""Geraeteprofile und sichere Erkennung (nur lesend, aendert nichts am Geraet).

Drei Stufen:
  SICHER      - USB-Kennung UND Antwort des Geraets passen zu genau einem Profil
  WAHRSCHEINLICH - nur die USB-Kennung passt, mehrere Geraete kommen in Frage
  UNBEKANNT   - nichts passt; nur manuelle Auswahl mit Haken "Ich bin sicher"

Pruefstatus je Profil: "geprueft" nur, wenn jemand das Geraet wirklich ausprobiert hat.
"""
from .i18n import _t
from dataclasses import dataclass

SICHER, WAHRSCHEINLICH, UNBEKANNT = "sicher", "wahrscheinlich", "unbekannt"


@dataclass(frozen=True)
class Profil:
    key: str
    name: str
    usb: tuple          # ((vid, pid), ...)  bekannte USB-Kennungen
    protokoll: str      # "litevna" (Binaer) oder "text" (NanoVNA-Familie)
    fmin: float         # Hz
    fmax: float         # Hz
    punkte: tuple       # (min, max)
    bildschirm: tuple   # (Breite, Hoehe) oder None, wenn Bildschirmfoto nicht moeglich
    s21: bool
    geraete_kal: bool   # True: Kalibrierung liegt im Geraet (Textprotokoll)
    geprueft: bool      # wirklich an echter Hardware ausprobiert
    firmware_flash: bool = False  # nur LiteVNA 64 darf geflasht werden


PROFILE = (
    Profil("litevna64", _t("Zeenko LiteVNA 64"), ((0x04B4, 0x0008),), "litevna",
           50e3, 6.3e9, (2, 65535), (480, 320), True, False, True, True),
    # Der LiteVNA 67 meldet dieselbe USB-Kennung und Geraetekennung wie der 64 (laut SM6WHY).
    Profil("litevna67", _t("Zeenko LiteVNA 67"), ((0x04B4, 0x0008),), "litevna",
           50e3, 6.3e9, (2, 65535), None, True, False, False),
    # Der LiteVNA 62 (2,8-Zoll-Bildschirm) spricht dieselbe Sprache wie der 64 und meldet dieselben Register.
    Profil("litevna62", _t("Zeenko LiteVNA 62"), ((0x04B4, 0x0008),), "litevna",
           50e3, 6.3e9, (2, 65535), None, True, False, False),
    # NanoVNA V2 (NanoRFE/HCXQS und Nachbauten): gleiches Binaerprotokoll wie der LiteVNA, Firmware-Hauptversion 1.
    # Register 0xF2 (Platine): 0, 1, 2 = V2_0, V2_1, V2_2 (SAA2, SAA2N); 3 = V2 Plus; 4 = V2 Plus4 / Plus4 Pro.
    Profil("nanovna_v2", _t("NanoVNA V2 (SAA2/SAA2N)"), ((0x04B4, 0x0008),), "v2",
           50e3, 3e9, (2, 1024), None, True, False, False),
    Profil("nanovna_v2plus", _t("NanoVNA V2 Plus"), ((0x04B4, 0x0008),), "v2",
           50e3, 3e9, (2, 1024), None, True, False, False),
    Profil("nanovna_v2plus4", _t("NanoVNA V2 Plus4"), ((0x04B4, 0x0008),), "v2",
           50e3, 4.4e9, (2, 65535), None, True, False, False),
    Profil("nanovna_f_v2", _t("NanoVNA-F V2"), ((0x0483, 0x5740),), "text",
           50e3, 3e9, (11, 301), None, True, True, False),
    # NanoVNA-F (Original, BH5HNU/flyoob, Platinen HW 2.2/2.3/3.1) und F V3 (Sysjoint): Textprotokoll,
    # "info" nennt "NanoVNA-F" bzw. "NanoVNA-F_V3" (so erkennt sie auch NanoVNA-Saver). Ungeprueft.
    Profil("nanovna_f", "NanoVNA-F", ((0x0483, 0x5740),), "text",
           50e3, 1.5e9, (101, 101), None, True, True, False),
    Profil("nanovna_f_v3", _t("NanoVNA-F V3"), ((0x0483, 0x5740),), "text",
           1e6, 6e9, (11, 801), None, True, True, False),
    Profil("sv6301a", _t("Sysjoint SV6301A"), ((0x0483, 0x5740),), "text",
           1e6, 6.3e9, (101, 1001), None, True, True, False),
    Profil("sv4401a", _t("Sysjoint SV4401A"), ((0x0483, 0x5740),), "text",
           50e3, 4.4e9, (101, 1001), None, True, True, True),
    Profil("nanovna_h4", "NanoVNA-H4", ((0x0483, 0x5740),), "text",
           50e3, 1.5e9, (11, 401), (480, 320), True, True, True),
    Profil("nanovna_h", "NanoVNA-H", ((0x0483, 0x5740),), "text",
           50e3, 1.5e9, (11, 401), None, True, True, False),
    Profil("nanovna", _t("NanoVNA / NanoVNA-H (Textprotokoll)"), ((0x0483, 0x5740),), "text",
           50e3, 900e6, (101, 101), None, True, True, False),
)

PROFIL = {p.key: p for p in PROFILE}


@dataclass
class Erkennung:
    stufe: str
    kandidaten: tuple   # Profile, die in Frage kommen
    grund: str

    @property
    def profil(self):
        """Das Profil nur bei SICHER; sonst None (dann ist die manuelle Wahl noetig)."""
        return self.kandidaten[0] if self.stufe == SICHER and len(self.kandidaten) == 1 else None


# Schluessel = Name der Geraeteklasse von NanoVNA-Saver (vna.name), die sie aus "info" waehlt
MODELL = {"SV4401A": "sv4401a", "SV6301A": "sv6301a",
          "NanoVNA-F_V2": "nanovna_f_v2", "NanoVNA_F_V2": "nanovna_f_v2", "F_V2": "nanovna_f_v2",
          "NanoVNA-F_V3": "nanovna_f_v3", "NanoVNA-F": "nanovna_f",
          "NanoVNA-H4": "nanovna_h4", "NanoVNA-H": "nanovna_h", "SimpleVNA H": "nanovna_h"}


V2_PLATINE = {0: "nanovna_v2", 1: "nanovna_v2", 2: "nanovna_v2", 3: "nanovna_v2plus", 4: "nanovna_v2plus4"}


def _binaer(kennung):
    """Geraete mit Binaerprotokoll (04B4:0008) anhand der Register 0xF0 bis 0xF4 (core.Device.identity()).
    None: Register nicht lesbar, dann entscheidet der Rest von erkenne()."""
    if not kennung or kennung.get("Bauart") != 2 or "FW-Haupt" not in kennung:
        return None
    haupt, platine = kennung["FW-Haupt"], kennung.get("Hardware")
    if haupt == 0xFF:
        return Erkennung(UNBEKANNT, (), _t("Das Gerät ist im Bootloader (Firmware-Update-Modus). Aus- und wieder "
                                        "einschalten, dann normal verbinden."))
    if haupt == 1:  # Firmware des NanoVNA V2 (NanoRFE, DiSlord)
        if platine in V2_PLATINE:
            return Erkennung(SICHER, (PROFIL[V2_PLATINE[platine]],),
                             _t('Das Gerät meldet sich als NanoVNA V2 (Platine {0}).').format(platine))
        return Erkennung(WAHRSCHEINLICH, tuple(PROFIL[k] for k in ("nanovna_v2", "nanovna_v2plus", "nanovna_v2plus4")),
                         _t('NanoVNA-V2-Firmware, aber unbekannte Platine {0}.').format(platine))
    # LiteVNA (Hersteller- und SimpleVNA-Firmware melden Hauptversion 2): 62, 64 und 67 nicht zu trennen
    return Erkennung(WAHRSCHEINLICH, tuple(PROFIL[k] for k in ("litevna64", "litevna67", "litevna62")),
                     _t("LiteVNA 62, 64 und 67 melden sich gleich."))


def erkenne(vid, pid, firmware_text="", modell="", kennung=None, plattform=""):
    """Erkennung aus USB-Kennung, (falls schon gelesen) Versionstext der Firmware und bei Binaergeraeten den
    Kennungsregistern. LiteVNA 62, 64 und 67 sind nie sicher zu trennen, deshalb gibt es fuer sie nur
    WAHRSCHEINLICH, ausser unsere eigene Firmware nennt ausdruecklich "LiteVNA 64"."""
    if modell in MODELL and (vid, pid) in PROFIL[MODELL[modell]].usb:  # das Geraet nennt sich selbst (Text von "info"), von NanoVNA-Saver gelesen; passt die USB-Kennung nicht dazu, gilt es nicht als sicher
        return Erkennung(SICHER, (PROFIL[MODELL[modell]],), _t('Das Gerät meldet sich als {0}.').format(modell))
    treffer = tuple(p for p in PROFILE if (vid, pid) in p.usb)
    if treffer and (vid, pid) == (0x0483, 0x5740) and "STM32F072" in (plattform or ""):
        # Eigener Bau der DiSlord-Firmware (Board: NanoVNA): der Chip STM32F072 gehoert nur zum NanoVNA-H
        return Erkennung(WAHRSCHEINLICH, (PROFIL["nanovna_h"],),
                         _t("Der Chip ist ein STM32F072, das passt zum NanoVNA-H. Die Firmware nennt die Platine aber nur „NanoVNA“."))
    if not treffer:
        return Erkennung(UNBEKANNT, (), _t('USB-Kennung {0:04X}:{1:04X} ist uns nicht bekannt.').format(vid, pid))
    text = firmware_text or ""
    if "for LiteVNA 64" in text:
        if text.lstrip("0123456789 ").startswith("DipStick"):  # vor dem Text steht ein Protokollbyte, z. B. "2DipStick ..."  # fremde Firmware (DipStick): Geraet stimmt, aber es ist nicht unsere Firmware
            return Erkennung(SICHER, (PROFIL["litevna64"],), _t("Die DipStick-Firmware meldet sich als LiteVNA 64."))
        return Erkennung(SICHER, (PROFIL["litevna64"],), _t("Unsere Firmware meldet sich als LiteVNA 64."))
    if (vid, pid) == (0x04B4, 0x0008):
        binaer = _binaer(kennung)
        if binaer is not None:
            return binaer
    if len(treffer) == 1:
        return Erkennung(SICHER, treffer, _t("USB-Kennung passt zu genau einem Gerät."))
    return Erkennung(WAHRSCHEINLICH, treffer,
                     _t("Die USB-Kennung passt zu mehreren Geräten: ") + ", ".join(p.name for p in treffer) + ".")


def flashen_erlaubt(erkennung, bestaetigt=False):
    """Firmware aufspielen nur, wenn der LiteVNA 64 in Frage kommt UND der Nutzer ausdruecklich
    bestaetigt, dass es ein 64 ist (nicht 67). Textprotokoll-Geraete: nie."""
    if not any(p.firmware_flash for p in erkennung.kandidaten):
        return False
    return erkennung.profil is not None or bool(bestaetigt)
