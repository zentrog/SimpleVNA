/* Anzeige 320x240 ueber SPI1 (PB3 Takt, PB4 MISO, PB5 MOSI, PB6 CS, PB7 Daten/Befehl, PA15 Reset).
 * Der Typ (ILI9341 oder ST7789) wird wie bei der Originalfirmware aus dem Anzeige-Kennwert erkannt.
 * Die Befehlsfolgen stammen aus den Datenblaettern der Steuerchips. */
#include "regs.h"
#include "lcd.h"
#include "font.h"

extern void warte_ms(uint32_t ms);
static int typ_st7789;
static uint32_t kennung;
uint32_t lcd_id_vor(void) { return 0; }

#define CS_LO()  pin_lo(GPIOB, 6)
#define CS_HI()  pin_hi(GPIOB, 6)
#define DC_CMD() pin_lo(GPIOB, 7)
#define DC_DAT() pin_hi(GPIOB, 7)

static void spi_warte(void) { while (SPI1_SR & 0x80) { } }
static uint8_t spi_byte(uint8_t b) {
    while (!(SPI1_SR & 2)) { }
    SPI1_DR8 = b;
    while (!(SPI1_SR & 1)) { }
    return SPI1_DR8;
}
static void spi_tempo(uint32_t br) { SPI1_CR1 &= ~0x40u; SPI1_CR1 = (SPI1_CR1 & ~0x38u) | (br << 3); SPI1_CR1 |= 0x40u; }

static void befehl(uint8_t c, const uint8_t *d, int n) {
    CS_LO(); DC_CMD(); spi_byte(c); spi_warte();
    DC_DAT();
    for (int i = 0; i < n; i++) spi_byte(d[i]);
    spi_warte(); CS_HI();
}

uint32_t lcd_id(void) { return kennung; }
const char *lcd_typ(void) { return typ_st7789 ? "ST7789" : "ILI9341"; }

static uint32_t lies_id(void) {
    spi_tempo(5);  /* langsam lesen: Teiler 64 */
    CS_LO(); DC_CMD(); spi_byte(0x04); spi_warte();
    DC_DAT();
    uint32_t v = 0;
    for (int i = 0; i < 4; i++) v = (v << 8) | spi_byte(0xFF);  /* vier Bytes wie bei der Originalfirmware */
    CS_HI();
    spi_tempo(0);
    return v;
}

static const uint8_t i9341_pg[15] = {0x0F, 0x31, 0x2B, 0x0C, 0x0E, 0x08, 0x4E, 0xF1, 0x37, 0x07, 0x10, 0x03, 0x0E, 0x09, 0x00};
static const uint8_t i9341_ng[15] = {0x00, 0x0E, 0x14, 0x03, 0x11, 0x07, 0x31, 0xC1, 0x48, 0x08, 0x0F, 0x0C, 0x31, 0x36, 0x0F};

void lcd_init(void) {
    RCC_AHBENR |= (1u << 17) | (1u << 18);        /* GPIOA, GPIOB */
    RCC_APB2ENR |= (1u << 12);                    /* SPI1 */
    /* PB3,4,5: Alternativfunktion 0 (SPI1); PB6,7: Ausgang */
    pin_mode(GPIOB, 3, 2); pin_mode(GPIOB, 4, 2); pin_mode(GPIOB, 5, 2);
    pin_mode(GPIOB, 6, 1); pin_mode(GPIOB, 7, 1);
    G_OSPEEDR(GPIOB) |= (3u << 6) | (3u << 10) | (3u << 12) | (3u << 14);
    CS_HI(); DC_DAT();
    pin_mode(GPIOA, 15, 1); pin_hi(GPIOA, 15);
    SPI1_CR1 = 0x0300 | 0x0004 | 0x0002 | 0x0001;  /* SSM, SSI, Master, CPOL, CPHA, Teiler 2 */
    SPI1_CR2 = 0x0700 | 0x1000;                   /* 8 Bit, FRXTH */
    SPI1_CR1 |= 0x40;                             /* SPI ein */
    pin_lo(GPIOA, 15); warte_ms(5); pin_hi(GPIOA, 15); warte_ms(20);
    kennung = lies_id();
    uint32_t id = kennung >> 7;                   /* wie in der Originalfirmware */
    typ_st7789 = (id == 0x858552 || id == 0x8181B3);
    uint8_t d[16];
    befehl(0x01, 0, 0); warte_ms(10);             /* Software-Reset */
    befehl(0x28, 0, 0);                           /* Anzeige aus */
    if (!typ_st7789) {
        d[0] = 0x23; befehl(0xC0, d, 1);
        d[0] = 0x10; befehl(0xC1, d, 1);
        d[0] = 0x3E; d[1] = 0x28; befehl(0xC5, d, 2);
        d[0] = 0xBE; befehl(0xC7, d, 1);
        d[0] = 0x28; befehl(0x36, d, 1);   /* quer, BGR */
        d[0] = 0x55; befehl(0x3A, d, 1);
        d[0] = 0x00; d[1] = 0x18; befehl(0xB1, d, 2);
        d[0] = 0x01; befehl(0x26, d, 1);
        befehl(0xE0, i9341_pg, 15); befehl(0xE1, i9341_ng, 15);
        d[0] = 0x06; befehl(0xB7, d, 1);
        d[0] = 0x08; d[1] = 0x82; d[2] = 0x27; befehl(0xB6, d, 3);
        d[0] = 0; d[1] = 0; d[2] = 0; befehl(0xF6, d, 3);
    } else {
        d[0] = 0x60; befehl(0x36, d, 1);                     /* MX | MV | RGB */
        d[0] = 0x55; befehl(0x3A, d, 1);
        d[0] = 0x1F; befehl(0xBB, d, 1);
        d[0] = 0x01; d[1] = 0xC3; befehl(0xC2, d, 2);
    }
    befehl(0x11, 0, 0); warte_ms(120);            /* Schlaf aus */
    befehl(0x29, 0, 0); warte_ms(20);             /* Anzeige ein */
    lcd_fill(0, 0, LCD_BREITE, LCD_HOEHE, 0);
}

static void fenster(int x, int y, int w, int h) {
    uint8_t a[4] = {x >> 8, x, (x + w - 1) >> 8, (x + w - 1)};
    uint8_t b[4] = {y >> 8, y, (y + h - 1) >> 8, (y + h - 1)};
    befehl(0x2A, a, 4); befehl(0x2B, b, 4);
}

void lcd_fill(int x, int y, int w, int h, uint16_t farbe) {
    fenster(x, y, w, h);
    CS_LO(); DC_CMD(); spi_byte(0x2C); spi_warte(); DC_DAT();
    uint32_t n = (uint32_t)w * h;
    uint8_t hi = farbe >> 8, lo = farbe;
    while (n--) {
        while (!(SPI1_SR & 2)) { } SPI1_DR8 = hi;
        while (!(SPI1_SR & 2)) { } SPI1_DR8 = lo;
        if (SPI1_SR & 1) (void)SPI1_DR8;
    }
    spi_warte();
    while (SPI1_SR & 1) (void)SPI1_DR8;
    CS_HI();
}

void lcd_text(int x, int y, const char *s, int mass, uint16_t fg, uint16_t bg) {
    for (; *s; s++, x += 6 * mass) {
        char c = *s;
        if (c >= 'a' && c <= 'z') c -= 32;
        const uint8_t *r = 0;
        for (unsigned i = 0; i < sizeof FONT / sizeof FONT[0]; i++) if (FONT[i].z == c) { r = FONT[i].r; break; }
        static const uint8_t leer[7];
        if (!r) r = leer;
        fenster(x, y, 6 * mass, 7 * mass);
        CS_LO(); DC_CMD(); spi_byte(0x2C); spi_warte(); DC_DAT();
        for (int zy = 0; zy < 7 * mass; zy++)
            for (int zx = 0; zx < 6 * mass; zx++) {
                int sx = zx / mass;
                uint16_t f = (sx < 5 && (r[zy / mass] & (0x10 >> sx))) ? fg : bg;
                spi_byte(f >> 8); spi_byte(f);
            }
        spi_warte();
        while (SPI1_SR & 1) (void)SPI1_DR8;
        CS_HI();
    }
}

void lcd_spalte(int x, int y, int h, const uint16_t *pix) {
    fenster(x, y, 1, h);
    CS_LO(); DC_CMD(); spi_byte(0x2C); spi_warte(); DC_DAT();
    for (int i = 0; i < h; i++) {
        while (!(SPI1_SR & 2)) { } SPI1_DR8 = pix[i] >> 8;
        while (!(SPI1_SR & 2)) { } SPI1_DR8 = pix[i];
        if (SPI1_SR & 1) (void)SPI1_DR8;
    }
    spi_warte();
    while (SPI1_SR & 1) (void)SPI1_DR8;
    CS_HI();
}
