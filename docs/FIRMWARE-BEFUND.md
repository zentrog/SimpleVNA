# Befund: erste Fassung der Original-Firmware 1.4.10 startete nicht auf HW 64-0.3.1

Stand: 17.12.2026, Nachtrag 20.12.2026

> **Nachtrag 20.12.2026:** Der Hersteller hat inzwischen eine überarbeitete 1.4.10 herausgegeben (stabilere Taktstart-Routine). Sie läuft auf unserem Gerät mit HW 64-0.3.1. Die Rückkehr zu den Hersteller-Versionen 1.2, 1.3.07 und 1.4.10 ist dort geprüft. Wer zur Original-Firmware zurück will, nimmt die aktuelle Fassung vom Hersteller. Der Befund unten beschreibt die erste Fassung und bleibt als Nachweis stehen.

## Kurz gesagt

Auf unserem LiteVNA 64 (Hardware 64-0.3.1) blieb die erste Fassung der Original-Firmware 1.4.10
dunkel: kein Bild, kein USB. Das war schon so, bevor je eine fremde
Firmware auf dem Gerät war (Versuch vom 27.10.2026). SimpleVNA ist nicht die Ursache.

## Was auf diesem Gerät läuft

| Firmware | CPU-Takt | Ergebnis |
|---|---|---|
| Original 1.2 (Build 28.02.2022) | 192 MHz | läuft |
| DiSlord 1.3.39 | 240 MHz | läuft |
| SimpleVNA 1.4 | 48 MHz | läuft |
| Original 1.4.10, erste Fassung | 264 MHz | startet nicht |
| 1.4.10, Testkopie mit 240 MHz | 240 MHz | startet |

## Ursache

Die erste Fassung der 1.4.10 stellt den Prozessor (AT32F403A) auf 264 MHz. Laut Datenblatt sind höchstens
240 MHz erlaubt. Manche Geräte verkraften das offenbar, unseres nicht.

- Register CRM_CFG: `0xA8972501` (264 MHz), im Test `0xA88F2501` (240 MHz)
- Geändertes Byte bei Dateiposition `0x8AFA`: `0x97` wird `0x8F`
- Die Taktwerte sind aus dem Programmcode gelesen und auf den Quarz zurückgerechnet.

Die Testkopie dient nur dem Nachweis. Ihr Zeitverhalten passt nicht mehr zum Programm, deshalb
damit **nicht messen** und sie **nicht weitergeben**.

## Grenzen

An **zwei** Geräten mit HW 64-0.3.1 bestätigt: an unserem und an dem von eriksalo (17.12.2026,
DipStick #150). Andere Hardware-Stände und die Messgenauigkeit der Testkopie sind nicht geprüft.

## Zurück, wenn der Bildschirm schwarz bleibt

Der Bootloader bleibt erhalten. Gerät ausschalten, Multifunktionstaster gedrückt halten,
einschalten, dann eine funktionierende Firmware aufspielen.

## Gemeldet an

- Zeenko (mail@zeenko.tech), mit der Frage, ob eine ältere Original-Version mitgeliefert werden darf
- <https://github.com/HamRadioDude/NanoVNA-DipStick/pull/150#issuecomment-7818715506>
