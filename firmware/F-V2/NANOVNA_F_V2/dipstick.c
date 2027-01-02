/*
 * DipStick for the NanoVNA-F V2 (SYSJOINT, 4.3 inch, 50 kHz - 3 GHz).
 *
 * The DipStick screens and analyzer (vna_modules/dt_*.c) are the same files the
 * NanoVNA-H4 build uses. On the H4 they sit on top of NanoVNA-D. This board has
 * no NanoVNA-D port, so this file supplies the part of it that DipStick needs,
 * under the same names: sweeps, the one-port calibration, storage, keys, touch,
 * the battery reading and the screen. Board details are in hw.c and rf.c.
 *
 * The calibration maths (cal_collect, cal_done, the error terms) follows
 * NanoVNA-D's main.c, by DiSlord, from the original NanoVNA by edy555.
 *
 * No interrupts and no RTOS: one loop sweeps, reads the keys and draws.
 *
 * GPL v3 or later, same as NanoVNA-D.
 */
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
#include <stdlib.h>
#include "hw.h"
#include "rf.h"
#include "usb.h"
#include "dt_gfx.h"

//------------------------------------------------------------------------------
// The NanoVNA-D names DipStick is written against
//------------------------------------------------------------------------------
typedef uint32_t freq_t;
typedef uint32_t systime_t;
#define SWEEP_POINTS_MAX 201
#define SWEEP_POINTS_MIN 21
#define SAVEAREA_MAX 5
#define TRACES_MAX 4
#define LCD_WIDTH 480                       // the layout grid on its side: touch_position() answers in this
#define LCD_HEIGHT 320
#define SPI_BUFFER_SIZE (480 * 16)          // drawing band: 16 rows of real pixels
#define FREQUENCY_MIN 50000U
#ifdef DT_F1
#define FREQUENCY_MAX 1300000000U   // original NanoVNA-F: Si5351 harmonics
#else
#ifdef DT_DEEPVNA
#define FREQUENCY_MAX 1500000000U           // the DeepVNA 101's top end (Si5351 harmonics)
#else
#define FREQUENCY_MAX 3000000000U
#endif
#endif
#define INFINITY_F INFINITY
#define vna_isinff(x) isinf(x)
#define vna_sqrtf(x) sqrtf(x)
#define vna_atan2f atan2f
#define VNA_PI 3.14159265358979323846f
#define vna_log10f_x_10(x) (10.0f * log10f(x))
#define MS2ST(ms) ((systime_t)(ms))
#define __DT_ANALYZER__
#define __DT_UI__
#define VNA_MODE(x) 0
#define DT_LOG(...) do {} while (0)

enum { ST_START, ST_STOP, ST_CENTER, ST_SPAN, ST_CW };
enum { TRC_LOGMAG = 0, TRC_SMITH = 3, TRC_SWR = 6, TRC_R = 9, TRC_X = 10 };
#define MEASURE_NONE 0
#define MEASURE_DT_ANALYZER 7
#define MEASURE_UPD_SWEEP 1
#define CAL_LOAD 0
#define CAL_OPEN 1
#define CAL_SHORT 2
#define CAL_THRU 3
#define CAL_ISOLN 4
#define ETERM_ED 0                          // directivity, kept where LOAD was read
#define ETERM_ES 1                          // source match, where OPEN was
#define ETERM_ER 2                          // reflection tracking, where SHORT was
#define CALSTAT_LOAD  0x001
#define CALSTAT_OPEN  0x002
#define CALSTAT_SHORT 0x004
#define CALSTAT_THRU  0x008
#define CALSTAT_ISOLN 0x010
#define CALSTAT_ED    CALSTAT_LOAD
#define CALSTAT_ES    0x020
#define CALSTAT_ER    0x040
#define CALSTAT_ET    0x080
#define CALSTAT_APPLY 0x100
#define REDRAW_PLOT 0x01
#define REDRAW_ALL  0x02
#define REDRAW_BATTERY 0x04
#define UI_NORMAL 0
#define OP_NONE  0
#define OP_LEVER 1
#define OP_TOUCH 2
#define EVT_BUTTON_SINGLE_CLICK 0x01
#define EVT_BUTTON_DOWN_LONG    0x04
#define EVT_UP   0x10
#define EVT_DOWN 0x20
#define EVT_TOUCH_NONE     0
#define EVT_TOUCH_DOWN     1
#define EVT_TOUCH_PRESSED  2
#define EVT_TOUCH_RELEASED 3
#define BUTTON_UP   1
#define BUTTON_DOWN 2
#define BUTTON_PUSH 4

// Bands, modes and results: as in nanovna.h
typedef struct { freq_t lo, hi; const char *name; } dt_band_t;
#define DT_BAND_COUNT     26   // with ADS-B 978 and 1090
#define DT_BAND_HF_FIRST    0
#define DT_BAND_VU_FIRST   10
#define DT_BAND_LORA_FIRST 16
#define DT_BAND_SVC_FIRST  19
enum { DT_MODE_BAND = 0, DT_MODE_CW, DT_MODE_DIGI, DT_MODE_SSB, DT_MODE_AM, DT_MODE_FM, DT_MODE_COUNT };
enum { DT_ITU_R1 = 1, DT_ITU_R2 = 2, DT_ITU_R3 = 3 };
typedef struct { uint8_t flags, stamp; float swr, r, x; freq_t f_dip, bw_lo, bw_hi; } dt_result_t;
extern const dt_band_t dt_bands[DT_BAND_COUNT];
extern int8_t dt_mode;
extern int8_t dt_itu;
freq_t dt_band_lo(int b);
freq_t dt_band_hi(int b);
freq_t dt_band_center(int b);
void dt_mode_apply(void);
void dt_itu_apply(int region);
typedef struct { uint8_t flags; float delay; float loss_lo, loss_hi; freq_t f_lo, f_hi; } dt_cable_t;
#define DT_CABLE_VALID   0x01
#define DT_CABLE_SHORT   0x02
#define DT_CABLE_LOADED  0x04
#define DT_CABLE_ALIAS   0x08
#define DT_CFG_FLAGS_RAW  config._reserved[1]
#define DT_FLAG_Z75       0x10
#define DT_CAL_IMPORTED 0xD1
#define DT_CAL_FROM_SD  0xD2
#define DT_CAL_STARTER  0xD3
float dt_port_z(void);

//------------------------------------------------------------------------------
// What is kept in flash (addresses in hw.h, clear of the stock firmware's own data)
//------------------------------------------------------------------------------
#define FV2_MAGIC      0x44543246u                  // "F2TD"
#define CONFIG_ADDR    (FLASH2_BASE)                // 1 sector
#define RESULTS_ADDR   (FLASH2_BASE + 0x0800u)      // 1 sector: saved results
#define SLOT_ADDR(i)   (FLASH2_BASE + 0x1000u + (uint32_t)(i) * 0x2000u)   // 4 sectors a calibration
#define DT_RESULTS_SIZE 0x800

typedef struct {
  uint32_t magic;
  freq_t _cal_frequency0, _cal_frequency1, _frequency0, _frequency1;
  uint16_t _cal_status, _sweep_points, _cal_sweep_points;
  uint8_t _reserved, _spare;
  float _cal_data[5][SWEEP_POINTS_MAX][2];
  uint32_t checksum;
} properties_t;
_Static_assert(sizeof(properties_t) <= 0x2000, "a calibration fits its four sectors");

typedef struct {
  uint32_t magic;
  uint8_t _reserved[4];                             // DipStick's own settings (theme, flags, band)
  uint8_t _brightness, _band_mode;
  uint8_t touch_ok, _spare;
  int32_t touch[5];                                 // axes swapped, then x and y: reading at the first target, change to the next
  uint32_t checksum;
} config_t;

static properties_t current_props;
static config_t config = {FV2_MAGIC, {0}, 70, 0, 0, 0, {0}, 0};
#define frequency0       current_props._frequency0
#define frequency1       current_props._frequency1
#define sweep_points     current_props._sweep_points
#define cal_frequency0   current_props._cal_frequency0
#define cal_frequency1   current_props._cal_frequency1
#define cal_sweep_points current_props._cal_sweep_points
#define cal_status       current_props._cal_status
#define cal_data         current_props._cal_data

static float measured[2][SWEEP_POINTS_MAX][2];
// As main.c: true from a completed sweep until what is swept changes, so the DT screens
// (dt_ui_draw) never analyse the previous range's data as the new one's.
// set_sweep_frequency() and load_properties() always clear it, set_sweep_points() when the count changes.
static bool dt_sweep_fresh;
static struct { bool enabled; int type; } trace[TRACES_MAX];
static int ui_mode = UI_NORMAL;
static uint16_t operation_requested, redraw_request, last_button;
static systime_t last_button_down_ticks;
static uint16_t spi_buffer[SPI_BUFFER_SIZE];

static uint32_t checksum(const void *p, uint32_t len) {
  const uint32_t *w = (const uint32_t *)p;
  uint32_t v = 0;
  for (uint32_t i = 0; i < len / 4; i++) v = ((v << 5) | (v >> 27)) + w[i];
  return v;
}

static int config_save(void) {
  config.magic = FV2_MAGIC;
  config.checksum = checksum(&config, offsetof(config_t, checksum));
  return flash2_erase(CONFIG_ADDR, FLASH2_SECTOR) && flash2_write(CONFIG_ADDR, &config, sizeof config) ? 0 : -1;
}
static void config_load(void) {
  const config_t *c = (const config_t *)CONFIG_ADDR;
  if (c->magic == FV2_MAGIC && c->checksum == checksum(c, offsetof(config_t, checksum))) config = *c;
}

#ifdef DT_DEEPVNA
// One redo journal, in the explicitly reserved tail of the application area.
// A complete journal is the commit point. Never erase the primary before it.
// The original slot format is unchanged. No writes in stock settings or bootloader.
// An updater can erase the journal: recover pending writes before any FW update.
#define CAL_JOURNAL_MAGIC 0x4A43414Cu
#define CAL_JOURNAL_COMMIT 0xC05A39A6u
#ifndef CAL_JOURNAL_PTR
#define CAL_JOURNAL_PTR ((const cal_journal_t *)CAL_JOURNAL_BASE)
#endif
typedef struct {
  uint32_t magic, slot, crc, commit;
  properties_t props;
} cal_journal_t;
_Static_assert(sizeof(cal_journal_t) <= CAL_JOURNAL_SIZE, "journal fits reserved flash");
static int journal_pending = -1;
static uint32_t journal_crc_update(uint32_t c, const void *buf, size_t n) {
  const uint8_t *b = buf;
  while (n--) {
    c ^= *b++;
    for (unsigned j = 0; j < 8; j++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
  }
  return c;
}
static uint32_t journal_crc(uint32_t slot, const properties_t *p) {
  return ~journal_crc_update(journal_crc_update(~0u, &slot, sizeof slot), p, sizeof *p);
}
static bool journal_props_valid(const properties_t *p) {
  return p->magic == FV2_MAGIC && p->checksum == checksum(p, offsetof(properties_t, checksum));
}
static bool journal_valid(void) {
  const cal_journal_t *j = CAL_JOURNAL_PTR;
  return j->magic == CAL_JOURNAL_MAGIC && j->commit == CAL_JOURNAL_COMMIT &&
    j->slot < SAVEAREA_MAX && journal_props_valid(&j->props) && j->crc == journal_crc(j->slot, &j->props);
}
// On a failure leave a verified committed copy readable. Never reuse that journal
// until the destination is correct and a fresh erase has succeeded.
static bool journal_clear(void) {
  const uint32_t *p = (const uint32_t *)CAL_JOURNAL_BASE;
  for (size_t i = 0; i < CAL_JOURNAL_SIZE / 4; i++)
    if (p[i] != UINT32_MAX) return flash2_erase(CAL_JOURNAL_BASE, CAL_JOURNAL_SIZE);
  return true;
}
static bool journal_replay(void) {
  const cal_journal_t *j = CAL_JOURNAL_PTR;
  if (!journal_valid()) { journal_pending = -1; return true; }
  journal_pending = (int)j->slot;
  uint32_t dst = SLOT_ADDR(j->slot);
  const properties_t *p = (const properties_t *)(uintptr_t)dst;
  if (memcmp(p, &j->props, sizeof *p)) {
    if (flash2_erase(dst, 0x2000)) flash2_write(dst, &j->props, sizeof *p);
    if (memcmp(p, &j->props, sizeof *p)) return false;
  }
  // Primary is now durable; even an interrupted cleanup cannot lose it.
  journal_pending = -1;
  return journal_clear();
}
static int journal_save(int id) {
  if (!journal_replay()) return -1;
  if (!journal_clear()) return -1;
  uint32_t head[3] = {CAL_JOURNAL_MAGIC, (uint32_t)id, journal_crc((uint32_t)id, &current_props)};
  const cal_journal_t *j = CAL_JOURNAL_PTR;
  if (!flash2_write(CAL_JOURNAL_BASE, head, sizeof head) ||
      !flash2_write(CAL_JOURNAL_BASE + offsetof(cal_journal_t, props), &current_props, sizeof current_props) ||
      memcmp(j, head, sizeof head) || memcmp(&j->props, &current_props, sizeof current_props)) return -1;
  const uint32_t commit = CAL_JOURNAL_COMMIT;
  flash2_write(CAL_JOURNAL_BASE + offsetof(cal_journal_t, commit), &commit, sizeof commit);
  if (!journal_valid()) return -1;
  // Success means the new calibration is durably committed, in primary or journal.
  // If replay fails, get_properties still returns the verified journal copy.
  journal_replay();
  return 0;
}
#endif
static const properties_t *get_properties(int id) {
  if (id < 0 || id >= SAVEAREA_MAX) return NULL;
#ifdef DT_DEEPVNA
  if (journal_pending == id) return &CAL_JOURNAL_PTR->props;
#endif
  const properties_t *p = (const properties_t *)(uintptr_t)SLOT_ADDR(id);
  if (p->magic != FV2_MAGIC || p->checksum != checksum(p, offsetof(properties_t, checksum))) return NULL;
  return p;
}
static bool caldata_verify(int id) { return get_properties(id) != NULL; }
static int caldata_save(int id) {
  if (id < 0 || id >= SAVEAREA_MAX) return -1;
  current_props.magic = FV2_MAGIC;
  current_props.checksum = checksum(&current_props, offsetof(properties_t, checksum));
#ifdef DT_DEEPVNA
  return journal_save(id);
#else
  return flash2_erase(SLOT_ADDR(id), 0x2000) && flash2_write(SLOT_ADDR(id), &current_props, sizeof current_props) ? 0 : -1;
#endif
}
static int load_properties(int id) {
  const properties_t *p = get_properties(id);
  if (!p) return -1;
  current_props = *p;
  dt_sweep_fresh = false;
  return 0;
}
#ifdef DT_DEEPVNA
// S11 OSL changes only the header, the first three calibration arrays and
// the checksum. Leave the unused THRU/ISOLN arrays in place. A full properties_t
// snapshot would exceed the reserved stack budget on this 64 KiB RAM target.
#define DT_OSL_PREFIX offsetof(properties_t, _cal_data[CAL_THRU])
static struct {
  uint8_t prefix[DT_OSL_PREFIX];
  uint32_t checksum;
  bool active;
} dt_osl_tx;
static void dt_osl_begin(void) {
  if (dt_osl_tx.active) return; // never replace the original on retry
  memcpy(dt_osl_tx.prefix, &current_props, DT_OSL_PREFIX);
  dt_osl_tx.checksum = current_props.checksum;
  dt_osl_tx.active = true;
}
static void dt_osl_abort(void) {
  if (!dt_osl_tx.active) return;
  memcpy(&current_props, dt_osl_tx.prefix, DT_OSL_PREFIX);
  current_props.checksum = dt_osl_tx.checksum;
  dt_osl_tx.active = false;
  dt_sweep_fresh = false; // measured[] contains raw or partial OSL data
}
static void dt_osl_commit(void) { dt_osl_tx.active = false; }
static bool dt_osl_saved_matches(int slot) {
  const properties_t *p = get_properties(slot);
  return p && memcmp(p, &current_props, sizeof current_props) == 0;
}
#endif
static int dt_import_old_cal(void) { return 0; }    // nothing from another firmware to bring in

static void dt_results_write(const void *buf) {
  if (flash2_erase(RESULTS_ADDR, FLASH2_SECTOR)) flash2_write(RESULTS_ADDR, buf, DT_RESULTS_SIZE);
}
#define DT_SAVED_AREA ((const dt_saved_t *)RESULTS_ADDR)
#define DT_SAVED_WRITE(buf) dt_results_write(buf)

//------------------------------------------------------------------------------
// Time
//------------------------------------------------------------------------------
static systime_t chVTGetSystemTimeX(void) { return now_ms(); }
static void chThdSleepMilliseconds(int ms) {
  uint32_t t = now_ms();
  // the turn count is a backstop (about twice as long), so a stopped timer could never hang the unit
  for (uint32_t turns = (uint32_t)ms * 500u + 500u; turns && now_ms() - t < (uint32_t)ms; turns--) { usb_poll(); spin(200); }
}

//------------------------------------------------------------------------------
// Sweep and calibration
//------------------------------------------------------------------------------
#if defined(DT_DEEPVNA)                     // codec frames at 48 kHz; whole 6 kHz cycles come in 8s
#define NSAMP_SWEEP 128u                    // 2.7 ms a reading
#define NSAMP_CAL   512u                    // 10.7 ms a reading while calibrating
#elif defined(DT_F1)                        // original NanoVNA-F: codec frames at 48 kHz, whole milliseconds
#define NSAMP_SWEEP 96u                     // 2 ms a reading
#define NSAMP_CAL   384u                    // 8 ms a reading while calibrating
#elif defined(DT_FV2_REVC)                  // half the sample rate
#define NSAMP_SWEEP 360u                    // 0.6 ms a reading (600 kHz)
#define NSAMP_CAL   1200u                   // 2 ms a reading while calibrating
#else
#define NSAMP_SWEEP 900u
#define NSAMP_CAL   3000u
#endif
static uint32_t sweep_nsamp = NSAMP_SWEEP;
static void input_poll(void);

static freq_t getFrequency(int i) {
  int n = sweep_points > 1 ? sweep_points - 1 : 1;
  return frequency0 + (freq_t)((uint64_t)(frequency1 - frequency0) * (uint32_t)i / (uint32_t)n);
}
static freq_t getFrequencyStep(void) { return sweep_points > 1 ? (frequency1 - frequency0) / (sweep_points - 1) : 0; }
static freq_t get_sweep_frequency(int t) {
  return t == ST_CENTER ? frequency0 / 2 + frequency1 / 2 : t == ST_START ? frequency0 : t == ST_SPAN ? frequency1 - frequency0 : frequency1;
}
static void set_sweep_points(int n) {
  if (n < SWEEP_POINTS_MIN) n = SWEEP_POINTS_MIN;
  if (n > SWEEP_POINTS_MAX) n = SWEEP_POINTS_MAX;
  if (n != sweep_points) dt_sweep_fresh = false;
  sweep_points = (uint16_t)n;
}
static void set_sweep_frequency(int t, freq_t f) {
  if (f < FREQUENCY_MIN) f = FREQUENCY_MIN;
  if (f > FREQUENCY_MAX) f = FREQUENCY_MAX;
  dt_sweep_fresh = false;
  if (t == ST_CW) { frequency0 = frequency1 = f; return; }
  if (t == ST_START) { frequency0 = f; if (frequency1 < f) frequency1 = f; }
  else { frequency1 = f; if (frequency0 > f) frequency0 = f; }
}

// S11m' = S11m - Ed;  S11a = S11m' / (Er + Es S11m')
#ifdef DT_DEEPVNA
static bool apply_error_term(float d[2], float c[3][2]) {
  float mr = d[0] - c[ETERM_ED][0], mi = d[1] - c[ETERM_ED][1];
  float er = c[ETERM_ER][0] + mr * c[ETERM_ES][0] - mi * c[ETERM_ES][1];
  float ei = c[ETERM_ER][1] + mr * c[ETERM_ES][1] + mi * c[ETERM_ES][0];
  float sq = er * er + ei * ei;
  if (!(sq > 0) || !isfinite(sq)) return false;
  d[0] = (mr * er + mi * ei) / sq;
  d[1] = (mi * er - mr * ei) / sq;
  return isfinite(d[0]) && isfinite(d[1]);
}
#else
static void apply_error_term(float d[2], float c[3][2]) {
  float mr = d[0] - c[ETERM_ED][0], mi = d[1] - c[ETERM_ED][1];
  float er = c[ETERM_ER][0] + mr * c[ETERM_ES][0] - mi * c[ETERM_ES][1];
  float ei = c[ETERM_ER][1] + mr * c[ETERM_ES][1] + mi * c[ETERM_ES][0];
  float sq = er * er + ei * ei;
  if (sq <= 0) return;
  d[0] = (mr * er + mi * ei) / sq;
  d[1] = (mi * er - mr * ei) / sq;
}
#endif
// Error terms at f, from the stored calibration's own frequency grid
static void cal_interpolate(freq_t f, float c[3][2]) {
  int n = cal_sweep_points, i = 0;
  float t = 0;
  if (n < 2 || f <= cal_frequency0) i = 0;
  else if (f >= cal_frequency1) { i = n - 2; t = 1; }
  else {
    uint32_t span = cal_frequency1 - cal_frequency0;
    uint64_t pos = (uint64_t)(f - cal_frequency0) * (uint32_t)(n - 1);
    i = (int)(pos / span);
    t = (float)(uint32_t)(pos % span) / (float)span;
    if (i > n - 2) { i = n - 2; t = 1; }
  }
  for (int k = 0; k < 3; k++)
    for (int j = 0; j < 2; j++) {
      float a = cal_data[k][i][j], b = n > 1 ? cal_data[k][i + 1][j] : a;
      c[k][j] = a + (b - a) * t;
    }
}

// One sweep into measured[0]. Returns false if a key or touch cut it short.
static bool sweep(bool break_on_operation) {
#ifdef DT_DEEPVNA
  dt_sweep_fresh = false;
#endif
  int n = sweep_points;
  bool apply = (cal_status & CALSTAT_APPLY) != 0;
#ifdef DT_DEEPVNA
  if (apply && (cal_sweep_points < 2 || cal_sweep_points > SWEEP_POINTS_MAX ||
      cal_frequency0 > cal_frequency1 || frequency0 < cal_frequency0 || frequency1 > cal_frequency1)) return false;
#endif
  bool same_grid = cal_frequency0 == frequency0 && cal_frequency1 == frequency1 && cal_sweep_points == n;
  for (int i = 0; i < n; i++) {
    freq_t f = getFrequency(i);
    cf_t g;
    rf_set_freq(f);
#ifdef DT_DEEPVNA
    if (!rf_measure_s11(&g, sweep_nsamp) || !isfinite(g.re) || !isfinite(g.im)) return false;
#else
    rf_measure_s11(&g, sweep_nsamp);
#endif
    float d[2] = {g.re, g.im};
    if (apply) {
      float c[3][2];
      if (same_grid) memcpy(c, (float[3][2]){{cal_data[0][i][0], cal_data[0][i][1]}, {cal_data[1][i][0], cal_data[1][i][1]},
                                             {cal_data[2][i][0], cal_data[2][i][1]}}, sizeof c);
      else cal_interpolate(f, c);
#ifdef DT_DEEPVNA
      if (!apply_error_term(d, c)) return false;
#else
      apply_error_term(d, c);
#endif
    }
    measured[0][i][0] = d[0]; measured[0][i][1] = d[1];
    if (break_on_operation) {
      input_poll();
      if (operation_requested || usb_line_pending()) return false;
    }
  }
  return true;
}
static void dt_sweep_now(freq_t lo, freq_t hi, uint16_t points) {
  set_sweep_points(points);
  set_sweep_frequency(ST_START, lo);
  set_sweep_frequency(ST_STOP, hi);
#ifdef DT_DEEPVNA
  dt_sweep_fresh = sweep(false);
#else
  sweep(false);
#endif
}

static void eterm_set(int term, float re, float im) {
  for (int i = 0; i < sweep_points; i++) { cal_data[term][i][0] = re; cal_data[term][i][1] = im; }
}
// Es = (S11mo' + S11ms') / (S11mo' - S11ms'), with S11m' = S11m - Ed
static void eterm_calc_es(void) {
  for (int i = 0; i < sweep_points; i++) {
    float or_ = cal_data[CAL_OPEN][i][0] - cal_data[ETERM_ED][i][0], oi = cal_data[CAL_OPEN][i][1] - cal_data[ETERM_ED][i][1];
    float sr = cal_data[CAL_SHORT][i][0] - cal_data[ETERM_ED][i][0], si = cal_data[CAL_SHORT][i][1] - cal_data[ETERM_ED][i][1];
    float nr = sr + or_, ni = si + oi, dr = or_ - sr, di = oi - si, d = dr * dr + di * di;
    if (d <= 0) d = 1e-12f;
    cal_data[ETERM_ES][i][0] = (nr * dr + ni * di) / d;
    cal_data[ETERM_ES][i][1] = (ni * dr - nr * di) / d;
  }
  cal_status &= ~CALSTAT_OPEN;
  cal_status |= CALSTAT_ES;
}
// Er = sign * (1 - sign * Es) * S11ms'
static void eterm_calc_er(int sign) {
  for (int i = 0; i < sweep_points; i++) {
    float sr = cal_data[CAL_SHORT][i][0] - cal_data[ETERM_ED][i][0], si = cal_data[CAL_SHORT][i][1] - cal_data[ETERM_ED][i][1];
    float esr = cal_data[ETERM_ES][i][0], esi = cal_data[ETERM_ES][i][1];
    if (sign > 0) { esr = -esr; esi = -esi; }
    esr = 1 + esr;
    float err = esr * sr - esi * si, eri = esr * si + esi * sr;
    if (sign < 0) { err = -err; eri = -eri; }
    cal_data[ETERM_ER][i][0] = err;
    cal_data[ETERM_ER][i][1] = eri;
  }
  cal_status &= ~CALSTAT_SHORT;
  cal_status |= CALSTAT_ER;
}
#ifdef DT_DEEPVNA
static bool cal_collect(int type) {
  static const struct { uint16_t set, clr; } how[] = {
    [CAL_LOAD]  = {CALSTAT_LOAD,  (uint16_t)~(CALSTAT_APPLY)},
    [CAL_OPEN]  = {CALSTAT_OPEN,  (uint16_t)~(CALSTAT_ES | CALSTAT_ER | CALSTAT_APPLY)},
    [CAL_SHORT] = {CALSTAT_SHORT, (uint16_t)~(CALSTAT_ES | CALSTAT_ER | CALSTAT_APPLY)},
  };
  if (type < 0 || type > CAL_SHORT) return false;            // one port: no THRU or ISOLATION here
  // Nothing about the calibration changes until the raw sweep has succeeded (SP6VWN's RC1)
  uint16_t saved_status = cal_status;
  uint32_t saved_nsamp = sweep_nsamp;
  cal_status &= ~CALSTAT_APPLY;
  sweep_nsamp = NSAMP_CAL;
  bool ok = sweep(false);                               // APPLY is off: raw readings
  sweep_nsamp = saved_nsamp;
  cal_status = saved_status;
  if (!ok) return false;
  if (cal_frequency0 != frequency0 || cal_frequency1 != frequency1 || cal_sweep_points != sweep_points) {
    cal_status = 0;
    cal_frequency0 = frequency0; cal_frequency1 = frequency1; cal_sweep_points = sweep_points;
  }
  cal_status &= how[type].clr;
  cal_status |= how[type].set;
  memcpy(cal_data[type], measured[0], sizeof measured[0]);
  return true;
}
#else
static void cal_collect(int type) {
  static const struct { uint16_t set, clr; } how[] = {
    [CAL_LOAD]  = {CALSTAT_LOAD,  (uint16_t)~(CALSTAT_APPLY)},
    [CAL_OPEN]  = {CALSTAT_OPEN,  (uint16_t)~(CALSTAT_ES | CALSTAT_ER | CALSTAT_APPLY)},
    [CAL_SHORT] = {CALSTAT_SHORT, (uint16_t)~(CALSTAT_ES | CALSTAT_ER | CALSTAT_APPLY)},
  };
  if (type < 0 || type > CAL_SHORT) return;            // one port: no THRU or ISOLATION here
  if (cal_frequency0 != frequency0 || cal_frequency1 != frequency1 || cal_sweep_points != sweep_points) {
    cal_status = 0;
    cal_frequency0 = frequency0; cal_frequency1 = frequency1; cal_sweep_points = sweep_points;
  }
  cal_status &= how[type].clr;
  cal_status |= how[type].set;
  sweep_nsamp = NSAMP_CAL;
  sweep(false);                                        // APPLY is off: raw readings
  sweep_nsamp = NSAMP_SWEEP;
  memcpy(cal_data[type], measured[0], sizeof measured[0]);
}
#endif
#ifdef DT_DEEPVNA
static bool cal_done(void) {
  // All three parts measured, on this grid, and a solution that is finite at every point (SP6VWN's RC1)
  const unsigned required = CALSTAT_LOAD | CALSTAT_OPEN | CALSTAT_SHORT;
  if ((cal_status & required) != required || sweep_points < 2 || sweep_points > SWEEP_POINTS_MAX ||
      cal_sweep_points != sweep_points || cal_frequency0 != frequency0 ||
      cal_frequency1 != frequency1 || frequency0 >= frequency1) return false;
  for (int i = 0; i < sweep_points; ++i) {
    float or_ = cal_data[CAL_OPEN][i][0] - cal_data[CAL_LOAD][i][0];
    float oi = cal_data[CAL_OPEN][i][1] - cal_data[CAL_LOAD][i][1];
    float sr = cal_data[CAL_SHORT][i][0] - cal_data[CAL_LOAD][i][0];
    float si = cal_data[CAL_SHORT][i][1] - cal_data[CAL_LOAD][i][1];
    float dr = or_ - sr, di = oi - si, den = dr*dr + di*di;
    if (!(den > 0) || !isfinite(den)) return false;
    float nr = or_ + sr, ni = oi + si;
    float er = (nr*dr + ni*di)/den, ei = (ni*dr - nr*di)/den;
    float tr = -((1+er)*sr - ei*si), ti = -((1+er)*si + ei*sr);
    float mag = tr*tr + ti*ti;
    if (!isfinite(er) || !isfinite(ei) || !(mag > 0) || !isfinite(mag)) return false;
  }
  if (!(cal_status & CALSTAT_LOAD)) eterm_set(ETERM_ED, 0, 0);
  if ((cal_status & CALSTAT_SHORT) && (cal_status & CALSTAT_OPEN)) { eterm_calc_es(); eterm_calc_er(-1); }
  else if (cal_status & CALSTAT_OPEN) {
    memcpy(cal_data[CAL_SHORT], cal_data[CAL_OPEN], sizeof cal_data[0]);
    cal_status &= ~CALSTAT_OPEN;
    eterm_set(ETERM_ES, 0, 0); eterm_calc_er(1);
  } else if (cal_status & CALSTAT_SHORT) { eterm_set(ETERM_ES, 0, 0); eterm_calc_er(-1); }
  cal_status |= CALSTAT_APPLY;
  return true;
}
#else
static void cal_done(void) {
  if (!(cal_status & CALSTAT_LOAD)) eterm_set(ETERM_ED, 0, 0);
  if ((cal_status & CALSTAT_SHORT) && (cal_status & CALSTAT_OPEN)) { eterm_calc_es(); eterm_calc_er(-1); }
  else if (cal_status & CALSTAT_OPEN) {
    memcpy(cal_data[CAL_SHORT], cal_data[CAL_OPEN], sizeof cal_data[0]);
    cal_status &= ~CALSTAT_OPEN;
    eterm_set(ETERM_ES, 0, 0); eterm_calc_er(1);
  } else if (cal_status & CALSTAT_SHORT) { eterm_set(ETERM_ES, 0, 0); eterm_calc_er(-1); }
  cal_status |= CALSTAT_APPLY;
}
#endif


// Readouts the analyzer asks the firmware for
static float linear(const float *v) { return sqrtf(v[0] * v[0] + v[1] * v[1]); }
static inline void vna_sincosf(float a, float *sn, float *cs) { a *= 2 * VNA_PI; *sn = sinf(a); *cs = cosf(a); }
static void dt_rereference(const float *v, float *o);   // in dt_analyzer.c
static float swr(int i, const float *v) {
  (void)i;
  float g[2]; dt_rereference(v, g);
  float x = linear(g);
  return x > 0.99f ? INFINITY : (1 + x) / (1 - x);
}
// Z = 50 (1 + G) / (1 - G)
static void z_of(const float *v, float *r, float *x) {
  float dr = 1 - v[0], di = -v[1], d = dr * dr + di * di;
#ifdef DT_DEEPVNA
  if (!isfinite(d)) { *r = *x = NAN; return; }
  if (d == 0) { *r = INFINITY; *x = 0; return; }        // an ideal OPEN stays infinite, not 0
#else
  if (d < 1e-12f) d = 1e-12f;
#endif
  *r = 50 * ((1 + v[0]) * dr + v[1] * di) / d;
  *x = 50 * (v[1] * dr - (1 + v[0]) * di) / d;
}
static float resistance(int i, const float *v) { (void)i; float r, x; z_of(v, &r, &x); return r; }
static float reactance(int i, const float *v)  { (void)i; float r, x; z_of(v, &r, &x); return x; }

// Parts of NanoVNA-D that have nothing to do here
static void set_trace_type(int t, int ty, int ch) { (void)ch; trace[t].type = ty; }
static void set_trace_enable(int t, bool e) { trace[t].enabled = e; }
static void plot_set_measure_mode(int m) { (void)m; }
static void request_to_redraw(int f) { redraw_request |= (uint16_t)f; }
static void si5351_set_band_mode(uint16_t t) { (void)t; }
#ifdef DT_DEEPVNA
static void lcd_set_rotation(uint8_t r) { lcd_set_flipped(r == 1); }   // 1 = DT_ROT_PORTRAIT_ALT: turned over
static void lcd_set_flip(bool f) { (void)f; }
static void lcd_setBrightness(int b) { backlight_set(b); }
#else
static void lcd_set_rotation(uint8_t r) { (void)r; }
static void lcd_set_flip(bool f) { (void)f; }
static void lcd_setBrightness(int b) { (void)b; }        // backlight is simply on for now
#endif
static void ui_mode_normal(void) { ui_mode = UI_NORMAL; }

//------------------------------------------------------------------------------
// Battery, screen
//------------------------------------------------------------------------------
static int adc_vbat_read(void) {
  static uint32_t next; static int mv;
  uint32_t t = now_ms();
#ifdef DT_DEEPVNA
  // The DeepVNA's divider is about 1/11.1: the stock firmware turns the PC0 reading into
  // millivolts as counts x 10 x 3663 / 4095, i.e. pin millivolts x 11.1
  if (!mv || (int32_t)(t - next) >= 0) { mv = bat_pin_mv() * 111 / 10; next = t + 2000; }
#else
  if (!mv || (int32_t)(t - next) >= 0) {
    int pin = bat_pin_mv();
#ifdef DT_F1
    // Two dividers are in use. Hardware 2.2 puts half the battery on PC0 (1.5 to 2.1 V for a cell at
    // 3.0 to 4.2 V). Hardware 3.1 and 3.2 put about one eleventh on it: owners' probe readings were
    // 0.36 to 0.38 V on cells the stock firmware showed near 4.1 V (issue #52), which is why the gauge
    // read 0%. The two ranges cannot overlap, so the reading itself says which board this is. The
    // 11.3 is from those readings. On 3.2 it is 11.1, the factor the stock firmware 1.0.5 uses there
    // (found by inksmudge16, issue #52).
    int now_mv = pin < 800 ? pin * (hw_f1_is_32() ? 111 : 113) / 10 : pin * 2;
    // Owners saw the level wander by a few percent as screens changed (the cell sags a little under
    // load, and one eleventh of that is near the converter's step). Average over about 16 seconds.
    mv = mv ? (mv * 7 + now_mv + 4) / 8 : now_mv;
#else
    mv = pin * 2;                                    // PC0 sees half the battery
#endif
    next = t + 2000;
  }
#endif
  return mv;
}

// The layout is 480 x 798 real pixels on a 480 x 800 panel: centred, the edge colours carried into the one-line margins
#define UI_Y0 ((LCD_H - DT_DH) / 2)
static uint16_t unswap(uint16_t v) { return (uint16_t)((v >> 8) | (v << 8)); }
static void lcd_bulk(int x, int y, int w, int h) {
  if (y == 0) fill(0, 0, LCD_W, UI_Y0, unswap(spi_buffer[w - 1]));      // top right: the status bar's own colour
  lcd_blit_swapped(x, UI_Y0 + y, w, h, spi_buffer);
  if (y + h >= DT_DH) fill(0, UI_Y0 + DT_DH, LCD_W, LCD_H - UI_Y0 - DT_DH, unswap(spi_buffer[w * h - 1]));
}

//------------------------------------------------------------------------------
// Keys. Left, middle and right become the jog's up, push and down.
//------------------------------------------------------------------------------
#define KEY_DEBOUNCE_MS 20
#define KEY_LONG_MS     500
static int get_buttons(void) {
  int b = buttons();
  return (b & BTN_LEFT ? BUTTON_DOWN : 0) | (b & BTN_RIGHT ? BUTTON_UP : 0) | (b & BTN_MID ? BUTTON_PUSH : 0);
}
// A fresh press of each key since the last call
static uint16_t btn_check(void) {
  uint32_t now = now_ms();
  if (now - last_button_down_ticks < KEY_DEBOUNCE_MS) return 0;
  int cur = get_buttons(), down = cur & ~last_button;
  uint16_t st = 0;
  if (cur != last_button) last_button_down_ticks = now;
  last_button = (uint16_t)cur;
  if (down & BUTTON_PUSH) st |= EVT_BUTTON_SINGLE_CLICK;
  if (down & BUTTON_UP) st |= EVT_UP;
  if (down & BUTTON_DOWN) st |= EVT_DOWN;
  return st;
}
// After a push: a click when it is let go, or "long" once it has been held half a second
static uint16_t btn_wait_release(void) {
  uint32_t t0 = now_ms();
  for (;;) {
    chThdSleepMilliseconds(5);
    if (!(get_buttons() & BUTTON_PUSH)) { last_button &= (uint16_t)~BUTTON_PUSH; last_button_down_ticks = now_ms(); return EVT_BUTTON_SINGLE_CLICK; }
    if (now_ms() - t0 >= KEY_LONG_MS) return EVT_BUTTON_DOWN_LONG;
  }
}

//------------------------------------------------------------------------------
// Touch
//------------------------------------------------------------------------------
#define TC_X0 60                            // calibration targets, real pixels
#define TC_X1 420
#define TC_Y0 150
#define TC_Y1 650
static int touch_down, touch_px, touch_py;  // last position, real pixels

static int touch_sample(void) {
  int rx, ry;
  if (!config.touch_ok || !touch_raw(&rx, &ry)) return 0;
  int a = config.touch[0] ? ry : rx, b = config.touch[0] ? rx : ry;
  touch_px = TC_X0 + (a - config.touch[1]) * (TC_X1 - TC_X0) / config.touch[2];
  touch_py = TC_Y0 + (b - config.touch[3]) * (TC_Y1 - TC_Y0) / config.touch[4];
  return 1;
}
static bool dt_console_waiting(void) { return usb_line_pending(); }   // a console line is waiting
static int touch_check(void) {
  int now = touch_sample();
  if (now && !touch_down) {                 // two readings that agree, so a glitch is not a tap
    int x = touch_px, y = touch_py;
    chThdSleepMilliseconds(3);
    if (!touch_sample() || abs(touch_px - x) > 24 || abs(touch_py - y) > 24) return EVT_TOUCH_NONE;
    touch_down = 1;
    return EVT_TOUCH_PRESSED;
  }
  if (!now && touch_down) { touch_down = 0; return EVT_TOUCH_RELEASED; }
  return now ? EVT_TOUCH_DOWN : EVT_TOUCH_NONE;
}
// DipStick wants the position on the H4's landscape grid and turns it upright itself
static void touch_position(int *x, int *y) {
  int px = touch_px * 2 / DT_SCALE2, py = (touch_py - UI_Y0) * 2 / DT_SCALE2;   // layout pixels, portrait
  if (px < 0) px = 0;
  if (px > 319) px = 319;
  if (py < 0) py = 0;
  if (py > DT_H - 1) py = DT_H - 1;
  *x = py;
  *y = LCD_HEIGHT - 1 - px;
}

static void cross(int x, int y, uint16_t c) { fill(x - 24, y - 2, 49, 5, c); fill(x - 2, y - 24, 5, 49, c); }
// Three targets: top left, top right, bottom left. Any key skips (touch stays off until it is done).
static void ui_touch_cal_exec(void) {
  static const int16_t tx[3] = {TC_X0, TC_X1, TC_X0}, ty[3] = {TC_Y0, TC_Y0, TC_Y1};
  int raw[3][2];
  fill(0, 0, LCD_W, LCD_H, C_BG);
  text(LCD_W / 2, 300, &dt_font_big, C_ACCENT, C_BG, 1, "Touch calibration");
  text(LCD_W / 2, 350, &dt_font_body, C_TEXT, C_BG, 1, "Touch the centre of each yellow cross");
  text(LCD_W / 2, 380, &dt_font_body, C_TEXT, C_BG, 1, "with a fingernail or stylus.");
  text(LCD_W / 2, 430, &dt_font_body, C_MUTED, C_BG, 1, "Any key: skip (keys still work everything)");
  while (buttons()) chThdSleepMilliseconds(10);
  {
    // Opened by a tap on its Settings row: wait for that finger to lift, or the
    // first cross is taken from where the row was (a key still skips)
    int rx, ry;
    while (touch_raw(&rx, &ry) && !buttons()) chThdSleepMilliseconds(10);
    chThdSleepMilliseconds(150);
  }
  for (int s = 0; s < 3; s++) {
    cross(tx[s], ty[s], C_ACCENT);
    int held = 0, x = 0, y = 0;
    while (held < 8) {
      if (usb_line_pending()) goto out;
      if (buttons()) { while (buttons()) chThdSleepMilliseconds(10); goto out; }
      int rx, ry;
      if (touch_raw(&rx, &ry)) {
        if (held && (abs(rx - x) > 120 || abs(ry - y) > 120)) held = 0;
        x = rx; y = ry; held++;
      } else held = 0;
      chThdSleepMilliseconds(8);
    }
    raw[s][0] = x; raw[s][1] = y;
    cross(tx[s], ty[s], C_GOOD);
    int rx, ry;
    while (touch_raw(&rx, &ry)) chThdSleepMilliseconds(10);
    chThdSleepMilliseconds(150);
  }
  {
    // which raw axis moved between the two top targets?
    int swap = abs(raw[1][0] - raw[0][0]) < abs(raw[1][1] - raw[0][1]);
    int ux = swap ? 1 : 0, uy = swap ? 0 : 1;
    int bx = raw[1][ux] - raw[0][ux], by = raw[2][uy] - raw[0][uy];
    if (abs(bx) > 400 && abs(by) > 400) {
      config.touch[0] = swap; config.touch[1] = raw[0][ux]; config.touch[2] = bx;
      config.touch[3] = raw[0][uy]; config.touch[4] = by;
      config.touch_ok = 1;
      config_save();
    }
  }
out:
  last_button = (uint16_t)get_buttons();
  last_button_down_ticks = now_ms();
  request_to_redraw(REDRAW_ALL);
}

static void input_poll(void) {
  int rx, ry;
  usb_poll();
  if (get_buttons() != last_button) operation_requested |= OP_LEVER;
  if (config.touch_ok && touch_raw(&rx, &ry)) operation_requested |= OP_TOUCH;
}

//------------------------------------------------------------------------------
// The DipStick modules themselves
//------------------------------------------------------------------------------
bool dt_ui_active(void);
bool dt_ui_draw(uint16_t redraw);
void dt_ui_start(void);
void dt_ui_enter(void);
#include "../vna_modules/dt_analyzer.c"
#include "../vna_modules/dt_ui.c"
#include "callsign.c"

static void drive_sector(uint32_t sector, uint8_t *buf) { spi_flash_read(sector * 512u, buf, 512); }

//------------------------------------------------------------------------------
#define SCB_VTOR     REG(0xE000ED08)
#define SYST_CSR     REG(0xE000E010)
#define NVIC_ICER(n) REG(0xE000E180 + 4 * (n))
#define NVIC_ICPR(n) REG(0xE000E280 + 4 * (n))

static void stop(const char *a, const char *b) {
  fill(0, 0, LCD_W, LCD_H, C_BG);
  text(LCD_W / 2, 320, &dt_font_big, C_BAD, C_BG, 1, a);
  text(LCD_W / 2, 370, &dt_font_body, C_TEXT, C_BG, 1, b);
#ifdef DT_DEEPVNA
  text(LCD_W / 2, 440, &dt_font_body, C_MUTED, C_BG, 1, "To go back to stock: power on holding the knob pressed");
#else
  text(LCD_W / 2, 440, &dt_font_body, C_MUTED, C_BG, 1, "To go back to stock: power on holding the middle button");
#endif
  text(LCD_W / 2, 466, &dt_font_body, C_MUTED, C_BG, 1, "and copy the stock update.bin to the drive.");
  for (;;) delay_ms(100);
}

#ifdef DT_DEEPVNA
#define SCB_ICSR     REG(0xE000ED04)
#define EXTI_IMR_    REG(0x40010400)
#define EXTI_EMR_    REG(0x40010404)
#define EXTI_PR_     REG(0x40010414)
// Called from Default_Handler (startup.c) for an interrupt with no handler: switch its source off
uint32_t spurious_count;
void spurious_irq(uint32_t n) {
  n &= 0x1FF;
  spurious_count++;
  if (n == 15) { SYST_CSR &= ~2u; SCB_ICSR = 1u << 25; }        // SysTick: no tick interrupt, clear pending
  else if (n == 14) SCB_ICSR = 1u << 27;                       // PendSV
  else if (n >= 16) {
    uint32_t irq = n - 16;
    NVIC_ICER(irq / 32) = 1u << (irq % 32);
    NVIC_ICPR(irq / 32) = 1u << (irq % 32);
    if (irq == 23) EXTI_PR_ = 0xFFFFF;                         // EXTI 9..5 storm: clear and carry on
  }
}
#endif

#if defined(DT_FV2_REVC) || defined(DT_DEEPVNA)
// The processor hit a fault (startup.c comes here on a fresh stack): show where, to be photographed
__attribute__((noreturn)) void fault_show(const uint32_t *frame) {
  char b[32] = "at ", *p = b + 3;
  if ((uint32_t)frame >= 0x20000000u && (uint32_t)frame <= 0x2000FFE0u) p = fmt_hex(p, frame[6], 8);
  memcpy(p, "  cause ", 8);
  fmt_hex(p + 8, REG(0xE000ED28), 8);
  stop("DipStick crashed", b);
  for (;;) {}
}
#endif

int main(void) {
  __asm volatile ("cpsid i");
  for (int n = 0; n < 3; n++) { NVIC_ICER(n) = 0xFFFFFFFF; NVIC_ICPR(n) = 0xFFFFFFFF; }
  SYST_CSR = 0;
#ifdef DT_DEEPVNA
  // the bootloader may leave interrupts pending that a plain NVIC clear does not reach
  for (int n = 3; n < 8; n++) { NVIC_ICER(n) = 0xFFFFFFFF; NVIC_ICPR(n) = 0xFFFFFFFF; }
  SCB_ICSR = (1u << 25) | (1u << 27);       // clear pending SysTick and PendSV
  EXTI_IMR_ = 0; EXTI_EMR_ = 0; EXTI_PR_ = 0xFFFFF;
#endif
  SCB_VTOR = 0x08010000;
  int xtal = hw_clock_init();
  hw_gpio_init();
  lcd_init();
  dt_fv2_set_lcd(lcd_id);
  time_init();
  bat_init();
  touch_init();
  fill(0, 0, LCD_W, LCD_H, C_BG);
#ifdef DT_DEEPVNA
  if (!xtal) {
    extern int hw_xtal_khz;
    char b[56] = "Crystal measured at ", *q = fmt_int(b + 20, hw_xtal_khz);
    memcpy(q, " kHz (12288 expected)", 22);
    stop(hw_xtal_khz ? "Unexpected clock crystal" : "Clock crystal not running", hw_xtal_khz ? b : "DipStick cannot measure without it.");
  }
  encoder_init();
  __asm volatile ("cpsie i");               // only the encoder's interrupt is switched on
#else
  if (!xtal) stop("Clock crystal not running", "DipStick cannot measure without it.");
#endif
  text(LCD_W / 2, 380, &dt_font_big, C_ACCENT, C_BG, 1, "DipStick");
  int rf = rf_init();
  if (!(rf & RF_ADC_RUNNING)) stop("Receiver sampling did not start", "Please report this.");
#ifdef DT_FV3                               // never run on a real unit: say what was found, for reports
  text(LCD_W / 2, 440, &dt_font_body, C_MUTED, C_BG, 1, "Experimental build for the NanoVNA-F V3");
  text(LCD_W / 2, 466, &dt_font_body, C_TEXT, C_BG, 1, rf_v3_lmx() ? "Synthesizers: LMX type" : "Synthesizers: MAX type");
  if (!(rf & RF_SI5351_FOUND)) text(LCD_W / 2, 492, &dt_font_body, C_BAD, C_BG, 1, "Signal source does not answer");
  delay_ms(3000);
#endif
#ifdef DT_F1                                // never run on a real unit: say so, for reports
  text(LCD_W / 2, 440, &dt_font_body, C_MUTED, C_BG, 1, "Experimental build for the original NanoVNA-F");
  { // signal levels at 10 MHz, for reports: both should be well above the noise with nothing connected
    rf_meas_t m; char b[48], *p = b;
    rf_set_freq(10000000u);
    rf_measure(&m, 480);
    memcpy(p, "Signal check: ref ", 18); p += 18;
    p = fmt_int(p, (int32_t)rf_level_db(&m.ref, 480));
    memcpy(p, " dB, port ", 10); p += 10;
    p = fmt_int(p, (int32_t)rf_level_db(&m.dut, 480));
    memcpy(p, " dB", 4);
    text(LCD_W / 2, 466, &dt_font_body, m.ok ? C_TEXT : C_BAD, C_BG, 1, m.ok ? b : "Signal check: no samples");
  }
  delay_ms(4000);
#endif
#ifdef DT_DEEPVNA                           // never run on a real unit: say what was found, for reports
  text(LCD_W / 2, 440, &dt_font_body, C_MUTED, C_BG, 1, "Experimental build for the DeepVNA 101");
  if (!(rf & RF_SI5351_FOUND)) text(LCD_W / 2, 470, &dt_font_body, C_BAD, C_BG, 1, "Signal source (Si5351) does not answer");
  if (rf & RF_CODEC_MISSING) text(LCD_W / 2, 500, &dt_font_body, C_BAD, C_BG, 1, "Receiver codec does not answer");
  delay_ms((rf & (RF_CODEC_MISSING)) || !(rf & RF_SI5351_FOUND) ? 4000 : 1500);
#endif
#ifdef DT_FV2_REVC
  if (!(rf & RF_SI5351_FOUND)) {            // carry on: the screens can still be tried
    text(LCD_W / 2, 440, &dt_font_body, C_BAD, C_BG, 1, "Signal source does not answer");
    delay_ms(3000);
  }
#endif

  config_load();
#ifdef DT_DEEPVNA
  journal_replay(); // recover a committed save before loading any calibration
  if (journal_pending >= 0) {
    text(LCD_W / 2, 530, &dt_font_body, C_BAD, C_BG, 1, "Calibration journal pending");
    text(LCD_W / 2, 560, &dt_font_small, C_BAD, C_BG, 1, "Do not update firmware. Restart to retry.");
    delay_ms(3500);
  }
  backlight_set(config._brightness ? config._brightness : 70);
#endif
  if (load_properties(0)) {                 // like NanoVNA-D: start on the first saved calibration, if there is one
    set_sweep_points(101);
    frequency0 = 13825000; frequency1 = 14525000;
  }
  usb_init();
  if (!config.touch_ok) ui_touch_cal_exec();

#if !defined(DT_FV3) && !defined(DT_F1)     // how the V3's and the original F's drive chips are wired has not been checked
  callsign_read(drive_sector, (uint8_t *)spi_buffer);
#endif
  dt_ui_start();
  redraw_request = REDRAW_ALL;
  for (;;) {
    usb_poll();
    usb_take_line();
    bool completed = sweep(true);
    if (completed) dt_sweep_fresh = true;  // before dt_ui_input(), which may change what is swept
    input_poll();
    dt_ui_input();
    operation_requested = OP_NONE;
#ifdef DT_DEEPVNA
    if (completed || U.have || U.tune_have) redraw_request |= REDRAW_PLOT;
#else
    if (completed) redraw_request |= REDRAW_PLOT;
#endif
    redraw_request |= REDRAW_BATTERY;
    if (dt_ui_draw(redraw_request)) redraw_request = 0;
  }
}
