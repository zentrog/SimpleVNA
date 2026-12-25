/*
 * Dude Tested UI screens. Builds each screen's display list from a plain data
 * model (dt_model_t), so the same code draws on the NanoVNA-H4 and on a PC.
 * GPL v3 or later, same as NanoVNA-D.
 */
#pragma once
#include "dt_lang.h"
#include "dt_gfx.h"

typedef struct {
  const char *name;
  dt_color_t bg, panel, text, strong, muted, para, border, rule, accent, accent_text,
             on_accent, good, warn, trace_color, band_fill, two_line,
             bad;                                       // SWR over 3:1 (red where red can be told apart)
} dt_theme_t;

#define DT_BASE_VERSION "DT-1.16"   // the DipStick version this firmware is built on
#define DT_THEME_COUNT 5
extern const dt_theme_t dt_themes[DT_THEME_COUNT];

// A frequency in the screen model: 32 bits (4.29 GHz) on the NanoVNA-H4, 64 bits where the unit goes further (DT_FREQ64)
#ifdef DT_FREQ64
typedef uint64_t dt_freq_t;
#else
typedef uint32_t dt_freq_t;
#endif

enum {
  DT_SCR_MENU = 0,     // main menu
  DT_SCR_CHECK,        // antenna check
  DT_SCR_LIST,         // generic list (band groups, bands, calibration setup, settings)
  DT_SCR_CAL_STEP,     // calibration: attach OPEN / SHORT / LOAD
  DT_SCR_CAL_DONE,     // calibration saved
  DT_SCR_ABOUT,        // version and credits
  DT_SCR_TUNE,         // one frequency, live
  DT_SCR_KEYPAD,       // type a frequency
  DT_SCR_CHART,        // SWR, Smith or R / X chart with a marker
  DT_SCR_CABLE,        // cable length, loss and far end
  DT_SCR_HELP,         // help text for a screen (note), paragraphs split by '\n'
  DT_SCR_COAXT,        // Coax Test: length, open, short, Z0 and VF
  DT_SCR_BANDS,        // every band on one screen, in two columns
  DT_SCR_PORT2,        // two ports: S11 and S21 graphs, or a calibration step
};

enum { DT_CHART_SWR = 0, DT_CHART_SMITH, DT_CHART_RX, DT_CHART_COUNT };

// Analyzer result flags (same meaning as in dt_analyzer.c)
#define DTM_DIP_BELOW  0x01
#define DTM_DIP_ABOVE  0x02
#define DTM_BW_VALID   0x04
#define DTM_BW_EDGE_LO 0x08
#define DTM_BW_EDGE_HI 0x10
#define DTM_FLAT       0x20
#define DTM_OPEN       0x40
#define DTM_VALID      0x80

#if defined(LV_FAST) || defined(DT_SV_FV2)
#define DT_LIST_MAX   15
#else
#define DT_LIST_MAX   12
#endif
extern uint8_t dt_help_clipped;      // set by the last help page drawn if any of its text did not make it
#define DT_COAX_LIST_MAX 16          // Cable Check selector: one row per coax type
// Glyphs outside ASCII in the DipStick fonts
#define OHM    "\x7f"
#define MDOT   "\x80"
#define MINUS  "\x81"
#define NDASH  "\x83"

#define DT_CURVE_MAX  64
// Two-port graphs: x of the plot, its width, top of S11 and S21, their height
#define DT_P2_X    34
#define DT_P2_W    276
#define DT_P2_Y1   66
#define DT_P2_Y2   256
#define DT_P2_H    150
typedef struct {
  uint8_t step;                    // 0 graphs, 1..4 calibration step
  uint8_t cal, hold, have;
  int n, mk, done;                 // points, marker, points of the running sweep
  const int16_t *s11, *s21;        // tenths of a dB
  const char *range, *mk_freq, *mk_s11, *mk_swr, *mk_s21;
  const char *head, *what, *note;  // calibration step
  const char *msg;                 // warning line, may be NULL
} dt_p2_t;
#define DT_CHART_MAX  101

typedef struct {
  const char *label;
  const char *value;     // right-hand text, may be NULL
  uint8_t value_good;    // draw value in the "good" color
  uint8_t value_warn;    // draw value in the "warn" color
  uint8_t stars;         // 1-5: star rating drawn left of the value, 0 none
  uint8_t mark;          // 1: green square at the right edge (calibrated), 2: yellow (not), 0 none
} dt_item_t;

typedef struct {
  uint8_t screen, theme;
  // status bar
  const char *title;           // e.g. "ANTENNA CHECK"
  const char *band;            // e.g. "20m" or NULL
  int8_t cal;                  // 1 ok, 2 starter (approximate), 0 none, -1 not shown
  uint8_t help;                // a help page exists: tap the title for it
  uint8_t z75;                 // 75 ohm reference in use
  int8_t battery;              // percent, -1 unknown
  uint8_t charging;            // a charger is plugged in: a bolt in front of the percentage
  // keys along the bottom (up to 5, last one is the main action); NULL = unused.
  // DT_KEY_DOWN / DT_KEY_UP draw as a triangle instead of text.
  const char *keys[5];
  uint8_t key_wide_last;       // 1: the main action (last in keys[]) takes double width
  // antenna check
  uint8_t flags;
  float swr, r, x, swr_edge_lo, swr_edge_hi;   // swr: best (at the dip); r, x: at the dip
  float t_swr, t_r, t_x;       // at the target frequency (the big number and the impedance row)
  dt_freq_t f_dip, bw, target, f0, f1, band_lo, band_hi;
  const char *mode;            // operating mode under TARGET (CW / SSB / ...), or NULL
  float curve[DT_CURVE_MAX];   // SWR across the sweep
  uint8_t curve_n;
  uint8_t stamp;               // DUDE APPROVED easter egg visible
  uint8_t uncal;               // no calibration loaded: show a warning instead of the trim hint
  uint8_t stars;               // star rating of the dip, 0 none
  // saved result drawn under the live curve (compare)
  const uint16_t *ref_curve;   // SWR x100 per point, NULL = none
  uint8_t ref_n;
  dt_freq_t ref_f0, ref_f1;
  const char *ref_label;       // e.g. "#3  1.20 @ 14.050"
  // tune mode (uses swr, r, x, uncal; flags DTM_VALID / DTM_OPEN)
  dt_freq_t tune_f;
  uint32_t tune_step;
  float tune_best;             // lowest SWR seen at this frequency, 0 = none
  uint8_t tune_mega;           // full-screen SWR readout (Antenna Check and Tune)
  // charts (also use f0, f1, band_lo, band_hi; marker values in swr, r, x)
  uint8_t chart, chart_n, mk;  // chart type, samples, marker sample
  dt_freq_t mk_f;              // marker frequency
  float ca[DT_CHART_MAX];      // SWR / gamma real / R
  float cb[DT_CHART_MAX];      // -    / gamma imag / X
  // cable check
  uint8_t cab_flags;           // DT_CABLE_* (0 = not measured yet), plus busy below
  uint8_t cab_busy, cab_feet, cab_nocal;
  float cab_len;               // metres
  float cab_vf;
  const char *cab_coax;
  float cab_loss_hf, cab_loss_vhf;   // dB one way at 28 and 146 MHz, < 0 = not measured
  const char *cab_band;        // band in use, for the "LOSS ON" row (NULL: none or not measured)
  float cab_loss_band;
  uint8_t cab_band_hf;         // the band in use is below 45 MHz
  // coax selector pushed up over the rows (coax_open)
  uint8_t coax_open, coax_n, coax_sel;
  const char *coax_name[DT_COAX_LIST_MAX];
  float coax_vf[DT_COAX_LIST_MAX];
  // custom velocity factor keypad (0.XX, the leading 0. is fixed)
  uint8_t vf_edit, vf_n, vf_d0, vf_d1, vf_key, vf_err;
  // coax test
  uint8_t cx_step, cx_busy;    // 0 length, 1 open, 2 short, 3 results
  const char *cx_len;          // real length typed so far, e.g. "50.0", or NULL = not given
  const char *cx_unit, *cx_stepv;   // "ft" / "m", the jog step e.g. "1 ft"
  const char *cx_msg;          // a warning for this step, or NULL
  float cx_z0, cx_vf, cx_delay; // results: Z0 (0 = couldn't tell), VF (0 = no length), one-way delay s
  // keypad
  const char *kp_text;         // digits typed so far
  const char *kp_err;          // why the last entry was refused, or NULL
  // list screens (menu, bands, setup, settings)
  dt_item_t items[DT_LIST_MAX];
  uint8_t n_items, sel, numbered;
  const char *(*tile_val)(int pos, int *level);   // optional: a result to show at the right of a tile (Multi-band Scan)
  const char *(*tile)(int pos, int *cal);   // band list: name at that place; cal 1 calibrated, 0 not, -1 no mark
  const char *note;            // description under the list
#if defined(DT_FV2) || defined(DT_SV_FV2)
  const char *owner;           // main menu: call sign line above the keys, or NULL (not on the H4: its RAM is nearly full)
#endif
  // calibration
  uint8_t rl_minus;            // return loss shown with a minus sign (-26 dB, not 26 dB)
  uint8_t cal_step;            // 0 open, 1 short, 2 load
  uint8_t cal_done_mask;       // bit per finished step
  uint8_t cal_save_bad;        // the calibration did not read back from flash
  uint8_t cal_warn;            // 0 none, else what the part reads like: 1 open, 2 short, 3 load; 4 the OPEN step was a load
  uint8_t meas;                // status bar: 0 fine, 1 points without a reading, 2 doubtful points
  uint16_t meas_n;             // calibration step: how many (cal_warn 5 no reading, 6 doubtful)
  uint8_t cal_busy;            // measuring now
  const char *cal_prog;        // all bands in one pass: the one being measured, or NULL
  uint8_t cal_pct;
  const char *cal_name;        // e.g. "HF ALL"
  dt_freq_t cal_lo, cal_hi;
  uint16_t cal_points;
  const char *cal_bands;       // e.g. "160m - 10m"
  const char *cal_band_list[12];
  uint8_t cal_band_n;
  const dt_p2_t *p2;
  const char *clock;           // "08:12" in the status bar, or NULL
  // about
  const char *version;
  uint8_t about_scroll;        // first block shown on the About screen
} dt_model_t;

// Build the display list for the model's screen (call dt_gfx_render after)
void dt_screen_build(const dt_model_t *m);

// Layout constants shared with touch handling
#define DT_STATUS_H   22
#ifdef DT_FV2
#define DT_KEYS_Y     468                            // taller keys (64 against 36) and 24 more lines for lists, notes and help
#else
#define DT_KEYS_Y     444
#endif
#define DT_KEYS_H     (DT_H - DT_KEYS_Y)
#define DT_MENU_ROW_H 36
#define DT_CHECK_ROW_H    29                              // Antenna Check detail rows
#define DT_CHECK_TARGET_Y (DT_STATUS_H + 100 + 4 * DT_CHECK_ROW_H)   // the TARGET row
#define DT_CHECK_MODE_H   24                              // indented MODE sub-row under TARGET
#define DT_CHECK_MODE_Y   (DT_CHECK_TARGET_Y + DT_CHECK_ROW_H)
#define DT_CABLE_LEN_H    100                             // Cable Check length card
#define DT_CABLE_COAX_Y   (DT_STATUS_H + DT_CABLE_LEN_H)  // the COAX row under it
// Coax row under a touch while the selector is open: 0..n-1,
// -1 on the box but not a row (the heading), -2 outside the box
int dt_coax_hit(const dt_model_t *m, int x, int y);
// Charts: plot area (SWR and R/X use a frame inside it, Smith the whole height)
#define DT_CHART_Y    116
#define DT_CHART_H    296
#define DT_CHART_PX   12                                // SWR, R/X frame
#define DT_CHART_PY   (DT_CHART_Y + 4)
#define DT_CHART_PW   296
#define DT_CHART_PH   270
// Sample nearest a touch on the chart, or -1
int dt_chart_hit(const dt_model_t *m, int x, int y);

// Frequency keypad: 3 x 4 grid of 1-9, ".", 0, backspace
#define DT_KP_LEN     10
#ifdef DT_LITEVNA
#define DT_KP_MIN     50000                             // the unit measures from 50 kHz
#else
#define DT_KP_MIN     10000                             // 10 kHz
#endif
#define DT_KP_Y       128
#define DT_KP_ROW_H   76
// Key under a touch: '0'-'9', '.', '<' (backspace) or 0 for none
char dt_kp_key_at(int x, int y);
// Custom velocity-factor keypad (same grid): 0..11, or -1
int dt_vf_key_at(int x, int y);
#define DT_KEY_DOWN   "\x01"
#define DT_KEY_UP     "\x02"
#define DT_LIST_ROW_H 38
// Band list: two columns, read downwards
#ifdef DT_FREQ64
#define DT_TILE_ROWS  16                             // 31 bands: two columns of 16
#define DT_TILE_ROW_H 25
#else
#define DT_TILE_ROWS  13
#define DT_TILE_ROW_H 30
#endif
// Which soft key a touch at x falls on (0..3), given the model's key layout
// Star rating for a band's best SWR: 5 at 1.2 or lower, 4 to 1.5, 3 to 2.0,
// 2 to 2.5, 1 to 3.0, 0 above 3
int dt_stars(float swr);
int dt_key_at(const dt_model_t *m, int x);

// Number formatting without printf (keeps float printf code out of flash)
char *dt_fmt_uint(char *p, uint32_t v);
char *dt_fmt_fixed(char *p, float v, int decimals);
char *dt_fmt_fixed_pt(char *p, float v, int decimals);   // always a point: for lines sent to the PC
char *dt_fmt_freq(char *p, dt_freq_t hz);     // "14.050 MHz", "595 kHz"

// About screen scrolls by blocks: how far it can go (valid for the model's language and build)
int dt_about_max(const dt_model_t *m);
