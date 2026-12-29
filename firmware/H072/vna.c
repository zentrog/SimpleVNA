/* Messkern: Audio-Daten (I2S + DMA), Mischen mit der Zwischenfrequenz, Verhaeltnis Messsignal / Referenz. */
#include "regs2.h"
#include "vna.h"
#include "usb.h"

#define BLOCK 48                          /* Abtastpaare je Halbpuffer (250 us bei 192 kHz) */
static int16_t puffer[BLOCK * 2 * 2];
int bandbreite = 7;
float dbg_amp[4];            /* letzte Summen: Messsignal sin/cos, Referenz sin/cos */                       /* 8 Bloecke je Messpunkt */

static const int16_t SIN16[16] = {6379, 18167, 27189, 32072, 32072, 27189, 18167, 6379, -6379, -18167, -27189, -32072, -32072, -27189, -18167, -6379};
static const int16_t COS16[16] = {32072, 27189, 18167, 6379, -6379, -18167, -27189, -32072, -32072, -27189, -18167, -6379, 6379, 18167, 27189, 32072};

void vna_init(void) {
    RCC_AHBENR |= (1u << 0) | (1u << 18);                 /* DMA, GPIOB */
    RCC_APB1ENR |= (1u << 14);                            /* SPI2 */
    pin_af(GPIOB, 12, 0); pin_af(GPIOB, 13, 0); pin_af(GPIOB, 15, 0);
    DMA1_C4CPAR = 0x4000380C;
    DMA1_C4CMAR = (uint32_t)puffer;
    DMA1_C4CNDTR = BLOCK * 2 * 2;
    DMA1_C4CCR = (3u << 12) | (1u << 10) | (1u << 8) | (1u << 7) | (1u << 5) | 1u;   /* sehr hoch, 16 Bit, Speicher +1, kreisend, ein */
    SPI2_CR2 = 1;                                         /* Empfangs-DMA */
    SPI2_I2SPR = 0;
    SPI2_I2SCFGR = (1u << 8) | (1u << 11) | (3u << 4) | (1u << 7) | (1u << 10);      /* Slave-Empfang, I2S-Modus, PCM, kurzer Sync, ein */
}

static int warte_block(void) {          /* wartet auf den naechsten fertigen Halbpuffer, gibt 0 oder 1 zurueck */
    for (;;) {
        uint32_t s = DMA1_ISR;
        if (s & (1u << 14)) { DMA1_IFCR = (1u << 14); return 0; }
        if (s & (1u << 13)) { DMA1_IFCR = (1u << 13); return 1; }
        usb_poll();
    }
}

int vna_messen(uint32_t f, int ch, float *g) {
    int warte = si5351_frequenz(f);
    aic_kanal(ch);
    int skip = (warte + 100) / 250 + 2;
    DMA1_IFCR = (1u << 12) | (1u << 13) | (1u << 14);
    int32_t ss = 0, sc = 0, rs = 0, rc = 0;
    float acc_ss = 0, acc_sc = 0, acc_rs = 0, acc_rc = 0;
    int n = bandbreite + 1;
    while (n > 0) {
        int h = warte_block();
        if (skip > 0) { skip--; continue; }
        const int16_t *p = puffer + h * BLOCK * 2;
        ss = sc = rs = rc = 0;
        for (int i = 0; i < BLOCK; i++) {
            int32_t ref = p[2 * i], smp = p[2 * i + 1];
            int32_t s = SIN16[i & 15], c = COS16[i & 15];
            ss += (smp * s) / 16; sc += (smp * c) / 16;
            rs += (ref * s) / 16; rc += (ref * c) / 16;
        }
        acc_ss += ss; acc_sc += sc; acc_rs += rs; acc_rc += rc;
        n--;
    }
    dbg_amp[0] = acc_ss; dbg_amp[1] = acc_sc; dbg_amp[2] = acc_rs; dbg_amp[3] = acc_rc;
    if (acc_rc == 0) { static int nochmal; if (!nochmal) { nochmal = 1; int e = vna_messen(f, ch, g); nochmal = 0; return e; } return -1; }
    float rs_rc = acc_rs / acc_rc, sc_rc = acc_sc / acc_rc, ss_rc = acc_ss / acc_rc;
    float rr = rs_rc * rs_rc + 1.0f;
    g[0] = (sc_rc + ss_rc * rs_rc) / rr;
    g[1] = (ss_rc - sc_rc * rs_rc) / rr;
    return 0;
}
