/* DeepVNA 101, HW3.2 (Cortex-M4, 512 KB flash; 64 KB RAM assumed: the stock firmware's stack
 * starts just under 0x20010000).
 *   0x08000000  64 KB   the U-disk bootloader (never touched)
 *   0x08010000  268 KB  the application (this image; the stock firmware goes here too)
 *   0x08053000  44 KB   DipStick's settings, saved results and calibrations (hw.h)
 *   0x0805E000   8 KB   DipStick's calibration journal (hw.h)
 *   0x08060000  128 KB  the stock firmware's settings and seven calibration slots, and whatever
 *                       else may be there: never written (SP6VWN's flash audit, pull request #299)
 */
MEMORY {
  FLASH (rx)  : ORIGIN = 0x08010000, LENGTH = 268K
  RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 64K
}
_estack = ORIGIN(RAM) + LENGTH(RAM);
SECTIONS {
  .isr_vector : { KEEP(*(.isr_vector)) } > FLASH
  .text : { *(.text*) *(.rodata*) . = ALIGN(4); } > FLASH
  _sidata = LOADADDR(.data);
  .data : { _sdata = .; *(.data*) . = ALIGN(4); _edata = .; } > RAM AT > FLASH
  .bss  : { _sbss = .; *(.bss*) *(COMMON) . = ALIGN(4); _ebss = .; } > RAM
  _stack_room = _estack - _ebss;
  ASSERT(_stack_room >= 6144, "less than 6 KB left for the stack")
}
