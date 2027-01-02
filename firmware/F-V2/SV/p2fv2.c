/*
 * SimpleVNA fuer den NanoVNA-F V2: zwei Tore (S11 und S21), 50 kHz bis 3 GHz.
 *
 * Der F V2 misst nur von Tor 1 aus (S11 ueber die Bruecke, S21 ueber Tor 2). Die Kalibrierung ist die
 * uebliche Ein-Weg-Kalibrierung mit idealen Normalen: OFFEN, KURZ, LAST (S11, dazu S21 der Last als
 * Uebersprechen) und DURCHGANG (S21 als Uebertragung). Jeder Bereich hat seine eigene Kalibrierung im Flash.
 * GPL v3 oder neuer.
 */
#include <stdint.h>
#include <string.h>
#include <math.h>
#include "board.h"
#include "rf.h"

typedef struct { float re, im; } cpx;
#define NS P2_POINTS

static const uint64_t ranges[P2_RANGES][2] = {
  { 50000u, 3000000000ull }, { 1000000u, 60000000u }, { 50000000u, 200000000u },
  { 380000000u, 520000000u }, { 2300000000ull, 2600000000ull },
};
#ifdef DT_FV2_REVC
#define NSAMP_LIVE 360u   /* Rev.C: 600 kHz Abtastung, Vielfache von 4 */
#define NSAMP_CAL  1200u
#else
#define NSAMP_LIVE 450u
#define NSAMP_CAL  1500u
#endif

enum { OPEN, SHORT, LOAD, THRU };
static uint8_t range, loaded, have, have_std;         /* have_std: bit n = standard n measured in this calibration */
static int next, bad, bad_last;
static cpx std11[4][NS], std21[4][NS];                /* the raw standards of the calibration being made */
static cpx ed[NS], es[NS], er[NS], ex[NS], et[NS];    /* the error terms */
static uint8_t cal_valid;
static float live[NS][4];                             /* corrected S11 re, im and S21 re, im of the last sweep */

static uint64_t freq_at(int i) { return ranges[range][0] + (ranges[range][1] - ranges[range][0]) * (uint32_t)i / (NS - 1); }
uint64_t p2_freq(int i) { return freq_at(i); }
int p2_range(void) { return range; }
int p2_cal_ok(void) { return cal_valid; }
int p2_have(void) { return have; }
int p2_next(void) { return next; }
int p2_bad(void) { return bad_last; }
void p2_get(int i, float v[4]) { v[0] = live[i][0]; v[1] = live[i][1]; v[2] = live[i][2]; v[3] = live[i][3]; }

static cpx c_sub(cpx a, cpx b) { return (cpx){ a.re - b.re, a.im - b.im }; }
static cpx c_mul(cpx a, cpx b) { return (cpx){ a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re }; }
static cpx c_div(cpx a, cpx b) {
  float d = b.re * b.re + b.im * b.im;
  if (d < 1e-30f) d = 1e-30f;
  return (cpx){ (a.re * b.re + a.im * b.im) / d, (a.im * b.re - a.re * b.im) / d };
}

/* one point: raw S11 and S21; 0 good, < 0 no reading */
static int measure(int i, uint32_t nsamp, cpx *s11, cpx *s21) {
  cf_t g, h;
  rf_set_freq((uint32_t)freq_at(i));
  if (!rf_measure_s11(&g, nsamp) || g.re != g.re || g.im != g.im) return -1;
  if (!rf_measure_s21(&h, nsamp) || h.re != h.re || h.im != h.im) return -1;
  s11->re = g.re; s11->im = g.im; s21->re = h.re; s21->im = h.im;
  return 0;
}

/* corrected readings */
static void apply(int i, cpx m11, cpx m21, float out[4]) {
  cpx mm = c_sub(m11, ed[i]);                       /* S11a = m' / (Er + Es m') */
  cpx den = { er[i].re + (es[i].re * mm.re - es[i].im * mm.im), er[i].im + (es[i].re * mm.im + es[i].im * mm.re) };
  cpx a = c_div(mm, den);
  cpx t = c_div(c_sub(m21, ex[i]), et[i]);          /* S21a = (m21 - Ex) / Et */
  out[0] = a.re; out[1] = a.im; out[2] = t.re; out[3] = t.im;
}

/* ---------------- Flash: eine Kalibrierung je Bereich ---------------- */
#define CAL_MAGIC 0x32463256u                       /* "V2F2" */
#define CAL_REV   1u
typedef struct { uint32_t magic, rev, range, points, sum; } head_t;
static uint32_t cal_addr(int r) { return LV_P2_CAL_BASE + (uint32_t)r * 0x2000u; }
static uint32_t sum_of(const void *p, uint32_t bytes, uint32_t s) {
  const uint32_t *w = (const uint32_t *)p;
  for (uint32_t i = 0; i < bytes / 4; i++) s = (s << 1 | s >> 31) ^ w[i];
  return s;
}
static uint32_t terms_sum(void) {
  uint32_t s = 0;
  s = sum_of(ed, sizeof ed, s); s = sum_of(es, sizeof es, s); s = sum_of(er, sizeof er, s);
  s = sum_of(ex, sizeof ex, s); s = sum_of(et, sizeof et, s);
  return s;
}
static int cal_save(void) {
  uint32_t a = cal_addr(range);
  if (!lv_flash_erase(a, 0x2000u)) return 0;
  head_t h = { CAL_MAGIC, CAL_REV, range, NS, terms_sum() };
  uint32_t o = a + sizeof h;
  if (!lv_flash_write(o, ed, sizeof ed)) return 0; o += sizeof ed;
  if (!lv_flash_write(o, es, sizeof es)) return 0; o += sizeof es;
  if (!lv_flash_write(o, er, sizeof er)) return 0; o += sizeof er;
  if (!lv_flash_write(o, ex, sizeof ex)) return 0; o += sizeof ex;
  if (!lv_flash_write(o, et, sizeof et)) return 0;
  return lv_flash_write(a, &h, sizeof h);           /* last: a cut-off save stays invalid */
}
static int cal_load(int r) {
  uint32_t a = cal_addr(r);
  const head_t *h = (const head_t *)a;
  if (h->magic != CAL_MAGIC || h->rev != CAL_REV || h->points != NS || h->range != (uint32_t)r) return 0;
  uint32_t o = a + sizeof *h;
  memcpy(ed, (const void *)o, sizeof ed); o += sizeof ed;
  memcpy(es, (const void *)o, sizeof es); o += sizeof es;
  memcpy(er, (const void *)o, sizeof er); o += sizeof er;
  memcpy(ex, (const void *)o, sizeof ex); o += sizeof ex;
  memcpy(et, (const void *)o, sizeof et);
  if (terms_sum() != h->sum) return 0;
  return 1;
}

static void restart(void) { next = 0; bad = 0; have = 0; bad_last = 0; }
void p2_open(void) {
  if (!loaded) { loaded = 1; cal_valid = (uint8_t)cal_load(range); }
  restart();
}
void p2_set_range(int r) {
  range = (uint8_t)((r % P2_RANGES + P2_RANGES) % P2_RANGES);
  cal_valid = (uint8_t)cal_load(range);
  have_std = 0;
  restart();
}

/* ---------------- Live-Messung ---------------- */
int p2_step(void) {
  if (next == 0) { lv_sweep_begin(); bad = 0; }
  cpx a, b;
  int e = measure(next, NSAMP_LIVE, &a, &b);
  if (e < 0) { bad++; live[next][0] = live[next][1] = live[next][2] = live[next][3] = 0; }
  else if (cal_valid) apply(next, a, b, live[next]);
  else { live[next][0] = a.re; live[next][1] = a.im; live[next][2] = b.re; live[next][3] = b.im; }
  lv_console_poll();
  if (++next < NS) return 0;
  next = 0; have = 1; bad_last = bad;
  return 1;
}

/* ---------------- Kalibrieren ---------------- */
static void solve(void) {
  for (int i = 0; i < NS; i++) {
    cpx l = std11[LOAD][i];
    ed[i] = l;
    cpx o = c_sub(std11[OPEN][i], l), s = c_sub(std11[SHORT][i], l);
    cpx sum = { s.re + o.re, s.im + o.im }, dif = { o.re - s.re, o.im - s.im };
    es[i] = c_div(sum, dif);                         /* Es = (O' + S') / (O' - S') */
    cpx k = { 1 + es[i].re, es[i].im };              /* Er = -(1 + Es) S' */
    er[i] = c_mul(k, s); er[i].re = -er[i].re; er[i].im = -er[i].im;
    ex[i] = std21[LOAD][i];
    et[i] = c_sub(std21[THRU][i], ex[i]);
  }
}
int p2_cal_measure(int step) {                       /* 0 open, 1 short, 2 load, 3 thru (solves and saves) */
  if (step < 0 || step > 3) return -1;
  if (step == 0) have_std = 0;
  int miss = 0;
  for (int i = 0; i < NS; i++) {
    if (measure(i, NSAMP_CAL, &std11[step][i], &std21[step][i]) < 0) miss++;
    lv_console_poll();
  }
  restart();
  if (miss) return -2;
  have_std |= (uint8_t)(1u << step);
  if (step < 3) return 0;
  if ((have_std & 7u) != 7u) return -1;
  solve();
  cal_valid = 1;
  return cal_save() ? 0 : -4;
}
/* "alle Baender in einem Durchgang" braucht die SD-Karte: gibt es hier nicht */
int p2_all_std(int r, int w) { (void)r; (void)w; return -1; }
int p2_all_thru(int r) { (void)r; return -1; }
