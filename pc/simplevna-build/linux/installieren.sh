#!/bin/sh
# SimpleVNA unter Linux einrichten: fehlende Systembibliotheken, USB-Zugriff auf den
# LiteVNA 64 und Eintrag im Startmenue.  Aufruf im entpackten Ordner:  sudo ./installieren.sh
set -e
DIR=$(cd "$(dirname "$0")" && pwd)
# Meldungen deutsch, wenn die Systemsprache deutsch ist, sonst englisch
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in de*) DE=1 ;; *) DE=0 ;; esac
msg() { if [ "$DE" = 1 ]; then echo "$1"; else echo "$2"; fi; }
if [ "$(id -u)" != "0" ]; then
    msg "Bitte mit sudo starten:  sudo ./installieren.sh" "Please run with sudo:  sudo ./installieren.sh"
    exit 1
fi

# Qt braucht unter X11 einige xcb-Bibliotheken, die nicht jede Installation mitbringt.
if command -v apt-get >/dev/null; then
    apt-get install -y libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
        libxcb-render-util0 libxcb-xkb1 libxkbcommon-x11-0 || msg "Hinweis: Bibliotheken nicht installiert." "Note: libraries were not installed."
elif command -v dnf >/dev/null; then
    dnf install -y xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm \
        libxkbcommon-x11 || msg "Hinweis: Bibliotheken nicht installiert." "Note: libraries were not installed."
else
    msg "Hinweis: Startet SimpleVNA nicht, fehlen evtl. xcb-cursor und xkbcommon-x11." "Note: if SimpleVNA does not start, xcb-cursor and xkbcommon-x11 may be missing."
fi

rm -f /etc/udev/rules.d/60-easyvna.rules   # alter Dateiname bis 1.19
install -m 644 "$DIR/60-simplevna.rules" /etc/udev/rules.d/60-simplevna.rules
udevadm control --reload-rules
udevadm trigger --subsystem-match=tty || true

rm -f /usr/share/applications/easy-vna.desktop   # alter Name bis 1.12
cat > /usr/share/applications/simplevna.desktop <<DESK
[Desktop Entry]
Type=Application
Name=SimpleVNA
Comment=Antennen, Kabel und Filter messen (LiteVNA 64, NanoVNA-H4, F V2)
Comment[en]=Measure antennas, cables and filters (LiteVNA 64, NanoVNA-H4, F V2)
Exec="$DIR/SimpleVNA"
Icon=$DIR/simplevna.png
Terminal=false
Categories=Science;Electronics;
DESK

# Verknuepfung auf dem Schreibtisch des Nutzers, der sudo aufgerufen hat
if [ -n "$SUDO_USER" ]; then
    HOMEDIR=$(getent passwd "$SUDO_USER" | cut -d: -f6)
    for D in "$HOMEDIR/Desktop" "$HOMEDIR/Schreibtisch"; do
        if [ -d "$D" ]; then
            install -o "$SUDO_USER" -m 755 /usr/share/applications/simplevna.desktop "$D/SimpleVNA.desktop"
            sudo -u "$SUDO_USER" gio set "$D/SimpleVNA.desktop" metadata::trusted true 2>/dev/null || true
        fi
    done
fi
msg "Fertig. Das Geraet einmal abziehen und wieder einstecken. SimpleVNA steht jetzt im Startmenue und auf dem Schreibtisch." "Done. Unplug the device once and plug it in again. SimpleVNA is now in the start menu and on the desktop."
