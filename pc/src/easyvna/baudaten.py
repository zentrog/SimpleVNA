"""Daten fuer den Bau-Assistenten: Ringkerne, Drahtsorten, Baender.

Ferritringe (FT-...): Masse und AL-Werte nach den Tabellen von amidon.de (Seiten "Ferrit-Ringkerne" und
"Permeabilitaet 43 - 68", 17.12.2026). Magnetische Weglaenge le, Querschnitt Ae und Volumen Ve ebenfalls dort.
Das sind Durchschnittswerte des Haendlers. Jeder Ring ist etwas anders, erst das Nachmessen zeigt, was stimmt.

Eisenpulverringe (T-...): Masse und AL nach https://www.qsl.net/ok1dxd/amidon.htm (Amidon-Tabelle),
AL in uH je 100 Windungen, das ist zahlenmaessig dasselbe wie nH je Windung zum Quadrat.
"""
from .i18n import _t

# Name: (Aussendurchmesser, Innendurchmesser, Hoehe in mm, le in cm, Ae in cm2, Ve in cm3, {Material: AL in nH})
FERRITE = {
    "FT-23":   (5.84, 3.05, 1.52, 1.34, 0.021, 0.029, {"43": 188, "61": 24.8, "77": 356}),
    "FT-37":   (9.53, 4.75, 3.18, 2.15, 0.076, 0.163, {"43": 420, "61": 55.3, "77": 796}),
    "FT-50":   (12.7, 7.14, 4.78, 3.02, 0.133, 0.401, {"43": 523, "61": 68.0, "77": 990}),
    "FT-50A":  (12.7, 7.92, 6.35, 3.68, 0.152, 0.559, {"43": 570, "61": 75.0, "77": 1080}),
    "FT-50B":  (12.7, 7.92, 12.7, 3.18, 0.303, 0.963, {"43": 1140, "61": 150.0, "77": 2160}),
    "FT-82":   (20.96, 13.1, 6.35, 5.26, 0.246, 1.290, {"43": 557, "61": 73.3, "77": 1060}),
    "FT-114":  (29.0, 19.05, 7.5, 7.42, 0.375, 2.790, {"43": 603, "61": 79.3, "77": 1140}),
    "FT-140":  (35.6, 22.7, 12.7, 9.02, 0.806, 7.280, {"43": 952, "61": 140.0, "77": 2340}),
    "FT-240":  (61.0, 35.6, 12.7, 14.80, 1.610, 23.900, {"43": 1240, "61": 173.0, "77": 3130}),
}

# Eisenpulver (Mischung 2 = rot, 6 = gelb): Name: (Aussen, Innen, Hoehe in mm, AL in nH)
EISENPULVER = {
    "T-25-2":  (6.48, 3.05, 2.44, 34),
    "T-37-2":  (9.53, 5.21, 3.25, 40),
    "T-44-2":  (11.18, 5.82, 4.04, 52),
    "T-50-2":  (12.7, 7.70, 4.83, 49),
    "T-68-2":  (17.53, 9.40, 4.83, 57),
    "T-80-2":  (20.19, 12.57, 6.35, 55),
    "T-94-2":  (23.93, 14.22, 7.92, 84),
    "T-106-2": (26.92, 19.81, 11.10, 135),
    "T-130-2": (33.02, 24.13, 11.10, 110),
    "T-200-2": (50.80, 31.75, 13.97, 120),
    "T-37-6":  (9.53, 5.21, 3.25, 30),
    "T-50-6":  (12.7, 7.70, 4.83, 46),
    "T-68-6":  (17.53, 9.40, 4.83, 47),
}

# Lackdraht: (Kupfer in mm, Aussen mit Lack in mm, Strom in A bei etwa 3 A je mm2)
DRAHT = (
    (0.4, 0.45, 0.4), (0.5, 0.56, 0.6), (0.6, 0.67, 0.8), (0.8, 0.88, 1.5),
    (1.0, 1.09, 2.4), (1.2, 1.31, 3.4), (1.5, 1.63, 5.3), (2.0, 2.15, 9.4),
)

BAENDER = (
    ("160 m", 1.85e6), ("80 m", 3.65e6), ("60 m", 5.35e6), ("40 m", 7.1e6), ("30 m", 10.12e6),
    ("20 m", 14.2e6), ("17 m", 18.1e6), ("15 m", 21.2e6), ("12 m", 24.94e6), ("10 m", 28.5e6),
    ("6 m", 51.0e6), ("2 m", 145.0e6),
)

# Obere und untere Bandgrenzen fuer Filter (Hz)
BANDGRENZEN = {
    "160 m": (1.81e6, 2.0e6), "80 m": (3.5e6, 3.8e6), "60 m": (5.3e6, 5.41e6), "40 m": (7.0e6, 7.2e6),
    "30 m": (10.1e6, 10.15e6), "20 m": (14.0e6, 14.35e6), "17 m": (18.068e6, 18.168e6),
    "15 m": (21.0e6, 21.45e6), "12 m": (24.89e6, 24.99e6), "10 m": (28.0e6, 29.7e6),
    "6 m": (50.0e6, 52.0e6), "2 m": (144.0e6, 146.0e6),
}

# Sattigungsflussdichte in Gauss bei 10 Oe (Fair-Rite Materialtabelle, 17.12.2026)
B_SAETTIGUNG = {"15": 2700, "31": 3600, "43": 3500, "44": 3000, "46": 2550, "51": 3500, "52": 4200,
                "61": 2500, "73": 4200, "75": 4800, "77": 5100, "78": 4800}

MATERIAL_NAMEN = {
    "43": _t("43 (Nickel-Zink, Allrounder für Mantelwellensperren ab etwa 7 MHz)"),
    "31": _t("31 (Mangan-Zink, stark auf den tiefen Bändern 160 bis 40 m)"),
    "61": _t("61 (Nickel-Zink, erst ab etwa 30 MHz sinnvoll)"),
    "77": _t("77 (Mangan-Zink, nur unter etwa 5 MHz)"),
    "78": _t("78 (Mangan-Zink, nur unter etwa 3 MHz)"),
    "73": _t("73 (Mangan-Zink, tiefe Frequenzen)"),
    "75": _t("75 (Mangan-Zink, nur Langwelle und 160 m)"),
    "15": _t("15 (Mangan-Zink, tiefe Bänder)"),
    "44": _t("44 (Nickel-Zink, ab etwa 10 MHz)"),
    "46": _t("46 (Nickel-Zink, ab etwa 10 MHz)"),
    "51": _t("51 (Nickel-Zink, ab etwa 25 MHz)"),
    "52": _t("52 (Nickel-Zink, ab etwa 25 MHz)"),
}

LEITENDE = {"15", "31", "73", "75", "77", "78"}   # Mangan-Zink: Wicklung isolieren

C0 = 299_792_458.0
