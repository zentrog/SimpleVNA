/* SimpleVNA fuer den NanoVNA-F V2 Rev.C (64 KB RAM).
 *   0x08000000  64 KB   Hersteller-Ladeprogramm (nie beruehrt)
 *   0x08010000  224 KB  das Programm (dieses Abbild)
 *   0x08048000  223 KB  Einstellungen, Kalibrierungen (LV_FLASH_BASE..LV_FLASH_END in board.h), Besitzertext auf der letzten Seite */
MEMORY {
  FLASH (rx)  : ORIGIN = 0x08010000, LENGTH = 224K
  RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 64K
}
_estack = ORIGIN(RAM) + LENGTH(RAM);
SECTIONS {
  .isr_vector : { KEEP(*(.isr_vector)) } > FLASH
  .text : { *(.text*) *(.rodata*) . = ALIGN(4); } > FLASH
  _sidata = LOADADDR(.data);
  .data : { _sdata = .; *(.data*) . = ALIGN(4); _edata = .; } > RAM AT > FLASH
  .bss  : { _sbss = .; *(.bss*) *(COMMON) . = ALIGN(4); _ebss = .; } > RAM
}
ASSERT(_estack - _ebss >= 6K, "less than 6 KB left for the stack")

