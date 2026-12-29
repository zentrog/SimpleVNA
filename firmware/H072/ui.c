/* Bedienung am Geraet: Anzeige der Messkurve, Marker, Bereichswahl, gefuehrte Kalibrierung, Touch-Abgleich. */
#include "regs2.h"
#include "lcd.h"
#include "usb.h"
#include "vna.h"
#include "input.h"
#include "kal.h"
#include "ui.h"

#define GX 30          /* Diagramm: linke Kante, Breite, obere Kante, Hoehe */
#define GB 290
#define GY 34
#define GH 160
#define BY 206         /* Tastenleiste unten */

#define C_BG   RGB(0, 0, 0)
#define C_TX   RGB(255, 255, 255)
#define C_GR   RGB(60, 60, 60)
#define C_S11  RGB(255, 220, 0)
#define C_S21  RGB(0, 220, 255)
#define C_MK   RGB(255, 60, 60)
#define C_TA   RGB(30, 50, 120)
#define C_RD   RGB(255, 80, 80)
#define C_GN   RGB(0, 230, 0)

extern uint32_t ms_zaehler(void);
extern void *memcpy(void *d, const void *s, unsigned n);
extern void *memset(void *d, int v, unsigned n);

static const struct { uint32_t a, b; const char *name; } BAND[] = {
    {50000, 30000000, "50K-30M"}, {30000000, 300000000, "30-300M"}, {300000000, 900000000, "300-900M"},
    {900000000, 1500000000, "0.9-1.5G"}, {50000, 900000000, "50K-900M"}, {50000, 1500000000, "50K-1.5G"},
};
#define NBAND (int)(sizeof BAND / sizeof BAND[0])

static int band = 4;
static int modus;                  /* 0 S11 dB, 1 S21 dB, 2 SWR, 3 S11 und S21 */
static int halt, marker = 50;
static int lauf_i;
static cz roh[2][UN];
static float wert[2][UN];
static einst_t einst;
extern int bandbreite;

static const char *MODUS[] = {"S11 DB", "S21 DB", "S11 SWR", "S11+S21"};
static uint32_t ufreq(int i) { return (uint32_t)(BAND[band].a + (uint64_t)(BAND[band].b - BAND[band].a) * i / (UN - 1)); }
static int brauche(int ch) { return ch == 0 ? (modus != 1) : (modus == 1 || modus == 3); }

/* ---- kleine Hilfen ---- */
static void warte_poll(uint32_t t) { uint32_t s = ms_zaehler(); while (ms_zaehler() - s < t) konsole_schritt(); }
static int slen(const char *s) { int n = 0; while (s[n]) n++; return n; }
static void text_mitte(int x, int w, int y, const char *s, int mass, uint16_t fg, uint16_t bg) {
    int b = slen(s) * 6 * mass - mass; lcd_text(x + (w - b) / 2, y, s, mass, fg, bg);
}
static int fmt_u(char *o, uint32_t v) { char t[12]; int n = 0, k = 0; do { t[n++] = '0' + v % 10; v /= 10; } while (v); while (n) o[k++] = t[--n]; return k; }
static int fmt_f(char *o, float x, int nk) {            /* Dezimalzahl mit nk Nachkommastellen */
    int k = 0; if (x < 0) { o[k++] = '-'; x = -x; }
    uint32_t p = 1; for (int i = 0; i < nk; i++) p *= 10;
    uint32_t v = (uint32_t)(x * p + 0.5f);
    k += fmt_u(o + k, v / p);
    if (nk) { o[k++] = '.'; uint32_t fr = v % p; for (int i = nk - 1; i >= 0; i--) { o[k + i] = '0' + fr % 10; fr /= 10; } k += nk; }
    return k;
}
static int fmt_hz(char *o, uint32_t f) {
    int k = 0;
    if (f < 1000000u) { k += fmt_u(o, f / 1000); o[k++] = 'K'; }
    else if (f < 1000000000u) { k += fmt_f(o, f / 1e6f, f < 100000000u ? 2 : 1); o[k++] = 'M'; }
    else { k += fmt_f(o, f / 1e9f, 3); o[k++] = 'G'; }
    o[k] = 0; return k;
}
static void taste_zeichne(int x, int y, int w, int h, const char *s, int mass, uint16_t farbe) {
    lcd_fill(x, y, w, h, RGB(160, 160, 160)); lcd_fill(x + 2, y + 2, w - 4, h - 4, farbe);
    text_mitte(x, w, y + (h - 7 * mass) / 2, s, mass, C_TX, farbe);
}

/* ---- Beruehrfeld ---- */
static int tx0 = 745, ty0 = 1026, tx1 = 3258, ty1 = 3022;
static int roh_tipp(int *x, int *y) {
    int sx = 0, sy = 0, ok = 0, a, b;
    if (!touch_lesen(&a, &b)) return 0;                   /* schnelle Pruefung zuerst */
    for (int i = 0; i < 4; i++) { if (touch_lesen(&a, &b)) { sx += a; sy += b; ok++; } warte_us(200); }
    if (ok < 3) return 0;
    *x = sx / ok; *y = sy / ok; return 1;
}
static int tipp(int *px, int *py) {
    int x, y; if (!roh_tipp(&x, &y)) return 0;
    int a = 30 + (x - tx0) * 260 / (tx1 - tx0), b = 30 + (y - ty0) * 180 / (ty1 - ty0);
    *px = a < 0 ? 0 : a > 319 ? 319 : a; *py = b < 0 ? 0 : b > 239 ? 239 : b; return 1;
}
static void warte_los(void) { int x, y; uint32_t t = ms_zaehler(); while (ms_zaehler() - t < 60 || roh_tipp(&x, &y)) { konsole_schritt(); if (roh_tipp(&x, &y)) t = ms_zaehler(); } }

static void touch_abgleich(void) {
    static const int KX[2] = {30, 290}, KY[2] = {30, 210};
    int rx[2], ry[2];
    for (int k = 0; k < 2; k++) {
        lcd_fill(0, 0, 320, 240, C_BG);
        text_mitte(0, 320, 100, "TIPPE AUF DAS KREUZ", 2, C_TX, C_BG);
        lcd_fill(KX[k] - 10, KY[k], 21, 1, C_TX); lcd_fill(KX[k], KY[k] - 10, 1, 21, C_TX);
        int x, y; while (!roh_tipp(&x, &y)) konsole_schritt();
        rx[k] = x; ry[k] = y; warte_los();
    }
    if (rx[1] != rx[0] && ry[1] != ry[0]) {
        /* Abbildung: Bild = 30 + (roh - t0) * 260 / (t1 - t0) mit t0 bei Bild 30 und t1 bei Bild 290 (x) bzw. 210 (y) */
        tx0 = rx[0]; tx1 = rx[1]; ty0 = ry[0]; ty1 = ry[1];
        einst.tx0 = tx0; einst.ty0 = ty0; einst.tx1 = tx1; einst.ty1 = ty1; einst.modus = modus;
        einst_speichere(&einst);
    }
}

/* ---- Zeichnen ---- */
static void ymass(float *oben, float *unten, int *teile) {
    if (modus == 0) { *oben = 0; *unten = -60; *teile = 6; }
    else if (modus == 2) { *oben = 7; *unten = 1; *teile = 6; }
    else { *oben = 0; *unten = -90; *teile = 9; }
}
static void gitter_beschriftung(void) {
    float o, u; int teile; ymass(&o, &u, &teile);
    lcd_fill(0, GY, GX, GH, C_BG);
    for (int k = 0; k <= teile; k++) {
        float v = o + (u - o) * k / teile; char b[8]; int q = fmt_f(b, v, 0); b[q] = 0;
        int y = GY + (GH - 1) * k / teile - 3; if (y < GY) y = GY; if (y > GY + GH - 8) y = GY + GH - 8;
        lcd_text(0, y, b, 1, RGB(160, 160, 160), C_BG);
    }
    char b[24]; int q = fmt_hz(b, BAND[band].a); lcd_fill(GX, GY + GH + 1, GB, 9, C_BG); lcd_text(GX, GY + GH + 3, b, 1, RGB(160, 160, 160), C_BG);
    q = fmt_hz(b, BAND[band].b); lcd_text(GX + GB - q * 6, GY + GH + 3, b, 1, RGB(160, 160, 160), C_BG);
}
static float werte_bei(int t, float pos) {              /* lineare Zwischenwerte: pos in Punkten */
    int i = (int)pos; if (i >= UN - 1) return wert[t][UN - 1];
    float f = pos - i; return wert[t][i] + (wert[t][i + 1] - wert[t][i]) * f;
}
static int ypix(float v, float o, float u) {
    float f = (o - v) / (o - u); if (f < 0) f = 0; if (f > 1) f = 1; return (int)(f * (GH - 1) + 0.5f);
}
static void zeichne_graph(void) {
    float o, u; int teile; ymass(&o, &u, &teile);
    static uint16_t sp[GH];
    int gy[10]; for (int k = 0; k <= teile; k++) gy[k] = (GH - 1) * k / teile;
    int mx = marker * (GB - 1) / (UN - 1);
    int nt = (modus == 3) ? 2 : 1; int kanal[2] = {modus == 1 ? 1 : 0, 1};
    int vor[2] = {-1, -1};
    for (int cx = 0; cx < GB; cx++) {
        for (int j = 0; j < GH; j++) sp[j] = C_BG;
        if (cx % (GB / 10) == 0 || cx == GB - 1) for (int j = 0; j < GH; j++) sp[j] = C_GR;
        for (int k = 0; k <= teile; k++) sp[gy[k]] = C_GR;
        for (int t = 0; t < nt; t++) {
            int ch = kanal[t];
            float v = werte_bei(ch, cx * (UN - 1) / (float)(GB - 1));
            int y = ypix(v, o, u);
            int a = vor[t] < 0 ? y : vor[t], b = y; if (a > b) { int s = a; a = b; b = s; }
            uint16_t farbe = (modus == 3 && t == 1) ? C_S21 : (modus == 1 ? C_S21 : C_S11);
            for (int j = a; j <= b; j++) sp[j] = farbe;
            vor[t] = y;
        }
        if (cx == mx) for (int j = 0; j < GH; j++) sp[j] = C_MK;
        lcd_spalte(GX + cx, GY, GH, sp);
    }
}
static int kal_ok_anzeige(void) {            /* 2 = ganz kalibriert, 1 = teilweise, 0 = roh */
    int a = (modus != 1) ? kal_s11 : 1, b = (modus == 1 || modus == 3) ? kal_s21 : 1;
    if (modus == 0 || modus == 2) return kal_s11 ? 2 : 0;
    if (modus == 1) return kal_s21 ? 2 : 0;
    return (a && b) ? 2 : (kal_s11 || kal_s21) ? 1 : 0;
}
static void zeichne_kopf(void) {
    char b[40]; int q = 0; const char *m = MODUS[modus]; while (*m) b[q++] = *m++; b[q++] = ' ';
    const char *n = BAND[band].name; while (*n) b[q++] = *n++; b[q++] = ' '; b[q] = 0;
    lcd_text(2, 2, b, 2, C_TX, C_BG);
    int s = kal_ok_anzeige();
    const char *t = s == 2 ? "KAL " : s == 1 ? "TEIL" : "ROH ";
    lcd_text(2 + q * 12, 2, t, 2, s == 2 ? C_GN : C_RD, C_BG);
    if (halt) lcd_text(2 + (q + 5) * 12, 2, "HALT", 2, RGB(255, 160, 0), C_BG);
    /* Markerzeile */
    char z[40]; int k = 0; k += fmt_hz(z + k, ufreq(marker)); z[k++] = ' ';
    for (int t2 = 0; t2 < ((modus == 3) ? 2 : 1); t2++) {
        int ch = (modus == 1 || t2 == 1) ? 1 : 0; float v = wert[ch][marker];
        if (modus == 2) { k += fmt_f(z + k, v, 2); }
        else { k += fmt_f(z + k, v, 1); z[k++] = 'D'; z[k++] = 'B'; }
        z[k++] = ' ';
    }
    while (k < 26) z[k++] = ' ';
    z[k] = 0; lcd_text(2, 18, z, 2, C_MK, C_BG);
}
static void zeichne_tasten(void) {
    static const char *T[5] = {"BAND", "KAL", "ANZ", "HALT", "SYS"};
    for (int k = 0; k < 5; k++) taste_zeichne(3 + k * 63, BY, 60, 32, k == 3 && halt ? "LAUF" : T[k], 2, C_TA);
}
static void rahmen(void) {
    lcd_fill(0, 0, 320, 240, C_BG);
    gitter_beschriftung(); zeichne_tasten(); zeichne_kopf(); zeichne_graph();
}
static void neu_berechnen(void) {
    for (int i = 0; i < UN; i++) {
        cz g = roh[0][i];
        if (kal_s11) g = kal_s11_an(i, g);
        float p = g.r * g.r + g.i * g.i;
        wert[0][i] = db10(p);
        float rho = wurzel(p); if (rho > 0.99f) rho = 0.99f;
        float swr = (1 + rho) / (1 - rho);
        if (modus == 2) wert[0][i] = swr;
        cz s = roh[1][i];
        if (kal_s21) s = kal_s21_an(i, s);
        wert[1][i] = db10(s.r * s.r + s.i * s.i);
    }
}

/* ---- Messen ---- */
static void messe_punkt(int i, int ch) {
    float g[2]; if (vna_messen(ufreq(i), ch, g)) { g[0] = g[1] = 0; }
    roh[ch][i].r = g[0]; roh[ch][i].i = g[1];
}
static void messe_ganz(int ch) { for (int i = 0; i < UN; i++) { messe_punkt(i, ch); konsole_schritt(); } }

static void lade_kal(void) { kal_suche(BAND[band].a, BAND[band].b, UN); }

/* ---- Untermenues ---- */
static int wahl_tasten(const char *titel, const char *const *namen, int n, int zurueck) {
    /* n Tasten in 3 Spalten; liefert Index oder -1 (Zurueck) */
    lcd_fill(0, 0, 320, 240, C_BG);
    text_mitte(0, 320, 8, titel, 2, C_TX, C_BG);
    for (int k = 0; k < n; k++) taste_zeichne(6 + (k % 3) * 105, 40 + (k / 3) * 50, 100, 42, namen[k], 2, C_TA);
    if (zurueck) taste_zeichne(110, 200, 100, 34, "ZURUECK", 2, RGB(90, 40, 40));
    for (;;) {
        konsole_schritt();
        int x, y; if (!tipp(&x, &y)) continue;
        int r = -2;
        for (int k = 0; k < n; k++) { int bx = 6 + (k % 3) * 105, by = 40 + (k / 3) * 50; if (x >= bx && x < bx + 100 && y >= by && y < by + 42) r = k; }
        if (zurueck && x >= 110 && x < 210 && y >= 200 && y < 234) r = -1;
        if (r != -2) { warte_los(); return r; }
    }
}

static void menue_band(void) {
    const char *n[NBAND]; for (int k = 0; k < NBAND; k++) n[k] = BAND[k].name;
    int r = wahl_tasten("FREQUENZBEREICH", n, NBAND, 1);
    if (r >= 0) { band = r; lade_kal(); lauf_i = 0; marker = 50; memset(roh, 0, sizeof roh); }
}

static int schritt_dialog(const char *zeile1, const char *zeile2, const char *taste_links, const char *taste_rechts) {
    lcd_fill(0, 0, 320, 240, C_BG);
    text_mitte(0, 320, 10, "KALIBRIERUNG", 2, C_TX, C_BG);
    text_mitte(0, 320, 70, zeile1, 3, C_S11, C_BG);
    text_mitte(0, 320, 110, zeile2, 2, C_TX, C_BG);
    taste_zeichne(10, 170, 140, 50, taste_links, 2, RGB(20, 110, 40));
    taste_zeichne(170, 170, 140, 50, taste_rechts, 2, RGB(90, 40, 40));
    for (;;) {
        konsole_schritt();
        int x, y; if (!tipp(&x, &y)) continue;
        if (y >= 170 && y < 220 && x >= 10 && x < 150) { warte_los(); return 1; }
        if (y >= 170 && y < 220 && x >= 170 && x < 310) { warte_los(); return 0; }
    }
}
static void meldung(const char *s, uint16_t farbe) {
    lcd_fill(0, 100, 320, 40, C_BG); text_mitte(0, 320, 110, s, 2, farbe, C_BG);
}
static void kalibrieren(void) {
    static const char *NAME[3] = {"OFFEN", "KURZ", "LAST"};
    cz *ziel[3] = {kal_a, kal_b, kal_c};
    for (int k = 0; k < 3; k++) {
        char z[24]; int q = 0; z[q++] = '1' + k; z[q++] = '/'; z[q++] = '4'; z[q++] = ' '; for (const char *p = NAME[k]; *p; p++) z[q++] = *p; z[q] = 0;
        if (!schritt_dialog(z, "AN PORT 1 ANSCHLIESSEN", "MESSEN", "ABBRUCH")) { lade_kal(); return; }
        meldung("MESSE ...", RGB(255, 200, 0));
        messe_ganz(0);
        memcpy(ziel[k], roh[0], sizeof roh[0]);
    }
    kal_rechne(UN);
    kal_s21 = 0;
    if (schritt_dialog("4/4 DURCHGANG", "PORT 1 MIT PORT 2 VERBINDEN", "MESSEN", "OHNE S21")) {
        meldung("MESSE ...", RGB(255, 200, 0));
        messe_ganz(1);
        memcpy(kal_t, roh[1], sizeof roh[1]); kal_s21 = 1;
    }
    meldung("SPEICHERE ...", RGB(255, 200, 0));
    int f = kal_speichere(BAND[band].a, BAND[band].b, UN);
    meldung(f ? "SPEICHERN FEHLGESCHLAGEN" : "FERTIG", f ? C_RD : C_GN);
    warte_poll(900);
}

static void menue_sys(void) {
    static const char *N[3] = {"TOUCH", "KAL LOESCH", "INFO"};
    int r = wahl_tasten("SYSTEM", N, 3, 1);
    if (r == 0) touch_abgleich();
    else if (r == 1) { kal_loesche(BAND[band].a, BAND[band].b, UN); lade_kal(); }
    else if (r == 2) {
        lcd_fill(0, 0, 320, 240, C_BG);
        text_mitte(0, 320, 20, "SIMPLEVNA H", 3, C_TX, C_BG);
        text_mitte(0, 320, 60, "VERSION 0.3  STUFE 3", 2, C_S11, C_BG);
        text_mitte(0, 320, 90, lcd_typ(), 2, RGB(180, 180, 180), C_BG);
        text_mitte(0, 320, 120, usb_bereit() ? "USB: VERBUNDEN" : "USB: NICHT VERBUNDEN", 2, usb_bereit() ? C_GN : RGB(180, 180, 180), C_BG);
        taste_zeichne(110, 190, 100, 34, "ZURUECK", 2, RGB(90, 40, 40));
        for (;;) { konsole_schritt(); int x, y; if (tipp(&x, &y) && y >= 190) { warte_los(); break; } }
    }
}

/* ---- Hauptschleife der Oberflaeche ---- */
void ui_init(void) {
    lcd_fill(0, 0, 320, 240, C_BG);
    text_mitte(0, 320, 90, "SIMPLEVNA H", 4, C_TX, C_BG);
    text_mitte(0, 320, 140, "VERSION 0.3", 2, RGB(180, 180, 180), C_BG);
    if (einst_lade(&einst)) {
        if (einst.tx1 != einst.tx0 && einst.ty1 != einst.ty0) { tx0 = einst.tx0; ty0 = einst.ty0; tx1 = einst.tx1; ty1 = einst.ty1; }
        if (einst.modus >= 0 && einst.modus < 4) modus = einst.modus;
        einst.magic = 0;
    } else { einst.tx0 = tx0; einst.ty0 = ty0; einst.tx1 = tx1; einst.ty1 = ty1; }
    warte_poll(700);
    if (taste_lesen() & 2) touch_abgleich();
    lade_kal();
    for (int i = 0; i < UN; i++) { wert[0][i] = wert[1][i] = -100; }
    rahmen();
}

void ui_schritt(void) {
    static uint32_t letzte_taste;
    static int war_touch;
    int x, y;
    int t = tipp(&x, &y);
    if (t && !war_touch) {
        war_touch = 1;
        if (y >= BY) {
            int k0 = (x - 3) / 63; warte_los(); x = 3 + k0 * 63;
            int k = k0;
            if (k == 0) menue_band();
            else if (k == 1) kalibrieren();
            else if (k == 2) { modus = (modus + 1) & 3; einst.modus = modus; }
            else if (k == 3) halt = !halt;
            else if (k == 4) menue_sys();
            warte_los(); war_touch = 0; lauf_i = 0;
            neu_berechnen(); rahmen();
            return;
        }
    }
    if (t && x >= GX && y >= GY && y < GY + GH) {
        int m = (x - GX) * (UN - 1) / (GB - 1); if (m < 0) m = 0; if (m > UN - 1) m = UN - 1;
        if (m != marker) { marker = m; zeichne_graph(); zeichne_kopf(); }
    }
    if (!t) war_touch = 0;
    int w = taste_lesen();
    if (w && ms_zaehler() - letzte_taste > 180) {
        letzte_taste = ms_zaehler();
        if (w & 2) { halt = !halt; zeichne_tasten(); zeichne_kopf(); warte_poll(250); }
        else if (w & 4) { if (marker < UN - 1) marker++; zeichne_graph(); zeichne_kopf(); }
        else if (w & 1) { if (marker > 0) marker--; zeichne_graph(); zeichne_kopf(); }
    }
    if (halt) return;
    for (int ch = 0; ch < 2; ch++) if (brauche(ch)) messe_punkt(lauf_i, ch);
    if (++lauf_i >= UN) { lauf_i = 0; neu_berechnen(); zeichne_graph(); zeichne_kopf(); }
}
