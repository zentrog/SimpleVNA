/* NanoVNA-F V2 Rev.C (GigaDevice Cortex-M3: 512 KB flash, 64 KB RAM).
 *   0x08000000  64 KB   the U-disk bootloader (never touched)
 *   0x08010000  176 KB  the application (this image)
 *   0x0803C000  44 KB   DipStick's settings and calibrations (FLASH2_BASE in hw.h)
 *   0x08048000  224 KB  where the stock firmware keeps its own settings (left alone)
 */
MEMORY {
  FLASH (rx)  : ORIGIN = 0x08010000, LENGTH = 176K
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
