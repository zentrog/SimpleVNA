#!/bin/sh
# SimpleVNA H (STM32F072, Cortex-M0): nur arm-none-eabi-gcc noetig.   sh build.sh  ->  build/SimpleVNA_H.bin
set -e
cd "$(dirname "$0")"
CROSS=${CROSS:-arm-none-eabi-}
mkdir -p build
${CROSS}gcc -mcpu=cortex-m0 -mthumb -Os -ffunction-sections -fdata-sections -ffreestanding -fno-builtin -Wall -Wextra \
  -nostdlib -Wl,--gc-sections -Wl,-Map=build/SimpleVNA_H.map -T link.ld start.c main.c lcd.c usb.c i2c.c si5351.c aic.c vna.c input.c flash.c kal.c ui.c -lgcc -o build/SimpleVNA_H.elf
${CROSS}objcopy -O binary build/SimpleVNA_H.elf build/SimpleVNA_H.bin
${CROSS}size build/SimpleVNA_H.elf
