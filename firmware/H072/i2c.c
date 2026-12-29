/* I2C1 (PB8 Takt, PB9 Daten), 400 kHz bei 48 MHz Systemtakt. Nur Schreiben, wie fuer Si5351 und Audio-Chip noetig. */
#include "regs2.h"
#include "vna.h"

void i2c_init(void) {
    RCC_AHBENR |= (1u << 18);
    RCC_APB1ENR |= (1u << 21);
    pin_af(GPIOB, 8, 1); pin_af(GPIOB, 9, 1);
    G_OTYPER(GPIOB) |= (1u << 8) | (1u << 9);
    G_OSPEEDR(GPIOB) |= (3u << 16) | (3u << 18);
    I2C1_CR1 = 0;
    I2C1_TIMINGR = (1u << 28) | (3u << 20) | (1u << 16) | (0x15u << 8) | 0x25u;
    I2C1_CR1 = 1;
}

/* Schreibt n Bytes an die Adresse (7 Bit). 0 = ok, -1 = keine Antwort. */
int i2c_write(uint8_t adr, const uint8_t *d, int n) {
    I2C1_ICR = 0x3F38;
    I2C1_CR2 = ((uint32_t)adr << 1) | ((uint32_t)n << 16) | (1u << 25) | (1u << 13);  /* Ziel, Anzahl, AUTOEND, START */
    for (int i = 0; i < n; i++) {
        uint32_t t = 0;
        while (!(I2C1_ISR & 2)) {
            if ((I2C1_ISR & 0x10) || ++t > 200000) { I2C1_ICR = 0x3F38; return -1; }
        }
        I2C1_TXDR = d[i];
    }
    uint32_t t = 0;
    while (!(I2C1_ISR & 0x20)) { if ((I2C1_ISR & 0x10) || ++t > 200000) { I2C1_ICR = 0x3F38; return -1; } }
    I2C1_ICR = 0x20;
    return 0;
}
