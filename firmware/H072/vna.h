#ifndef VNA_H
#define VNA_H
#include <stdint.h>
void i2c_init(void);
int i2c_write(uint8_t adr, const uint8_t *d, int n);
void warte_ms(uint32_t ms);
void warte_us(uint32_t us);

/* Si5351 (Taktgeber) */
void si5351_init(void);
void si5351_neu(void);
int si5351_frequenz(uint32_t f);        /* gibt die noetige Einschwingzeit in Mikrosekunden zurueck */
/* Audio-Chip TLV320AIC3204 */
void aic_init(void);
void aic_kanal(int ch);                  /* 0 = Reflexion, 1 = Durchgang */
void aic_verstaerkung(uint8_t l, uint8_t r);
/* Messkern */
#define PUNKTE_MAX 101
void vna_init(void);
int vna_messen(uint32_t f, int ch, float *g); /* g[0] = Real, g[1] = Imag (Verhaeltnis Messsignal / Referenz), 0 = ok */
#endif
