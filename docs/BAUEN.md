# Selbst bauen

| Ordner | Inhalt |
|---|---|
| `firmware/` | Gerätesoftware: LiteVNA 64 (`LITEVNA64`), NanoVNA-F V2 (`F-V2`, baut `bauen.py` mit; die fertige Datei liegt in `firmware/F-V2` und kommt in alle Pakete), H4 (`H4`, fertige Datei im Repo) |
| `pc/src/easyvna/` | Windows-Programm |
| `pc/src/NanoVNASaver/` | Geräteansteuerung aus NanoVNA-Saver |
| `pc/easy-vna-build/` | Verpacken und Installationsprogramm |

## Voraussetzungen (Windows, 64 Bit)

- ARM GNU Toolchain 14.2 rel1 und Git Bash
- Python 3.12 und Inno Setup 6

```
py -3.12 -m venv .venv
.venv\Scripts\pip install pyside6==6.12.1 numpy==2.5.5 scipy==1.18.1 pyserial==3.5 pyinstaller==6.22.3 pefile
```

## Bauen

```
.venv\Scripts\python bauen.py              alles, Ergebnis in ausgabe\
.venv\Scripts\python bauen.py firmware     nur die Firmware
.venv\Scripts\python bauen.py flash COM13  bauen, Trockenlauf, nach Rückfrage flashen
```

Für `bauen.py` ohne Zusatz muss `bibliotheksquellen/SimpleVNA-Bibliotheksquellen.zip` vorhanden sein
(Quelltext zu Qt und PySide, liegt jedem Release bei).

## Classic-Fassung für Windows 7, 8, 8.1

Eigene Python-Umgebung mit Python 3.8 (z. B. das NuGet-Paket `python` 3.8.10) und:

```
python -m pip install PySide2==5.15.2.1 numpy==1.24.4 scipy==1.10.1 pyserial certifi pyinstaller==5.13.2
python bauen_classic.py
```

Vorher `bauen.py` laufen lassen. `MODERN_STAGE=<Pfad>\pc\easy-vna-build\stage-<Version>` zeigt auf die normale Fassung. `bauen_classic.py` führt die Tests, baut Classic mit PyInstaller
und macht daraus **einen gemeinsamen** `SimpleVNA-Setup-….exe` in `ausgabe-classic/`, der beide Fassungen enthält (Windows 10 ab 1809 und 11: normal,
sonst Classic). Dieser Installer ersetzt bei der Veröffentlichung den bisherigen aus `ausgabe/`. Mit `--test` entsteht ein Probe-Installer mit eigener
Kennung (`SimpleVNA-Setup-….-test.exe`), der eine vorhandene Installation nicht anfasst; Aufruf mit `/CURRENTUSER`, in PowerShell starten. Der Quelltext ist derselbe wie bei der normalen Fassung; `pc/classic/PySide6/` übersetzt nur die Qt-Namen
auf Qt 5 und kommt nie in die normale Fassung. Die Firmwaredateien nimmt das Skript aus dem Ordner `ausgabe/` der normalen
Fassung (`FIRMWARE_ORDNER`). Die Windows-10-SDK-Dateien für die C-Laufzeit (`UCRT_ORDNER`) werden mitgepackt.
Neue Schreibweisen ab Python 3.9 gehören nicht in den Quelltext; `vermin --target=3.8-` zeigt sie an.

## Linux-Paket (Beta)

Auf einem Linux-Rechner (x86_64, getestet Ubuntu 26.04, Python 3.14) mit der Firmware aus `ausgabe/`
und ihrer `SHA256SUMS.txt` daneben:

```
python3 -m venv venv
venv/bin/pip install pyside6-essentials==6.12.1 numpy==2.5.5 scipy==1.18.1 pyserial==3.5 pyinstaller==6.22.3
cd pc/easy-vna-build
../../venv/bin/python paket_linux.py <Pfad>/SimpleVNA_LiteVNA64-V….bin
```

Ergebnis: `pc/easy-vna-build/ausgabe/SimpleVNA-<Version>-Linux-x86_64.tar.gz`. Der Pakettest läuft dabei
ohne Fenster mit. Die Datei kommt mit ins Release und in dessen `SHA256SUMS.txt`.

## Pakete für Linux (x86_64, ARM64) und macOS über GitHub

Der Ablauf `.github/workflows/pakete.yml` baut `paket_linux.py` auf einem x86_64- und einem ARM64-Rechner
(Raspberry Pi 4/5, 64 Bit) und `paket_mac.py` auf einem Mac. Starten: auf GitHub unter **Actions → Pakete
bauen → Run workflow**, dabei den Release-Tag angeben, aus dem die fertige Firmware geholt wird. Die Pakete
liegen danach am Lauf als Artifacts. Veröffentlicht wird nichts von selbst: zum Release hängst du sie von
Hand an und nimmst sie in `SHA256SUMS.txt` auf.

Die Linux-Pakete entstehen unter Ubuntu 24.04 und laufen deshalb ab dieser Version oder neuer.

## Regel: alle Systeme gemeinsam pflegen

Jede Änderung, jeder Fehlerfix und jedes Feature am PC-Programm wird für **Windows, Linux und Mac (Beta)**
und **Raspberry Pi (Beta, ab Pi 4, nur 64 Bit; Pi 3B und 32 Bit werden nicht unterstützt)**
umgesetzt, gebaut und gepflegt, nie nur für ein System. Geht etwas auf einem System nicht, steht das in
Anleitung und `CHANGELOG.md`. Ein Release enthält alle verfügbaren Pakete mit gleicher Versionsnummer und
gemeinsamer `SHA256SUMS.txt`. Vor dem Release wird das Linux-Paket am Linux-Rechner getestet.

## Veröffentlichen

Versionsnummer in `pc/src/easyvna/meta.py`, `pc/easy-vna-build/easyvna.iss` und `version.txt` setzen, `CHANGELOG.md`
umbenennen („Nächste Version“ wird zur Versionsüberschrift), mit `bauen.py` Firmware und Windows-Paket bauen. Dann:

1. Stand nach `main` schieben (nur Fast-Forward, kein Force-Push). Das aktualisiert auch die Webseite.
2. Ein **Entwurf** (Draft) mit dem Tag `vX.Y` anlegen und aus `ausgabe/` den Installer, die Firmware (`.bin`), `SHA256SUMS.txt`
   und die Bibliotheksquellen anhängen. Achtung: Wird ein Entwurf per API geändert, springt sein Tag auf „untagged“ zurück;
   `tag_name` immer mit angeben und Dateien erst danach hochladen.
3. Den Ablauf „Pakete bauen“ (Actions) mit `firmware_tag=vX.Y` starten. Er holt die Firmware aus dem Entwurf und baut Linux
   (x86_64 und ARM64, also auch Raspberry Pi) und Mac. Die Pakete aus dem Lauf herunterladen und zum Entwurf hochladen.
4. `SHA256SUMS.txt` um die neuen Pakete ergänzen, hochladen, den Entwurf veröffentlichen („Latest“).
5. Firmware zusätzlich als eigenes Release `fw-lite64-vX.Y` anlegen (nur `.bin` und deren Prüfsumme).
6. **Spiegel und Signatur (Pflicht, jedes Release):** `python pc/easy-vna-build/signieren.py veroeffentlichen` (am PC des
   Herausgebers, braucht den Schlüssel in `eigene-daten/` und `gh`). Das baut den signierten Spiegel, hängt
   `SHA256SUMS.txt.sig` an das GitHub-Release, lädt den Spiegel per FTPS nach `do1anb.de/simplevna/update/` und prüft live.
   Danach `python pc/easy-vna-build/signieren.py kontrolle`: muss „ALLES GLEICH“ melden. Ohne diesen Schritt kann ein Rechner
   mit Zertifikatsproblemen bei GitHub nicht aktualisieren. Das gilt gleich für Windows, Linux, Pi und Mac.
7. Prüfen: Update-Prüfung im Programm gegen das echte Release (auch mit gesperrtem GitHub: Spiegel muss einspringen), Webseite im Browser.

## Regel: die Download-Seite mitpflegen

Die Download-Seite (`docs/index.html`, online unter https://zentrog.github.io/SimpleVNA/) ist das Gesicht des Projekts
und muss bei **jeder** Veroeffentlichung mitgepflegt werden, genauso wie README und CHANGELOG.

Was von allein stimmt: Die Download-Knoepfe holen sich die neueste Version und die passenden Dateien per GitHub-Schnittstelle.
Das klappt aber nur, wenn die Dateinamen der Pakete stimmen:
`SimpleVNA-Setup-<v>.exe`, `SimpleVNA-<v>-Linux-amd64.deb`, `SimpleVNA-<v>-Linux-arm64.deb`,
`SimpleVNA-<v>-Linux-x86_64.tar.gz`, `SimpleVNA-<v>-Linux-aarch64.tar.gz`, `SimpleVNA-<v>-macOS-arm64.zip`.
Aendert sich ein Name oder kommt ein System dazu, die Muster im Skript am Ende der Seite (`SYS`) und die Karten anpassen.

Was von Hand nachzuziehen ist (vor jedem Release pruefen):
1. Screenshots in `docs/bilder/` neu aufnehmen, wenn sich die Oberflaeche sichtbar geaendert hat (und die Versionsnummer darauf stimmt).
2. Liste "Was SimpleVNA kann" und Texte bei neuen Funktionen ergaenzen.
3. FAQ "Welche VNAs funktionieren?": neue Geraete eintragen, Beta-Status aendern, wenn ein Geraet bestaetigt ist.
4. Systemanforderungen und Plattform-Status (Beta/geprueft) wie in README und INSTALLATION.
5. Nach dem Push 2 bis 5 Minuten warten, dann die Seite im Browser ansehen (Strg+F5). Nicht mehrfach schnell hintereinander pushen,
   sonst bricht GitHub fruehere Bauläufe ab. `docs/.nojekyll` muss bleiben.

Beginnerfreundlich bleiben: keine Fachbegriffe ohne Erklaerung, auf einer Webseite wird nur geklickt (nicht "doppelklicken").
  
- Release-Checkliste: Geraetetabelle pruefen und aktualisieren (docs\GERAETE.md und Abschnitt Welches Geraet in docs\index.html): Geraet, Firmware-Stand, Status (Geprueft / Laeuft laut Rueckmeldung / Beta / Geht nicht), Einschraenkungen, eigene Firmware moeglich. 
