/*
 * DipStick for the LiteVNA 64: measuring for a computer (NanoVNA-Saver and others).
 *
 * The binary register protocol of the NanoVNA V2 family, on the same USB serial
 * port as the text console. A byte that can start a binary command, arriving
 * while no text line is being typed, belongs to the protocol; everything else is
 * the console's. Values are sent raw: the computer calibrates them itself.
 * pc_rx_byte() runs inside the USB poll, so it only stores and answers from
 * memory; measuring and drawing happen in pc_run(), from the main loop.
 * GPL v3 or later.
 */
#include "aether/hw.h"
#include "aether/vna.h"
#include "board.h"
#include "dt_screens.h"

#define FWD      16777216                    /* the reference sent with every point: ratios up to +-100 */
#define IDLE_MS  3000u                       /* back to the unit's own screens after this silence */

static uint8_t cmd[10], got, skip;
static uint32_t t_byte, t_use;
static uint64_t start = 50000u, step = 1000000u;
static uint16_t points = 101, idx, vbat = 0;
static volatile uint16_t todo;               /* points the computer is waiting for */
static volatile uint8_t gen;                 /* counts every new sweep the computer sets (start, step, points, restart) */
static uint8_t rejected;                     /* the sweep asked for is outside the unit: every point answers "out of range" */
#define POINT_TIMEOUT_MS 2000u               /* a point that takes longer than this is answered as failed */
static volatile uint8_t shot, active;
static uint8_t txpower = 3, txpower_set = 0xFF, drawn;
/* SimpleVNA test: continuous wave / two-tone FSK on the stimulus, for feeding a receiver (registers 0x50, 0x60, 0x64, 0x66).
 * The computer must refresh register 0x66 at least every 2 minutes, else the output is switched off (board heating). */
static uint64_t cw_f = 433500000ull;
static uint32_t cw_dev = 2000, cw_t, cw_arm;
static uint16_t cw_half = 5;
static uint8_t cw_mode, cw_started, cw_phase, cw_off_req;
int tune(uint64_t f, uint64_t *tuned);
static volatile uint8_t calstep;                /* 0 measuring, 1 open, 2 short, 3 load, 4 thru: set by the computer */

static int length(uint8_t op)
{
    switch (op) {
    case 0x00: case 0x0D: return 1;
    case 0x10: case 0x11: case 0x12: return 2;
    case 0x18: case 0x20: case 0x28: return 3;
    case 0x21: return 4;
    case 0x22: return 6;
    case 0x23: return 10;
    }
    return 0;
}
static void touch_use(void) { active = 1; t_use = ms_ticks; }
/* The computer works with the SD card (console sdls, sdget, sdput): the unit keeps out of the way as
 * while it measures, so nothing borrows adc_buf (the card's sector buffers) between two lines. */
void pc_hold(void) { touch_use(); }

static uint8_t reg_read(uint8_t a)
{
    switch (a) {
    case 0xF0: return 2;                     /* device variant, hardware 2: */
    case 0xF2: return 2;                     /* a computer takes it for a LiteVNA 64 */
    case 0xF3: return 2;
    case 0xF4: return 2;
    case 0xF1: return 1;                     /* protocol version */
    case 0x5C: return (uint8_t)vbat;         /* battery in mV */
    case 0x5D: return (uint8_t)(vbat >> 8);
    }
    return 0;
}
static void reg_write(uint8_t a, const uint8_t *v, int n)
{
    uint64_t x = 0;
    for (int i = 0; i < n; i++) x |= (uint64_t)v[i] << (8 * i);
    if (a == 0x00) { start = x; idx = 0; gen++; touch_use(); }
    else if (a == 0x10) { step = x; idx = 0; gen++; touch_use(); }
    else if (a == 0x20) { points = x == 0 ? 1 : x > 0xFFFFu ? 0 : (uint16_t)x; idx = 0; gen++; touch_use(); }
    else if (a == 0x30) { idx = 0; gen++; todo = 0; touch_use(); }
    else if (a == 0x42) txpower = (uint8_t)(x & 3);
    else if (a == 0x50) cw_f = x;                              /* continuous wave: frequency, Hz */
    else if (a == 0x60) cw_dev = (uint32_t)x;                  /* FSK shift, Hz */
    else if (a == 0x64) cw_half = (uint16_t)(x ? x : 1);       /* FSK half period, ms */
    else if (a == 0x66) { cw_mode = (uint8_t)(x & 3); cw_arm = ms_ticks; cw_started = 0; if (!cw_mode) cw_off_req = 1; touch_use(); }   /* 0 off, 1 carrier, 2 FSK */
    else if (a == 0x26 && x == 2) { if (active) t_use = ms_ticks - IDLE_MS / 2; }   /* the computer is done */
    else if (a == 0xEE) shot = 1;
    else if (a == 0xEF) { calstep = (uint8_t)(x > 4 ? 0 : x); touch_use(); }   /* which calibration step is running */
}

/* 0: not ours (console text). 1: taken. 2: taken, and a half-typed line is to be forgotten */
int pc_rx_byte(uint8_t c, int typed)
{
    if (got && ms_ticks - t_byte > 500) got = 0, skip = 0;
    t_byte = ms_ticks;
    if (skip) { skip--; return 1; }
    if (!got) {
        if (c == 0x00) return 2;             /* the protocol's "nothing": also its way of starting over */
        if (typed || !length(c)) return 0;
    }
    cmd[got++] = c;
    if (got < length(cmd[0])) return 1;
    got = 0;
    switch (cmd[0]) {
    case 0x0D: con_putc('2'); break;
    case 0x10: con_putc((char)reg_read(cmd[1])); break;
    case 0x11: case 0x12:
        for (int i = 0; i < (cmd[0] == 0x11 ? 2 : 4); i++) con_putc((char)reg_read((uint8_t)(cmd[1] + i)));
        break;
    case 0x18: if (cmd[1] == 0x30) { uint32_t t = (uint32_t)todo + cmd[2]; todo = (uint16_t)(t > 0xFFFFu ? 0xFFFFu : t); touch_use(); } break;
    case 0x20: reg_write(cmd[1], cmd + 2, 1); break;
    case 0x21: reg_write(cmd[1], cmd + 2, 2); break;
    case 0x22: reg_write(cmd[1], cmd + 2, 4); break;
    case 0x23: reg_write(cmd[1], cmd + 2, 8); break;
    case 0x28: skip = cmd[2]; break;
    }
    return 1;
}

int pc_active(void)
{
    if (active && !todo && ms_ticks - t_use > IDLE_MS) active = 0;
    return active;
}
int pc_pending(void) { return todo || shot; }
int pc_take_shot(void) { int s = shot; shot = 0; return s; }
void pc_battery(int mv) { vbat = (uint16_t)mv; }
void pc_screen_reset(void) { drawn = 0; }

static const dt_theme_t *TH;
static void centre(int y, const char *s, uint16_t c, int sc) { lv_text((LV_W - lv_text_width(s, sc)) / 2, y, s, c, TH->bg, sc); }
static char *num(char *p, uint32_t v, int min)
{
    char b[11]; int n = 0;
    do b[n++] = (char)('0' + v % 10); while ((v /= 10) || n < min);
    while (n) *p++ = b[--n];
    *p = 0; return p;
}
static char *mhz(char *p, uint64_t f) { p = num(p, (uint32_t)(f / 1000000u), 1); *p++ = '.'; return num(p, (uint32_t)(f % 1000000u / 1000u), 3); }
static char *cat(char *p, const char *s) { while (*s) *p++ = *s++; *p = 0; return p; }

static void bar(int y, int pct)
{
    int x = 30, w = LV_W - 60, h = 22;
    lv_fill(x, y, w, h, TH->border);
    lv_fill(x + 2, y + 2, w - 4, h - 4, TH->bg);
    if (pct > 100) pct = 100;
    int f = (w - 4) * pct / 100;
    if (f > 0) lv_fill(x + 2, y + 2, f, h - 4, TH->accent);
}

/* The screen while a computer is using the unit, in the unit's own colours (theme). */
static void screen(void)
{
    static uint64_t a0, s0; static uint16_t n0; static int p0; static uint8_t c0, b0;
    TH = &dt_themes[pc_theme() % DT_THEME_COUNT];
    uint8_t cs = calstep;
    char line[48], *p;
    if (!drawn) {
        lv_fill(0, 0, LV_W, LV_H, TH->bg);
        centre(26, "SimpleVNA", TH->accent, 4);
        lv_fill(40, 74, LV_W - 80, 2, TH->rule);
        lv_fill(40, 424, 10, 10, TH->good);
#ifdef DT_LANG_DE
        lv_text(58, 424, "Computer verbunden (USB)", TH->muted, TH->bg, 1);
        centre(462, "Ohne Messung geht es nach 3 s weiter", TH->muted, 1);
#else
        lv_text(58, 424, "Computer connected (USB)", TH->muted, TH->bg, 1);
        centre(462, "Back to the unit after 3 s of silence", TH->muted, 1);
#endif
        drawn = 1; n0 = 0; a0 = 0; s0 = 0; p0 = -1; c0 = 0xFF; b0 = 0xFF;
    }
    int by = cs ? 330 : 250;                 /* where the progress bar sits */
    if (cs != c0 || a0 != start || s0 != step || n0 != points) {
        c0 = cs; a0 = start; s0 = step; n0 = points; p0 = -1;
        lv_fill(0, 86, LV_W, 330, TH->bg);
        if (!cs) {
#ifdef DT_LANG_DE
            centre(100, "Messung l\205uft", TH->strong, 3);
#else
            centre(100, "Measuring", TH->strong, 3);
#endif
            p = mhz(line, start); p = cat(p, " - "); p = mhz(p, start + step * (uint32_t)(points - 1)); cat(p, " MHz");
            centre(180, line, TH->text, 2);
            p = num(line, points, 1);
#ifdef DT_LANG_DE
            cat(p, " Punkte");
#else
            cat(p, " points");
#endif
            centre(208, line, TH->muted, 1);
        } else {
#ifdef DT_LANG_DE
            static const char *const name[4] = { "1   Offen", "2   Kurzschluss", "3   Dummy (50 Ohm)", "4   Durchgang" };
            centre(100, "Kalibrierung", TH->strong, 3);
#else
            static const char *const name[4] = { "1   Open", "2   Short", "3   Load (50 ohm)", "4   Thru" };
            centre(100, "Calibration", TH->strong, 3);
#endif
            int rows = cs == 4 ? 4 : 3;
            for (int k = 0; k < rows; k++) {
                int y = 170 + 36 * k;
                uint16_t dot = (k + 1 < cs) ? TH->good : (k + 1 == cs ? TH->accent : TH->border);
                lv_fill(40, y + 2, 14, 14, dot);
                lv_text(70, y, name[k], k + 1 == cs ? TH->strong : TH->muted, TH->bg, 2);
            }
#ifdef DT_LANG_DE
            centre(390, "Folge den Hinweisen am Computer", TH->muted, 1);
#else
            centre(390, "Follow the notes on the computer", TH->muted, 1);
#endif
        }
    }
    int pct = points > 1 ? (int)idx * 100 / (int)points : 0;
    if (pct != p0) {
        p0 = pct;
        bar(by, pct);
        lv_fill(0, by + 30, LV_W, 20, TH->bg);
        p = mhz(line, start + step * idx); cat(p, " MHz");
        centre(by + 32, line, TH->text, 2);
    }
    int mv = vbat, pc = mv < 3200 ? 0 : mv > 4100 ? 100 : (mv - 3200) / 9;   /* as dt_battery_pct in the status bar */
    if (mv && pc != b0) {
        b0 = (uint8_t)pc;
        lv_fill(0, 440, LV_W, 14, TH->bg);
#ifdef DT_LANG_DE
        p = cat(line, "Akku ");
#else
        p = cat(line, "Battery ");
#endif
        p = num(p, (uint32_t)pc, 1); cat(p, " %");
        centre(442, line, TH->muted, 1);
    }
}

static void put32(uint8_t *p, int32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24); }
static int32_t scaled(float v)
{
    if (v != v) return 0;
    if (v > 100.0f) v = 100.0f;
    if (v < -100.0f) v = -100.0f;
    return (int32_t)(v * (float)FWD);
}

/* The points asked for, at most a few per call so that the main loop keeps turning */
/* SimpleVNA: the sweep asked for is checked as a whole before a point is measured. One that
 * starts below 50 kHz, ends above 6.3 GHz, has no points (a count above 65535), or whose
 * step overflows is not measured at all: each point comes back with no reading and the
 * "out of range" flag (4), so the computer can say why, instead of readings at clamped
 * frequencies that are not the ones asked for. */
static int sweep_ok(void)
{
    if (points == 0) return 0;
    if (start < FREQ_MIN || start > FREQ_MAX) return 0;
    if (points > 1 && step > (FREQ_MAX - start) / (uint64_t)(points - 1)) return 0;
    return 1;
}
int pc_rejected(void) { return rejected; }

void pc_run(void)
{
    screen();
    if (txpower != txpower_set) { txpower_set = txpower; vna_set_txpower(txpower); cw_started = 0; }
    if (cw_off_req) { cw_off_req = 0; synth_all_off(); pin_set(P_STIM_PORT, 1); }
    if (cw_mode) {
        if (ms_ticks - cw_arm > 120000u) { cw_mode = 0; synth_all_off(); pin_set(P_STIM_PORT, 1); return; }
        touch_use();
        if (!cw_started || (cw_mode == 2 && ms_ticks - cw_t >= cw_half)) {
            if (cw_started && cw_mode == 2) cw_phase ^= 1; else cw_phase = 0;
            cw_started = 1; cw_t = ms_ticks;
            uint64_t tn;
            tune(cw_f + (cw_phase ? cw_dev : 0), &tn);
            pin_set(P_STIM_PORT, 0); pin_set(P_RX_SEL, 0);   /* stimulus to port 1, as in a port 1 measurement (capture3 sets it back) */
        }
        return;
    }
    for (int k = 0; k < 8 && todo; k++) {
        if (idx == 0 || idx >= points) rejected = !sweep_ok();
        if (rejected) {                      /* answered at once, without touching the synthesizers */
            uint8_t r[32] = { 0 };
            uint16_t i = points ? (uint16_t)(idx % points) : idx;
            r[24] = (uint8_t)i; r[25] = (uint8_t)(i >> 8); r[26] = PF_RANGE;
            con_write((const char *)r, 32);
            idx++; todo--; t_use = ms_ticks;
            continue;
        }
        if (idx >= points) idx = 0;
        uint64_t f = start + step * idx;
        if (idx == 0) lv_sweep_begin();
        int avg = sweep_cfg.avg;
        sweep_cfg.avg = 1;
        uint8_t g0 = gen;
        uint32_t t0 = ms_ticks;
        int e = measure_point(0, f);
        /* as on the unit's own screen: try again before a reading is called bad or doubtful,
         * but never past the point's time limit */
        for (int retry = 0; retry < 2 && (e < 0 || (pts[0].flags & (PF_LOWREF | PF_MISSED))) && ms_ticks - t0 < POINT_TIMEOUT_MS; retry++)
            e = measure_point(0, f);
        if (e >= 0 && ms_ticks - t0 > POINT_TIMEOUT_MS) pts[0].flags |= PF_MISSED;   /* took too long: answered, but marked doubtful */
        sweep_cfg.avg = (uint8_t)avg;
        service();
        if (!todo || gen != g0) return;      /* started over meanwhile: this reading belongs to the old sweep */
        uint8_t r[32] = { 0 };
        if (e >= 0) {                        /* no reading: reference 0, never a made-up match */
            put32(r, FWD);
            put32(r + 8, scaled(pts[0].s11.re)); put32(r + 12, scaled(pts[0].s11.im));
            put32(r + 16, scaled(pts[0].s21.re)); put32(r + 20, scaled(pts[0].s21.im));
        }
        r[24] = (uint8_t)idx; r[25] = (uint8_t)(idx >> 8);
        r[26] = e < 0 ? (uint8_t)(pts[0].flags & PF_RANGE) : (uint8_t)(pts[0].flags & (PF_CLIP | PF_LOWREF | PF_MISSED));
        con_write((const char *)r, 32);
        idx++; todo--;
        t_use = ms_ticks;
    }
    service();
}
