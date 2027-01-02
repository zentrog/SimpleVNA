/*
 * DipStick for the LiteVNA 64 (Zeenko, 4 inch, 50 kHz - 6.3 GHz).
 *
 * The DipStick screens and analyzer (vna_modules/dt_*.c) are the same files the
 * NanoVNA-H4 build uses. On the H4 they sit on top of NanoVNA-D. This board has
 * no NanoVNA-D port, so this file supplies the part of it that DipStick needs,
 * under the same names: sweeps, the one-port calibration, storage, the jog,
 * touch, the battery reading and the screen. It follows NANOVNA_F_V2/dipstick.c,
 * the NanoVNA-F V2 port. The hardware itself is driven by AetherVNA's open
 * firmware (aether/, reached through board.h).
 *
 * The calibration maths (cal_collect, cal_done, the error terms) follows
 * NanoVNA-D's main.c, by DiSlord, from the original NanoVNA by edy555.
 *
 * No interrupts and no RTOS: AetherVNA's main loop calls dipstick_poll(), which
 * sweeps once, reads the jog and the touch panel, and draws.
 *
 * GPL v3 or later, same as NanoVNA-D.
 */
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
#include <stdlib.h>
#include "board.h"
#include "dt_gfx.h"
#include "dt_lang.h"

//------------------------------------------------------------------------------
// The NanoVNA-D names DipStick is written against
//------------------------------------------------------------------------------
typedef uint64_t freq_t;                    // frequencies in 64 bits: 32 stop at 4.29 GHz, the unit goes to 6.3 GHz
typedef uint32_t systime_t;
#define SWEEP_POINTS_MAX 201
#define SWEEP_POINTS_MIN 21
#define SAVEAREA_MAX 5
#define TRACES_MAX 4
#define LCD_WIDTH 532                       // the layout grid on its side: touch_position() answers in this
#define LCD_HEIGHT 320
#ifdef DT_FV2_REVC
#define SPI_BUFFER_SIZE (320 * 7)           // Rev.C (64 KB RAM): a smaller drawing band
#else
#define SPI_BUFFER_SIZE (320 * 16)
#endif          // drawing band: 5120 pixels (10 rows at 480 across), as on the LiteVNA
#define FREQUENCY_MIN 50000U
#define FREQUENCY_MAX 3000000000ULL         // what the unit tunes (aether/vna.h FREQ_MAX)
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
#define DT_BAND_COUNT     32   // with ADS-B 978 and 1090, the user's own range, and five bands above 1.3 GHz after it
#define DT_BAND_USER      26   // from and to in config2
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
// What is kept in flash (in the area AetherVNA sets aside for saved data)
//------------------------------------------------------------------------------
#define LV_MAGIC       0x564C5444u                  // "DTLV"
#define LV_CALMAGIC    0x334C5444u                  // "DTL3": frequencies stored in 64 bits (V1.9); older calibrations are not valid
#define CONFIG_ADDR    (LV_FLASH_BASE)              // 1 sector
#define RESULTS_ADDR   (LV_FLASH_BASE + 0x0800u)    // 1 sector: saved results
#define SLOT_ADDR(i)   (LV_FLASH_BASE + 0x1000u + (uint32_t)(i) * 0x2000u)   // 4 sectors a calibration
#define STORE_SIZE     (0x1000u + SAVEAREA_MAX * 0x2000u)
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

// Touch: screen = a * reading + b on each axis, on the layout grid on its side (480 x 320).
// `touch_swap`: the grid's long axis is the controller's second reading (it is on this board).
typedef struct {
  uint32_t magic;
  uint8_t _reserved[4];                             // DipStick's own settings (theme, flags, band)
  uint8_t _brightness, _band_mode;
  uint8_t touch_swap, _spare;
  float touch_ax, touch_bx, touch_ay, touch_by;
  uint32_t checksum;
} config_t;

// SimpleVNA settings that did not fit config_t without changing its layout (Settings > Device).
// Their own sector right after the calibrations, so older firmware never sees them.
#define CONFIG2_ADDR   (LV_FLASH_BASE + STORE_SIZE)
#define LV_MAGIC2      0x32435653u                  // "SVC2"
enum { START_MENU = 0, START_LAST = 1 };
enum { LAST_NONE = 0, LAST_CHECK, LAST_TUNE, LAST_CHART };
typedef struct {
  uint32_t magic;
  int32_t tcxo_ppb;                                 // reference correction, parts per billion
  int16_t vbat_mv;                                  // battery reading correction
  uint8_t start_mode, last_view, last_chart, _spare[3];
  freq_t tune_f;                                    // Tune Mode's frequency, for START_LAST
  uint32_t checksum;
  freq_t user_lo, user_hi;                          // the band list's own range, 0 = none. After the checksum, so settings
  uint32_t user_check;                              // saved before it existed stay valid (and older firmware reads these)
} config2_t;
#define USER_CHECK(c) ((uint32_t)(c)->user_lo ^ (uint32_t)(c)->user_hi ^ 0x55534552u)
static config2_t config2 = {LV_MAGIC2, 0, 0, START_MENU, LAST_NONE, 0, {0}, 0, 0, 0, 0, 0};
// What lies in the flash is the layout of the 32-bit firmware (freq_t was 32 bits), so settings made before stay valid:
// the 64-bit frequencies are cut to their low 32 bits there, and the bits above them follow after user_check.
typedef struct {
  uint32_t magic;
  int32_t tcxo_ppb;
  int16_t vbat_mv;
  uint8_t start_mode, last_view, last_chart, _spare[3];
  uint32_t tune_f;
  uint32_t checksum;
  uint32_t user_lo, user_hi;
  uint32_t user_check;
  uint32_t user_top, user_top_chk;                  // bits 32 and up of user_hi (a range ends at 6.3 GHz), and its check
} config2_flash_t;
#define USER_TOP_CHK(t) ((t) ^ 0x48494748u)

static properties_t current_props;
// The touch map to start with is the one AetherVNA measured on its bench unit (its ui.c);
// Settings > Touch calibration replaces it.
static config_t config = {LV_MAGIC, {0}, 100, 0, 1, 0, -0.131839f, 519.89f, 0.094118f, -35.39f, 0};
#define frequency0       current_props._frequency0
#define frequency1       current_props._frequency1
#define sweep_points     current_props._sweep_points
#define cal_frequency0   current_props._cal_frequency0
#define cal_frequency1   current_props._cal_frequency1
#define cal_sweep_points current_props._cal_sweep_points
#define cal_status       current_props._cal_status
#define cal_data         current_props._cal_data

static float measured[2][SWEEP_POINTS_MAX][2];
static struct { bool enabled; int type; } trace[TRACES_MAX];
static int ui_mode = UI_NORMAL;
static uint16_t operation_requested, redraw_request, last_button;
static systime_t last_button_down_ticks;
/* LABOR: the drawing band shares adc_buf with the captures (the card's sector buffers sit in its first KB). Nothing
 * measures while a band is drawn, so the 10 KB of RAM serve both. */
extern uint16_t adc_buf[];
#ifdef DT_FV2_REVC
_Static_assert(2048 + 2 * SPI_BUFFER_SIZE <= 6528, "the band fits adc_buf");
#else
_Static_assert(2048 + 2 * SPI_BUFFER_SIZE <= 12288, "the band fits adc_buf");
#endif
static uint16_t *const spi_buffer_p = (uint16_t *)((uint8_t *)adc_buf + 2048);
#define spi_buffer spi_buffer_p

static uint32_t checksum(const void *p, uint32_t len) {
  const uint32_t *w = (const uint32_t *)p;
  uint32_t v = 0;
  for (uint32_t i = 0; i < len / 4; i++) v = ((v << 5) | (v >> 27)) + w[i];
  return v;
}

static int config_save(void) {
  config.magic = LV_MAGIC;
  config.checksum = checksum(&config, offsetof(config_t, checksum));
  return lv_flash_erase(CONFIG_ADDR, LV_FLASH_SECTOR) && lv_flash_write(CONFIG_ADDR, &config, sizeof config) ? 0 : -1;
}
static int config_valid;                              // 1 if settings were saved before: else this is the first start
static void config_load(void) {
  const config_t *c = (const config_t *)CONFIG_ADDR;
  if (c->magic == LV_MAGIC && c->checksum == checksum(c, offsetof(config_t, checksum))) { config = *c; config_valid = 1; }
}
static int config2_save(void) {
  config2_flash_t f = { LV_MAGIC2, config2.tcxo_ppb, config2.vbat_mv, config2.start_mode, config2.last_view, config2.last_chart, {0},
                        (uint32_t)config2.tune_f, 0, (uint32_t)config2.user_lo, (uint32_t)config2.user_hi, 0,
                        (uint32_t)(config2.user_hi >> 32), 0 };
  f.checksum = checksum(&f, offsetof(config2_flash_t, checksum));
  f.user_check = f.user_lo ^ f.user_hi ^ 0x55534552u;
  f.user_top_chk = USER_TOP_CHK(f.user_top);
  return lv_flash_erase(CONFIG2_ADDR, LV_FLASH_SECTOR) && lv_flash_write(CONFIG2_ADDR, &f, sizeof f) ? 0 : -1;
}
static void config2_apply(void) {
  if (config2.tcxo_ppb > 50000 || config2.tcxo_ppb < -50000) config2.tcxo_ppb = 0;   // more than 50 ppm is no TCXO error
  if (config2.vbat_mv > 500 || config2.vbat_mv < -500) config2.vbat_mv = 0;
  tcxo_ppb = config2.tcxo_ppb;
  vbat_offset_mv = config2.vbat_mv;
}
static void config2_load(void) {
  const config2_flash_t *c = (const config2_flash_t *)CONFIG2_ADDR;
  if (c->magic == LV_MAGIC2 && c->checksum == checksum(c, offsetof(config2_flash_t, checksum))) {
    config2.tcxo_ppb = c->tcxo_ppb; config2.vbat_mv = c->vbat_mv;
    config2.start_mode = c->start_mode; config2.last_view = c->last_view; config2.last_chart = c->last_chart;
    config2.tune_f = c->tune_f;
    if (c->user_check == (c->user_lo ^ c->user_hi ^ 0x55534552u)) {
      uint64_t top = c->user_top_chk == USER_TOP_CHK(c->user_top) && c->user_top < 4 ? c->user_top : 0;
      config2.user_lo = c->user_lo; config2.user_hi = c->user_hi | top << 32;
    }
  }
  if (config2.user_hi <= config2.user_lo || config2.user_hi > FREQUENCY_MAX) config2.user_lo = config2.user_hi = 0;
  config2_apply();
}

// Each band's own calibration, made in one pass over all bands: the raw OPEN, SHORT and LOAD readings, one
// sector a band. Two banks: a pass writes into the older one, so one that is stopped halfway loses nothing.
// The wide ranges of the same pass wait in the stage until the last part is measured. All of this lies in
// the free part of the saved-data area, between the settings and the two-port calibration (port2.c).
#define BREC_COUNT     25                            // LoRa 433 is measured as part of 70cm
#define BREC_SD_COUNT  5                             // bands above 1.3 GHz: calibrated on the card only, no sector left for them
#define BREC_TOTAL     (BREC_COUNT + BREC_SD_COUNT)
#define BREC_POINTS    80                            // the most that fits a sector
#define BREC_ADDR(bank, i) (CONFIG2_ADDR + LV_FLASH_SECTOR + (uint32_t)((bank) * BREC_COUNT + (i)) * LV_FLASH_SECTOR)
#define STAGE_WIDE     5
#define STAGE_ADDR(r, part) (BREC_ADDR(2, 0) + (uint32_t)((r) * 3 + (part)) * LV_FLASH_SECTOR)
#define BREC_MAGIC     0x33435242u                  // "BRC3": 64-bit frequencies, card tag
typedef struct {                                    // begins like properties_t, so get_properties can hand it out
  uint32_t magic;
  freq_t _cal_frequency0, _cal_frequency1, _frequency0, _frequency1;
  uint16_t _cal_status, _sweep_points, _cal_sweep_points;
  uint8_t _reserved, _spare;                        // _spare: points on the card = (_cal_sweep_points - 1) * _spare + 1, 0 = none
  uint32_t seq, tag, checksum;                      // tag: the pass that wrote the card's files
} brec_t;
_Static_assert(offsetof(brec_t, _reserved) == offsetof(properties_t, _reserved), "same start as properties_t");
_Static_assert(sizeof(brec_t) + 3 * BREC_POINTS * 8 <= LV_FLASH_SECTOR, "a band fits its sector");
_Static_assert(STAGE_ADDR(STAGE_WIDE, 0) <= LV_P2_CAL_BASE, "clear of the two-port calibration");
#define BREC_DATA(r, part) ((const uint8_t *)(r) + sizeof(brec_t) + (uint32_t)(part) * (r)->_cal_sweep_points * 8u)

static uint32_t brec_sum(const brec_t *h, const void *data) {
  return checksum(h, offsetof(brec_t, checksum)) ^ checksum(data, 3u * h->_cal_sweep_points * 8u);
}
static const brec_t *brec_at(int bank, int i) {
  const brec_t *r = (const brec_t *)BREC_ADDR(bank, i);
  if (r->magic != BREC_MAGIC || r->_cal_sweep_points < 2 || r->_cal_sweep_points > BREC_POINTS) return NULL;
  return r->checksum == brec_sum(r, r + 1) ? r : NULL;
}
static const brec_t *brec_find(int i) {              // the newer of the two
  const brec_t *a = brec_at(0, i), *b = brec_at(1, i);
  return !a ? b : !b ? a : a->seq > b->seq ? a : b;
}
static uint32_t brec_newest(int *bank) {             // highest number given so far, and the bank it is in
  uint32_t top = 0;
  *bank = 1;
  for (int k = 0; k < 2; k++)
    for (int i = 0; i < BREC_COUNT; i++) { const brec_t *r = brec_at(k, i); if (r && r->seq > top) { top = r->seq; *bank = k; } }
  return top;
}
// Bands inside a range that has just been calibrated by itself: that calibration is the newer one
static void sdhdr_drop(freq_t lo, freq_t hi);
static void brec_drop(freq_t lo, freq_t hi) {
  for (int k = 0; k < 2; k++)
    for (int i = 0; i < BREC_COUNT; i++) {
      const brec_t *r = brec_at(k, i);
      if (r && r->_cal_frequency0 >= lo && r->_cal_frequency1 <= hi) lv_flash_erase(BREC_ADDR(k, i), LV_FLASH_SECTOR);
    }
  sdhdr_drop(lo, hi);
}
static bool flash_blank(uint32_t a, uint32_t len) {
  for (uint32_t k = 0; k < len; k += 4) if (*(const uint32_t *)(a + k) != 0xFFFFFFFFu) return false;
  return true;
}
static brec_t sd_hdr[BREC_SD_COUNT];                 // headers of those bands, kept in KBHDR.CAL on the card
static uint8_t sd_hdr_ok[BREC_SD_COUNT];
static const properties_t *get_properties(int id) {
  if (id >= SAVEAREA_MAX + BREC_COUNT && id < SAVEAREA_MAX + BREC_TOTAL) {
    int k = id - SAVEAREA_MAX - BREC_COUNT;
    return sd_hdr_ok[k] ? (const properties_t *)&sd_hdr[k] : NULL;
  }
  if (id >= SAVEAREA_MAX && id < SAVEAREA_MAX + BREC_COUNT) return (const properties_t *)brec_find(id - SAVEAREA_MAX);   // its header only
  if (id < 0 || id >= SAVEAREA_MAX) return NULL;
  const properties_t *p = (const properties_t *)SLOT_ADDR(id);
  if (p->magic != LV_CALMAGIC || p->checksum != checksum(p, offsetof(properties_t, checksum))) return NULL;
  return p;
}
static bool caldata_verify(int id) { return get_properties(id) != NULL; }
static int caldata_save(int id) {
  if (id < 0 || id >= SAVEAREA_MAX) return -1;
  current_props.magic = LV_CALMAGIC;
  current_props.checksum = checksum(&current_props, offsetof(properties_t, checksum));
  return lv_flash_erase(SLOT_ADDR(id), 0x2000) && lv_flash_write(SLOT_ADDR(id), &current_props, sizeof current_props) ? 0 : -1;
}
static void cal_done(void);
// ---- a band's fine calibration on the card: the same readings with more points (lab: labor/kali-sd) ----
// KBnnO.CAL, KBnnS.CAL, KBnnL.CAL for band record nn: a header and the raw readings. The flash record is the
// emergency copy (every stride-th point of the same grid); the card's files only count for the pass whose tag the
// flash record holds, so files left from an older pass are never used.
#define KSD_MAGIC 0x3144534Bu                        // "KSD1"
typedef struct { uint32_t magic, tag; freq_t f0, f1; uint16_t n, part; uint32_t sum; } ksd_t;
static uint8_t cal_fallback;                         // the last band came from flash: no or wrong card files
static void ksd_name(char *nm, int rec, int part) {
  strcpy(nm, "KB00O.CAL"); nm[2] = (char)('0' + rec / 10); nm[3] = (char)('0' + rec % 10); nm[4] = "OSL"[part];
}
static uint32_t ksd_sum(const ksd_t *h, const void *data) {
  return checksum(h, offsetof(ksd_t, sum)) ^ checksum(data, (uint32_t)h->n * 8u);
}
// 0 written
static int ksd_write(int rec, int part, uint32_t tag, freq_t f0, freq_t f1, int n, const float (*data)[2]) {
  uint8_t *buf = (uint8_t *)spi_buffer_p;
  ksd_t h = {KSD_MAGIC, tag, f0, f1, (uint16_t)n, (uint16_t)part, 0};
  char nm[16];
  memcpy(buf, &h, sizeof h); memcpy(buf + sizeof h, data, (uint32_t)n * 8u);
  ((ksd_t *)buf)->sum = ksd_sum(&h, buf + sizeof h);
  ksd_name(nm, rec, part);
  return lv_sd_write(nm, buf, (uint32_t)(sizeof h + (uint32_t)n * 8u));
}
// 0 loaded into cal_data
static int ksd_load(int rec, const brec_t *r, int n) {
  uint8_t *buf = (uint8_t *)spi_buffer_p;
  char nm[16];
  for (int part = 0; part < 3; part++) {
    ksd_name(nm, rec, part);
    if (lv_sd_read(nm, buf, (uint32_t)(sizeof(ksd_t) + (uint32_t)n * 8u))) return -1;
    ksd_t h; memcpy(&h, buf, sizeof h);
    if (h.magic != KSD_MAGIC || h.tag != r->tag || h.n != n || h.part != part || h.f0 != r->_cal_frequency0 || h.f1 != r->_cal_frequency1) return -2;
    if (h.sum != ksd_sum(&h, buf + sizeof h)) return -3;
    memcpy(cal_data[part == 0 ? CAL_OPEN : part == 1 ? CAL_SHORT : CAL_LOAD], buf + sizeof h, (uint32_t)n * 8u);
  }
  return 0;
}

// Headers of the card-only bands: KBHDR.CAL, one brec_t each, an invalid one has no magic
static void sdhdr_save(void) {
  static brec_t buf[BREC_SD_COUNT];
  for (int k = 0; k < BREC_SD_COUNT; k++) { memset(&buf[k], 0, sizeof buf[k]); if (sd_hdr_ok[k]) buf[k] = sd_hdr[k]; }
  lv_sd_write("KBHDR.CAL", buf, sizeof buf);
}
static void sdhdr_load(void) {
  static brec_t buf[BREC_SD_COUNT];
  memset(sd_hdr_ok, 0, sizeof sd_hdr_ok);
  if (lv_sd_read("KBHDR.CAL", buf, sizeof buf)) return;           // no card or no file: those bands use the wide calibrations
  for (int k = 0; k < BREC_SD_COUNT; k++)
    if (buf[k].magic == BREC_MAGIC && buf[k]._cal_sweep_points >= 2 && buf[k]._cal_sweep_points <= SWEEP_POINTS_MAX) { sd_hdr[k] = buf[k]; sd_hdr_ok[k] = 1; }
}
static void sdhdr_drop(freq_t lo, freq_t hi) {     // a range calibrated by itself replaces the bands inside it
  int changed = 0;
  for (int k = 0; k < BREC_SD_COUNT; k++)
    if (sd_hdr_ok[k] && sd_hdr[k]._cal_frequency0 >= lo && sd_hdr[k]._cal_frequency1 <= hi) { sd_hdr_ok[k] = 0; changed = 1; }
  if (changed) sdhdr_save();
}
static int dt_find_cal_slot(freq_t lo, freq_t hi);

static int load_properties(int id) {
  const properties_t *p = get_properties(id);
  if (!p) return -1;
  cal_fallback = 0;
  if (id >= SAVEAREA_MAX + BREC_COUNT) {             // a band that is only on the card: no flash copy
    const brec_t *r = (const brec_t *)p;
    int k = id - SAVEAREA_MAX - BREC_COUNT, n = r->_cal_sweep_points;
    cal_fallback = 0;
    memcpy(&current_props, r, offsetof(brec_t, _reserved) + 2);
    if (ksd_load(BREC_COUNT + k, r, n)) {            // card gone or file wrong: the wide calibration that covers it, if any
      sd_hdr_ok[k] = 0;
      int sl = dt_find_cal_slot(r->_cal_frequency0, r->_cal_frequency1);
      int rv = sl >= 0 && sl != id ? load_properties(sl) : -1;
      cal_fallback = 1;                              // the wide calibration instead of the card's
      return rv;
    }
    cal_sweep_points = (uint16_t)n;
    sweep_points = cal_sweep_points;
    cal_done();
    sweep_points = SWEEP_POINTS_MAX;
    return 0;
  }
  if (id >= SAVEAREA_MAX) {                          // a band's own: work out the error terms from its readings
    const brec_t *r = (const brec_t *)p;
    memcpy(&current_props, r, offsetof(brec_t, _reserved) + 2);
    cal_fallback = 0;
    int nfine = r->_spare ? ((int)r->_cal_sweep_points - 1) * r->_spare + 1 : 0;
    if (nfine > r->_cal_sweep_points && nfine <= SWEEP_POINTS_MAX && r->tag && !ksd_load(id - SAVEAREA_MAX, r, nfine)) {
      cal_sweep_points = (uint16_t)nfine;            // the fine calibration from the card
    } else {
      if (nfine) cal_fallback = 1;                   // it should have been on the card: the emergency copy is used
      memcpy(cal_data[CAL_OPEN],  BREC_DATA(r, 0), r->_cal_sweep_points * 8u);
      memcpy(cal_data[CAL_SHORT], BREC_DATA(r, 1), r->_cal_sweep_points * 8u);
      memcpy(cal_data[CAL_LOAD],  BREC_DATA(r, 2), r->_cal_sweep_points * 8u);
    }
    sweep_points = cal_sweep_points;
    cal_done();
    sweep_points = SWEEP_POINTS_MAX;                 // measured finer than calibrated: the terms in between are interpolated
    return 0;
  }
  current_props = *p;
  return 0;
}
static int dt_import_old_cal(void) { return 0; }    // nothing from another firmware to bring in

static void dt_results_write(const void *buf) {
  if (lv_flash_erase(RESULTS_ADDR, LV_FLASH_SECTOR)) lv_flash_write(RESULTS_ADDR, buf, DT_RESULTS_SIZE);
}
#define DT_SAVED_AREA ((const dt_saved_t *)RESULTS_ADDR)
#define DT_SAVED_WRITE(buf) dt_results_write(buf)

//------------------------------------------------------------------------------
// Time
//------------------------------------------------------------------------------
static systime_t chVTGetSystemTimeX(void) { return lv_ms(); }
static void chThdSleepMilliseconds(int ms) { lv_sleep_ms((uint32_t)ms); }

//------------------------------------------------------------------------------
// Sweep and calibration
//------------------------------------------------------------------------------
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
  sweep_points = (uint16_t)n;
}
static void set_sweep_frequency(int t, freq_t f) {
  if (f < FREQUENCY_MIN) f = FREQUENCY_MIN;
  if (f > FREQUENCY_MAX) f = FREQUENCY_MAX;
  if (t == ST_CW) { frequency0 = frequency1 = f; return; }
  if (t == ST_START) { frequency0 = f; if (frequency1 < f) frequency1 = f; }
  else { frequency1 = f; if (frequency0 > f) frequency0 = f; }
}

// S11m' = S11m - Ed;  S11a = S11m' / (Er + Es S11m')
static void apply_error_term(float d[2], float c[3][2]) {
  float mr = d[0] - c[ETERM_ED][0], mi = d[1] - c[ETERM_ED][1];
  float er = c[ETERM_ER][0] + mr * c[ETERM_ES][0] - mi * c[ETERM_ES][1];
  float ei = c[ETERM_ER][1] + mr * c[ETERM_ES][1] + mi * c[ETERM_ES][0];
  float sq = er * er + ei * ei;
  if (sq <= 0) return;
  d[0] = (mr * er + mi * ei) / sq;
  d[1] = (mi * er - mr * ei) / sq;
}
// Error terms at f, from the stored calibration's own frequency grid
static void cal_interpolate(freq_t f, float c[3][2]) {
  int n = cal_sweep_points, i = 0;
  float t = 0;
  if (n < 2 || f <= cal_frequency0) i = 0;
  else if (f >= cal_frequency1) { i = n - 2; t = 1; }
  else {
    uint64_t span = cal_frequency1 - cal_frequency0;   // 64 bit: the whole range is wider than 4.29 GHz
    uint64_t pos = (uint64_t)(f - cal_frequency0) * (uint32_t)(n - 1);
    i = (int)(pos / span);
    t = (float)(pos % span) / (float)span;
    if (i > n - 2) { i = n - 2; t = 1; }
  }
  for (int k = 0; k < 3; k++)
    for (int j = 0; j < 2; j++) {
      float a = cal_data[k][i][j], b = n > 1 ? cal_data[k][i + 1][j] : a;
      c[k][j] = a + (b - a) * t;
    }
}

// The last complete sweep: points without any reading, points the hardware
// layer warned about (clipping, weak reference, lost samples) and which warnings
static uint16_t sweep_failed, sweep_doubt;
static uint8_t sweep_doubt_flags;
static bool sweep_stoppable, sweep_stopped;           // calibrating all bands: a touch or the jog ends the sweep
static uint32_t cal_pass_ms;                         // how long the last pass over all bands took

// One sweep into measured[0]. Returns false if the jog or a touch cut it short.
int dt_zl_on(void);
void dt_zl_apply(freq_t f, float d[2]);
static uint32_t sweep_ms, draw_ms;                    // how long the last sweep and the last redraw took (console: sweep)
static bool sweep(bool break_on_operation) {
  uint32_t t_start = lv_ms();
  int n = sweep_points;
  bool apply = (cal_status & CALSTAT_APPLY) != 0;
  bool same_grid = cal_frequency0 == frequency0 && cal_frequency1 == frequency1 && cal_sweep_points == n;
  float last[2] = {0, 0};                              // the last good raw reading
  bool have_last = false;
  uint16_t failed = 0, doubt = 0;
  uint8_t flags = 0;
  lv_sweep_begin();
  for (int i = 0; i < n; i++) {
    // A computer setting up the USB link must be answered within milliseconds, and a reading
    // takes longer than that: let it finish first (it gives up by itself after 1.5 s)
    for (uint32_t t0 = lv_ms(); lv_usb_busy() && lv_ms() - t0 < 3000;) {}
    freq_t f = getFrequency(i);
    float d[2];
    int ok = lv_measure_s11(f, &d[0], &d[1]);
    for (int retry = 0; ok < 0 && retry < 2; retry++) ok = lv_measure_s11(f, &d[0], &d[1]);
    bool blank = false;
    if (ok < 0) {                                      // no reading: the point before it
      failed++;
      if (have_last) { d[0] = last[0]; d[1] = last[1]; }
      else { d[0] = 1; d[1] = 0; blank = true; }       // none yet: total reflection, never a made-up match
    } else {
      last[0] = d[0]; last[1] = d[1]; have_last = true;
      if (ok > 0) { doubt++; flags |= (uint8_t)ok; }
    }
    if (apply && !blank) {
      float c[3][2];
      if (same_grid) memcpy(c, (float[3][2]){{cal_data[0][i][0], cal_data[0][i][1]}, {cal_data[1][i][0], cal_data[1][i][1]},
                                             {cal_data[2][i][0], cal_data[2][i][1]}}, sizeof c);
      else cal_interpolate(f, c);
      apply_error_term(d, c);
      if (dt_zl_on()) dt_zl_apply(f, d);            // feed line removed (only for antenna screens)
    }
    measured[0][i][0] = d[0]; measured[0][i][1] = d[1];
    lv_console_poll();                                 // a computer must not wait for the whole sweep
    if (sweep_stoppable) { input_poll(); if (operation_requested) { sweep_stopped = true; return false; } }
    if (break_on_operation && (pc_active() || pc_pending())) return false;
    if (break_on_operation) {
      input_poll();
      if (operation_requested) return false;
    }
  }
  sweep_failed = failed; sweep_doubt = doubt; sweep_doubt_flags = flags;
  sweep_ms = lv_ms() - t_start;
  return true;
}
static void dt_sweep_now(freq_t lo, freq_t hi, uint16_t points) {
  set_sweep_points(points);
  set_sweep_frequency(ST_START, lo);
  set_sweep_frequency(ST_STOP, hi);
  sweep(false);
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
  lv_set_averaging(2);                                 // two readings a point while calibrating
  sweep(false);                                        // APPLY is off: raw readings
  lv_set_averaging(0);
  memcpy(cal_data[type], measured[0], sizeof measured[0]);
}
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
  if (d < 1e-12f) d = 1e-12f;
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
static void lcd_set_flip(bool f) { (void)f; }
static void lcd_setBrightness(int b) {
#ifdef LV_FAST
  if ((config._spare & 1) && b > 25) b = 25;   // Eco caps the backlight, the stored value stays
#endif
  lv_backlight(b);
}
#define __LCD_BRIGHTNESS__
static void ui_mode_normal(void) { ui_mode = UI_NORMAL; }

//------------------------------------------------------------------------------
// Battery, screen
//------------------------------------------------------------------------------
static int adc_vbat_read(void) {
  static uint32_t next; static int mv;
  uint32_t t = lv_ms();
  if (!mv || (int32_t)(t - next) >= 0) { mv = lv_vbat_mv(); next = t + 2000; }
  return mv;
}

// DipStick asks for 3 (ports on top) or 1 (the other way up); 0 is the stock screens'
// landscape, which this port never shows (its own touch calibration is drawn upright).
static uint8_t rot_alt;
static void lcd_set_rotation(uint8_t r) {
  if (r == 0) return;
  rot_alt = r == 1;
  lv_lcd_rotation(rot_alt);
}
static void lcd_bulk(int x, int y, int w, int h) { lv_blit_swapped(x, y, w, h, spi_buffer); }

//------------------------------------------------------------------------------
// The jog. Left and right move. The push (PB12, DipStick #338) selects, and held
// for KEY_HOLD_MS it is "back". Holding right still selects and holding left still
// goes back, as in AetherVNA's own menus.
//------------------------------------------------------------------------------
#define KEY_DEBOUNCE_MS 20
#define KEY_HOLD_MS     600
static uint8_t key_wait_up;                 // a hold was acted on: nothing more until the jog is let go
static uint8_t key_hold_left;               // that hold was to the left, or a long push
static int get_buttons(void) { return 0; }  // nothing counts as "still held": a hold is the push here, not a repeat

static uint16_t btn_check(void) {
  int k = lv_keys();
  if (key_wait_up) { if (!k) key_wait_up = 0; return 0; }
  if (!k) return 0;
  lv_sleep_ms(KEY_DEBOUNCE_MS);
  k = lv_keys();
  if (!k) return 0;
  if (k & LV_KEY_PUSH) {                    // the push: short = select, long = back
    for (uint32_t t0 = lv_ms(); lv_keys() & LV_KEY_PUSH;) {
      if (lv_ms() - t0 >= KEY_HOLD_MS) { key_hold_left = 1; key_wait_up = 1; return EVT_BUTTON_SINGLE_CLICK; }
      lv_sleep_ms(5);
    }
    key_hold_left = 0;
    return EVT_BUTTON_SINGLE_CLICK;
  }
  for (uint32_t t0 = lv_ms(); lv_keys();) {
    if (lv_ms() - t0 >= KEY_HOLD_MS) {
      key_hold_left = (k & LV_KEY_LEFT) != 0;
      key_wait_up = 1;
      return EVT_BUTTON_SINGLE_CLICK;
    }
    lv_sleep_ms(5);
  }
  return (k & LV_KEY_RIGHT) ? EVT_UP : EVT_DOWN;
}
// After btn_check reported the push: was it the long one?
static uint16_t btn_wait_release(void) { return key_hold_left ? EVT_BUTTON_DOWN_LONG : EVT_BUTTON_SINGLE_CLICK; }

//------------------------------------------------------------------------------
// Touch
//------------------------------------------------------------------------------
static int touch_down, touch_lx, touch_ly;  // last position, on the layout grid on its side
#ifdef LV_ADAPT_RAM
/* LAB: `tap X Y [ms]` on the console presses the screen at X,Y (the upright screen's pixels) as if touched, to drive the
 * screens without a hand. The raw reading is worked back through the touch calibration. */
static int inj_ra, inj_rb; static uint32_t inj_until;
static int lv_touch_in(int *a, int *b) {
  if ((int32_t)(inj_until - lv_ms()) > 0) { *a = inj_ra; *b = inj_rb; return 1; }
  return lv_touch_raw(a, b);
}
#define lv_touch_raw lv_touch_in
#endif

static int touch_sample(void) {
  int ra, rb;
  if (!lv_touch_raw(&ra, &rb)) return 0;
  float a = config.touch_swap ? rb : ra, b = config.touch_swap ? ra : rb;
  touch_lx = (int)(config.touch_ax * a + config.touch_bx);
  touch_ly = (int)(config.touch_ay * b + config.touch_by);
  return 1;
}
static bool dt_console_waiting(void) { return false; }
static int touch_check(void) {
  int now = touch_sample();
  if (now && !touch_down) {                 // two readings that agree, so a glitch is not a tap
    int x = touch_lx, y = touch_ly;
    chThdSleepMilliseconds(3);
    if (!touch_sample() || abs(touch_lx - x) > 16 || abs(touch_ly - y) > 16) return EVT_TOUCH_NONE;
    touch_down = 1;
    return EVT_TOUCH_PRESSED;
  }
  if (!now && touch_down) { touch_down = 0; return EVT_TOUCH_RELEASED; }
  return now ? EVT_TOUCH_DOWN : EVT_TOUCH_NONE;
}
// DipStick wants the position on the H4's landscape grid and turns it upright itself
static void touch_position(int *x, int *y) {
  int lx = touch_lx, ly = touch_ly;
  if (lx < 0) lx = 0;
  if (lx > LCD_WIDTH - 1) lx = LCD_WIDTH - 1;
  if (ly < 0) ly = 0;
  if (ly > LCD_HEIGHT - 1) ly = LCD_HEIGHT - 1;
  *x = lx; *y = ly;
}

// Plain screens outside DipStick's own drawing: start-up faults, touch calibration, firmware update
#define C_BG     0x0000
#define C_TEXT   0xFFFF
#define C_MUTED  0xAD55
#define C_ACCENT 0xFE40
#define C_GOOD   0x2ECB
#define C_BAD    0xFA28
static void centred(int y, const char *s, uint16_t fg, int scale) {
  lv_text((LV_W - lv_text_width(s, scale)) / 2, y + LV_Y0, s, fg, C_BG, scale);
}

static void cross(int x, int y, uint16_t c) { lv_fill(x - 16, y - 1, 33, 3, c); lv_fill(x - 1, y - 16, 3, 33, c); }
// Three targets on the upright screen: top left, top right, bottom left. The jog skips.
static void ui_touch_cal_exec(void) {
  static const int16_t tx[3] = {60, 420, 60}, ty[3] = {150, 150, 650};   // real pixels of the 480 x 800 panel
  int raw[3][2];
  lv_fill(0, 0, LV_W, LV_H, C_BG);
  centred(200, TR("Touch calibration", "Touch-Kalibrierung"), C_ACCENT, 2);
  centred(236, TR("Touch the centre of each yellow cross", "Jedes gelbe Kreuz in der Mitte antippen,"), C_TEXT, 1);
  centred(252, TR("with a fingernail or a stylus.", "mit Fingernagel oder Stift."), C_TEXT, 1);
  centred(284, TR("Jog left or right: leave it as it was", "Taster links/rechts: unver\205ndert lassen"), C_MUTED, 1);
  while (lv_keys()) lv_sleep_ms(10);
  {
    // Opened by a tap on its Settings row: wait for that finger to lift, or the
    // first cross is taken from where the row was (the jog still skips)
    int ra, rb;
    while (lv_touch_raw(&ra, &rb) && !lv_keys()) lv_sleep_ms(10);
    lv_sleep_ms(150);
  }
  for (int s = 0; s < 3; s++) {
    cross(tx[s], ty[s], C_ACCENT);
    int held = 0, x = 0, y = 0;
    while (held < 8) {
      if (lv_keys()) { while (lv_keys()) lv_sleep_ms(10); config_save(); config_valid = 1; goto out; }   // skipped by hand: ask no more
      if (pc_pending()) goto out;                  // a console line: do not wait for a hand
      int ra, rb;
      if (lv_touch_raw(&ra, &rb)) {
        if (held && (abs(ra - x) > 120 || abs(rb - y) > 120)) held = 0;
        x = ra; y = rb; held++;
      } else held = 0;
      lv_sleep_ms(8);
    }
    raw[s][0] = x; raw[s][1] = y;
    cross(tx[s], ty[s], C_GOOD);
    int ra, rb;
    while (lv_touch_raw(&ra, &rb)) lv_sleep_ms(10);
    lv_sleep_ms(150);
  }
  {
    // The targets on the layout grid on its side, for the way up the screen is now
    int gx[3], gy[3];
    for (int s = 0; s < 3; s++) {
      gx[s] = (ty[s] - 1) * 2 / DT_SCALE2; gy[s] = LCD_HEIGHT - 1 - tx[s] * 2 / DT_SCALE2;   // real pixels -> layout grid
    }
    // First to second target moves along the grid's short axis, first to third along its long one:
    // the reading that changed more between the first and third is the long axis's
    int cx = abs(raw[2][1] - raw[0][1]) > abs(raw[2][0] - raw[0][0]) ? 1 : 0, cy = !cx;
    int dx = raw[2][cx] - raw[0][cx], dy = raw[1][cy] - raw[0][cy];
    if (abs(dx) > 400 && abs(dy) > 400) {
      config.touch_swap = (uint8_t)cx;
      config.touch_ax = (float)(gx[2] - gx[0]) / (float)dx; config.touch_bx = (float)gx[0] - config.touch_ax * (float)raw[0][cx];
      config.touch_ay = (float)(gy[1] - gy[0]) / (float)dy; config.touch_by = (float)gy[0] - config.touch_ay * (float)raw[0][cy];
      config_save();
    }
  }
out:
  key_wait_up = lv_keys() != 0;
  touch_down = 0;
  request_to_redraw(REDRAW_ALL);
}

// Settings > Device: a bar while the card or the flash is busy (dump, update, format)
static const char *dv_title;
static int dv_last = -1;
static void dv_progress(int pct) {
  if (pct == dv_last) return;
  if (dv_last < 0) {
    lv_fill(0, 0, LV_W, LV_H, C_BG);
    centred(170, dv_title, C_ACCENT, 2);
    centred(300, TR("Do not switch off.", "Nicht ausschalten."), C_BAD, 1);
    lv_fill(40, 220, LV_W - 80, 24, C_MUTED);
  }
  dv_last = pct;
  int w = (LV_W - 84) * (pct < 0 ? 0 : pct > 100 ? 100 : pct) / 100;
  lv_fill(42, 222, LV_W - 84, 20, C_BG);
  if (w > 0) lv_fill(42, 222, w, 20, C_GOOD);
}
static void dv_begin(const char *title) { dv_title = title; dv_last = -1; dv_progress(0); }

// Settings > Firmware update, pressed twice
static void ui_enter_dfu(void) {
  lv_fill(0, 0, LV_W, LV_H, C_BG);
  centred(200, TR("Firmware update", "Firmware-Update"), C_ACCENT, 2);
  centred(240, TR("Hold the MIDDLE key now. The unit restarts as", "Jetzt die MITTLERE Taste halten. Das Ger\205t startet als"), C_TEXT, 1);
  centred(256, TR("a USB drive: copy the file there as update.bin.", "USB-Laufwerk: dort die Datei als update.bin ablegen."), C_TEXT, 1);
  centred(288, TR("Switch off and on to cancel.", "Aus- und einschalten bricht ab."), C_MUTED, 1);
  // A restart with the jog pressed in would start the chip's own ROM loader instead (AetherVNA's NOTES.md)
  for (uint32_t t0 = lv_ms(); lv_ms() - t0 < 4000;) lv_sleep_ms(10);   // time to find the middle key
  lv_bootloader();
}

static void input_poll(void) {
  int ra, rb;
  int k = lv_keys();
  if (key_wait_up) { if (!k) key_wait_up = 0; }
  else if (k) operation_requested |= OP_LEVER;
  /* Only a NEW press or a release counts as an operation (same fix as the LiteVNA 64 build): a panel that reads
   * "touched" for good used to cut every sweep short after one point, so the display froze while the keys worked. */
  { static uint8_t was_down; int t = lv_touch_raw(&ra, &rb) ? 1 : 0;
    if (t != was_down) { was_down = (uint8_t)t; operation_requested |= OP_TOUCH; } }
}

//------------------------------------------------------------------------------
// The DipStick modules themselves
//------------------------------------------------------------------------------
bool dt_ui_active(void);
bool dt_ui_draw(uint16_t redraw);
void dt_ui_start(void);
void dt_ui_enter(void);
bool dt_p2_active(void);
void dt_p2_run(void);
#include "dt_analyzer.c"
#define DT_CHARGE_ICON
#define DT_BEEP
#define DT_CHARGE_STEP_MV 400            // the F V2 knows its charger from the USB link; the voltage step is off
#define DT_CHARGE_MS() lv_ms()
int usb_configured(void);
#define DT_CHARGE_HINT() (usb_configured())
#include "dt_ui.c"
int pc_theme(void) { return DT_THEME_IDX; }

//------------------------------------------------------------------------------
static uint8_t state;                       // 0 not started, 1 running, 2 stopped on a fault

static void stop(const char *a, const char *b) {
  lv_fill(0, 0, LV_W, LV_H, C_BG);
  centred(190, a, C_BAD, 2);
  centred(226, b, C_TEXT, 1);
  centred(270, TR("To go back to the stock firmware: switch on", "Zur\207ck zur Original-Firmware: mit gedr\207cktem"), C_MUTED, 1);
  centred(286, TR("with the jog pressed in, then send the stock", "Taster einschalten, dann die Originaldatei"), C_MUTED, 1);
  centred(302, TR("file with the usual update program.", "mit dem \207blichen Update-Programm senden."), C_MUTED, 1);
  centred(318, TR("This does not work on every unit.", "Das klappt nicht bei jedem Ger\204t."), C_BAD, 1);
  state = 2;                                // the USB console goes on working
}

/* Startbild von SimpleVNA: dasselbe Zeichen wie am PC (pc/src/simplevna/logo.py). */
#define LOGO_GREEN 0x3EF0
#define LOGO_CARD  0x1103
#define LOGO_GRID  0x2205
#define LOGO_X(v)  (LV_X0 + 80 + (int)((v) * 1.6f))    // 100 Einheiten des Zeichens sind 160 Pixel
#define LOGO_Y(v)  (LV_Y0 + 84 + (int)((v) * 1.6f))
static void disc(int cx, int cy, int r, uint16_t c) {
  for (int dy = -r; dy <= r; dy++) {
    int w = (int)sqrtf((float)(r * r - dy * dy));
    lv_fill(cx - w, cy + dy, 2 * w + 1, 1, c);
  }
}
static void boot_logo(void) {
  const int x = LOGO_X(2), y = LOGO_Y(2), s = 154, r = 35;   // abgerundete Kachel
  for (int i = 0; i < s; i++) {
    int d = i < r ? r - i : i >= s - r ? i - (s - r - 1) : 0;
    int in = r - (int)sqrtf((float)(r * r - d * d));
    lv_fill(x + in, y + i, s - 2 * in, 1, LOGO_CARD);
  }
  for (int v = 30; v <= 70; v += 20) lv_fill(LOGO_X(14), LOGO_Y(v), LOGO_X(86) - LOGO_X(14), 2, LOGO_GRID);
  // SWR-Kurve aus zwei Bezierstuecken
  static const uint8_t p[2][8] = {{16, 24, 36, 30, 40, 74, 50, 74}, {50, 74, 60, 74, 64, 30, 84, 24}};
  for (int seg = 0; seg < 2; seg++)
    for (int i = 0; i <= 60; i++) {
      float t = (float)i / 60.0f, u = 1.0f - t;
      float a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
      float px = a * p[seg][0] + b * p[seg][2] + c * p[seg][4] + d * p[seg][6];
      float py = a * p[seg][1] + b * p[seg][3] + c * p[seg][5] + d * p[seg][7];
      disc(LOGO_X(px), LOGO_Y(py), 7, LOGO_GREEN);
    }
  disc(LOGO_X(50), LOGO_Y(74), 13, 0xFFFF);
  centred(272, "SimpleVNA", LOGO_GREEN, 4);
  centred(316, "Messen und verstehen", C_TEXT, 1);
  centred(336, DT_SV_BOARD "  " DT_BUILD, C_MUTED, 1);
  centred(440, "Andreas Bodyn  DO1ANB", C_MUTED, 1);
  { static char cs[52]; if (lv_callsign(cs, sizeof cs) > 0) centred(400, cs, C_TEXT, 1); }   // callsign.txt of the USB drive, like the stock firmware
}

void dipstick_logo_trace(void) { lv_capture(2); boot_logo(); lv_capture(0); }   // console `logo`: the primitives of the start picture go to the computer

static void start(void) {
  int hw = lv_init();
  boot_stage(6);
#if defined(LV_INFO_ONLY) || defined(LV_ERASE_ONLY)
  if (hw & LV_NO_CLOCK) { stop(TR("No reference clock", "Kein Referenztakt"), TR("SimpleVNA cannot measure without it.", "SimpleVNA kann ohne ihn nicht messen.")); return; }
#endif
#ifdef LV_INFO_ONLY
  // The "info" file (sh compile.sh info): writes nothing to flash. It is linked with its stack at the
  // top of 224 KB of RAM, as the stock firmware is, so if this screen shows at all, the bootloader
  // starts such an image. It shows the option bytes (EOPB0 at 0x1FFFF810 is the RAM setting), tries
  // the RAM above 96 KB, and shows a checksum and the text found in the bootloader, 0x08000000-0x08003FFF.
  static const char hex[] = "0123456789ABCDEF";
  char line[56]; int n, y = 8;
  #define HEX8(v) for (int k = 28; k >= 0; k -= 4) line[n++] = hex[((v) >> k) & 15]
  centred(y, TR("Unit info 2 (nothing is written)", "Ger\205teinfo 2 (nichts wird geschrieben)"), C_ACCENT, 1); y += 18;
  for (int i = 0; i < 5; i++) {
    uint32_t v = *(volatile uint32_t *)(0x1FFFF800u + 4u * (uint32_t)i);
    n = 0; line[n++] = 'O'; line[n++] = 'B'; line[n++] = (char)('0' + i); line[n++] = ' '; HEX8(v); line[n] = 0;
    lv_text(8 + (i % 2) * 150, y + (i / 2) * 12, line, C_TEXT, C_BG, 1);
  }
  y += 40;
  volatile uint32_t *hi = (volatile uint32_t *)0x20030000u;      // well above 96 KB, well below the stack
  hi[0] = 0x12345678u; hi[1] = 0xA5A55A5Au;
  int ram_ok = hi[0] == 0x12345678u && hi[1] == 0xA5A55A5Au;
  uint32_t sp_now; __asm volatile ("mov %0, sp" : "=r"(sp_now));
  n = 0; line[n++] = 'S'; line[n++] = 'P'; line[n++] = ' '; HEX8(sp_now); line[n] = 0;
  lv_text(8, y, line, C_TEXT, C_BG, 1);
  lv_text(150, y, ram_ok ? TR("high RAM OK", "oberes RAM OK") : TR("high RAM BAD", "oberes RAM FEHLER"), ram_ok ? C_ACCENT : C_BAD, C_BG, 1); y += 14;
  const uint8_t *bl = (const uint8_t *)0x08000000u;
  uint32_t crc = 0xFFFFFFFFu; int used = 0;
  for (int i = 0; i < 0x4000; i++) {
    crc ^= bl[i];
    for (int k = 0; k < 8; k++) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    if (bl[i] != 0xFF) used = i + 1;
  }
  crc = ~crc;
  n = 0; line[n++] = 'C'; line[n++] = 'R'; line[n++] = 'C'; line[n++] = ' '; HEX8(crc); line[n] = 0;
  lv_text(8, y, line, C_ACCENT, C_BG, 1);
  n = 0; line[n++] = 'e'; line[n++] = 'n'; line[n++] = 'd'; line[n++] = ' '; HEX8((uint32_t)used); line[n] = 0;
  lv_text(150, y, line, C_TEXT, C_BG, 1); y += 12;
  uint32_t v0 = *(const uint32_t *)0x08000000u, v1 = *(const uint32_t *)0x08000004u;
  n = 0; line[n++] = 'v'; line[n++] = 'e'; line[n++] = 'c'; line[n++] = ' '; HEX8(v0); line[n++] = ' '; HEX8(v1); line[n] = 0;
  lv_text(8, y, line, C_TEXT, C_BG, 1); y += 16;
  for (int i = 0; i < 0x4000 && y < LV_H - 12; ) {              // text of 5 or more characters
    int len = 0;
    while (i + len < 0x4000 && bl[i + len] >= 0x20 && bl[i + len] < 0x7F) len++;
    if (len >= 5) {
      n = 0;
      for (int k = 0; k < len && n < 50; k++) line[n++] = (char)bl[i + k];
      line[n] = 0;
      lv_text(8, y, line, C_MUTED, C_BG, 1); y += 11;
    }
    i += len + 1;
  }
  #undef HEX8
  state = 2;
  return;
#endif
#ifdef LV_ERASE_ONLY
  // The "eraser" file (sh compile.sh eraser): clears the whole saved-data area, 0x08050000 to 0x0807FFFF,
  // and stops. For going back to the stock firmware, which did not start on one unit with DipStick's
  // data left there. It does the same as the console's `erase`, without needing the console.
  centred(190, TR("Erasing saved data...", "L\206sche Daten..."), C_ACCENT, 2);
  // Also reset the battery-powered domain (clock and backup registers); it survives flashing.
  *(volatile uint32_t *)0x4002101Cu |= (1u << 28) | (1u << 27);   // power control, backup registers
  *(volatile uint32_t *)0x40007000u |= 1u << 8;                   // allow writes to that domain
  *(volatile uint32_t *)0x40021020u |= 1u << 16;                  // reset it
  lv_sleep_ms(10);
  *(volatile uint32_t *)0x40021020u &= ~(1u << 16);
  int erased = lv_flash_erase(LV_FLASH_BASE, LV_FLASH_END - LV_FLASH_BASE);
  lv_fill(0, 0, LV_W, LV_H, C_BG);
  centred(190, erased ? TR("Saved data erased", "Daten gel\206scht") : TR("ERASE FAILED", "L\211SCHEN FEHLER"), erased ? C_ACCENT : C_BAD, 2);
  centred(226, erased ? TR("Now send the stock firmware file.", "Jetzt die Original-Firmware senden.") : TR("Nothing more was done.", "Nichts weiter ge\205ndert."), C_TEXT, 1);
  centred(270, TR("Switch off, then on with the jog pressed in,", "Ausschalten, mit gedr\207cktem Taster einschalten"), C_MUTED, 1);
  centred(286, TR("and send the file with lv_flash.py.", "und die Datei mit lv_flash.py senden."), C_MUTED, 1);
  state = 2;
  return;
#endif
  boot_logo();                              // bleibt stehen, bis der erste Bildschirm kommt
  int warn = 0;
  if (hw & LV_NO_CLOCK) {                   // emergency mode: menus, settings, USB and updates work, measuring does not
    centred(364, TR("Reference clock (24 MHz) did not start.", "Referenztakt (24 MHz) startet nicht."), C_BAD, 1);
    centred(380, TR("Running on the internal clock: no measuring.", "Notbetrieb mit internem Takt: keine Messung."), C_TEXT, 1);
    centred(396, TR("It is tried again every 5 s.", "Er wird alle 5 s neu versucht."), C_MUTED, 1);
    warn = 1;
  }
  if (hw & LV_NO_SYNTH) {                   // carry on: the screens can still be tried
    centred(300, TR("Signal source does not answer", "Signalquelle antwortet nicht"), C_BAD, 1);
    warn = 1;
  }
  { int total, st;                          // the last start ended in a hang: say where, for a report
    if (boot_info(&total, &st)) {
      char line[48], *q = line;
      for (const char *t = TR("Restarted after a hang (stage ", "Neustart nach H\205nger (Stufe "); *t;) *q++ = *t++;
      *q++ = (char)('0' + st % 10); *q++ = ',';
      *q++ = ' '; if (total > 9) *q++ = (char)('0' + total / 10 % 10); *q++ = (char)('0' + total % 10); *q++ = 'x'; *q++ = ')'; *q = 0;
      centred(412, line, C_BAD, 1);
      warn = 1;
    } }
  if (warn) lv_sleep_ms(4000);
  config_load();
  config2_load();
  boot_stage(7);
  if (!config_valid) config._brightness = 50;   // the stock firmware runs the backlight at half: full light costs hours of battery
  if (!config_valid) ui_touch_cal_exec();   // first start: the three crosses (a key or a console line skips)
#ifdef LV_FAST
  if (config._brightness >= 1 && config._brightness < 25) config._brightness = 25;
#endif
  if (config._brightness < 25 || config._brightness > 100) config._brightness = 100;   // never a dark screen
  lcd_setBrightness(config._brightness);
#ifdef LV_FAST
  lv_tempo(config._spare & 1);
#endif
  sdhdr_load();                             // the bands that are only on the card
  if (load_properties(0)) {                 // like NanoVNA-D: start on the first saved calibration, if there is one
    set_sweep_points(101);
    frequency0 = 13825000; frequency1 = 14525000;
  }
  if (!(hw & LV_NO_SYNTH)) lv_sleep_ms(1500);   // Startbild kurz zeigen
  lv_fill(0, 0, LV_W, LV_H, C_BG);           // the start picture goes completely before the first screen
  { static char cs[52]; extern void dt_owner_set(const char *); if (lv_callsign(cs, sizeof cs) > 0) dt_owner_set(cs); }
  dt_ui_start();
  boot_stage(8);
  redraw_request = REDRAW_ALL;
  if (dt_ui_draw(redraw_request)) redraw_request = 0;
  state = 1;
  boot_stage(9);                            // running
}

void dipstick_poll(void) {
  static uint32_t first;
  if (state == 2) return;
  if (state == 0) {
    // Plugged into a computer at power-on: let it set up the USB link first (the screen start-up
    // and a first flash write would each keep it waiting), but never for long
    uint32_t now = lv_ms();
    if (!first) first = now | 1;
    if (lv_usb_busy() && now - first < 3000) return;
    start();
    return;
  }
  if (lv_usb_busy()) return;
  static bool was_pc;
  static uint32_t vbat_at;
  if (!vbat_at || lv_ms() - vbat_at > 5000) { vbat_at = lv_ms() | 1; pc_battery(lv_vbat_mv()); dt_charge_poll(); }
  if (pc_take_shot()) dt_pc_shot();
  if (pc_active()) {                                   // a computer is measuring: DipStick waits
    if (!was_pc) { was_pc = true; pc_screen_reset(); }
    lv_console_poll();
    pc_run();
    return;
  }
  if (was_pc) {
    was_pc = false;
    p2_set_range(p2_range());                          // its points were used for the computer
    U.dirty = true; redraw_request = REDRAW_ALL;
  }
  bool completed = false;
  if (dt_p2_active()) dt_p2_run();                     // its own sweep, on its own screen
  else {
    completed = sweep(true);
  }
  input_poll();
  dt_ui_input();
  operation_requested = OP_NONE;
  if (completed) redraw_request |= REDRAW_PLOT;
  redraw_request |= REDRAW_BATTERY;
  { uint32_t t_d = lv_ms(); if (dt_ui_draw(redraw_request)) redraw_request = 0; draw_ms = lv_ms() - t_d; }
}

// The console's `capture`: draw the screen again with a copy sent over USB
#ifdef LV_ADAPT_RAM
void con_puts(const char *s); void con_udec(uint32_t v); void con_dec(int32_t v); void con_flush(void); void synth_all_off(void);
/* LABOR: wie lange dauert es, den aktuellen Bildschirm einmal ganz zu zeichnen? (console `rendertest`) */
void dipstick_lab_render(void) {
  for (int k = 0; k < 4; k++) {
    uint32_t t0 = *(volatile uint32_t *)0xE0001004u;
    U.dirty = true; dt_out = 0; dt_render();
    uint32_t c = *(volatile uint32_t *)0xE0001004u - t0;
    con_puts("Bild "); con_udec((uint32_t)k + 1); con_puts(": "); con_udec(c / 192u); con_puts(" us\r\n");
  }
}
/* LABOR: Synthesizer-Test. `mxtest VAR REPS LO HI POINTS`: jeder Durchlauf schaltet die Synthesizer erst ganz aus (wie nach dem Einschalten
 * des Hochbands), dann ein Sweep; ausgegeben werden Sweep-Zeit und die rohen Messwerte (Re, Im in Zehntausendstel). */
extern uint8_t mx_var;
void dipstick_lab_mxtest(int var, int reps, uint64_t lo, uint64_t hi, int pts) {
  mx_var = (uint8_t)var;
  set_sweep_frequency(ST_START, lo); set_sweep_frequency(ST_STOP, hi);
  sweep_points = (uint16_t)pts;
  for (int r = 0; r < reps; r++) {
    synth_all_off();
    sweep(false);
    con_puts("R "); con_udec((uint32_t)r); con_puts(" "); con_udec(sweep_ms); con_puts(" ms f ");
    con_udec((uint32_t)(frequency0 / 1000000u)); con_puts(" ");
    con_udec((uint32_t)(frequency1 / 1000000u));
    for (int i = 0; i < pts; i++) {
      con_puts(" "); con_dec((int32_t)(measured[0][i][0] * 10000.0f)); con_puts(" "); con_dec((int32_t)(measured[0][i][1] * 10000.0f));
    }
    con_puts("\r\n"); con_flush();
  }
}
#endif
void dipstick_screenshot(void) {
  if (state != 1) return;
  lv_capture(1);
  dt_render();
  lv_capture(0);
}

// The console's `sweep`
// The console's `calinfo`: which calibration the band in use runs on, and what is in it
void dipstick_calinfo(void) {
  char line[120], *p;
  int slot = dt_band >= 0 ? dt_band_cal_slot(dt_band) : -1;
  p = p2_str(line, "band "); p = dt_fmt_fixed_pt(p, (float)dt_band, 0); p = p2_str(p, " slot "); p = dt_fmt_fixed_pt(p, (float)slot, 0);
  p = p2_str(p, " sweep "); p = dt_fmt_fixed_pt(p, frequency0 / 1e6f, 3); p = p2_str(p, "-"); p = dt_fmt_fixed_pt(p, frequency1 / 1e6f, 3);
  p = p2_str(p, " pts "); p = dt_fmt_fixed_pt(p, (float)sweep_points, 0); p2_str(p, "\r\n"); lv_console(line);
  p = p2_str(line, "cal "); p = dt_fmt_fixed_pt(p, cal_frequency0 / 1e6f, 3); p = p2_str(p, "-"); p = dt_fmt_fixed_pt(p, cal_frequency1 / 1e6f, 3);
  p = p2_str(p, " pts "); p = dt_fmt_fixed_pt(p, (float)cal_sweep_points, 0); p = p2_str(p, " status "); p = dt_fmt_fixed_pt(p, (float)cal_status, 0); p2_str(p, "\r\n"); lv_console(line);
  for (int k = 0; k < 3; k++) {                        // ED, ES, ER at the first, middle and last point
    p = p2_str(line, k == 0 ? "ED" : k == 1 ? "ES" : "ER");
    for (int j = 0; j < 3; j++) {
      int i = j == 0 ? 0 : j == 1 ? cal_sweep_points / 2 : cal_sweep_points - 1;
      p = p2_str(p, "  "); p = dt_fmt_fixed_pt(p, cal_data[k][i][0], 3); p = p2_str(p, " "); p = dt_fmt_fixed_pt(p, cal_data[k][i][1], 3);
    }
    p2_str(p, "\r\n"); lv_console(line);
  }
  for (int i = 0; i < BREC_COUNT; i++) {               // every band's own record: where it lies and what range it covers
    const brec_t *r = brec_find(i);
    p = p2_str(line, "rec "); p = dt_fmt_fixed_pt(p, (float)i, 0); p = p2_str(p, " ");
    if (!r) p2_str(p, "-\r\n");
    else { p = dt_fmt_fixed_pt(p, r->_cal_frequency0 / 1e6f, 3); p = p2_str(p, "-"); p = dt_fmt_fixed_pt(p, r->_cal_frequency1 / 1e6f, 3); p = p2_str(p, " #"); p = dt_fmt_fixed_pt(p, (float)r->seq, 0); p2_str(p, "\r\n"); }
    lv_console(line);
  }
}
static char *lab_u64(char *p, uint64_t v) {
  char n[21]; int k = 0;
  do n[k++] = (char)('0' + v % 10); while (v /= 10);
  while (k) *p++ = n[--k];
  return p;
}
// LABOR: `lsweep LO HI` sweeps between two frequencies in Hz through the sweep code the screens use
// LABOR: console `brecs`: state of every band record in both banks (magic ok, points, stride, checksum ok, seq)
void dipstick_lab_brecs(void) {
  char line[100];
  for (int k = 0; k < 2; k++) for (int i = 0; i < BREC_COUNT; i++) {
    const brec_t *r = (const brec_t *)BREC_ADDR(k, i);
    char *p = line;
    *p++ = 'b'; *p++ = (char)('0' + k); *p++ = ' '; p = lab_u64(p, (uint64_t)i); *p++ = ' ';
    if (r->magic == 0xFFFFFFFFu) { *p++ = 'b'; *p++ = 'l'; *p++ = 'a'; *p++ = 'n'; *p++ = 'k'; }
    else {
      p = lab_u64(p, r->magic == BREC_MAGIC); *p++ = ' '; p = lab_u64(p, r->_cal_sweep_points); *p++ = ' '; p = lab_u64(p, r->_spare); *p++ = ' ';
      p = lab_u64(p, r->magic == BREC_MAGIC && r->_cal_sweep_points >= 2 && r->_cal_sweep_points <= BREC_POINTS && r->checksum == brec_sum(r, r + 1)); *p++ = ' ';
      p = lab_u64(p, r->seq);
    }
    *p++ = '\r'; *p++ = '\n'; *p = 0;
    lv_console(line);
  }
}
void dipstick_lab_sweep(uint64_t lo, uint64_t hi) {
  char line[140], *p = line;
  set_sweep_frequency(ST_START, lo); set_sweep_frequency(ST_STOP, hi);
  sweep_points = 21;
  sweep(false);
  *p++ = 'f'; *p++ = ' '; p = lab_u64(p, frequency0); *p++ = ' '; p = lab_u64(p, frequency1);
  *p++ = ' '; *p++ = 'm'; *p++ = ' ';
  for (int i = 0; i < 21; i += 10) {
    float re = measured[0][i][0], im = measured[0][i][1];
    p = lab_u64(p, (uint64_t)(sqrtf(re * re + im * im) * 1000.0f)); *p++ = ' ';
  }
  *p++ = '\r'; *p++ = '\n'; *p = 0;
  lv_console(line);
}

void dipstick_sweep_report(void) {
  char line[120], *p = line;
  const struct { const char *name; unsigned v; } f[] = {
    {"points ", sweep_points}, {" failed ", sweep_failed}, {" doubtful ", sweep_doubt}, {" flags ", sweep_doubt_flags}, {" calpass_s ", cal_pass_ms / 1000}, {" sweep_ms ", sweep_ms}, {" draw_ms ", draw_ms}};
  for (int i = 0; i < 7; i++) {
    for (const char *s = f[i].name; *s;) *p++ = *s++;
    char num[6]; int k = 0; unsigned v = f[i].v;
    do num[k++] = (char)('0' + v % 10); while (v /= 10);
    while (k) *p++ = num[--k];
  }
  *p++ = '\r'; *p++ = '\n'; *p = 0;
  lv_console(line);
}

// The console's `p2` / `p2info`
#ifdef LV_ADAPT_RAM
void dipstick_tap(int x, int y, int ms) {
  int lx, ly;                                       // upright pixel -> the layout grid on its side (dt_touch_to_portrait backwards)
  if (DT_CFG_FLAGS & DT_FLAG_ROT_ALT) { ly = x; lx = LCD_WIDTH - 1 - y; } else { ly = LCD_HEIGHT - 1 - x; lx = y; }
  float a = (lx - config.touch_bx) / config.touch_ax, b = (ly - config.touch_by) / config.touch_ay;
  inj_ra = (int)(config.touch_swap ? b : a); inj_rb = (int)(config.touch_swap ? a : b);
  inj_until = lv_ms() + (uint32_t)(ms > 0 ? ms : 250);
}
#endif
void dipstick_p2(int range) {
  if (state != 1) return;
  dt_p2_enter();
  if (range >= 0) p2_set_range(range);
}
void dipstick_p2_report(void) {
  char line[80], *p = line;
  p = p2_str(p, "range "); p = dt_fmt_uint(p, p2_range()); p = p2_str(p, " cal "); p = dt_fmt_uint(p, p2_cal_ok());
  p = p2_str(p, " have "); p = dt_fmt_uint(p, p2_have()); p = p2_str(p, " bad "); p = dt_fmt_uint(p, p2_bad()); p2_str(p, "\r\n");
  lv_console(line);
  if (!p2_have()) return;
  for (int i = 0; i < P2_POINTS; i += 20) {
    float v[4]; p2_get(i, v);
    p = dt_fmt_uint(line, (uint32_t)(p2_freq(i) / 1000)); p = p2_str(p, " kHz  S11 "); p = p2_num(p, p2_db(v[0], v[1]), 1);
    p = p2_str(p, "  S21 "); p = p2_num(p, p2_db(v[2], v[3]), 1); p2_str(p, " dB\r\n");
    lv_console(line);
  }
}
// The console's `s1p`, `s2p`, `shot`
void dipstick_save(int what) {
  if (state != 1) return;
  int e = what == 1 ? dt_save_s1p() : what == 2 ? dt_save_s2p() : dt_save_shot();
  char line[40], *p = p2_str(line, e ? "sd error " : "saved ");
  p = p2_str(p, dt_toast ? dt_toast : dt_file); p2_str(p, "\r\n");
  lv_console(line);
  U.dirty = true;
}
// The console's `sdsave` / `sdload`: the same as the two entries under Settings
void dipstick_sd(int restore) {
  if (state != 1) return;
  int n = restore ? dt_sd_restore(0) : dt_sd_backup();
  char line[24], *p = line;
  for (const char *s = n < 0 ? "sd error " : "sd ok "; *s;) *p++ = *s++;
  unsigned v = (unsigned)(n < 0 ? -n : n);
  if (v > 9) *p++ = (char)('0' + v / 10 % 10);
  *p++ = (char)('0' + v % 10); *p++ = '\r'; *p++ = '\n'; *p = 0;
  lv_console(line);
  request_to_redraw(REDRAW_ALL);
}

// The console's `erase`: everything DipStick keeps in flash (before going back to another firmware)
void dipstick_erase_all(void) { lv_flash_erase(LV_FLASH_BASE, LV_FLASH_END - LV_FLASH_BASE); }

// The console's `tcxo` / `vbatofs`: show, or set and keep, a correction (Settings > Device)
void dipstick_correction(int vbat, int set, int32_t v) {
  if (set) {
    if (vbat) config2.vbat_mv = (int16_t)(v > 500 ? 500 : v < -500 ? -500 : v);
    else config2.tcxo_ppb = v > 50000 ? 50000 : v < -50000 ? -50000 : v;
    config2_apply();
    config2_save();
    U.dirty = true;
  }
  char line[40], *p = line;
  int32_t x = vbat ? config2.vbat_mv : config2.tcxo_ppb;
  if (x < 0) { *p++ = '-'; x = -x; }
  p = dt_fmt_uint(p, (uint32_t)x);
  p2_str(p, vbat ? " mV\r\n" : " ppb\r\n");
  lv_console(line);
}
// The console's `get` / `set`: the same settings as the Settings screen, readable and changeable from the PC
// `get` -> one line "theme=N bright=N eco=N screen=N jog=N z0=N itu=N rl=N themes=N"; `set NAME VALUE` -> the same line again
static int set_num(const char *s, int *v) {
  int n = 0, any = 0;
  while (*s == ' ') s++;
  while (*s >= '0' && *s <= '9') { n = n * 10 + (*s++ - '0'); any = 1; }
  *v = n; return any;
}
static int set_is(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return !*a && (*b == 0 || *b == ' '); }
void dipstick_setting(char *args) {
  while (*args == ' ') args++;
  if (*args) {
    int v = 0; char *val = args;
    while (*val && *val != ' ') val++;
    int ok = set_num(val, &v);
    if (!ok) { lv_console("error: set NAME NUMBER\r\n"); return; }
    if (set_is("theme", args) && v >= 0 && v < DT_THEME_COUNT) DT_CFG_THEME = (DT_CFG_THEME & 0xF0) | v;
    else if (set_is("bright", args) && v >= 5 && v <= 100) { config._brightness = v; lcd_setBrightness(config._brightness); }
    else if (set_is("eco", args) && v <= 1) { config._spare = (config._spare & ~1) | v; lv_tempo(v); lcd_setBrightness(config._brightness); }
    else if (set_is("screen", args) && v <= 1) { DT_CFG_FLAGS = (DT_CFG_FLAGS & ~DT_FLAG_ROT_ALT) | (v ? DT_FLAG_ROT_ALT : 0); dt_apply_rotation(); }
    else if (set_is("jog", args) && v <= 1) DT_CFG_FLAGS = (DT_CFG_FLAGS & ~DT_FLAG_JOG_REV) | (v ? DT_FLAG_JOG_REV : 0);
    else if (set_is("z0", args) && (v == 50 || v == 75)) DT_CFG_FLAGS = (DT_CFG_FLAGS & ~DT_FLAG_Z75) | (v == 75 ? DT_FLAG_Z75 : 0);
    else if (set_is("rl", args) && v <= 1) config._spare = (config._spare & ~2) | (v ? 2 : 0);
    else if (set_is("itu", args) && v >= 1 && v <= 3) {
      int r = v == 1 ? DT_ITU_R1 : v == 2 ? DT_ITU_R2 : DT_ITU_R3;
      dt_itu_store(r); dt_itu_apply(r);
      if (dt_band >= 0) dt_select_band(dt_band);
    }
    else { lv_console("error: unknown or out of range\r\n"); return; }
    dt_save_config();
    U.dirty = true;
  }
  char line[96], *p = line;
  p = p2_str(p, "theme="); p = dt_fmt_uint(p, DT_THEME_IDX);
  p = p2_str(p, " bright="); p = dt_fmt_uint(p, config._brightness);
  p = p2_str(p, " eco="); p = dt_fmt_uint(p, config._spare & 1);
  p = p2_str(p, " screen="); p = dt_fmt_uint(p, (DT_CFG_FLAGS & DT_FLAG_ROT_ALT) ? 1 : 0);
  p = p2_str(p, " jog="); p = dt_fmt_uint(p, (DT_CFG_FLAGS & DT_FLAG_JOG_REV) ? 1 : 0);
  p = p2_str(p, " z0="); p = dt_fmt_uint(p, (DT_CFG_FLAGS & DT_FLAG_Z75) ? 75 : 50);
  p = p2_str(p, " itu="); p = dt_fmt_uint(p, dt_itu == DT_ITU_R1 ? 1 : dt_itu == DT_ITU_R3 ? 3 : 2);
  p = p2_str(p, " rl="); p = dt_fmt_uint(p, (config._spare >> 1) & 1);
  p = p2_str(p, " themes="); p = dt_fmt_uint(p, DT_THEME_COUNT);
  p2_str(p, "\r\n");
  lv_console(line);
}
// The console's `own`: the band list's own range (the Settings of "Own range" on the screen), set from the PC.
// `own` shows it, `own LOHZ HIHZ` sets it, `own 0` removes it. Answer: "own=LO-HI" in Hz (0-0 = none)
static char *own_u64(char *p, uint64_t v) {
  char t[24]; int n = 0;
  do { t[n++] = (char)('0' + (int)(v % 10)); v /= 10; } while (v);
  while (n) *p++ = t[--n];
  *p = 0; return p;
}
void dipstick_own(char *args) {
  uint64_t v[2] = {0, 0}; int n = 0;
  while (*args && n < 2) {
    while (*args == ' ') args++;
    if (*args < '0' || *args > '9') break;
    while (*args >= '0' && *args <= '9') { if (v[n] < 100000000000ULL) v[n] = v[n] * 10 + (uint64_t)(*args - '0'); args++; }
    n++;
  }
  if (n) {
    if (n == 1 && v[0] == 0) { config2.user_lo = 0; config2.user_hi = 0; }
    else if (n == 2 && v[0] >= 50000 && v[1] > v[0] && v[1] <= FREQUENCY_MAX) { config2.user_lo = (freq_t)v[0]; config2.user_hi = (freq_t)v[1]; }
    else { lv_console("error: own LOHZ HIHZ (50 kHz up to the unit's limit), or own 0\r\n"); return; }
    config2_save();
    U.dirty = true;
  }
  char line[48], *p = line;
  p = p2_str(p, "own="); p = own_u64(p, (uint64_t)config2.user_lo);
  p = p2_str(p, "-"); p = own_u64(p, (uint64_t)config2.user_hi);
  p2_str(p, "\r\n");
  lv_console(line);
}
// The console's `fwdump`, `sdformat yes`, `sdupdate yes`: the same as the rows under Settings > Device
void dipstick_device(int what) {
  if (state != 1) { lv_console("error: not running\r\n"); return; }
  static char name[13];
  int e;
  if (what == 0) { dv_begin(TR("Backing up firmware", "Firmware sichern")); e = lv_fw_dump(name, dv_progress); }
  else if (what == 1) { dv_begin(TR("Formatting SD card", "SD-Karte formatieren")); e = lv_sd_format(dv_progress); }
  else { dv_begin(TR("Update from SD", "Update von SD")); e = lv_fw_update(dv_progress); }
  char line[40], *p = p2_str(line, e ? "error: " : "done ");
  p = p2_str(p, e ? dv_err(e) : what == 0 ? name : ""); p2_str(p, "\r\n");
  lv_console(line);
  U.dirty = true; request_to_redraw(REDRAW_ALL);
}
