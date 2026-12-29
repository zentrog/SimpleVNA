MEMORY { RAM (rwx): ORIGIN = 0x20015000, LENGTH = 0x2000 }
SECTIONS { .text : { *(.text.run) *(.text*) } > RAM }
