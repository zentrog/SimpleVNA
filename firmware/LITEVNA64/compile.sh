#!/bin/sh
# DipStick for the LiteVNA 64. Needs only arm-none-eabi-gcc (set CROSS to its prefix if it is not on the PATH).
#   sh compile.sh          ->  build/SimpleVNA_LiteVNA64-$VERSION[-DE].bin (192 MHz, Energie Normal/Eco)
#   sh compile.sh slow     ->  the same with a fixed 48 MHz core (fallback)
#   sh compile.sh info     ->  build/LiteVNA64_Info.bin: writes nothing; shows option bytes and bootloader facts (stack at 224 KB)
#   sh compile.sh hiram    ->  build/SimpleVNA_LiteVNA64-$VERSION-224K.bin: LAB ONLY, RAM 224 KB instead of 96 KB (only for units whose EOPB0 is 0xFE; crashes on 96 KB units)
#   sh compile.sh eraser   ->  build/LiteVNA64_Eraser.bin: only clears DipStick's saved data (before going back to stock)
# Works in any POSIX shell, Git Bash on Windows included; `make` runs the same script.
set -e
cd "$(dirname "$0")"
VERSION=V2.3
CROSS=${CROSS:-arm-none-eabi-}
OUT=build/SimpleVNA_LiteVNA64-$VERSION
# Sprache: deutsch ist Vorgabe, "DT_LANG=en sh compile.sh" baut die englische Fassung
LANGDEF=
if [ "${DT_LANG:-de}" = de ]; then LANGDEF=-DDT_LANG_DE; SUF=-DE; else SUF=; fi
OUT=$OUT$SUF
# Ordner gleich anlegen: die ADAPT-Zeilen weiter unten schreiben schon vorher in build/ (sonst Abbruch "build/link_hiram.ld: No such file")
mkdir -p build
CPU="-mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard"
COMMON="$CPU $LANGDEF -O2 -ffunction-sections -fdata-sections -fsingle-precision-constant -Wall -Wextra -DPOINTS_MAX=${PTS:-161} -DP2_POINTS=${PTS:-161}"
# AetherVNA's files: as its own Makefile builds them
AETHER="$COMMON -ffreestanding -fno-builtin -Werror -DGIT_VERSION=\"simplevna\""
# DipStick's files: as the NanoVNA-F V2 port builds them
DT="$COMMON -fno-strict-aliasing -Wno-unused-parameter -Wno-unused-function -Wno-unused-variable -std=gnu11 \
    -DDT_V2 -DDT_LITEVNA -DDT_FREQ64 -DDT_HOST_PORT_ARROW -DDT_BUILD=\"$VERSION\" -I. -I.. -I../vna_modules"
if [ "$1" = eraser ]; then OUT=build/LiteVNA64_Eraser$SUF; DT="$DT -DLV_ERASE_ONLY"; fi
# Normal: core 192 MHz with "Energie: Normal / Eco" (Eco = 48 MHz); "sh compile.sh slow" builds the old fixed 48 MHz
if [ "$1" = slow ]; then OUT=build/SimpleVNA_LiteVNA64-$VERSION-48MHz$SUF; else AETHER="$AETHER -DLV_FAST"; DT="$DT -DLV_FAST"; if [ -n "$ADAPT" ]; then AETHER="$AETHER -DLV_ADAPT_RAM $EXTRA"; DT="$DT -DLV_ADAPT_RAM"; echo "ASSERT(_end_static <= 0x20015000, \"adaptive image: static RAM must leave 12 KB below 96 KB\")" >> build/link_hiram.ld; OUT=build/SimpleVNA_LiteVNA64-$VERSION-ADAPT$SUF; fi; fi
LD=link.ld
if [ "$1" = info ]; then OUT=build/LiteVNA64_Info$SUF; DT="$DT -DLV_INFO_ONLY"; mkdir -p build; sed "s/LENGTH = 96K/LENGTH = 224K/" link.ld > build/link_info.ld; LD=build/link_info.ld; fi
if [ "$1" = hiram ]; then OUT=build/SimpleVNA_LiteVNA64-$VERSION-224K-P${PTS:-161}$SUF; mkdir -p build; sed "s/LENGTH = 96K/LENGTH = 224K/" link.ld > build/link_hiram.ld; LD=build/link_hiram.ld; AETHER="$AETHER -DLV_FAST"; DT="$DT -DLV_FAST"; if [ -n "$ADAPT" ]; then AETHER="$AETHER -DLV_ADAPT_RAM $EXTRA"; DT="$DT -DLV_ADAPT_RAM"; echo "ASSERT(_end_static <= 0x20015000, \"adaptive image: static RAM must leave 12 KB below 96 KB\")" >> build/link_hiram.ld; OUT=build/SimpleVNA_LiteVNA64-$VERSION-ADAPT$SUF; fi; fi
mkdir -p build
OBJS=
for f in main gpio usb vna lcd font5x7 sd rtc; do
  ${CROSS}gcc $AETHER -c aether/$f.c -o build/$f.o; OBJS="$OBJS build/$f.o"
done
for f in board port2 pc console dipstick; do
  ${CROSS}gcc $DT -c $f.c -o build/$f.o; OBJS="$OBJS build/$f.o"
done
for f in dt_screens dt_gfx dt_fonts dt_fonts_de; do
  ${CROSS}gcc $DT -c ../vna_modules/$f.c -o build/$f.o; OBJS="$OBJS build/$f.o"
done
${CROSS}gcc $CPU -T $LD -nostartfiles -Wl,--gc-sections -Wl,-Map=$OUT.map -specs=nano.specs -specs=nosys.specs -o $OUT.elf $OBJS -lm
${CROSS}objcopy -O binary $OUT.elf $OUT.bin
${CROSS}size $OUT.elf
