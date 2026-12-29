/* Audio-Chip TLV320AIC3204 (Adresse 0x18): zwei Kanaele (Referenz links, Messsignal rechts), 192 kHz, DSP-Format 16 Bit.
 * Registerfolge nach dem Datenblatt (Taktbaum, Abtastrate, Eingangsweg); der Chip bekommt 8 MHz vom Si5351 (CLK2). */
#include "vna.h"
#define ADR 0x18

static const uint8_t INIT[] = {
    0x00, 0x00,  0x01, 0x01,                       /* Seite 0, Software-Reset */
    0x04, 0x43,  0x05, 0x91,  0x06, 12,  0x07, 0x0B,  0x08, 0x40,   /* PLL: 8 MHz * 12,288 = 98,304 MHz */
    0x0b, 0x82,  0x0c, 0x84,  0x0d, 0x00,  0x0e, 0x40,  0x3c, 17,   /* DAC-Seite: nur fuer die Abtastrate noetig */
    0x12, 0x82,  0x13, 0x84,  0x14, 0x40,  0x3d, 7,                 /* ADC: 98,304 MHz / (2*4*64) = 192 kHz */
    0x1b, 0x4C,  0x1e, 0x88,                       /* DSP-Format, 16 Bit, Takte vom Chip, Bitteiler 8 */
    0x00, 0x01,                                    /* Seite 1 */
    0x01, 0x08,  0x02, 0x01,  0x0a, 0x33,
    0x3d, 0x00,  0x47, 0x32,  0x7b, 0x01,
    0x34, 0x10,  0x36, 0x10,                       /* IN2L / IN2R auf den linken Eingang (Referenz) */
};
static const uint8_t UNMUTE[] = { 0x00, 0x00,  0x51, 0xC2,  0x52, 0x00,  0x00, 0x01 };

static void liste(const uint8_t *p, int n) { for (int i = 0; i < n; i += 2) i2c_write(ADR, p + i, 2); }

void aic_init(void) { liste(INIT, sizeof INIT); liste(UNMUTE, sizeof UNMUTE); aic_verstaerkung(0, 0); aic_kanal(0); }

void aic_verstaerkung(uint8_t l, uint8_t r);
void aic_kanal(int ch) {
    static const uint8_t k0[5] = {0x37, 0x04, 0x00, 0x04, 0xC0};   /* rechter Eingang: IN3 */
    static const uint8_t k1[5] = {0x37, 0x40, 0x00, 0x10, 0x0C};   /* rechter Eingang: IN1 */
    i2c_write(ADR, ch ? k1 : k0, 5);
}

void aic_verstaerkung(uint8_t l, uint8_t r) { uint8_t d[3] = {0x3b, l, r}; i2c_write(ADR, d, 3); }
