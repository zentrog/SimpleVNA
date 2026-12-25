/*
 * DipStick for the LiteVNA 64: two ports (S11 and S21), 50 kHz to 6.3 GHz.
 *
 * Kept apart from DipStick's own one-port code, which counts in 32-bit hertz
 * and stops at 3 GHz. Measurement and calibration are AetherVNA's (aether/vna.c,
 * one-path SOLT with ideal standards). The LiteVNA measures from port 1 only:
 * S12 and S22 need the part turned round.
 * GPL v3 or later.
 */
#include "aether/hw.h"
#include "aether/vna.h"
#include "board.h"

#ifdef LV_ADAPT_RAM
int p2_points = 161;                                 /* 401 on 224 KB units (set in main.c), else the low tables' size */
_Static_assert(POINTS_MAX == 161, "adaptive image: the low tables are the 96 KB case");
#define HI_PORT2 ((uint8_t *)0x20028000u)            /* above vna.c's tables (0x20018000 + 51 KB): raw standards and the card file */
#else
_Static_assert(POINTS_MAX == P2_POINTS, "compile.sh: -DPOINTS_MAX must match P2_POINTS");
#endif

static const uint64_t ranges[P2_RANGES][2] = {
    { 50000u, 6300000000ull }, { 1000000u, 60000000u }, { 50000000u, 200000000u },
    { 380000000u, 520000000u }, { 2300000000u, 2600000000u }, { 5000000000ull, 6000000000ull },
};

/* The saved calibration: its own sectors at the top of the saved-data area */
#define CAL_ADDR  0x0807C000u
#define CAL_SIZE  0x4000u
#define CAL_MAGIC 0x32503244u                        /* "D2P2" */
typedef struct { uint32_t magic, rev, range, points, sum; } head_t;

static uint8_t range, loaded, have;
static int next, bad, bad_last;

static void use_range(void)
{
    sweep_cfg.start = ranges[range][0];
    sweep_cfg.stop = ranges[range][1];
    sweep_cfg.points = P2_POINTS;
}
int p2_range(void) { return range; }
uint64_t p2_freq(int i) { return ranges[range][0] + (ranges[range][1] - ranges[range][0]) * (uint32_t)i / (P2_POINTS - 1); }
int p2_cal_ok(void) { use_range(); return cal_valid(); }

static uint32_t sum_of(const cpx *p, int n, uint32_t s)
{
    const uint32_t *w = (const uint32_t *)p;
    for (int i = 0; i < 2 * n; i++) s = (s << 1 | s >> 31) ^ w[i];
    return s;
}
/* per point: open, short, load s11; load s21 (isolation); thru s11, s21 */
static void rec_get(int i, cpx r[6])
{
    cpx x;
    cal_std_get(CAL_OPEN, i, &r[0], &x);
    cal_std_get(CAL_SHORT, i, &r[1], &x);
    cal_std_get(CAL_LOAD, i, &r[2], &r[3]);
    cal_std_get(CAL_THRU, i, &r[4], &r[5]);
}
static int cal_save(void)
{
#ifdef LV_ADAPT_RAM
    if (p2_points > 161) return 1;                   /* 401 points do not fit the 16 KB sector: the card keeps it (sd_save) */
#endif
    if (!lv_flash_erase(CAL_ADDR, CAL_SIZE)) return 0;
    head_t h = { CAL_MAGIC, CAPTURE_REV, range, P2_POINTS, 0 };
    for (int i = 0; i < P2_POINTS; i++) {
        cpx r[6]; rec_get(i, r);
        h.sum = sum_of(r, 6, h.sum);
        if (!lv_flash_write(CAL_ADDR + sizeof h + (uint32_t)i * sizeof r, r, sizeof r)) return 0;
    }
    return lv_flash_write(CAL_ADDR, &h, sizeof h);   /* last: a cut-off save stays invalid */
}
static void cal_load(void)
{
    const head_t *h = (const head_t *)CAL_ADDR;
    const cpx *d = (const cpx *)(CAL_ADDR + sizeof *h);
    if (h->magic != CAL_MAGIC || h->rev != CAPTURE_REV || h->points != P2_POINTS || h->range >= P2_RANGES) return;
    if (sum_of(d, 6 * P2_POINTS, 0) != h->sum) return;
    range = (uint8_t)h->range;
    use_range();
    cal_reset();
    for (int i = 0; i < P2_POINTS; i++, d += 6) {
        cpx z = c_mk(0, 0);
        cal_std_put(CAL_OPEN, i, d[0], z);
        cal_std_put(CAL_SHORT, i, d[1], z);
        cal_std_put(CAL_LOAD, i, d[2], d[3]);
        cal_std_put(CAL_THRU, i, d[4], d[5]);
    }
    cal_solve();
}

/* Every range keeps its own calibration on the card (P2R0..5.CAL): a switch of the range loads
   that range's, instead of losing the one saved in the flash. Without a card nothing changes. */
extern uint16_t adc_buf[];                           /* free between measurements; the card file is built here */
#define P2_FILE_LEN (sizeof(head_t) + (uint32_t)P2_POINTS * 6u * sizeof(cpx))
#ifdef LV_ADAPT_RAM
#define sdbuf (p2_points > 161 ? HI_PORT2 + 7000 : (uint8_t *)adc_buf + 2048)   /* 401 points: 19 KB file, more than adc_buf has */
#else
static uint8_t *const sdbuf = (uint8_t *)adc_buf + 2048;
#endif
static void sd_name(char n[9]) { n[0] = 'P'; n[1] = '2'; n[2] = 'R'; n[3] = (char)('0' + range); n[4] = '.'; n[5] = 'C'; n[6] = 'A'; n[7] = 'L'; n[8] = 0; }
static void sd_save(void)
{
    head_t *h = (head_t *)sdbuf;
    cpx *d = (cpx *)(sdbuf + sizeof *h);
    uint32_t sum = 0;
    for (int i = 0; i < P2_POINTS; i++, d += 6) { rec_get(i, d); sum = sum_of(d, 6, sum); }
    h->magic = CAL_MAGIC; h->rev = CAPTURE_REV; h->range = range; h->points = P2_POINTS; h->sum = sum;
    char n[9]; sd_name(n);
    lv_sd_write(n, sdbuf, P2_FILE_LEN);
}
static void sd_load(void)
{
    char n[9]; sd_name(n);
    if (lv_sd_read(n, sdbuf, P2_FILE_LEN)) return;
    const head_t *h = (const head_t *)sdbuf;
    const cpx *d = (const cpx *)(sdbuf + sizeof *h);
    if (h->magic != CAL_MAGIC || h->rev != CAPTURE_REV || h->points != P2_POINTS || h->range != range) return;
    if (sum_of(d, 6 * P2_POINTS, 0) != h->sum) return;
    cal_reset();
    for (int i = 0; i < P2_POINTS; i++, d += 6) {
        cpx z = c_mk(0, 0);
        cal_std_put(CAL_OPEN, i, d[0], z);
        cal_std_put(CAL_SHORT, i, d[1], z);
        cal_std_put(CAL_LOAD, i, d[2], d[3]);
        cal_std_put(CAL_THRU, i, d[4], d[5]);
    }
    cal_solve();
}

/* "All bands in one pass": the three standards of every range go to the card as they are attached
   (P2Rn[O|S|L].CAL), the thru step then measures its part, solves and saves each range */
static void restart(void);
#define P2_RAW_LEN (sizeof(head_t) + (uint32_t)P2_POINTS * 2u * sizeof(cpx))
static const char std_ch[3] = { 'O', 'S', 'L' };
static void raw_name(int r, int w, char n[10]) { n[0] = 'P'; n[1] = '2'; n[2] = 'R'; n[3] = (char)('0' + r); n[4] = std_ch[w]; n[5] = '.'; n[6] = 'C'; n[7] = 'A'; n[8] = 'L'; n[9] = 0; }
int p2_all_std(int r, int w)                         /* 0 open, 1 short, 2 load; 0 done, < 0 failed */
{
    static const uint8_t which[3] = { CAL_OPEN, CAL_SHORT, CAL_LOAD };
    if (w < 0 || w > 2 || r < 0 || r >= P2_RANGES) return -1;
    range = (uint8_t)r; use_range(); cal_reset();
    int avg = sweep_cfg.avg; sweep_cfg.avg = 2;
    int e = cal_measure(which[w]);
    sweep_cfg.avg = (uint8_t)avg;
    restart();
    if (e) return -1;
    for (int i = 0; i < P2_POINTS; i++) if (pts[i].flags & (PF_LOWREF | PF_MISSED | PF_RANGE)) return -2;
    head_t *h = (head_t *)sdbuf;
    cpx *d = (cpx *)(sdbuf + sizeof *h);
    uint32_t sum = 0;
    for (int i = 0; i < P2_POINTS; i++, d += 2) { cal_std_get(which[w], i, &d[0], &d[1]); sum = sum_of(d, 2, sum); }
    h->magic = CAL_MAGIC ^ 0x55u; h->rev = CAPTURE_REV; h->range = (uint32_t)r; h->points = P2_POINTS; h->sum = sum;
    char n[10]; raw_name(r, w, n);
    return lv_sd_write(n, sdbuf, P2_RAW_LEN) ? -3 : 0;
}
static int raw_get(int r, int w, cpx *a, cpx *b)    /* one standard back from the card, 0 if it is intact */
{
    char n[10]; raw_name(r, w, n);
    if (lv_sd_read(n, sdbuf, P2_RAW_LEN)) return -1;
    const head_t *h = (const head_t *)sdbuf;
    const cpx *d = (const cpx *)(sdbuf + sizeof *h);
    if (h->magic != (CAL_MAGIC ^ 0x55u) || h->rev != CAPTURE_REV || h->points != P2_POINTS || h->range != (uint32_t)r) return -1;
    if (sum_of(d, 2 * P2_POINTS, 0) != h->sum) return -1;
    for (int i = 0; i < P2_POINTS; i++, d += 2) { a[i] = d[0]; b[i] = d[1]; }
    return 0;
}
int p2_all_thru(int r)                               /* the thru for range r; 0 done and saved, < 0 failed */
{
    static cpx ra_lo[161], rb_lo[161];
#ifdef LV_ADAPT_RAM
    cpx *ra = p2_points > 161 ? (cpx *)HI_PORT2 : ra_lo, *rb = p2_points > 161 ? (cpx *)HI_PORT2 + 401 : rb_lo;
#else
    cpx *ra = ra_lo, *rb = rb_lo;
#endif
    if (r < 0 || r >= P2_RANGES) return -1;
    static const uint8_t which[3] = { CAL_OPEN, CAL_SHORT, CAL_LOAD };
    range = (uint8_t)r; use_range(); cal_reset();
    cpx zero = c_mk(0, 0);
    for (int w = 0; w < 3; w++) {
        if (raw_get(r, w, ra, rb)) return -4;
        for (int i = 0; i < P2_POINTS; i++) cal_std_put(which[w], i, ra[i], w == 2 ? rb[i] : zero);
    }
    int avg = sweep_cfg.avg; sweep_cfg.avg = 2;
    int e = cal_measure(CAL_THRU);
    sweep_cfg.avg = (uint8_t)avg;
    restart();
    if (e) return -1;
    for (int i = 0; i < P2_POINTS; i++) if (pts[i].flags & (PF_LOWREF | PF_MISSED | PF_RANGE)) return -2;
    if (cal_solve()) return -3;
    sd_save();
    if (r == 0) cal_save();                          /* the flash keeps the whole range for the next start */
    return 0;
}

static void restart(void) { next = 0; bad = 0; have = 0; bad_last = 0; }
void p2_open(void)
{
    if (!loaded) { loaded = 1; cal_load(); if (!cal_valid()) sd_load(); }
    use_range();
    restart();                                       /* DipStick's sweeps reuse pts[0] */
}
void p2_set_range(int r)
{
    range = (uint8_t)((r % P2_RANGES + P2_RANGES) % P2_RANGES);
    use_range();
    if (!cal_valid()) sd_load();                     /* this range's own calibration from the card */
    restart();
}

int p2_step(void)
{
    use_range();
    if (next == 0) { lv_sweep_begin(); bad = 0; }
    for (uint32_t t0 = lv_ms(); lv_usb_busy() && lv_ms() - t0 < 3000;) {}
    int avg = sweep_cfg.avg;
    sweep_cfg.avg = 1;                               /* a live view: one capture a point */
    int e = measure_point(next, p2_freq(next));
    sweep_cfg.avg = (uint8_t)avg;
    service();
    point_t *p = &pts[next];
    if (e < 0 || (p->flags & (PF_LOWREF | PF_MISSED | PF_RANGE))) bad++;
    else if (cal_valid()) cal_apply(next, &p->s11, &p->s21);
    if (++next < P2_POINTS) return 0;
    next = 0; have = 1; bad_last = bad;
    return 1;
}
int p2_have(void) { return have; }
int p2_next(void) { return next; }
int p2_bad(void) { return bad_last; }
void p2_get(int i, float v[4])
{
    v[0] = pts[i].s11.re; v[1] = pts[i].s11.im; v[2] = pts[i].s21.re; v[3] = pts[i].s21.im;
}

int p2_cal_measure(int step)
{
    static const uint8_t which[4] = { CAL_OPEN, CAL_SHORT, CAL_LOAD, CAL_THRU };
    if (step < 0 || step > 3) return -1;
    use_range();
    if (step == 0) cal_reset();
    int avg = sweep_cfg.avg;
    sweep_cfg.avg = 2;
    int e = cal_measure(which[step]);
    sweep_cfg.avg = (uint8_t)avg;
    restart();
    if (e) return -1;
    for (int i = 0; i < P2_POINTS; i++) if (pts[i].flags & (PF_LOWREF | PF_MISSED | PF_RANGE)) return -2;
    if (step < 3) return 0;
    if (cal_solve()) return -3;
    int ok = cal_save();
    sd_save();                                       /* this range's file on the card, if there is one */
    return ok ? 0 : -4;
}
