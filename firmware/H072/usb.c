/* USB-Geraet (Vollgeschwindigkeit) als serielle Schnittstelle (CDC-ACM), eigener Treiber fuer das USB-Modul des STM32F072.
 * Kennung 0483:5740 wie bei den NanoVNA-Geraeten, damit Windows, Linux und Mac den Standardtreiber nutzen. */
#include "regs.h"
#include "usb.h"

#define EP_TYPE_BULK 0x0000
#define EP_TYPE_CTRL 0x0200
#define EP_TYPE_INT  0x0600
#define ST_TX(v) ((v) << 4)
#define ST_RX(v) ((v) << 12)
#define CTR_RX 0x8000
#define CTR_TX 0x0080
#define SETUP  0x0800
#define TOGGLE_MASK (0x7000u | 0x0040u | 0x0030u)   /* DTOG_RX, STAT_RX, DTOG_TX, STAT_TX */

/* Pufferlage im Paketspeicher */
#define BTABLE_SIZE 0x40
#define EP0_RX 0x040
#define EP0_TX 0x080
#define EP1_TX 0x0C0
#define EP2_RX 0x0D0
#define EP2_TX 0x110

static volatile uint16_t *pma(uint32_t off) { return (volatile uint16_t *)(USB_PMA + off); }
static void pma_ein(uint32_t off, const uint8_t *s, int n) {
    volatile uint16_t *p = pma(off);
    for (int i = 0; i < n; i += 2) p[i / 2] = s[i] | ((i + 1 < n ? s[i + 1] : 0) << 8);
}
static void pma_aus(uint32_t off, uint8_t *d, int n) {
    volatile uint16_t *p = pma(off);
    for (int i = 0; i < n; i += 2) { uint16_t v = p[i / 2]; d[i] = v; if (i + 1 < n) d[i + 1] = v >> 8; }
}
static void bt_set(int ep, uint16_t atx, uint16_t ctx, uint16_t arx, uint16_t crx) {
    volatile uint16_t *b = pma(ep * 8);
    b[0] = atx; b[1] = ctx; b[2] = arx; b[3] = crx;
}
#define RXCNT64 0x8400   /* Puffer 64 Byte */

static void stat_tx(int ep, uint16_t neu) {
    uint16_t r = USB_EPR(ep);
    uint16_t t = (r ^ ST_TX(neu)) & 0x0030;
    USB_EPR(ep) = (r & 0x070F) | CTR_RX | CTR_TX | t;
}
static void stat_rx(int ep, uint16_t neu) {
    uint16_t r = USB_EPR(ep);
    uint16_t t = (r ^ ST_RX(neu)) & 0x3000;
    USB_EPR(ep) = (r & 0x070F) | CTR_RX | CTR_TX | t;
}
static void ctr_loesche(int ep, uint16_t bit) {   /* CTR_RX oder CTR_TX loeschen, Rest unveraendert */
    uint16_t r = USB_EPR(ep);
    USB_EPR(ep) = (r & 0x070F) | ((CTR_RX | CTR_TX) & ~bit);
}

static const uint8_t DEV[18] = {18, 1, 0x00, 0x02, 0x02, 0, 0, 64, 0x83, 0x04, 0x40, 0x57, 0x01, 0x00, 1, 2, 3, 1};
static const uint8_t CFG[67] = {
    9, 2, 67, 0, 2, 1, 0, 0xC0, 50,
    9, 4, 0, 0, 1, 2, 2, 0, 0,                    /* Schnittstelle 0: Steuerung */
    5, 0x24, 0, 0x10, 0x01,                       /* Kopf */
    5, 0x24, 1, 0, 1,                             /* Anrufverwaltung */
    4, 0x24, 2, 2,                                /* ACM */
    5, 0x24, 6, 0, 1,                             /* Union */
    7, 5, 0x81, 3, 16, 0, 255,                    /* Endpunkt 1 IN Interrupt */
    9, 4, 1, 0, 2, 0x0A, 0, 0, 0,                 /* Schnittstelle 1: Daten */
    7, 5, 0x02, 2, 64, 0, 0,                      /* Endpunkt 2 OUT Bulk */
    7, 5, 0x82, 2, 64, 0, 0,                      /* Endpunkt 2 IN Bulk */
};
static const uint8_t S0[4] = {4, 3, 0x09, 0x04};
static const char *const SNAME[3] = {"SimpleVNA", "SimpleVNA H", "H0001"};

static int konfiguriert;
static uint8_t adresse_neu;
static const uint8_t *tx_p; static int tx_n; static int tx_zlp;
static uint8_t lineco[7] = {0x00, 0xC2, 0x01, 0x00, 0, 0, 8};
static int erwarte_linecoding;
static uint8_t strbuf[40];

static void ep0_chunk(void) {
    int n = tx_n > 64 ? 64 : tx_n;
    pma_ein(EP0_TX, tx_p, n);
    pma(0 * 8)[1] = n;
    tx_p += n; tx_n -= n;
    stat_tx(0, 3);
}
static void ep0_senden(const uint8_t *p, int n, int max) {
    if (n > max) n = max;
    tx_zlp = (n < max && n > 0 && (n % 64) == 0);
    tx_p = p; tx_n = n;
    ep0_chunk();
}
static void ep0_status(void) { pma(0 * 8)[1] = 0; tx_n = 0; tx_zlp = 0; stat_tx(0, 3); }
static void ep0_stall(void) { stat_tx(0, 1); stat_rx(0, 1); }

static void setup(void) {
    uint8_t s[8];
    pma_aus(EP0_RX, s, 8);
    uint8_t typ = s[0], req = s[1];
    uint16_t wv = s[2] | (s[3] << 8), wl = s[6] | (s[7] << 8);
    stat_rx(0, 3);
    erwarte_linecoding = 0;
    if ((typ & 0x60) == 0) {                         /* Standardanfragen */
        if (req == 6) {                               /* Beschreibung lesen */
            int art = wv >> 8, idx = wv & 0xFF;
            if (art == 1) { ep0_senden(DEV, 18, wl); return; }
            if (art == 2) { ep0_senden(CFG, 67, wl); return; }
            if (art == 3) {
                if (idx == 0) { ep0_senden(S0, 4, wl); return; }
                if (idx >= 1 && idx <= 3) {
                    const char *t = SNAME[idx - 1]; int n = 0;
                    while (t[n]) { strbuf[2 + n * 2] = t[n]; strbuf[3 + n * 2] = 0; n++; }
                    strbuf[0] = 2 + n * 2; strbuf[1] = 3;
                    ep0_senden(strbuf, strbuf[0], wl); return;
                }
            }
            ep0_stall(); return;
        }
        if (req == 5) { adresse_neu = wv | 0x80; ep0_status(); return; }       /* Adresse setzen, nach der Statusphase gueltig */
        if (req == 9) {                                                        /* Konfiguration waehlen */
            bt_set(1, EP1_TX, 0, 0, 0);
            USB_EPR(1) = 0x0001 | EP_TYPE_INT; stat_tx(1, 2);
            bt_set(2, EP2_TX, 0, EP2_RX, RXCNT64);
            USB_EPR(2) = 0x0002 | EP_TYPE_BULK; stat_rx(2, 3); stat_tx(2, 2);
            konfiguriert = wv ? 1 : 0;
            ep0_status(); return;
        }
        if (req == 8) { static const uint8_t c = 1; ep0_senden(&c, 1, wl); return; }
        if (req == 0) { static const uint8_t z[2] = {0, 0}; ep0_senden(z, 2, wl); return; }
        if (req == 1 || req == 3 || req == 11) { ep0_status(); return; }
        ep0_stall(); return;
    }
    if ((typ & 0x60) == 0x20) {                       /* Klassenanfragen CDC */
        if (req == 0x20) { erwarte_linecoding = 1; return; }          /* Datenphase folgt */
        if (req == 0x21) { ep0_senden(lineco, 7, wl); return; }
        if (req == 0x22) { ep0_status(); return; }
    }
    ep0_stall();
}

/* Empfangs- und Sendepuffer fuer die Konsole */
#define RB 512
static uint8_t rx_buf[RB]; static volatile uint16_t rx_k, rx_g;
static uint8_t tx_buf[1024]; static volatile uint16_t tx_k, tx_g;
static int tx_laeuft;

void usb_init(void) {
    RCC_APB1ENR |= (1u << 23) | (1u << 27);   /* USB, CRS */
    RCC_CR2 |= (1u << 16); while (!(RCC_CR2 & (1u << 17))) { }
    RCC_CFGR3 &= ~(1u << 7);                  /* USB-Takt aus HSI48 */
    CRS_CR = (1u << 6) | (1u << 5);           /* Selbstabgleich mit den USB-Rahmen */
    USB_CNTR = 1;                             /* Reset-Zustand */
    for (volatile int i = 0; i < 2000; i++) { }
    USB_CNTR = 0; USB_ISTR = 0;
    USB_BTABLE = 0;
    USB_BCDR = 0x8000;                        /* Pull-up an D+ */
}

static void bulk_senden(void) {
    if (tx_laeuft || tx_k == tx_g) return;
    uint8_t p[64]; int n = 0;
    while (tx_g != tx_k && n < 64) { p[n++] = tx_buf[tx_g]; tx_g = (tx_g + 1) % sizeof tx_buf; }
    pma_ein(EP2_TX, p, n);
    pma(2 * 8)[1] = n;
    tx_laeuft = 1;
    stat_tx(2, 3);
}

void usb_poll(void) {
    uint16_t i = USB_ISTR;
    if (i & 0x0400) {                         /* Reset */
        USB_ISTR = (uint16_t)~0x0400;
        konfiguriert = 0; tx_laeuft = 0;
        bt_set(0, EP0_TX, 0, EP0_RX, RXCNT64);
        USB_EPR(0) = EP_TYPE_CTRL; stat_rx(0, 3); stat_tx(0, 2);
        USB_DADDR = 0x80;
        return;
    }
    while ((i = USB_ISTR) & CTR_RX) {
        int ep = i & 0xF;
        uint16_t r = USB_EPR(ep);
        if (ep == 0) {
            if (i & 0x10) {                    /* empfangen */
                if (r & SETUP) { ctr_loesche(0, CTR_RX); setup(); }
                else {
                    if (erwarte_linecoding) {
                        pma_aus(EP0_RX, lineco, 7); erwarte_linecoding = 0; ctr_loesche(0, CTR_RX);
                        stat_rx(0, 3); ep0_status();
                    } else { ctr_loesche(0, CTR_RX); stat_rx(0, 3); }
                }
            } else {                           /* gesendet */
                ctr_loesche(0, CTR_TX);
                if (adresse_neu) { USB_DADDR = adresse_neu; adresse_neu = 0; }
                if (tx_n > 0) ep0_chunk();
                else if (tx_zlp) { tx_zlp = 0; pma(0)[1] = 0; stat_tx(0, 3); }
            }
        } else if (ep == 2) {
            if (i & 0x10) {
                int n = pma(2 * 8)[3] & 0x3FF;
                uint8_t p[64]; if (n > 64) n = 64;
                pma_aus(EP2_RX, p, n);
                for (int k = 0; k < n; k++) { uint16_t nx = (rx_k + 1) % RB; if (nx != rx_g) { rx_buf[rx_k] = p[k]; rx_k = nx; } }
                ctr_loesche(2, CTR_RX); stat_rx(2, 3);
            } else { ctr_loesche(2, CTR_TX); tx_laeuft = 0; }
        } else {
            ctr_loesche(ep, CTR_RX | CTR_TX);
        }
    }
    bulk_senden();
}

int usb_getc(void) {
    if (rx_g == rx_k) return -1;
    uint8_t c = rx_buf[rx_g]; rx_g = (rx_g + 1) % RB; return c;
}
int usb_bereit(void) { return konfiguriert; }
void usb_write(const char *s, int n) {
    for (int i = 0; i < n; i++) {
        uint16_t nx = (tx_k + 1) % sizeof tx_buf;
        while (nx == tx_g) { usb_poll(); if (!konfiguriert) return; }
        tx_buf[tx_k] = s[i]; tx_k = nx;
    }
    usb_poll();
}
