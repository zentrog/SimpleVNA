#!/bin/sh
# VERSUCH Rev.C (GD32 Cortex-M3, 64 KB RAM): SimpleVNA fuer den NanoVNA-F V2 Rev.C. Braucht nur arm-none-eabi-gcc.
#   sh build.sh          ->  build/SimpleVNA_FV2-$VERSION-DE.bin
#   DT_LANG=en sh build.sh  ->  englische Fassung
set -e
cd "$(dirname "$0")"
VERSION=${SV_VERSION:-V0.3}
CROSS=${CROSS:-arm-none-eabi-}
LANGDEF=-DDT_LANG_DE; SUF=-DE
if [ "${DT_LANG:-de}" != de ]; then LANGDEF=; SUF=; fi
OUT=build/SimpleVNA_FV2-RevC-$VERSION$SUF
CPU="-mcpu=cortex-m3 -mthumb"
COMMON="$CPU $LANGDEF -O2 -ffunction-sections -fdata-sections -fsingle-precision-constant -fno-strict-aliasing -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-unused-variable -std=gnu11"
HW="$COMMON -DSV_VERSION=\"${VERSION#V}\" -DDT_V2 -DDT_FV2 -DDT_FV2_REVC -DDT_SCALE2=3 -I. -I../NANOVNA_F_V2 -I../../vna_modules"
DT="$COMMON -DDT_V2 -DDT_FV2_REVC -DDT_SV_FV2 -DDT_LITEVNA -DDT_FREQ64 -DDT_HOST_PORT_ARROW -DDT_SCALE2=3 -include svconf.h -DDT_BUILD=\"$VERSION\" -DP2_POINTS=51 -DDT_SD_PERFILE=2 -I. -I../NANOVNA_F_V2 -I../../vna_modules"
mkdir -p build
OBJS=
for f in hw rf startup usb console; do ${CROSS}gcc $HW -DSV_HOST -c ../NANOVNA_F_V2/$f.c -o build/$f.o; OBJS="$OBJS build/$f.o"; done
for f in board_fv2 p2fv2 dipstick dt_fonts_x15; do ${CROSS}gcc $DT -c $f.c -o build/$f.o; OBJS="$OBJS build/$f.o"; done
for f in dt_screens dt_gfx; do ${CROSS}gcc $DT -c ../../vna_modules/$f.c -o build/$f.o; OBJS="$OBJS build/$f.o"; done
${CROSS}gcc $CPU -T ${LDS:-link_revc_sv.ld} -nostartfiles -Wl,--gc-sections -Wl,-Map=$OUT.map -specs=nano.specs -specs=nosys.specs $OBJS -lm -o $OUT.elf
${CROSS}objcopy -O binary $OUT.elf $OUT.bin
${CROSS}size $OUT.elf
ls -l $OUT.bin
