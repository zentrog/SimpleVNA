/* SimpleVNA H, Stufe 1: Start, Anzeige, USB-Konsole. Noch keine Messung. */
#include "regs.h"
#include "lcd.h"
#include "usb.h"
#include "vna.h"
#include "input.h"
#include "ui.h"

#define VERSION "0.3"
extern int bandbreite;
static volatile uint32_t ms;
void SysTick_Handler(void) { ms++; }
uint32_t ms_zaehler(void) { return ms; }
void warte_ms(uint32_t t) { uint32_t s = ms; while (ms - s < t) { } }

void *memcpy(void *d, const void *s, unsigned n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int v, unsigned n) { uint8_t *a = d; while (n--) *a++ = v; return d; }

static void takt_48mhz(void) {
    FLASH_ACR = 0x11;                          /* 1 Wartezyklus, Vorabruf */
    RCC_CFGR = (RCC_CFGR & ~(0xFu << 18)) | (10u << 18);   /* HSI/2 x 12 = 48 MHz */
    RCC_CR |= (1u << 24);
    while (!(RCC_CR & (1u << 25))) { }
    RCC_CFGR = (RCC_CFGR & ~3u) | 2u;
    while ((RCC_CFGR & 0xC) != 8) { }
}

static void puts_usb(const char *s) { int n = 0; while (s[n]) n++; usb_write(s, n); }
static void hex(char *o, uint32_t v, int stellen) {
    for (int i = 0; i < stellen; i++) o[i] = "0123456789ABCDEF"[(v >> ((stellen - 1 - i) * 4)) & 15];
    o[stellen] = 0;
}
static int gleich(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }


void warte_us(uint32_t us) {
    int32_t rest = (int32_t)(us * 48u);
    uint32_t letzt = STK_VAL;
    while (rest > 0) {
        uint32_t jetzt = STK_VAL;
        rest -= (letzt >= jetzt) ? (int32_t)(letzt - jetzt) : (int32_t)(letzt + 48000u - jetzt);
        letzt = jetzt;
    }
}

/* Zahlen */
static int64_t zahl(const char *s) {
    int neg = 0; int64_t v = 0;
    if (*s == '-') { neg = 1; s++; }
    if (s[0] == '0' && (s[1] == 'b' || s[1] == 'B')) { s += 2; while (*s == '0' || *s == '1') v = v * 2 + (*s++ - '0'); }
    else if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) { s += 2; for (;; s++) { int d = (*s >= '0' && *s <= '9') ? *s - '0' : (*s >= 'a' && *s <= 'f') ? *s - 'a' + 10 : (*s >= 'A' && *s <= 'F') ? *s - 'A' + 10 : -1; if (d < 0) break; v = v * 16 + d; } }
    else while (*s >= '0' && *s <= '9') v = v * 10 + (*s++ - '0');
    return neg ? -v : v;
}
static int dezimal(char *o, uint64_t v) { char t[24]; int n = 0, k = 0; do { t[n++] = '0' + v % 10; v /= 10; } while (v); while (n) o[k++] = t[--n]; return k; }
static int kommazahl(char *o, float x) {   /* 8 Nachkommastellen */
    int k = 0; double d = x;
    if (d < 0) { o[k++] = '-'; d = -d; }
    uint64_t v = (uint64_t)(d * 1e8 + 0.5);
    k += dezimal(o + k, v / 100000000u);
    o[k++] = '.';
    uint32_t fr = (uint32_t)(v % 100000000u);
    for (int i = 7; i >= 0; i--) { o[k + i] = '0' + fr % 10; fr /= 10; }
    return k + 8;
}

/* Durchlauf */
static uint32_t sw_start = 50000, sw_stop = 900000000, sw_n = 101;
static float daten[2][PUNKTE_MAX][2];
static int daten_ok;
static uint32_t freq_nr(uint32_t i) { return sw_n < 2 ? sw_start : (uint32_t)(sw_start + (uint64_t)(sw_stop - sw_start) * i / (sw_n - 1)); }

static void messe_punkt(uint32_t i, int s11, int s21, float *r) {
    uint32_t f = freq_nr(i);
    if (s11) { if (vna_messen(f, 0, r)) { r[0] = r[1] = 0; } }
    if (s21) { if (vna_messen(f, 1, r + 2)) { r[2] = r[3] = 0; } }
}
static void zeile(uint32_t f, int mf, int s11, int s21, const float *r) {
    char b[160]; int k = 0;
    if (mf) { k += dezimal(b + k, f); b[k++] = ' '; }
    if (s11) { k += kommazahl(b + k, r[0]); b[k++] = ' '; k += kommazahl(b + k, r[1]); b[k++] = ' '; }
    if (s21) { k += kommazahl(b + k, r[2]); b[k++] = ' '; k += kommazahl(b + k, r[3]); b[k++] = ' '; }
    if (k) k--;
    b[k++] = '\r'; b[k++] = '\n';
    usb_write(b, k);
}
static void messe_alles(void) {
    for (uint32_t i = 0; i < sw_n; i++) {
        float r[4];
        messe_punkt(i, 1, 1, r);
        daten[0][i][0] = r[0]; daten[0][i][1] = r[1]; daten[1][i][0] = r[2]; daten[1][i][1] = r[3];
    }
    daten_ok = 1;
}

static void befehl(char *c) {
    char *arg[6]; int n = 0;
    for (char *p = c; *p && n < 6;) { while (*p == ' ') *p++ = 0; if (!*p) break; arg[n++] = p; while (*p && *p != ' ') p++; }
    if (!n) return;
    const char *k = arg[0];
    if (gleich(k, "version")) { puts_usb("1.0.0\r\n"); return; }
    if (gleich(k, "info")) {
        puts_usb("Board: SimpleVNA H\r\n");
        puts_usb("Version: " VERSION " (Stufe 3: Bedienung am Geraet, Kalibrierung; Konsole liefert Rohwerte) [p:101, IF:12k, ADC:192k, Lcd:320x240]\r\n");
        puts_usb("Build Time: " __DATE__ " - " __TIME__ "\r\n");
        puts_usb("Architecture: ARMv6-M Core Variant: Cortex-M0\r\n");
        puts_usb("Platform: STM32F072xB Entry Level Medium Density devices\r\n");
        return;
    }
    if (gleich(k, "lcdid")) {
        char b[16]; puts_usb("RDDID: "); hex(b, lcd_id() >> 16, 4); puts_usb(b); hex(b, lcd_id(), 4); puts_usb(b);
        puts_usb(" Typ: "); puts_usb(lcd_typ()); puts_usb("\r\n"); return;
    }
    if (gleich(k, "help")) { puts_usb("Befehle: help version info lcdid sweep scan frequencies data cal bandwidth gain reset(dfu)\r\n"); return; }
    if (gleich(k, "reset")) { if (n >= 2 && gleich(arg[1], "dfu")) R32(0x20000000) = 0xB007DF00u; R32(0xE000ED0C) = 0x05FA0004; for (;;) { } }
    if (gleich(k, "sweep")) {
        if (n >= 3) {
            uint32_t a = (uint32_t)zahl(arg[1]), b = (uint32_t)zahl(arg[2]);
            if (b < a) { uint32_t t = a; a = b; b = t; }
            sw_start = a; sw_stop = b;
            if (n >= 4) { int64_t p = zahl(arg[3]); sw_n = p < 1 ? 1 : p > PUNKTE_MAX ? PUNKTE_MAX : (uint32_t)p; }
            daten_ok = 0;
        } else {
            char b[48]; int q = 0; q += dezimal(b + q, sw_start); b[q++] = ' '; q += dezimal(b + q, sw_stop); b[q++] = ' '; q += dezimal(b + q, sw_n); b[q++] = '\r'; b[q++] = '\n';
            usb_write(b, q);
        }
        return;
    }
    if (gleich(k, "frequencies")) { for (uint32_t i = 0; i < sw_n; i++) zeile(freq_nr(i), 1, 0, 0, 0); return; }
    if (gleich(k, "scan")) {
        if (n < 4) { puts_usb("usage: scan {start(Hz)} {stop(Hz)} [points] [outmask]\r\n"); return; }
        uint32_t a = (uint32_t)zahl(arg[1]), b = (uint32_t)zahl(arg[2]);
        int64_t p = zahl(arg[3]); uint32_t m = n >= 5 ? (uint32_t)zahl(arg[4]) : 3;
        if (b < a) { uint32_t t = a; a = b; b = t; }
        sw_start = a; sw_stop = b; sw_n = p < 1 ? 1 : p > PUNKTE_MAX ? PUNKTE_MAX : (uint32_t)p;
        daten_ok = 0;
        for (uint32_t i = 0; i < sw_n; i++) {
            float r[4] = {0, 0, 0, 0};
            messe_punkt(i, m & 2, m & 4, r);
            zeile(freq_nr(i), m & 1, m & 2, m & 4, r);
        }
        return;
    }
    if (gleich(k, "data")) {
        int ch = n >= 2 ? (int)zahl(arg[1]) : 0;
        if (ch == 0 || !daten_ok) messe_alles();
        if (ch == 0 || ch == 1) for (uint32_t i = 0; i < sw_n; i++) { float r[4] = {daten[ch][i][0], daten[ch][i][1], daten[ch][i][0], daten[ch][i][1]}; zeile(0, 0, 1, 0, r); }
        return;
    }
    if (gleich(k, "cal") || gleich(k, "resume") || gleich(k, "pause")) return;   /* keine Kalibrierung im Geraet: Rohwerte */
    if (gleich(k, "bandwidth")) {
        if (n >= 2) { int64_t v = zahl(arg[1]); if (v >= 0 && v < 512) bandbreite = v; }
        char b[48]; int q = 0; const char *t = "bandwidth "; while (*t) b[q++] = *t++;
        q += dezimal(b + q, bandbreite); b[q++] = ' '; b[q++] = '(';
        q += dezimal(b + q, 4000u / (bandbreite + 1)); b[q++] = 'H'; b[q++] = 'z'; b[q++] = ')'; b[q++] = '\r'; b[q++] = '\n';
        usb_write(b, q); return;
    }
    if (gleich(k, "amp")) {   /* Fehlersuche: Summen von Referenz und Messsignal bei einer Frequenz */
        extern float dbg_amp[4]; float g[2]; uint32_t f = n >= 2 ? (uint32_t)zahl(arg[1]) : 10000000; int ch = n >= 3 ? (int)zahl(arg[2]) : 0;
        vna_messen(f, ch, g); char b[64];
        for (int i = 0; i < 4; i++) { int q = kommazahl(b, dbg_amp[i] * 1e-3f); b[q++] = ' '; usb_write(b, q); }
        puts_usb("\r\n"); return;
    }
    if (gleich(k, "pllmax")) { extern uint32_t pllmax_mhz; if (n >= 2) { int64_t v = zahl(arg[1]); if (v >= 600 && v <= 1500) pllmax_mhz = v; si5351_neu(); } char b[24]; int q = dezimal(b, pllmax_mhz); b[q++] = '\r'; b[q++] = '\n'; usb_write(b, q); return; }
    if (gleich(k, "eingabe")) {   /* Fehlersuche: Wippe und Beruehrfeld fuer n Sekunden mitschreiben */
        int sek = n >= 2 ? (int)zahl(arg[1]) : 10; uint32_t ende = ms + sek * 1000u; int letzt_t = -1, letzt_x = -1, letzt_y = -1;
        while ((int32_t)(ende - ms) > 0) {
            int x = 0, y = 0, t = touch_lesen(&x, &y), w = taste_lesen();
            if (t != letzt_t || w != letzt_x || (t && (x - letzt_y > 60 || letzt_y - x > 60))) {
                char b[64]; int q = 0; b[q++] = 'W'; b[q++] = '='; q += dezimal(b + q, w); b[q++] = ' '; b[q++] = 'T'; b[q++] = '=';
                if (t) { q += dezimal(b + q, x); b[q++] = ','; q += dezimal(b + q, y); } else b[q++] = '-';
                b[q++] = '\r'; b[q++] = '\n'; usb_write(b, q); letzt_t = t; letzt_x = w; letzt_y = x;
            }
            usb_poll(); warte_ms(20);
        }
        return;
    }
    if (gleich(k, "gain")) { if (n >= 2) { uint8_t l = zahl(arg[1]), r = n >= 3 ? zahl(arg[2]) : l; aic_verstaerkung(l, r); } return; }
    puts_usb("Unbekannter Befehl: "); puts_usb(k); puts_usb("\r\n");
}

static char zeile_[64]; static int zn_;
static uint32_t led_letzte;
void konsole_schritt(void) {
    usb_poll();
    if (ms - led_letzte >= 500) { led_letzte = ms; pin_mode(GPIOC, 13, 1); G_BSRR(GPIOC) = (G_IDR(GPIOC) & (1u << 13)) ? (1u << 29) : (1u << 13); }
    int c = usb_getc();
    if (c < 0) return;
    if (c == '\r' || c == '\n') {
        if (zn_ == 0 && c == '\n') return;
        puts_usb("\r\n"); zeile_[zn_] = 0; befehl(zeile_); zn_ = 0; puts_usb("ch> ");
    } else if (c == 8 || c == 127) {
        if (zn_) { zn_--; puts_usb("\b \b"); }
    } else if (zn_ < 62 && c >= 32) { zeile_[zn_++] = c; char e = c; usb_write(&e, 1); }
}

int main(void) {
    takt_48mhz();
    STK_LOAD = 48000 - 1; STK_VAL = 0; STK_CTRL = 7;
    RCC_AHBENR |= (1u << 19);
    pin_mode(GPIOC, 13, 1);
    lcd_init();
    eingabe_init();
    i2c_init();
    si5351_init();
    aic_init();
    vna_init();
    warte_ms(100);
    { float g[2]; vna_messen(1000000, 0, g); vna_messen(1000000, 1, g); }   /* Audio-Kette anlaufen lassen */
    usb_init();

    ui_init();
    for (;;) { konsole_schritt(); ui_schritt(); }
}
