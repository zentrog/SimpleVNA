/* Start: Vektortabelle, Daten kopieren, main() rufen. */
#include <stdint.h>
extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _estack;
extern int main(void);
void Reset_Handler(void);
void Default_Handler(void) { for (;;) { } }
void __attribute__((weak, alias("Default_Handler"))) NMI_Handler(void);
void __attribute__((weak, alias("Default_Handler"))) HardFault_Handler(void);
void __attribute__((weak, alias("Default_Handler"))) SVC_Handler(void);
void __attribute__((weak, alias("Default_Handler"))) PendSV_Handler(void);
void SysTick_Handler(void);
__attribute__((section(".vectors"), used))
const void *const vektoren[48] = {
    &_estack, Reset_Handler, NMI_Handler, HardFault_Handler, 0, 0, 0, 0, 0, 0, 0, SVC_Handler, 0, 0, PendSV_Handler, SysTick_Handler,
};
#define DFU_MAGIC (*(volatile uint32_t *)0x20000000)   /* Merkwort fuer "beim naechsten Start in den ST-Bootloader" */
void Reset_Handler(void) {
    if (DFU_MAGIC == 0xB007DF00u) {                    /* Update-Modus: System-Bootloader des Chips starten (USB-DFU) */
        DFU_MAGIC = 0;
        *(volatile uint32_t *)0x40021018 |= 1;           /* SYSCFG-Takt */
        *(volatile uint32_t *)0x40010000 = 1;            /* Systemspeicher auf Adresse 0 einblenden */
        uint32_t sp = *(volatile uint32_t *)0x1FFFC800, pc = *(volatile uint32_t *)0x1FFFC804;
        __asm volatile("msr msp, %0\n bx %1" : : "r"(sp), "r"(pc));
    }
    uint32_t *s = &_sidata, *d = &_sdata;
    while (d < &_edata) *d++ = *s++;
    for (d = &_sbss; d < &_ebss;) *d++ = 0;
    main();
    for (;;) { }
}
