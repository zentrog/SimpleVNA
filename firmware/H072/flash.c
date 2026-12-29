/* Eigene Flash-Schreibroutinen (Seite loeschen, Halbworte programmieren) nach Referenzhandbuch RM0091, Abschnitt Flash. */
#include "regs.h"
#include "flash.h"
#define FL_KEYR R32(0x40022004)
#define FL_SR   R32(0x4002200C)
#define FL_CR   R32(0x40022010)
#define FL_AR   R32(0x40022014)
static void entsperren(void) { if (FL_CR & 0x80) { FL_KEYR = 0x45670123; FL_KEYR = 0xCDEF89AB; } }
static int fertig(void) { while (FL_SR & 1) { } int f = FL_SR & 0x14; FL_SR = 0x34; return f; }
int flash_loesche(uint32_t adr) {
    entsperren(); fertig();
    FL_CR = 2; FL_AR = adr; FL_CR = 2 | 0x40;
    int f = fertig(); FL_CR = 0x80; return f;
}
int flash_schreibe(uint32_t adr, const void *d, int n) {
    const uint16_t *p = d; int f = 0;
    entsperren(); fertig();
    for (int i = 0; i < (n + 1) / 2 && !f; i++) {
        if (p[i] == 0xFFFF) continue;
        FL_CR = 1; *(volatile uint16_t *)(adr + 2 * i) = p[i];
        f = fertig();
    }
    FL_CR = 0x80; return f;
}
