/* Si5351 als Taktgeber: CLK0 = f + ZF, CLK1 = f, CLK2 = 8 MHz fuer den Audio-Chip.
 * Rechenweg nach Herstellernotiz AN619 (PLL-/Multisynth-Register). Oberhalb von 100 MHz wird mit Oberwellen gearbeitet;
 * die Stufentabelle (Teiler, Oberwellenzahl, Treiberstaerke, Verstaerkung) ist ein Messwert der Platine H v3.x. */
#include "vna.h"

#define ADR 0x60
#define XTAL 26000000u
#define ZF 12000u
#define AUDIO_REF 8000000u
#define PLL_N2 32

enum { MODE_FIXPLL = 1, MODE_MULT = 2 };
typedef struct { uint32_t f; uint8_t mode; uint8_t div; uint8_t mul, omul; uint8_t pow, opow; uint8_t lg, rg; } band_t;
/* f = obere Grenze der Stufe in Hz. Treiberstaerke: 0 = 2 mA, 1 = 4 mA, 2 = 6 mA, 3 = 8 mA. */
static const band_t BAND[] = {
    {0, 0, 0, 0, 0, 0, 0, 255, 255},
    {26000, MODE_FIXPLL, 8, 1, 1, 0, 0, 0, 0},
    {100000000, MODE_FIXPLL, 32, 1, 1, 0, 0, 0, 0},
    {0, MODE_MULT, 8, 1, 1, 3, 2, 0, 0},      /* Obergrenze je Stufe = PLL-Grenze * Oberwelle / Teiler (band_grenze) */
    {0, MODE_MULT, 6, 1, 1, 3, 2, 0, 0},
    {0, MODE_MULT, 4, 1, 1, 3, 2, 0, 0},
    {0, MODE_MULT, 8, 3, 5, 3, 2, 40, 40},   /* ab hier 3., 5., 7. Oberwelle */
    {0, MODE_MULT, 6, 3, 5, 3, 2, 40, 40},
    {0, MODE_MULT, 4, 3, 5, 3, 2, 50, 50},
    {0, MODE_MULT, 4, 5, 7, 3, 2, 70, 70},
    {0, MODE_MULT, 4, 7, 9, 3, 3, 70, 70},
    {0, MODE_MULT, 4, 9, 11, 3, 3, 85, 85},
    {0, MODE_MULT, 4, 11, 12, 3, 3, 95, 95},
};
#define NBAND (sizeof BAND / sizeof BAND[0])

uint32_t pllmax_mhz = 1050;   /* hoechste PLL-Frequenz der Sendeseite (VCO) in MHz */
static int aktuelles_band, aktuelle_f;
static uint8_t clk_cache[3];

static void schreibe(uint8_t reg, uint8_t v) { uint8_t b[2] = {reg, v}; i2c_write(ADR, b, 2); }

static void approx(uint32_t *n, uint32_t *d, uint32_t max) {
    uint32_t denom = *d, num = *n, a, p0 = 0, q0 = 1, p1 = 1, q1 = 0;
    while (1) {
        if (num == 0 || (q1 += (a = denom / num) * q0) > max) { *n = p0; *d = q0; return; }
        denom -= a * num; p1 += a * p0;
        if (denom == 0 || (q0 += (a = num / denom) * q1) > max) { *n = p1; *d = q1; return; }
        num -= a * denom; p0 += a * p1;
    }
}

static void pll_setzen(uint8_t reg, uint32_t mult, uint32_t num, uint32_t denom) {
    uint32_t P1 = mult - 4 * 128, P2 = num, P3 = denom;
    uint8_t r[9] = {reg, P3 >> 8, P3, (P1 >> 16) & 3, P1 >> 8, P1, ((P3 >> 12) & 0xF0) | ((P2 >> 16) & 0x0F), P2 >> 8, P2};
    i2c_write(ADR, r, 9);
}

static void ms_setzen(int kanal, uint32_t div, uint32_t num, uint32_t denom, uint32_t rdiv, uint8_t ctrl) {
    static const uint8_t base[3] = {42, 50, 58};
    uint32_t P1 = div - 4 * 128, P2 = num, P3 = denom;
    uint8_t rd = rdiv << 4;
    if (P1 == 0) rd |= 3 << 2;
    uint8_t r[9] = {base[kanal], P3 >> 8, P3, ((P1 >> 16) & 3) | rd, P1 >> 8, P1, ((P3 >> 12) & 0xF0) | ((P2 >> 16) & 0x0F), P2 >> 8, P2};
    i2c_write(ADR, r, 9);
    ctrl |= 3 << 2;                 /* Eingang: Multisynth */
    if (num == 0) ctrl |= 1 << 6;   /* ganzzahlig */
    if (clk_cache[kanal] != ctrl) { schreibe(16 + kanal, ctrl); clk_cache[kanal] = ctrl; }
}

/* Multisynth so einstellen, dass bei fester PLL-Frequenz pll die Ausgangsfrequenz f entsteht */
static void ms_fest_pll(int kanal, uint64_t pll, uint32_t f, uint32_t rdiv, uint8_t ctrl) {
    pll <<= (7 - rdiv);
    uint32_t div = (uint32_t)(pll / f);
    uint32_t num = (uint32_t)(pll % f), denom = f;
    approx(&num, &denom, (1u << 20) - 1);
    if (num == denom) { num = 0; div++; }
    ms_setzen(kanal, div, num, denom, rdiv, ctrl);
}

/* PLL so einstellen, dass bei festem Teiler div die Ausgangsfrequenz pll/div entsteht (pll = f * Teiler) */
static void pll_frequenz(uint8_t reg, uint64_t pll, uint32_t div) {
    pll <<= 7;
    uint32_t xtal = XTAL * div;
    uint32_t multi = (uint32_t)(pll / xtal);
    uint32_t num = (uint32_t)(pll % xtal), denom = xtal;
    approx(&num, &denom, (1u << 20) - 1);
    if (num == denom) { num = 0; multi++; }
    pll_setzen(reg, multi, num, denom);
}

void si5351_init(void) {
    schreibe(3, 0xFF);                         /* alle Ausgaenge aus */
    uint8_t aus[4] = {16, 0x80, 0x80, 0x80};
    i2c_write(ADR, aus, 4);
    schreibe(183, 0x40);                       /* Quarzlast 6 pF (wie die Originalfirmware) */
    schreibe(3, 0xF8);                         /* CLK0..2 ein */
    aktuelles_band = 0; aktuelle_f = 0;
    clk_cache[0] = clk_cache[1] = clk_cache[2] = 0;
    si5351_frequenz(XTAL);                     /* irgendeine Frequenz, damit der Audio-Chip seinen Takt bekommt */
}

static uint32_t band_grenze(unsigned i) {
    if (i < 3) return BAND[i].f;                                  /* Grundwelle mit fester PLL */
    return (uint32_t)((uint64_t)pllmax_mhz * 1000000u * BAND[i].mul / BAND[i].div);
}
static int harmonik_stufe(uint32_t f) {
    for (unsigned i = 0; i < NBAND; i++) {
        if (f <= band_grenze(i)) return i;
    }
    return NBAND - 1;
}

int si5351_frequenz(uint32_t f) {
    uint32_t rdiv = 0, band;
    if (f == 0) return 0;
    uint32_t of = f + ZF;
    if (f < BAND[1].f) { rdiv = 7; band = 1; }
    else if (f <= 1000000u) { rdiv = 4; band = 2; }
    else band = harmonik_stufe(f);
    uint8_t ds = BAND[band].pow, ods = BAND[band].opow;
    if (f < BAND[1].f) ds = ods = 0;
    if (f == (uint32_t)aktuelle_f) return 100;
    if (aktuelles_band != (int)band) {
        if (BAND[aktuelles_band].lg != BAND[band].lg || BAND[aktuelles_band].rg != BAND[band].rg)
            aic_verstaerkung(BAND[band].lg, BAND[band].rg);
    }
    uint32_t mul = BAND[band].mul, omul = BAND[band].omul;
    int warte = 100;
    if (BAND[band].mode == MODE_FIXPLL) {
        uint32_t n = BAND[band].div;
        if (aktuelles_band != (int)band) {
            pll_setzen(26, (n << 7), 0, 1);
            pll_setzen(34, (PLL_N2 << 7), 0, 1);
            ms_fest_pll(2, (uint64_t)XTAL * PLL_N2, AUDIO_REF, 0, 0 | (1 << 5));
        }
        ms_fest_pll(0, (uint64_t)omul * XTAL * n, of, rdiv, ods);
        ms_fest_pll(1, (uint64_t)mul * XTAL * n, f, rdiv, ds);
        warte = 100;
    } else {
        uint32_t fd = BAND[band].div;
        pll_frequenz(26, (uint64_t)of * fd, omul);
        pll_frequenz(34, (uint64_t)f * fd, mul);
        if (BAND[aktuelles_band].div != BAND[band].div || BAND[aktuelles_band].mode != MODE_MULT) {
            ms_setzen(0, fd << 7, 0, 1, rdiv, ods);
            ms_setzen(1, fd << 7, 0, 1, rdiv, ds | (1 << 5));
        }
        ms_fest_pll(2, (uint64_t)f * fd, AUDIO_REF * mul, rdiv, 1 << 5);
        warte = 140;
    }
    if (aktuelles_band != (int)band) {
        warte_us(4000);
        schreibe(177, 0xA0 | 0x0C);            /* beide PLL neu starten */
        aktuelles_band = band;
        warte = 5000;
    }
    aktuelle_f = f;
    return warte;
}

void si5351_neu(void) { aktuelles_band = 0; aktuelle_f = 0; }   /* naechste Frequenz stellt alles neu ein */
