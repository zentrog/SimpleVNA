#!/bin/bash
# Baut dfu-util 0.11 mit eigener libusb 1.0.27 aus dem Quelltext fuer Linux (statisch) und macOS.
# Aufruf: dfu_bauen.sh <Zielordner>   Ergebnis: dfu-util, dfu-util-COPYING.txt, libusb-COPYING.txt, LIESMICH.txt
# Die Quelltexte werden gegen feste Pruefsummen geprueft. Windows nutzt weiter die Dateien in werkzeug/.
set -euo pipefail
ZIEL="$(mkdir -p "$1" && cd "$1" && pwd)"
ARB="$(mktemp -d)"
cd "$ARB"
LIBUSB_SHA=ffaa41d741a8a3bee244ac8e54a72ea05bf2879663c098c82fc5757853441575
DFU_SHA=b4b53ba21a82ef7e3d4c47df2952adf5fa494f499b6b0b57c58c5d04ae8ff19e
curl -fsSL --retry 3 -o libusb.tar.bz2 https://github.com/libusb/libusb/releases/download/v1.0.27/libusb-1.0.27.tar.bz2
curl -fsSL --retry 3 -o dfu-util.tar.gz https://dfu-util.sourceforge.net/releases/dfu-util-0.11.tar.gz
pruefen() { if command -v sha256sum >/dev/null; then echo "$1  $2" | sha256sum -c -; else echo "$1  $2" | shasum -a 256 -c -; fi; }
pruefen "$LIBUSB_SHA" libusb.tar.bz2
pruefen "$DFU_SHA" dfu-util.tar.gz
tar xf libusb.tar.bz2
tar xf dfu-util.tar.gz
P="$ARB/inst"
JOBS="$( (nproc 2>/dev/null || sysctl -n hw.ncpu) )"
CONF_LIBUSB="--prefix=$P --enable-static --disable-shared"
LDF=""
if [ "$(uname -s)" = "Linux" ]; then
  CONF_LIBUSB="$CONF_LIBUSB --disable-udev"   # ohne libudev-Abhaengigkeit, damit die Datei ueberall laeuft
  LDF="-static"
elif [ "$(uname -s)" = "Darwin" ]; then
  LDF="-framework CoreFoundation -framework IOKit -framework Security"   # neuere macOS-Runner binden die Rahmen sonst nicht von selbst ein
fi
(cd libusb-1.0.27 && ./configure $CONF_LIBUSB >/dev/null && make -j"$JOBS" >/dev/null && make install >/dev/null)
(cd dfu-util-0.11 && PKG_CONFIG_PATH="$P/lib/pkgconfig" ./configure --prefix="$P" LDFLAGS="$LDF" >/dev/null && make -j"$JOBS" >/dev/null)
cp dfu-util-0.11/src/dfu-util "$ZIEL/dfu-util"
strip "$ZIEL/dfu-util" 2>/dev/null || true
chmod 755 "$ZIEL/dfu-util"
cp dfu-util-0.11/COPYING "$ZIEL/dfu-util-COPYING.txt"
cp libusb-1.0.27/COPYING "$ZIEL/libusb-COPYING.txt"
cat > "$ZIEL/LIESMICH.txt" <<'EOF'
dfu-util 0.11 (GPL-2.0, https://dfu-util.sourceforge.net/) mit libusb 1.0.27 (LGPL-2.1, https://libusb.info/).

Unveraendert aus den Original-Quelltexten gebaut (dfu-util-0.11.tar.gz, libusb-1.0.27.tar.bz2), nur beigelegt, damit
SimpleVNA den NanoVNA-H4 sichern und aktualisieren kann. Das Bauskript liegt im Quelltext von SimpleVNA
(pc/simplevna-build/dfu_bauen.sh). Lizenztexte: dfu-util-COPYING.txt, libusb-COPYING.txt. Den Quellcode gibt es unter den Adressen oben.
EOF
"$ZIEL/dfu-util" --version | head -1
rm -rf "$ARB"
echo "dfu-util fertig in $ZIEL"
