/*
 * Dude Tested full-screen interface (portrait, ports on top).
 *
 * Included at the end of ui.c so it can use the button and touch helpers.
 * Screens are drawn by dt_screens.c from a dt_model_t that this file fills
 * from the live firmware state. On the H4 this is the whole interface: the
 * NanoVNA-D Classic screens are not built (see dt_plot.c).
 *
 * GPL v3 or later, same as NanoVNA-D.
 */
#ifdef __DT_UI__
#include "dt_screens.h"

void lcd_set_rotation(uint8_t r);
void lcd_set_flip(bool flip);
#define DT_ROT_PORTRAIT      3     // MADCTL MX: ports on top (H4 turned a quarter turn clockwise)
#define DT_ROT_PORTRAIT_ALT  1     // the other portrait orientation, selectable in Settings

// Settings kept in the config's spare bytes, so the config layout does not change
#define DT_CFG_THEME     config._reserved[0]
#define DT_CFG_FLAGS     config._reserved[1]
#define DT_CFG_BAND      config._reserved[2]   // bits 0-4: last band used + 1 (0 = none). Bits 5-6: custom VF. Bit 7: ITU
#define DT_FLAG_ROT_ALT  0x01
#define DT_FLAG_JOG_REV  0x02
#define DT_FLAG_ITU0     0x04      // ITU region bit 0 (was Classic Mode; ignored legacy bit reused)
#define DT_FLAG_IMPORTED 0x08      // stock-layout calibrations already looked for
#define DT_FLAG_METRES   0x20      // Cable Check in metres (default feet)
#define DT_FLAG_VF_CUSTOM 0x40     // Cable Check uses a typed velocity factor, not a coax in the list
#define DT_FLAG_VF_B4    0x80      // custom VF hundredths, bit 4
#ifdef DT_LANG_DE   // deutsche Fassung: Vorgabe Meter, das gesetzte Bit bedeutet Fuss
#define DT_METRES        (!(DT_CFG_FLAGS & DT_FLAG_METRES))
#else
#define DT_METRES        (DT_CFG_FLAGS & DT_FLAG_METRES)
#endif
// Custom velocity factor is 0.00-0.99 (two digits). The config has no spare byte, so the
// hundredths are split across bits that the other settings do not use:
//   bits 0-3  theme high nibble (that nibble is the coax index when custom is off)
//   bit 4     DT_FLAG_VF_B4
//   bit 5     DT_CFG_BAND bit 0x20
//   bit 6     DT_CFG_BAND bit 0x40
// ITU region: FLAGS bit 0x04 + BAND bit 0x80, see dt_itu_load()
#define DT_BAND_MASK     0x1F
#define DT_BAND_VF_MASK  0x60
#define DT_BAND_ITU1     0x80
#define DT_BAND_NUM      (DT_CFG_BAND & DT_BAND_MASK)
#define DT_SET_BAND(n)   (DT_CFG_BAND = (uint8_t)((DT_CFG_BAND & ~DT_BAND_MASK) | ((n) & DT_BAND_MASK)))
#define DT_FLAG_CLASSIC  DT_FLAG_ITU0   // old name kept for the sim's legacy-flag test
// Theme byte: low nibble theme, high nibble Cable Check coax type
#define DT_THEME_IDX     ((DT_CFG_THEME & 0x0F) % DT_THEME_COUNT)
#define DT_COAX_IDX      ((DT_CFG_THEME >> 4) % DT_COAX_COUNT)

enum { V_MENU, V_CHECK, V_MULTI, V_BANDS, V_OWN, V_ASKCAL, V_CAL_SETUP, V_CAL_STEP, V_CAL_DONE, V_SETTINGS, V_ABOUT, V_SAVED, V_TUNE, V_KEYPAD, V_CHART, V_CABLE, V_HELP, V_CABLE_TBL, V_COAXT, V_ADV, V_CLOCK, V_PORT2, V_PORT2_CAL, V_DEVICE, V_PART, V_CAL_ALL, V_ZL };
#ifdef DT_LITEVNA
enum { CK_DAY, CK_MONTH, CK_YEAR, CK_HOUR, CK_MIN, CK_SAVE, CK_COUNT };
static int16_t p2_s11[P2_POINTS_MAX], p2_s21[P2_POINTS_MAX];
static dt_p2_t p2m;
static uint16_t p2_mk = 80;
static uint8_t p2_hold, p2_hold_req, p2_step_no, p2_err;  // HOLD waits for the end of the sweep
static uint8_t dt_cal_p2_on = 1;                   // the thru is measured with "All bands" (can be switched off in the list)
static uint8_t dt_cal_p2_k;                        // 1..6: which of the six through ranges is being measured now
static uint8_t dt_p2_after_all;                    // the THRU screen is the last part of "All bands"
static char dt_cal_p2_txt[28];
static int8_t ck_shown = -1;          // the minute in the status bar
static const char *dt_toast;            // shown as the title until the next input
static char dt_file[16];                // the last file written
static dt_flush_t dt_out;               // where dt_render's picture goes (0: the screen)
static int ck_t[6];              // year, month, day, hour, minute, second being edited
static uint8_t ck_edit, ck_set;  // UP/DOWN change the row; the clock has been set
#endif

// Main menu entries
// Cable Check coax types: velocity factor (typical; foam and solid versions differ)
static const struct { const char *name; float vf; } dt_coax[] = {
  {"RG-58", 0.66f}, {"RG-8X", 0.78f}, {"RG-213", 0.66f}, {"LMR-240", 0.84f},
  {"LMR-400", 0.85f}, {"RG-174", 0.66f}, {"RG-316", 0.69f}, {"RG-6", 0.85f}, {"RG-59", 0.66f},
  {"RG-142", 0.69f}, {"RG-179", 0.69f}, {"RG-402", 0.70f}, {"LMR-195", 0.80f}, {"LMR-600", 0.87f},
  {"Ecoflex 10", 0.85f}, {"Ecoflex 15", 0.86f},   // 16 at most: the saved choice is a 4-bit number
};
#define DT_COAX_COUNT ((int)(sizeof dt_coax / sizeof dt_coax[0]))
#ifdef DT_LITEVNA
// Antenna feed line: how the antenna hangs on the instrument. Asked at every start (no saved answer).
// 0 not asked yet, 1 direct, 2 feed line removed from the result, 3 feed line left in
static uint8_t zl_mode, zl_coax = 255, zl_then, zl_row_sel;
static uint16_t zl_len10 = 100;                     // tenths of a metre
static char zl_msg[96];
// typical loss, dB per 100 m at 100 MHz (data sheets differ by 10-20 %), same order as dt_coax[]
static const float dt_coax_loss100[] = {15.8f, 12.0f, 6.2f, 8.3f, 3.7f, 26.0f, 24.0f, 6.2f, 11.0f, 11.5f, 24.0f, 12.0f, 11.0f, 1.9f, 6.0f, 3.8f};
static int zl_c(void) { return zl_coax < DT_COAX_COUNT ? zl_coax : 2; }
#endif
#define DT_VF_MIN 30                 // custom velocity factor: 0.30 or more (real coax is about 0.60-0.95)
static int dt_vf_on(void) { return (DT_CFG_FLAGS & DT_FLAG_VF_CUSTOM) != 0; }
static int dt_vf_hh(void) {          // 0-99, only meaningful while dt_vf_on()
  int v = (DT_CFG_THEME >> 4) & 0x0F;
  if (DT_CFG_FLAGS & DT_FLAG_VF_B4) v |= 0x10;
  if (DT_CFG_BAND & 0x20) v |= 0x20;
  if (DT_CFG_BAND & 0x40) v |= 0x40;
  return v > 99 ? 99 : v;
}
static char *dt_cat(char *p, const char *s) { while (*s) *p++ = *s++; *p = 0; return p; }

// Cable Check loss table: one frequency per band
static const struct { const char *name; freq_t f; } dt_loss_tbl[] = {
  {"160m", 1850000}, {"80m", 3650000}, {"40m", 7150000}, {"20m", 14175000}, {"15m", 21225000},
  {"10m", 28500000}, {"6m", 50300000}, {"2m", 146000000}, {"1.25m", 223500000}, {"70cm", 440000000},
  {"LoRa 868", 868000000}, {"LoRa 915", 915000000},
};
#define DT_LOSS_TBL ((int)(sizeof dt_loss_tbl / sizeof dt_loss_tbl[0]))
#define DT_C_MPS      299792458.0f

// The main menu holds what a first-time user needs. Charts and tests that go deeper sit one
// level down, under Advanced, so new ones never crowd the first screen.
enum { M_CHECK, M_MULTI, M_SWR, M_CABLE, M_SAVED, M_CAL, M_ADV, M_SETTINGS, M_COUNT };
#ifdef DT_LITEVNA
enum { A_SMITH, A_RX, A_COAXT, A_PART, A_PORT2, A_FILTER, A_CHOKE, A_COUNT };
#else
enum { A_SMITH, A_RX, A_COAXT, A_COUNT };
#endif   // the SWR Chart is on the main menu: an SWR curve is a beginner's view too
#define DT_VERSION DT_BASE_VERSION      // shown on the About screen (H4 and V2 builds)
#define DT_FV2_VERSION "V0.17"    // the NanoVNA-F V2 port's own version (the same number is in NANOVNA_F_V2/Makefile)
#ifndef DT_SV_BOARD
#define DT_SV_BOARD "LiteVNA 64"          // the board this build is for (the NanoVNA-F V2 build names its own)
#endif
#ifdef DT_BUILD
#define DT_LITEVNA_VERSION DT_BUILD   // the LiteVNA 64 port's own version, from LITEVNA64/compile.sh
#else
#define DT_LITEVNA_VERSION "V1.0"  // the LiteVNA 64 port's own version (the same number is in LITEVNA64/compile.sh)
#endif
#if defined(DT_FV2)
#ifdef DT_FV3                     // NanoVNA-F V3: its own version number (the same number is in NANOVNA_F_V2/Makefile)
#undef DT_FV2_VERSION
#define DT_FV2_VERSION "V0.2"
#define DT_FV2_NAME "NanoVNA-F V3 port "
#elif defined(DT_FV2_REVC)
#define DT_FV2_NAME "NanoVNA-F V2 Rev.C "
#else
#define DT_FV2_NAME "NanoVNA-F V2 port "
#endif
// About line with the screen ID added, filled in by the port at start-up (dt_fv2_set_lcd). The ID
// is what tells the F V2's different LCD panels apart, so it is the first thing to ask for in a report.
static char dt_fv2_about[56];
// callsign.txt from the update drive, for the main menu: read once at start-up (NANOVNA_F_V2/callsign.c).
// Longer files are ignored, as the stock firmware does.
#define DT_OWNER_MAX 50
static char dt_owner[DT_OWNER_MAX + 1];   // "" = none
static void dt_fv2_set_lcd(const uint8_t id[3]) {
  static const char base[] = DT_FV2_VERSION " \x80 LCD ", hex[] = "0123456789ABCDEF";
  char *q = dt_fv2_about;
  for (const char *b = DT_FV2_NAME; *b;) *q++ = *b++;
  for (const char *b = base; *b;) *q++ = *b++;
  for (int k = 0; k < 3; k++) { *q++ = hex[id[k] >> 4]; *q++ = hex[id[k] & 15]; }
  *q = 0;
}
#endif
#if defined(DT_SV_FV2) && !defined(DT_FV2)
#define DT_OWNER_MAX 50
static char dt_owner[DT_OWNER_MAX + 1];
#endif
// Settings entries
#if defined(DT_FV2)
// NanoVNA-F V2: no SD card, no H4 generator chip, firmware goes in through its own
// U-disk bootloader, and the screen has one way up. Entries past S_COUNT are never
// listed (their code stays as is); they reuse S_COUNT's number on, so every index
// stays inside M.items[].
enum { S_THEME, S_JOG, S_TOUCH, S_REF, S_ITU, S_ABOUT, S_COUNT, S_BRIGHT = S_COUNT, S_SCREEN, S_GEN, S_BACKUP, S_RESTORE, S_DFU };
#elif defined(DT_SV_FV2)
// NanoVNA-F V2 with SimpleVNA: no SD card, no clock, one way up, the firmware goes in through the unit's own
// bootloader. The rows past S_COUNT are never listed (their code stays as is).
enum { S_THEME, S_BRIGHT, S_SOUND, S_JOG, S_TOUCH, S_REF, S_ITU, S_UNIT, S_ZL, S_RL, S_DFU, S_ABOUT, S_COUNT, S_SCREEN = S_COUNT, S_CLOCK, S_DEVICE, S_GEN, S_BACKUP, S_RESTORE };
enum { D_BACKUP, D_RESTORE, D_UPDATE, D_CLEAN, D_START, D_EXPERT, D_DUMP, D_FORMAT, D_TCXO, D_VBAT, D_COUNT, D_BOOT = D_COUNT };
#define D_X (D_EXPERT + 1)
#elif defined(DT_LITEVNA)
// LiteVNA 64: like the V2_2, but its backlight can be dimmed
#ifdef LV_FAST
void lv_tempo(int eco);
enum { S_THEME, S_BRIGHT, S_TEMPO, S_SCREEN, S_JOG, S_TOUCH, S_REF, S_ITU, S_UNIT, S_ZL, S_RL, S_CLOCK, S_DEVICE, S_DFU, S_ABOUT, S_COUNT, S_GEN = S_COUNT, S_BACKUP, S_RESTORE };
#else
enum { S_THEME, S_BRIGHT, S_SCREEN, S_JOG, S_TOUCH, S_REF, S_ITU, S_UNIT, S_ZL, S_RL, S_CLOCK, S_DEVICE, S_DFU, S_ABOUT, S_COUNT, S_GEN = S_COUNT, S_BACKUP, S_RESTORE };
#endif
// Settings > Device & SD card (SimpleVNA): card, firmware and correction tools
// Gerät & SD-Karte shows the first rows (up to D_EXPERT); the "Experten" row opens the rest (D_DUMP on) as a page of its own
enum { D_BACKUP, D_RESTORE, D_UPDATE, D_CLEAN, D_START, D_EXPERT, D_DUMP, D_FORMAT, D_TCXO, D_VBAT, D_COUNT, D_BOOT = D_COUNT };   // D_BOOT (restart counter) is no longer listed
#define D_X (D_EXPERT + 1)
#elif defined(DT_V2)
// V2_2: no dimmable backlight, no SD card, no H4 generator chip: those entries
// sit past S_COUNT, so they are never listed (their code stays as is). They
// start at S_COUNT's own number so the last one stays inside M.items[].
enum { S_THEME, S_SCREEN, S_JOG, S_TOUCH, S_REF, S_ITU, S_DFU, S_ABOUT, S_COUNT, S_BRIGHT = S_COUNT, S_GEN, S_BACKUP, S_RESTORE };
#else
enum { S_THEME, S_BRIGHT, S_SCREEN, S_JOG, S_TOUCH, S_REF, S_ITU, S_GEN, S_BACKUP, S_RESTORE, S_DFU, S_ABOUT, S_COUNT };
#endif

// ITU region code: FLAGS 0x04 = bit 0, BAND 0x80 = bit 1.
//   0 = Region 2 (virgin), 1 = Region 2 (0x04 alone is the old Classic Mode flag,
//   so units upgraded from DT-0.4/0.5 stay on Region 2), 2 = Region 1, 3 = Region 3
static int dt_itu_load(void) {
  int c = ((DT_CFG_FLAGS & DT_FLAG_ITU0) ? 1 : 0) | ((DT_CFG_BAND & DT_BAND_ITU1) ? 2 : 0);
#ifdef DT_LANG_DE
  return c == 1 ? DT_ITU_R2 : c == 3 ? DT_ITU_R3 : DT_ITU_R1;
#else
  return c == 2 ? DT_ITU_R1 : c == 3 ? DT_ITU_R3 : DT_ITU_R2;
#endif
}
static void dt_itu_store(int r) {
  DT_CFG_FLAGS &= (uint8_t)~DT_FLAG_ITU0;
  DT_CFG_BAND &= (uint8_t)~DT_BAND_ITU1;
  if (r == DT_ITU_R1) DT_CFG_BAND |= DT_BAND_ITU1;
  else if (r == DT_ITU_R3) { DT_CFG_BAND |= DT_BAND_ITU1; DT_CFG_FLAGS |= DT_FLAG_ITU0; }
#ifdef DT_LANG_DE
  else DT_CFG_FLAGS |= DT_FLAG_ITU0;
#endif
}

typedef struct { const char *name, *span; freq_t lo, hi; uint8_t slot; } dt_calrange_t;
static const dt_calrange_t dt_cal_ranges[] = {
  {TR("HF ALL", "HF GESAMT"),    "1.5\x83" "31 MHz",    1500000,   31000000, 0},
  {"VHF/UHF",   "45\x83" "475 MHz",   45000000,  475000000, 1},
  {"LoRa/33cm", "800\x83" "1000 MHz", 800000000, 1000000000, 2},
#ifdef DT_V2
#ifdef DT_SV_FV2
  {"1-3 GHz", "1\x83" "3 GHz",         1000000000U, 3000000000ULL, 3},   // 23cm, ADS-B, 2.4 GHz
#else
  {"1-6.3 GHz", "1\x83" "6.3 GHz",     1000000000U, 6300000000ULL, 3},   // 23cm, ADS-B, 2.4 GHz, WLAN 5 GHz
#endif
};
#define DT_CAL_PRESETS 4
#define DT_CAL_BAND_SLOT (SAVEAREA_MAX - 1)   // "This band only" (5 slots on the SAA-2N)
#else
};
#define DT_CAL_PRESETS 3
#endif


// The band list: every band by frequency, then the user's own range. LoRa 433 is not listed: it is inside 70cm
#define DT_BAND_LISTED (DT_BAND_COUNT - 1)
#define DT_BAND_LORA433 DT_BAND_LORA_FIRST
static int dt_band_pos(int b) {                    // place of band b in the list
  if (b == DT_BAND_USER) return DT_BAND_LISTED - 1;
  if (b == DT_BAND_LORA433) b = 13;                // 70cm
  int n = 0;
  for (int i = 0; i < DT_BAND_COUNT; i++)
    if (i != DT_BAND_LORA433 && i != DT_BAND_USER && (dt_bands[i].lo < dt_bands[b].lo || (dt_bands[i].lo == dt_bands[b].lo && i < b))) n++;
  return n;
}
static int dt_band_at(int pos) {                   // band at that place
  for (int b = 0; b < DT_BAND_COUNT; b++) if (b != DT_BAND_LORA433 && dt_band_pos(b) == pos) return b;
  return 0;
}
static const char *dt_multi_tile(int pos, int *cal) { *cal = -1; return dt_bands[dt_band_at(pos)].name; }
static const char *dt_multi_val(int pos, int *level);
static const char *dt_band_tile(int pos, int *cal) {
  int b = dt_band_at(pos);
  *cal = (b == DT_BAND_USER && !config2.user_hi) || (b != DT_BAND_USER && dt_bands[b].lo > FREQUENCY_MAX) ? -1 : dt_band_cal_slot(b) >= 0;
  return dt_bands[b].name;
}

#define DT_MULTI_MAX 10                           // the Saved list's texts
#define DT_MULTI_N   (DT_BAND_LISTED - 1)        // Multi-band Scan: every listed band except the user's own range
static struct {
  bool active, dirty, have;
  uint8_t view, sel;
  uint8_t band_menu;               // the band list was opened from the main menu: back returns there
  freq_t own_lo;                   // own range being typed: its lower end
  uint8_t cal_range;               // 0..2 presets, 3 = this band only
  uint8_t cal_step, cal_done, cal_warn, cal_busy, cal_save_bad;
  uint8_t cal_seg, cal_bank, cal_ignore;   // all bands: where the pass is, bank written, a wrong part was waved through
  dt_result_t res;
  // multi-band scan
  uint8_t multi_group, multi_busy, multi_n;
  uint8_t multi_state[DT_MULTI_N];   // 0 not scanned, 1 measured, 2 no calibration, 3 scanning
  float   multi_swr[DT_MULTI_N];
  // saved results
  uint16_t cmp_seq;                    // saved result drawn in Antenna Check, 0 = none
  uint8_t del_armed;                   // DELETE pressed once, press again to delete
  uint8_t sd_armed;                    // Restore pressed once, press again to restore
  const char *sd_msg;                  // result of the last SD backup / restore
  uint8_t band_save;                   // band changed with the arrows, not saved yet
  uint8_t chart, mk, mk_set;           // chart type, marker sample, marker placed by the user
  uint8_t chart_adv;                   // the chart was opened from Advanced: back returns there, not to the main menu
  uint8_t help_from, help_sel;         // the screen a help page was opened from
  uint8_t dfu_armed;
  uint8_t about_taps, about_scroll;                  // taps on the About screen (easter egg at 5)                   // Settings > Firmware update pressed once
  // cable check
  uint8_t cab_busy, cab_nocal, cab_pick, cab_pick_sel;   // cab_pick: coax selector box is up
  // coax test: step 0 length, 1 open, 2 short, 3 results
  uint8_t cx_step, cx_lstep, cx_err, cx_busy;
  int16_t cx_len10;                    // real length in tenths of a foot or metre, 0 = not given
  float cx_z0;
  dt_cable_t cx;
  uint8_t vf_edit, vf_n, vf_d0, vf_d1, vf_key, vf_err;  // custom velocity factor: 0.XX
  dt_cable_t cab;
  float cab_loss_hf, cab_loss_vhf, cab_loss_band;
  float cab_tbl[DT_LOSS_TBL];          // loss per dt_loss_tbl entry, < 0 = not measured
  int8_t cab_band;                     // band whose loss is in cab_loss_band, -1 none
  systime_t band_time;                 // when it changed
  // tune mode
  freq_t tune_f;
  uint8_t tune_step, tune_have;
  int8_t tune_cal;                     // calibration slot covering tune_f, -1 none
  float tune_swr, tune_r, tune_x, tune_best;
  // frequency keypad (Tune Mode, and Antenna Check's TARGET)
  char kp[DT_KP_LEN + 1];
  uint8_t kp_target;                   // the keypad was opened from Antenna Check, to type the TARGET (issue #68)
  const char *kp_err;
} U;
#if defined(DT_SV_FV2) && !defined(DT_FV2)
// the owner's text (call sign): the host passes the stored text at start-up and whenever the owner changes it
void dt_owner_set(const char *s) {
  int n = 0;
  for (; s && s[n] && n < DT_OWNER_MAX; n++) dt_owner[n] = s[n];
  dt_owner[n] = 0;
  U.dirty = true;
}
#endif

static const freq_t dt_tune_steps[] = {100, 1000, 10000, 100000, 1000000};
#define DT_TUNE_STEPS (int)(sizeof dt_tune_steps / sizeof dt_tune_steps[0])

static dt_model_t M;
static char dt_cal_name[12];
static char dt_multi_txt[DT_MULTI_MAX][20];

bool dt_ui_active(void) { return U.active; }

//------------------------------------------------------------------------------
// Helpers
//------------------------------------------------------------------------------
static int8_t dt_battery_pct(void) {
  int v = adc_vbat_read();
  if (v <= 0) return -1;
  int p = (v - 3200) * 100 / (4100 - 3200);
  return p < 0 ? 0 : p > 100 ? 100 : p;
}

#ifdef DT_CHARGE_ICON                      // the host defines it, with DT_CHARGE_MS() and DT_CHARGE_HINT(): see dt_charge.h
#include "dt_charge.h"
static int dt_charge_now(void) { return dt_charge_update(adc_vbat_read(), DT_CHARGE_MS(), DT_CHARGE_HINT()); }
void dt_charge_poll(void) { static int last = -1; int c = dt_charge_now(); if (c != last) { last = c; U.dirty = true; } }
#endif
static bool dt_cal_ok(void) { return (cal_status & CALSTAT_APPLY) != 0; }
// For the status bar: 1 calibrated, 2 a built-in starter (approximate), 0 none
static int dt_cal_state(void) { return !dt_cal_ok() ? 0 : current_props._reserved == DT_CAL_STARTER ? 2 : cal_fallback ? 3 : 1; }   // 3: the card's fine calibration was not available
// Any calibration made on this unit (not a built-in starter)?
static bool dt_own_cal(void) {
  for (int id = 0; id < SAVEAREA_MAX; id++) {
    const properties_t *p = get_properties(id);
    if (p && (p->_cal_status & CALSTAT_APPLY) && p->_reserved != DT_CAL_STARTER) return true;
  }
  return false;
}

// Name for a saved slot: preset name if it is one of ours, else "SLOT n"
static const char *dt_slot_name(int slot) {
  static char buf[12];
  if (slot < 0) return NULL;
  { const properties_t *p = get_properties(slot);
    if (p && p->_reserved == DT_CAL_STARTER) return "STARTER"; }
  for (int i = 0; i < DT_CAL_PRESETS; i++)
    if (dt_cal_ranges[i].slot == slot) {
      const properties_t *p = get_properties(slot);
      if (p && p->_cal_frequency0 == dt_cal_ranges[i].lo && p->_cal_frequency1 == dt_cal_ranges[i].hi)
        return dt_cal_ranges[i].name;
    }
  const properties_t *p = get_properties(slot);
  if (p && p->_reserved == DT_CAL_IMPORTED) return TR("IMPORTED", "IMPORT");
  if (p && p->_reserved == DT_CAL_FROM_SD) return TR("FROM SD", "VON SD");
  memcpy(buf, TR("SLOT ", "PLATZ "), sizeof TR("SLOT ", "PLATZ ") - 1);
  dt_fmt_uint(buf + sizeof TR("SLOT ", "PLATZ ") - 1, slot);
  return buf;
}

static void dt_view_range(int b, freq_t *lo, freq_t *hi) {
  freq_t m = (dt_band_hi(b) - dt_band_lo(b)) / 2;
  if (b == DT_BAND_USER) m = 0;
  *lo = dt_band_lo(b) - m;
  *hi = dt_band_hi(b) + m;
}

//------------------------------------------------------------------------------
// Calibrating all bands in one pass: with each part the device goes through the wide ranges and
// then every band by itself. The first one (VHF/UHF) also tells whether the right part is on.
//------------------------------------------------------------------------------
#define DT_CAL_ALL 0xFF                            // U.cal_range
static uint16_t cal_warn_n;                       // points behind the warning
// LoRa 433 is measured as part of 70cm and LoRa 915 as part of 33cm (the same range): neither has a record of its own
#define DT_BAND_LORA915 18
static int dt_brec_of(int b) {
  if (b == DT_BAND_USER) return BREC_COUNT - 1;
  if (b > DT_BAND_USER) return BREC_COUNT + (b - DT_BAND_USER - 1);   // the card-only bands
  if (b == DT_BAND_LORA433) b = 13;
  if (b == DT_BAND_LORA915) b = 14;
  int n = 0;
  for (int i = 0; i < b; i++) if (i != DT_BAND_LORA433 && i != DT_BAND_LORA915) n++;
  return n;
}
// A band wider than 5 MHz gets its readings on the card with a point every 100 kHz or finer (51, 101 or 201 points),
// the flash copy keeps every second or fourth point of the same grid. 0 = no card files for this band
static uint32_t dt_cal_tag;
static uint8_t dt_cal_sd_on;                         // this pass has a card
static uint8_t dt_cal_sd_mask[BREC_TOTAL];           // which of the three parts of each band are on the card
static int dt_cal_sd_n(freq_t lo, freq_t hi, int flash_n) {
  if (!dt_cal_sd_on || flash_n != 51) return flash_n;
  uint64_t n = (hi - lo) / 100000u + 1;
  return n > 101 ? 201 : n > 51 ? 101 : 51;
}
static int dt_cal_segs(void) { return STAGE_WIDE + (BREC_COUNT - 1) + (dt_cal_sd_on ? BREC_SD_COUNT : 0) + (config2.user_hi ? 1 : 0); }
// The j-th band of the list that is measured by itself
static int dt_cal_band(int j) {
  for (int pos = 0; pos < DT_BAND_LISTED; pos++) {
    int b = dt_band_at(pos);
    if (b == DT_BAND_LORA915 || (b > DT_BAND_USER && !dt_cal_sd_on)) continue;   // the card-only bands need the card
    if (j-- == 0) return b;
  }
  return 0;
}
// Segment s: its limits and points. Returns the band, or -1 - r for wide range r
static int dt_cal_seg(int s, freq_t *lo, freq_t *hi, int *points) {
  static const uint8_t order[STAGE_WIDE] = {1, 0, 2, 3, 4};
  *points = SWEEP_POINTS_MAX;
  if (s < STAGE_WIDE) {
    int r = order[s];
    if (r < DT_CAL_PRESETS) { *lo = dt_cal_ranges[r].lo; *hi = dt_cal_ranges[r].hi; }
    else { *lo = FREQUENCY_MIN; *hi = FREQUENCY_MAX; }
    return -1 - r;
  }
  int b = dt_cal_band(s - STAGE_WIDE);
  dt_view_range(b, lo, hi);
  *points = b == DT_BAND_USER ? BREC_POINTS : b > DT_BAND_USER ? dt_cal_sd_n(*lo, *hi, 51) : 51;
  return b;
}
static const char *dt_cal_seg_name(int s) {
  freq_t lo, hi; int n, b = dt_cal_seg(s, &lo, &hi, &n);
  return b >= 0 ? dt_bands[b].name : -1 - b < DT_CAL_PRESETS ? dt_cal_ranges[-1 - b].name : TR("Whole range", "Gesamtbereich");
}

static void dt_tune_leave(void);
#ifdef DT_LITEVNA
static void dv_remember(uint8_t view);
static void dv_back(void);
static void dv_restore_start(void);
#endif
static uint8_t tune_mega;            // Antenna Check / Tune Mode as a full-screen readout
static int dt_sd_restore(uint8_t mark);
static float dt_cx_len_m(void);
static bool dt_cx_vf_ok(void);
#ifdef DT_LITEVNA
// The correction is on only while an antenna measurement is on screen (never for cable check or calibration)
int dt_zl_on(void) {
  return zl_mode == 2 && (U.view == V_CHECK || U.view == V_CHART || U.view == V_MULTI || U.view == V_TUNE || U.view == V_BANDS);
}
// Remove the feed line from one reflection reading: loss (both ways) and the phase it turns
void dt_zl_apply(freq_t f, float d[2]) {
  float len = zl_len10 * 0.1f;
  float a_db = dt_coax_loss100[zl_c()] * (len / 100.0f) * sqrtf((float)f / 1e8f);
  float gain = expf(a_db * 0.2302585f);
  double ph = 4.0 * 3.14159265358979 * (double)f * (double)len / (299792458.0 * (double)dt_coax[zl_c()].vf);
  ph -= 6.28318530717959 * (double)(long)(ph / 6.28318530717959);
  float c = (float)cos(ph), sn = (float)sin(ph);
  float re = (d[0] * c - d[1] * sn) * gain, im = (d[0] * sn + d[1] * c) * gain;
  float m = sqrtf(re * re + im * im);
  if (m > 0.99f) { re *= 0.99f / m; im *= 0.99f / m; }
  d[0] = re; d[1] = im;
}
static void dt_go(uint8_t view, uint8_t sel);
static bool dt_zl_gate(uint8_t m) {                  // true: the question comes first
  if (zl_mode) return false;
  zl_then = m; zl_msg[0] = 0;
  if (zl_coax == 255) zl_coax = (uint8_t)DT_COAX_IDX;
  dt_go(V_ZL, 0);
  return true;
}
#else
#define dt_zl_gate(m) false
#endif
static void dt_go(uint8_t view, uint8_t sel) {
  tune_mega = 0;                                   // a new screen never starts in the giant readout
  if (view != U.view) DT_LOG("view %d -> %d", U.view, view);
#ifdef DT_LITEVNA
  if ((U.view == V_TUNE || U.view == V_PART) && view != V_TUNE && view != V_PART && view != V_KEYPAD && view != V_HELP) dt_tune_leave();
#else
  if (U.view == V_TUNE && view != V_TUNE && view != V_KEYPAD && view != V_HELP) dt_tune_leave();   // keypad and help stay in Tune Mode
#endif
  U.cab_pick = 0;
  U.vf_edit = 0;
  U.about_taps = 0;
  U.about_scroll = 0;
  U.view = view;
  U.sel = sel;
  U.dirty = true;
#ifdef DT_LITEVNA
  dv_remember(view);
#endif
}

static void dt_save_config(void) { config_save(); }

static void dt_set_keys(const char *a, const char *b, const char *c, const char *d) {
  M.keys[0] = a; M.keys[1] = b; M.keys[2] = c; M.keys[3] = d; M.keys[4] = NULL;
}

static void dt_apply_rotation(void) {
  lcd_set_rotation((DT_CFG_FLAGS & DT_FLAG_ROT_ALT) ? DT_ROT_PORTRAIT_ALT : DT_ROT_PORTRAIT);
}

static void dt_restore_landscape(void) {
#ifdef __FLIP_DISPLAY__
  lcd_set_flip(VNA_MODE(VNA_MODE_FLIP_DISPLAY));
#else
  lcd_set_rotation(0);
#endif
}

// ui.c turns the screen with these around the stock screens laid out for
// landscape (touch calibration, touch test, firmware update), so the USB
// commands get the same result as the Settings row. Not for the classic screens.
void dt_ui_landscape(bool on) {
  if (!U.active) return;
  if (on) { dt_restore_landscape(); return; }
  dt_apply_rotation();
  U.dirty = true;
}
// The message box is drawn over the portrait screen: redraw it afterwards
void dt_ui_redraw(void) { U.dirty = true; }

//------------------------------------------------------------------------------
// Saved results: up to DT_SAVED_MAX records in one flash page, oldest first.
// Read straight from flash (no RAM copy); every change rewrites the page,
// built in spi_buffer, which is free outside of drawing.
//------------------------------------------------------------------------------
#define DT_SAVED_MAX   10
#define DT_SAVED_MAGIC 0xD75Au
typedef struct {
  uint16_t magic, seq;
  uint8_t band, curve_n;
  uint16_t swr100;
  uint32_t f_dip, f0, f1;               // the low 32 bits: records made by the 32-bit firmware stay valid
  uint16_t curve[DT_CURVE_MAX];         // SWR x100, 65535 = off scale
  uint16_t check;
  uint16_t top;                         // bit 0, 1, 2: bit 32 of f_dip, f0, f1 (above 4.29 GHz); older records have 0
} dt_saved_t;
#define DT_SV_F(r, fld, bit) ((freq_t)(r)->fld | (freq_t)(((r)->top >> (bit)) & 1u) << 32)

#ifndef DT_SAVED_AREA                   // the PC simulator brings its own
#define DT_SAVED_AREA     ((const dt_saved_t *)DT_RESULTS_ADDR)
#define DT_SAVED_WRITE(buf) flash_program_half_word_buffer((uint16_t *)DT_RESULTS_ADDR, (uint16_t *)(buf), DT_RESULTS_SIZE)
#endif

_Static_assert(DT_SAVED_MAX * sizeof(dt_saved_t) <= DT_RESULTS_SIZE, "saved results must fit one page");
_Static_assert(DT_RESULTS_SIZE <= (2u * SPI_BUFFER_SIZE), "spi_buffer holds the page image");

static uint16_t dt_saved_sum(const dt_saved_t *r) {
  const uint16_t *w = (const uint16_t *)r;
  uint16_t sum = 0x5AD7;
  for (unsigned i = 0; i < offsetof(dt_saved_t, check) / 2; i++) sum = (uint16_t)(sum * 31 + w[i]);
  return sum;
}

static bool dt_saved_ok(const dt_saved_t *r) {
  return r->magic == DT_SAVED_MAGIC && r->check == dt_saved_sum(r) && r->band < DT_BAND_COUNT &&
         r->curve_n <= DT_CURVE_MAX;
}

// Records are kept packed from the start of the page
static int dt_saved_count(void) {
  int n = 0;
  while (n < DT_SAVED_MAX && dt_saved_ok(&DT_SAVED_AREA[n])) n++;
  return n;
}

static const dt_saved_t *dt_saved_find(uint16_t seq) {
  int n = dt_saved_count();
  for (int i = 0; i < n; i++) if (DT_SAVED_AREA[i].seq == seq) return &DT_SAVED_AREA[i];
  return NULL;
}

// Build the page image in spi_buffer from the old records except `skip`
// (-1 none). Returns the number copied; the next record slot is free.
static int dt_saved_image(int skip) {
  dt_saved_t *img = (dt_saved_t *)spi_buffer;
  memset(img, 0xFF, DT_RESULTS_SIZE);
  int n = dt_saved_count(), k = 0;
  for (int i = 0; i < n; i++) if (i != skip) img[k++] = DT_SAVED_AREA[i];
  return k;
}

static void dt_saved_delete(int i) {
  dt_saved_image(i);
  DT_SAVED_WRITE(spi_buffer);
}

// Save the current Antenna Check result; returns its list position or -1
static int dt_saved_add(void) {
#ifdef DT_LITEVNA
  if (sweep_failed) return -1;                     // the status bar says why
#endif
  if (!U.have || !(U.res.flags & DTM_VALID) || (U.res.flags & DTM_OPEN) || dt_band < 0) return -1;
  int n = dt_saved_count();
  uint16_t seq = 0;
  for (int i = 0; i < n; i++) if (DT_SAVED_AREA[i].seq > seq) seq = DT_SAVED_AREA[i].seq;
  int k = dt_saved_image(n >= DT_SAVED_MAX ? 0 : -1);   // full: the oldest goes
  dt_saved_t *r = (dt_saved_t *)spi_buffer + k;          // built in place, no RAM copy
  memset(r, 0, sizeof *r);
  r->magic = DT_SAVED_MAGIC; r->seq = (uint16_t)(seq + 1) ? (uint16_t)(seq + 1) : 1;   // 0 means none
  r->band = dt_band; r->f_dip = (uint32_t)U.res.f_dip; r->f0 = (uint32_t)frequency0; r->f1 = (uint32_t)frequency1;
  r->top = (uint16_t)((U.res.f_dip >> 32 & 1u) | (frequency0 >> 32 & 1u) << 1 | (frequency1 >> 32 & 1u) << 2);
  r->swr100 = U.res.swr < 600.0f ? (uint16_t)(U.res.swr * 100.0f + 0.5f) : 65535;
  int pts = sweep_points < DT_CURVE_MAX ? sweep_points : DT_CURVE_MAX;
  for (int i = 0; i < pts; i++) {
    float v = dt_swr_point(i * (sweep_points - 1) / (pts - 1));
    r->curve[i] = v < 600.0f ? (uint16_t)(v * 100.0f + 0.5f) : 65535;
  }
  r->curve_n = pts;
  r->check = dt_saved_sum(r);
  DT_SAVED_WRITE(spi_buffer);
  return k;
}

// "1.20 · 14.050" for a record (MHz, like the multi-band scan)
static void dt_saved_text(char *t, const dt_saved_t *r) {
  if (r->swr100 >= 999) { strcpy(t, TR("HIGH", "HOCH")); return; }
  char *p = dt_fmt_fixed(t, r->swr100 / 100.0f, 2);
  *p++ = ' '; *p++ = '\x80'; *p++ = ' ';
  freq_t fd = DT_SV_F(r, f_dip, 0);
  dt_fmt_fixed(p, fd / 1e6f, fd >= 100000000 ? 2 : 3);
}

//------------------------------------------------------------------------------
// Model building
//------------------------------------------------------------------------------
static const char *const dt_menu_notes[] = {
  TR("Big SWR at your target, best SWR, 2:1 width and a trim hint for the chosen band.", "SWR am Ziel, bestes SWR, 2:1-Breite und Trimmhinweis f\207r das gew\205hlte Band."),
  TR("Best SWR in every band of a group, one sweep each. Good for multiband antennas.", "Bestes SWR jedes Bandes einer Gruppe. Gut f\207r Mehrbandantennen."),
  TR("SWR across the band with a marker. Jog moves it, tap the chart to jump.", "SWR \207ber das Band mit Marker. Taster verschiebt ihn, Antippen springt."),
  TR("Length, loss and open or shorted far end of a coax run. Leave the far end open.", "L\205nge, D\205mpfung und offenes oder kurzes Ende eines Koaxkabels. Fernes Ende offen lassen."),
  TR("Results you saved in Antenna Check. Lay one over a live sweep to see what changed.", "Gespeicherte Messungen der Antennenpr\207fung. \212ber eine Live-Messung legen und vergleichen."),
  TR("Step-by-step open, short and load calibration on PORT 1.", "Schritt f\207r Schritt: OFFEN, KURZSCHLUSS und DUMMYLOAD an PORT 1."),
  TR("The Smith and R + jX charts and Coax Test, for when you want more than SWR.", "Smith, R + jX und Koax-Test, wenn SWR allein nicht reicht."),
#ifdef DT_LITEVNA
  TR("Theme, brightness, screen orientation, jog direction and touch calibration.", "Farben, Helligkeit, Anzeigerichtung, Tasterrichtung, Touch-Kalibrierung."),
#else
  TR("Theme, brightness, screen orientation, jog direction, touch calibration and SD backup.", "Farben, Anzeigerichtung, Tasterrichtung und Touch-Kalibrierung."),
#endif
};
_Static_assert(sizeof dt_menu_notes / sizeof dt_menu_notes[0] == M_COUNT, "one note per main menu entry");
static const char *const dt_adv_notes[] = {
  TR("Impedance on the Smith chart, with the 2:1 circle and a marker.", "Impedanz im Smith-Diagramm, mit 2:1-Kreis und Marker."),
  TR("Resistance and reactance across the band, with a marker.", "Wirk- und Blindwiderstand \207ber das Band, mit Marker."),
  TR("A cable's impedance (Z0) from open and shorted readings, and its VF if you know the length.", "Impedanz Z0 eines Kabels aus Leerlauf und Kurzschluss, mit L\205nge auch der VF."),
#ifdef DT_LITEVNA
  TR("One frequency, live: the part's value (L or C), its Q, and two L-networks that match it to 50 ohm.", "Eine Frequenz live: Wert des Bauteils (L oder C), G\207te Q und zwei Anpassglieder auf 50 Ohm."),
  #ifdef DT_SV_FV2
  TR("Both ports: S11 and S21 from 50 kHz to 3 GHz, for filters, cables and attenuators.", "Beide Anschl\207sse: S11 und S21 von 50 kHz bis 3 GHz, f\207r Filter, Kabel und D\205mpfungsglieder."),
#else
  TR("Both ports: S11 and S21 from 50 kHz to 6.3 GHz, for filters, cables and attenuators.", "Beide Anschl\207sse: S11 und S21 von 50 kHz bis 6,3 GHz, f\207r Filter, Kabel und D\205mpfungsglieder."),
#endif
  TR("Filter: where it passes, how little it loses there and how wide it is (3 dB). Measure it between port 1 and port 2.", "Filter: wo es durchl\205sst, wie wenig es dort d\205mpft und wie breit es ist (3 dB). Zwischen Port 1 und Port 2 messen."),
  TR("Choke or ferrite: how much it blocks and its impedance, measured in series between port 1 and port 2.", "Drossel oder Ferrit: wie stark sie sperrt und ihre Impedanz, in Reihe zwischen Port 1 und Port 2 gemessen."),
#endif
};
_Static_assert(sizeof dt_adv_notes / sizeof dt_adv_notes[0] == A_COUNT, "one note per Advanced entry");

// Help pages: '#' starts a heading line, '\n' a new paragraph
static const char *dt_help_text(uint8_t view) {
  switch (view) {
#ifdef DT_LITEVNA
  case V_PORT2:    return TR("#THROUGH\nS11 is what comes back into port 1, S21 what arrives at port 2.\n", "#DURCHGANG\nS11 ist, was zu Port 1 zur\207ckkommt, S21, was an Port 2 ankommt.\n")
                          TR("RANGE changes the frequencies, CAL calibrates that range. UP and DOWN on the jog move the marker, pushing it holds the picture.\n", "BEREICH w\205hlt die Frequenzen, KALIB. kalibriert diesen Bereich. Der Taster verschiebt den Marker, Dr\207cken h\205lt das Bild an.\n")
                          TR("Only port 1 sends: for the other direction turn the part round.\n", "Nur Port 1 sendet: f\207r die Gegenrichtung das Bauteil umdrehen.\n")
                          TR("SD saves a S2P file and a picture. A tap on the status bar, right side, saves a picture on any screen.", "SD speichert S2P-Datei und Bild. Antippen der Statusleiste rechts speichert auf jeder Seite ein Bild.");
#endif
  case V_ADV:      return TR("#ADVANCED\nThe screens here go further than SWR: the Smith chart and R + jX across the band, each with a marker, and Coax Test for a cable's impedance.\n", "#ERWEITERT\nDiese Seiten gehen \207ber SWR hinaus: Smith-Diagramm und R + jX \207ber das Band mit Marker sowie der Koax-Test f\207r die Kabelimpedanz.\n")
#ifdef DT_LITEVNA
                          TR("Nothing here is needed to check an antenna. Antenna Check does that. Hold the jog left, or press MENU, to return to the main menu.", "Zum Pr\207fen einer Antenne nicht n\206tig, das macht die Antennenpr\207fung. Taster links halten oder MEN\212 f\207hrt zum Hauptmen\207.");
#else
                          TR("Nothing here is needed to check an antenna. Antenna Check does that. Hold the push, or press MENU, to return to the main menu.", "Zum Pr\207fen einer Antenne nicht n\206tig, das macht die Antennenpr\207fung. Taster halten oder MEN\212 f\207hrt zum Hauptmen\207.");
#endif
  case V_MENU:     return
#ifdef DT_FV2
                          "#GETTING AROUND\nThe left and right keys move (hold one to keep going), the middle key opens. Hold the middle key to go back. Where a screen says jog, it means those keys.\n"
                          "You can also tap rows and the keys along the bottom. Tap a title with a ? for its help page.\n"
#else
#ifdef DT_LITEVNA
                          TR("#GETTING AROUND\nJog left or right moves. Hold right to open, hold left to go back. You can also tap rows and the keys along the bottom. A title with a ? has help.\n", "#BEDIENUNG\nTaster links/rechts bewegt. Rechts halten \206ffnet, links halten geht zur\207ck. Zeilen und Tasten sind antippbar. Titel mit ? \206ffnet die Hilfe.\n")
#else
                          TR("#GETTING AROUND\nRoll the jog to move (hold it to keep going), push it to open. Hold the push to go back. You can also tap rows and the keys along the bottom. Tap a title with a ? for its help page.\n", "#BEDIENUNG\nTaster kippen bewegt (halten l\205uft weiter), dr\207cken \206ffnet, lange dr\207cken geht zur\207ck. Zeilen und Tasten sind antippbar. Titel mit ? \206ffnet die Hilfe.\n")
#endif
#endif
#ifdef DT_V2
                          TR("#FIRST TIME\nCalibrate once per range with the OPEN, SHORT and LOAD from the box. Until then no reading can be trusted.", "#ERSTER START\nJeden Bereich einmal mit OFFEN, KURZSCHLUSS und DUMMYLOAD aus dem Zubeh\206r kalibrieren. Vorher ist kein Wert verl\205sslich.");
#else
                          "#FIRST TIME\nCalibrate once per range with the OPEN, SHORT and LOAD from the box. Until then the built-in STARTER calibrations give rough readings.";
#endif
  // (a paragraph must stay under 200 characters, and a page must fit above the keys: the simulator checks both)
  case V_CHECK:    return TR("#ANTENNA CHECK\nThe big number is the SWR at your TARGET, rated GOOD / OK / HIGH and with up to five squares. BEST SWR is the lowest point of the sweep and where it is.\n", "#ANTENNENPR\212FUNG\nDie gro\213e Zahl ist das SWR am ZIEL: GUT / OK / HOCH, bis zu f\207nf Quadrate. BESTES SWR ist der tiefste Punkt der Messung.\n")
                          TR("#TARGET AND MODE\nMODE is what you'll use the band for (CW, DIGITAL, SSB, AM, FM). TARGET moves to the middle of that part of the band plan for your ITU region (Settings).\n", "#ZIEL UND BETRIEBSART\nBETRIEBSART: CW, DIGITAL, SSB, AM, FM. Das ZIEL springt in die Mitte dieses Bandplan-Teils (ITU-Region).\n")
#ifdef DT_LITEVNA
                          TR("Hold the jog right or tap MODE for the next mode. Jog left or right nudges the TARGET, or tap it to type a frequency.\n", "Taster rechts halten: n\205chste Art. Kippen verschiebt das ZIEL, Antippen: Eingabe.\n")
#else
                          TR("Push the jog or tap MODE for the next mode. Roll the jog to nudge the TARGET, or tap it to type an exact frequency; RESET there puts it back.\n", "Taster dr\207cken: n\205chste Art. Kippen verschiebt das ZIEL, Antippen: Eingabe.\n")
#endif
                          TR("#TRIMMING\nSHORTEN: the dip is below your target, so the antenna is too long. LENGTHEN: it is too short.\n", "#ABGLEICH\nK\212RZEN: Dip unter dem Ziel, Antenne zu lang. VERL\210NGERN: zu kurz.\n")
                          TR("#KEYS\nThe arrows step bands, BAND opens the list, SAVE keeps the result to compare later.", "#TASTEN\nPfeile wechseln das Band, BAND \206ffnet die Liste, SPEICHERN sichert.");
  case V_MULTI:    return TR("#MULTI-BAND SCAN\nSweeps every band one after the other and shows the best SWR of each. Good for fan dipoles, EFHWs and verticals.\nTap a band to open it in Antenna Check.", "#MULTIBAND-SCAN\nMisst alle B\205nder nacheinander und zeigt bei jedem das beste SWR. Gut f\207r F\205cherdipole, EFHW und Vertikals.\nEin Band antippen \206ffnet die Pr\207fung.");
  case V_COAXT:    return TR("#COAX TEST\nMeasures a cable's impedance (Z0) and, if you know its real length, its velocity factor (VF). Handy for unmarked coax and home-made lines.\n", "#KOAX-TEST\nMisst die Impedanz Z0 eines Kabels und bei bekannter L\205nge den Verk\207rzungsfaktor VF. F\207r unbeschriftetes Koax und Eigenbau.\n")
                          TR("Measure with the far end open, then shorted: Z0 = square root of (Z open x Z short), so it needs no length or VF. Needs the HF calibration (and VHF/UHF for short cables).\n", "Erst offen, dann kurzgeschlossen messen: Z0 = Wurzel aus (Z offen x Z kurz). Braucht die HF-Kalibrierung (kurze Kabel: VHF/UHF).\n")
                          TR("USE VF saves the measured VF as Cable Check's custom VF.", "VF NUTZEN speichert den VF f\207r die Kabelpr\207fung.");
  case V_TUNE:     return TR("#TUNE MODE\nOne frequency, measured live: for adjusting a tuner, a matching network or a whip while you watch.\n", "#ABSTIMMEN\nEine Frequenz live gemessen: zum Abgleichen von Tuner, Anpassnetz oder Stabantenne.\n")
                          TR("FREQ (or tap the frequency) to type one in. The jog and ", "FREQ oder Frequenz antippen zum Eingeben. Taster und ") MINUS TR(" / + move it by the STEP. The white line on the meter is the best SWR seen since you arrived.", " / + \205ndern sie um SCHRITT. Die wei\213e Linie zeigt das beste SWR seit Beginn.");
  case V_CABLE:    return TR("#CABLE CHECK\nConnect the coax to PORT 1 with the far end open (nothing on it). Press COAX, tap a cable or press CUSTOM, then press MEASURE.\n", "#KABELPR\212FUNG\nKoax an PORT 1, fernes Ende offen. KOAX dr\207cken, Typ w\205hlen oder EIGEN, dann MESSEN.\n")
                          TR("Length comes from the coax's velocity factor, so the right type matters.\n", "Die L\205nge folgt aus dem VF, daher den richtigen Typ w\205hlen.\n")
                          TR("Loss is one way through the whole run: on the band you last used, and for every band under TABLE. The LoRa rows need a LoRa / 33cm calibration.\n", "D\205mpfung gilt einfach f\207r das ganze Kabel: letztes Band und unter LISTE alle. LoRa braucht die LoRa / 33cm-Kalibrierung.\n")
                          TR("If the far end reads as a SHORT, the length shown is the distance to it: look for a short or a crushed spot there.", "Bei KURZSCHL. zeigt die L\205nge den Abstand dorthin.");
  case V_CHART:    return TR("#CHARTS\nSWR, Smith and R + jX across the band. Roll the jog to move the marker or tap the chart; its readings are at the top.\nPush the jog or press CHART for the next chart. The arrows step bands.\n", "#DIAGRAMME\nSWR, Smith und R + jX \207ber das Band. Taster kippen verschiebt den Marker, oder antippen. Werte oben.\nDr\207cken oder DIAGR. wechselt. Pfeile wechseln das Band. SD speichert die Messung als Datei (S1P) und als Bild auf der Karte.\n")
                          TR("On the Smith chart the green circle is SWR 2:1: inside it is under 2.", "Im Smith-Diagramm ist der gr\207ne Kreis SWR 2:1, innen unter 2.");
  case V_SAVED:    return TR("#SAVED RESULTS\nResults you saved in Antenna Check. Select one to lay its curve under a live sweep and see what your last change did.", "#MESSWERTSPEICHER\nMessungen aus der Antennenpr\207fung. Eine w\205hlen, um ihre Kurve unter die Live-Messung zu legen und die \210nderung zu sehen.");
  case V_SETTINGS: return TR("#SETTINGS\nReference 75 ", "#EINSTELLUNGEN\nReferenz 75 ") OHM TR(" is for TV coax and 75 ", " f\207r TV-Koax und 75-") OHM TR(" antennas: SWR and the Smith chart are worked out against 75 ", "-Antennen: SWR und Smith beziehen sich auf 75 ") OHM TR(". Calibrate with your normal 50 ", ". Wie gewohnt mit 50-") OHM TR(" LOAD as usual.\n", "-Dummyload kalibrieren.\n")
                          TR("#ITU REGION\nPicks the IARU band plan for Antenna Check MODE targets and for band edges that differ by region (40m, 80m, 160m, 2m, 70cm). Region 2 is the Americas default.\n", "#ITU-REGION\nBandplan f\207r die Zielfrequenzen und regionale Bandkanten (40m, 80m, 160m, 2m, 70cm). Deutschland ist Region 1.\n")
                          TR("#TOUCH CALIBRATION\nUse the stylus or a fingernail, not a fingertip, or taps land a little off.\n", "#TOUCH-KALIBRIERUNG\nStift oder Fingernagel benutzen, nicht die Fingerkuppe, sonst sitzen Tipper daneben.\n")
#ifndef DT_V2
                          "#SD CARD\nBack up to SD copies every calibration to the card's DIPSTICK folder."
#endif
                          ;
  }
  return NULL;
}

#ifdef DT_LITEVNA
static char *dt_2(char *p, int v) { *p++ = (char)('0' + v / 10 % 10); *p++ = (char)('0' + v % 10); *p = 0; return p; }
static void dt_clock_open(void) {
  ck_set = lv_clock_get(ck_t) == 1; ck_t[5] = 0; ck_edit = 0;
  dt_go(V_CLOCK, 0);
}
// The row being edited moves by d, wrapping at its limits
static void dt_clock_step(int d) {
  static const uint8_t at[5] = { 2, 1, 0, 3, 4 };
  int i = at[U.sel < CK_SAVE ? U.sel : 0];
  int lo = i == 0 ? 2024 : i <= 2 ? 1 : 0, hi = i == 0 ? 2099 : i == 1 ? 12 : i == 2 ? 31 : i == 3 ? 23 : 59;
  int v = ck_t[i] + d;
  ck_t[i] = v > hi ? lo : v < lo ? hi : v;
  U.dirty = true;
}

// ---------- Settings > Device & SD card, and Advanced > Part & Match (SimpleVNA) ----------
static uint8_t dv_expert;              // the Experten page of Geraet & SD-Karte is open
static uint8_t dv_edit;                // the correction row being changed with UP/DOWN
static systime_t dv_tune_time;         // Tune Mode's frequency last changed
static int32_t dv_old;                 // its value before, for BACK
// Update from SD: dv_edit 2 while a firmware file is chosen with UP/DOWN
static lv_file_t dv_file;              // the one shown; the list itself is read again each step (no RAM to keep it)
static int8_t dv_nfiles, dv_fi;
static int dv_kind;                    // lv_fw_check of the file shown
static char dv_ver[12], dv_note[144];
static const char *dv_err(int e) {
  return e == -1 ? TR("no card", "keine Karte") : e == -2 ? TR("not FAT32", "nicht FAT32") : e == -4 ? TR("no UPDATE.BIN", "UPDATE.BIN fehlt")
       : e == -5 ? TR("card too small", "Karte zu klein") : e == -6 ? TR("wrong file", "falsche Datei") : e == -7 ? TR("no room", "kein Platz")
       : e == -8 ? TR("copy failed", "Kopierfehler") : e == -9 ? TR("clock too high", "Takt zu hoch") : e == -10 ? TR("for LiteVNA 62/67", "f\207r LiteVNA 62/67")
       : e == -11 ? TR("no .BIN on card", "keine .BIN auf Karte") : TR("card error", "Kartenfehler");
}
// v in unit with a prefix, 3 digits: "1.20 uH", "330 pF"
static char *dv_eng(char *p, float v, const char *unit) {
  static const char pre[] = "pnum kMG";
  if (v != v || v > 1e15f || v < -1e15f) return dt_cat(p, "--");
  if (v < 0) { *p++ = '-'; v = -v; }
  int k = 4;                           // ' ': no prefix
  while (v >= 1000.0f && k < 7) { v /= 1000.0f; k++; }
  while (v < 1.0f && v > 0 && k > 0) { v *= 1000.0f; k--; }
  p = dt_fmt_fixed(p, v, v < 10.0f ? 2 : v < 100.0f ? 1 : 0);
  *p++ = ' ';
  if (pre[k] != ' ') *p++ = pre[k];
  return dt_cat(p, unit);
}
// An element of reactance x (ohm) at w, as a part: "S 1.20 uH" / "P 330 pF" (series / parallel)
static char *dv_part(char *p, float x, float w, bool shunt) {
  *p++ = shunt ? 'P' : 'S'; *p++ = ' ';
  if (x > 0) return dv_eng(p, x / w, "H");
  if (x < 0) return dv_eng(p, -1.0f / (w * x), "F");
  return dt_cat(p, TR("none", "keins"));
}
// L-network from r + jx to z0 (Pozar 5.1): the two solutions, as text; false if there is none
static bool dv_match(float r, float x, float z0, float w, char a[2][28]) {
  if (!(r > 0.1f) || r != r || x != x) return false;
  for (int s = 0; s < 2; s++) {
    float sg = s ? -1.0f : 1.0f, xs, bp;   // series reactance, shunt susceptance
    char *q = a[s];
    if (r > z0) {                          // shunt across the load, series towards the source
      float m = r * r + x * x;
      float b = (x + sg * sqrtf(r / z0) * sqrtf(m - z0 * r)) / m;
      xs = 1.0f / b + x * z0 / r - z0 / (b * r); bp = b;
      q = dv_part(q, -1.0f / bp, w, true); q = dt_cat(q, ", "); dv_part(q, xs, w, false);
    } else {                               // series at the load, shunt towards the source
      xs = sg * sqrtf(r * (z0 - r)) - x; bp = sg * sqrtf((z0 - r) / r) / z0;
      q = dv_part(q, xs, w, false); q = dt_cat(q, ", "); dv_part(q, -1.0f / bp, w, true);
    }
  }
  return true;
}
#endif

#ifdef DT_LITEVNA
// ---------- two ports (LiteVNA): the engine is LITEVNA64/port2.c
static uint8_t p2_mode;                // 0 Durchgang, 1 Filter Check, 2 Choke Check: same sweep, other numbers under the graphs
static char *p2_str(char *p, const char *s) { while (*s) *p++ = *s++; *p = 0; return p; }
// v in hundredths, with 'dec' decimals (1 or 2)
// frequency in MHz with three decimals
static char *p2_mhz(char *p, uint64_t f) {
  uint32_t khz = (uint32_t)((f + 500) / 1000);
  p = dt_fmt_uint(p, khz / 1000); *p++ = TR('.', ','); *p++ = (char)('0' + khz / 100 % 10); *p++ = (char)('0' + khz / 10 % 10); *p++ = (char)('0' + khz % 10); *p = 0;
  return p;
}
static char *p2_num(char *p, float v, int dec) {
  if (v < 0) { *p++ = '-'; v = -v; }
  if (v > 1e7f) v = 1e7f;
  uint32_t m = dec == 1 ? 10 : 100, x = (uint32_t)(v * (float)m + 0.5f);
  p = dt_fmt_uint(p, x / m);
  *p++ = TR('.', ',');
  if (dec == 2) *p++ = (char)('0' + x / 10 % 10);
  *p++ = (char)('0' + x % 10); *p = 0;
  return p;
}
static float p2_db(float re, float im) { float m = re * re + im * im; return m > 1e-14f ? 10.0f * log10f(m) : -140.0f; }
static const char *p2_range_name(int r) {
#ifdef DT_P2_NAMES                                   // the board names its own ranges (board.h)
  static const char *const n[P2_RANGES] = DT_P2_NAMES;
#else
  static const char *const n[P2_RANGES] = { TR("0.05 - 6300 MHz", "0,05 - 6300 MHz"), "1 - 60 MHz", "50 - 200 MHz", "380 - 520 MHz", "2300 - 2600 MHz", "5000 - 6000 MHz" };
#endif
  return n[r];
}
static void p2_values(void) {                     // the graphs' points from the engine
  for (int i = 0; i < P2_POINTS; i++) {
    float v[4]; p2_get(i, v);
    float a = p2_db(v[0], v[1]) * 10, b = p2_db(v[2], v[3]) * 10;
    p2_s11[i] = (int16_t)(a > 3000 ? 3000 : a); p2_s21[i] = (int16_t)(b > 3000 ? 3000 : b);
  }
}
static void p2_hold_done(void) { if (p2_hold_req) { p2_values(); p2_hold = 1; p2_hold_req = 0; } }  // at a sweep's end
static void p2_model(void) {
  static char freq[20], s11[20], swr[20], s21[20], msg[40], head[24];
  memset(&p2m, 0, sizeof p2m);
  M.screen = DT_SCR_PORT2; M.p2 = &p2m;
  M.title = p2_mode == 1 && U.view == V_PORT2 ? TR("FILTER CHECK", "FILTER PR\212FEN") : p2_mode == 2 && U.view == V_PORT2 ? TR("CHOKE CHECK", "DROSSEL PR\212FEN") : TR("THROUGH", "DURCHGANG");
  M.cal = -1; M.meas = 0;
  if (U.view == V_PORT2_CAL) {
    static const char *const what[4] = { TR("OPEN on port 1", "OFFEN an Port 1"), TR("SHORT on port 1", "KURZSCHLUSS an Port 1"), TR("LOAD on port 1", "DUMMYLOAD an Port 1"), TR("THRU: port 1 to 2", "DURCHGANG 1 zu 2") };
    static const char *const note[4] = {
      TR("Put the OPEN standard on port 1, or on the end of the cable you will measure with.", "OFFEN-Normal an Port 1 oder an das Ende des Messkabels schrauben."),
      TR("Put the SHORT standard in the same place.", "KURZSCHLUSS-Normal an dieselbe Stelle schrauben."),
      TR("Put the LOAD in the same place. With a second load on port 2 the isolation is better.", "DUMMYLOAD an dieselbe Stelle. Mit einem zweiten Dummyload an Port 2 wird die Isolation besser."),
      TR("Connect port 1 (or the end of its cable) to port 2, with the cable you will measure with.", "Port 1 (oder das Kabelende) mit Port 2 verbinden, mit den Kabeln der sp\205teren Messung.") };
    int s = p2_step_no < 4 ? p2_step_no : 3;
    char *q = p2_str(head, TR("Step ", "Schritt ")); q = dt_fmt_uint(q, s + 1); p2_str(q, TR(" of 4", " von 4"));
    p2m.step = (uint8_t)(s + 1); p2m.head = head; p2m.what = what[s]; p2m.note = note[s];
    p2m.msg = p2_err == 9 ? TR("Measuring, about 10 seconds ...", "Messe, etwa 10 Sekunden ...")
            : p2_err == 4 ? TR("The calibration works but could not be saved.", "Kalibrierung gilt, Speichern schlug fehl.")
            : p2_err ? TR("No usable signal. Check the connection and measure again.", "Kein brauchbares Signal. Anschluss pr\207fen und neu messen.") : NULL;
    p2m.range = p2_range_name(p2_range());
    if (dt_cal_p2_k) p2m.msg = dt_cal_p2_txt;
    const char *mk = (dt_cal_p2_k || p2_err == 9) ? TR("MEASURING", "MISST...") : TR("MEASURE", "MESSEN");   // while it measures the key says so
    if (dt_p2_after_all) dt_set_keys(TR("SKIP", "\212BERSPRINGEN"), mk, NULL, NULL);
    else if (p2_step_no == 0) dt_set_keys(TR("CANCEL", "ABBRUCH"), TR("RANGE", "BEREICH"), mk, NULL);   // the lit key (last) is the main action: MEASURE
    else dt_set_keys(TR("CANCEL", "ABBRUCH"), mk, NULL, NULL);
    return;
  }
  if (p2_have() && !p2_hold) p2_values();
  p2m.n = P2_POINTS; p2m.mk = p2_mk; p2m.have = p2_have() || p2_hold; p2m.hold = p2_hold; p2m.cal = p2_cal_ok();
  p2m.s11 = p2_s11; p2m.s21 = p2_s21;
  p2m.range = p2_range_name(p2_range());
  if (p2_have() && p2_bad()) { char *q = p2_str(msg, TR("NO SIGNAL at ", "MESSFEHLER an ")); q = dt_fmt_uint(q, p2_bad()); p2_str(q, TR(" points", " Punkten")); p2m.msg = msg; }
  { uint64_t f = p2_freq(p2_mk); uint32_t khz = (uint32_t)((f + 500) / 1000);
    char *q = dt_fmt_uint(freq, khz / 1000); *q++ = TR('.', ','); *q++ = (char)('0' + khz / 100 % 10); *q++ = (char)('0' + khz / 10 % 10); *q++ = (char)('0' + khz % 10); p2_str(q, " MHz"); }
  s11[0] = swr[0] = s21[0] = 0;
  if (p2m.have) {
    float a = p2_s11[p2_mk] * 0.1f;
    char *q = p2_str(s11, "S11 "); q = p2_num(q, a, 1); p2_str(q, " dB");
    q = p2_str(s21, "S21 "); q = p2_num(q, p2_s21[p2_mk] * 0.1f, 1); p2_str(q, " dB");
    float g = powf(10.0f, a / 20.0f);
    q = p2_str(swr, "SWR ");
    if (g >= 0.98f) p2_str(q, "> 99"); else p2_num(q, (1 + g) / (1 - g), 2);
  }
  if (p2_mode && p2m.have) {
    char *q;
    if (p2_mode == 1) {                // filter: best point, then where it is 3 dB lower on both sides
      int b = 0; for (int i = 1; i < P2_POINTS; i++) if (p2_s21[i] > p2_s21[b]) b = i;
      int lo = b, hi = b, thr = p2_s21[b] - 30;
      while (lo > 0 && p2_s21[lo - 1] >= thr) lo--;
      while (hi < P2_POINTS - 1 && p2_s21[hi + 1] >= thr) hi++;
      q = p2_mhz(freq, p2_freq(b)); p2_str(q, " MHz");
      q = p2_str(s21, TR("loss ", "Verlust ")); q = p2_num(q, -p2_s21[b] * 0.1f, 1); p2_str(q, " dB");
      q = p2_str(s11, "3 dB: ");
      if (lo == 0 || hi == P2_POINTS - 1) p2_str(q, TR("beyond the view", "\207ber den Bereich"));
      else { q = p2_mhz(q, p2_freq(lo)); q = p2_str(q, " - "); p2_mhz(q, p2_freq(hi)); }
      q = p2_str(swr, TR("width ", "Breite "));
      if (lo == 0 || hi == P2_POINTS - 1) p2_str(q, "> ?");
      else { q = p2_mhz(q, p2_freq(hi) - p2_freq(lo)); p2_str(q, " MHz"); }
    } else {                           // choke: series part between the ports; |Z| from the size of S21 alone, so a rough value
      float a = p2_s21[p2_mk] * 0.1f, sm = powf(10.0f, a / 20.0f), z = sm > 0.001f ? 100.0f * (1.0f - sm) / sm : 99999.0f;
      if (z < 0) z = 0;
      q = p2_str(s21, TR("blocks ", "sperrt ")); q = p2_num(q, -a, 1); p2_str(q, " dB");
      q = p2_str(s11, "|Z| ~ ");
      if (z >= 1000.0f) { q = p2_num(q, z / 1000.0f, 1); p2_str(q, " k\x7f"); } else { q = p2_num(q, z, 1); p2_str(q, " \x7f"); }
      p2_str(swr, TR("in series", "in Reihe"));
    }
  }
  p2m.mk_freq = freq; p2m.mk_s11 = s11; p2m.mk_swr = swr; p2m.mk_s21 = s21;
  dt_set_keys(TR("BACK", "ZUR\212CK"), TR("RANGE", "BEREICH"), NULL, "SD");
  M.keys[4] = p2_hold ? TR("RUN", "WEITER") : p2_hold_req ? TR("WAIT", "MOMENT") : TR("HOLD", "HALT");
}
// ---------- files on the SD card ----------
static void dt_render(void);
static const char *ex_error(int e) {
  return e == -1 ? TR("NO SD CARD", "KEINE SD-KARTE") : e == -2 ? TR("NOT FAT32", "NICHT FAT32") : TR("SD ERROR", "SD-FEHLER");
}
static char *ex_uint(char *p, uint64_t v) {
  char t[21]; int k = 0;
  do t[k++] = (char)('0' + (int)(v % 10)); while (v /= 10);
  while (k) *p++ = t[--k];
  *p = 0; return p;
}
static char *ex_float(char *p, float v) {        // " -0.123456"
  *p++ = ' ';
  if (v < 0) { *p++ = '-'; v = -v; }
  if (!(v < 1e6f)) v = 1e6f;
  uint32_t ip = (uint32_t)v, fr = (uint32_t)((v - (float)ip) * 1e6f + 0.5f);
  if (fr >= 1000000) { ip++; fr -= 1000000; }
  p = ex_uint(p, ip); *p++ = '.';
  for (uint32_t d = 100000; d; d /= 10) *p++ = (char)('0' + fr / d % 10);
  *p = 0; return p;
}
static void ex_line(const char *s) { lv_sd_put(s, strlen(s)); }
static void ex_header(const char *cal) {
  char line[80], *p; int t[6];
  ex_line("! SimpleVNA " DT_SV_BOARD "\r\n");
  if (lv_clock_get(t) == 1) {
    p = p2_str(line, "! "); p = ex_uint(p, t[0]); *p++ = '-'; p = dt_2(p, t[1]); *p++ = '-'; p = dt_2(p, t[2]);
    *p++ = ' '; p = dt_2(p, t[3]); *p++ = ':'; p = dt_2(p, t[4]); p2_str(p, "\r\n"); ex_line(line);
  }
  ex_line(cal);
}
static int ex_end(void) {
  int e = lv_sd_end();
  dt_toast = e ? ex_error(e) : dt_file;
  return e;
}
// Two ports: one complete sweep (or the held one). S12 and S22 are not measured: zeros.
static int dt_save_s2p(void) {
  if (U.view == V_PORT2 && !p2_hold) { while (!p2_step()) lv_console_poll(); p2_hold_done(); }
  if (!p2_have()) { dt_toast = TR("NOTHING MEASURED", "KEINE MESSUNG"); return -1; }
  if (p2_bad()) { dt_toast = TR("NO SIGNAL", "MESSFEHLER"); return -1; }
  int e = lv_sd_new("MESS", "S2P", dt_file);
  if (e) { dt_toast = ex_error(e); return e; }
  ex_header(p2_cal_ok() ? "! calibrated (ideal OSLT standards)\r\n" : "! NOT CALIBRATED: raw ratios\r\n");
  ex_line("! S12 and S22 are not measured (written as 0)\r\n# HZ S RI R 50\r\n");
  for (int i = 0; i < P2_POINTS; i++) {
    char line[96], *p = ex_uint(line, p2_freq(i)); float v[4];
    p2_get(i, v);
    for (int k = 0; k < 4; k++) p = ex_float(p, v[k]);
    p2_str(p, " 0 0 0 0\r\n"); ex_line(line);
  }
  return ex_end();
}
// One port: a fresh sweep of what DipStick is looking at
static int dt_save_s1p(void) {
  sweep(false);
  if (sweep_failed) { dt_toast = TR("NO SIGNAL", "MESSFEHLER"); return -1; }
  int e = lv_sd_new("MESS", "S1P", dt_file);
  if (e) { dt_toast = ex_error(e); return e; }
  ex_header((cal_status & CALSTAT_APPLY) ? "! calibrated\r\n" : "! NOT CALIBRATED: raw ratios\r\n");
  ex_line("# HZ S RI R 50\r\n");
  for (int i = 0; i < sweep_points; i++) {
    char line[64], *p = ex_uint(line, getFrequency(i));
    p = ex_float(p, measured[0][i][0]); p = ex_float(p, measured[0][i][1]);
    p2_str(p, "\r\n"); ex_line(line);
  }
  return ex_end();
}
// The screen as a 16-bit BMP, drawn once more into the file
static void dt_shot_flush(int y, int h, const uint16_t *buf) {
  uint16_t *w = (uint16_t *)buf; (void)y;
  for (int i = 0; i < DT_W * h; i++) w[i] = (uint16_t)(w[i] << 8 | w[i] >> 8);   // drawn byte-swapped for the panel
  lv_sd_put(w, (uint32_t)DT_W * h * 2);
}
static void ex_le(uint8_t *p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }
static int dt_save_shot(void) {
  dt_toast = NULL;
  int e = lv_sd_new("BILD", "BMP", dt_file);
  if (!e) {
    uint8_t h[66] = {'B', 'M'};
    ex_le(h + 2, 66 + DT_W * DT_H * 2); ex_le(h + 10, 66); ex_le(h + 14, 40);
    ex_le(h + 18, DT_W); ex_le(h + 22, (uint32_t)-DT_H);          // top line first
    h[26] = 1; h[28] = 16; h[30] = 3; ex_le(h + 34, DT_W * DT_H * 2);
    ex_le(h + 54, 0xF800); ex_le(h + 58, 0x07E0); ex_le(h + 62, 0x001F);
    lv_sd_put(h, sizeof h);
    dt_out = dt_shot_flush; dt_render(); dt_out = 0;
    e = ex_end();
  } else dt_toast = ex_error(e);
  U.dirty = true;
  return e;
}
// One press of a save key: say at once that it is working (the sweep takes seconds), then what was saved.
// kind 1: S1P, 2: S2P, 0: only the picture. With picture: the data file and the picture of the screen.
static char dt_ok[32];
static void dt_sd_save(int kind, int quiet) {
  dt_toast = TR("SAVING ...", "SPEICHERE ..."); U.dirty = true; dt_render();
  int e = kind == 2 ? dt_save_s2p() : kind == 1 ? dt_save_s1p() : 0;
  if (!e) {
    char name[13]; strcpy(name, kind ? dt_file : "");
    e = dt_save_shot();
    if (!e) {
      char *q = dt_ok; const char *t = TR("SAVED ", "GESPEICHERT ");
      while (*t) *q++ = *t++;
      const char *n = kind ? name : dt_file;
      while (*n) *q++ = *n++;
      *q = 0; dt_toast = dt_ok;
    }
  } else if (quiet) dt_toast = NULL;
  U.dirty = true;
}
// The screen for a computer: 16-bit pixels, high byte first, as drawn for the panel
static void dt_pc_flush(int y, int h, const uint16_t *buf) {
  (void)y;
  lv_console_bytes(buf, DT_W * h * 2);
}
static void dt_pc_shot(void) {
  static const uint8_t head[5] = {DT_W & 255, DT_W >> 8, DT_H & 255, DT_H >> 8, 16};
  lv_console_bytes(head, 5);
  dt_out = dt_pc_flush; dt_render(); dt_out = 0;
  U.dirty = true;
}
static void dt_p2_enter(void) { p2_hold = p2_hold_req = 0; p2_open(); dt_go(V_PORT2, 0); }
// HOLD keeps one complete sweep: pressed in the middle of a sweep, it takes effect when that sweep ends,
// so the picture and the S2P file never mix two sweeps.
static void p2_hold_toggle(void) {
  if (p2_hold || p2_hold_req) { p2_hold = p2_hold_req = 0; U.dirty = true; return; }
  if (!p2_have() && !p2_next()) return;
  if (p2_have() && !p2_next()) { p2_values(); p2_hold = 1; } else p2_hold_req = 1;
  U.dirty = true;
}
static void dt_render(void);
static void p2_cal_next(void) {
  p2_err = 9; dt_render();
  int e = p2_cal_measure(p2_step_no);
  p2_err = 0;
  if (e == -4) { p2_err = 4; p2_step_no = 3; }
  else if (e) p2_err = 1;
  else if (p2_step_no < 3) p2_step_no++;
  else { p2_hold = p2_hold_req = 0; dt_go(V_PORT2, 0); }
  U.dirty = true;
}
static void dt_p2_progress(const char *what, int k) {
  char *q = dt_cal_p2_txt; for (const char *w = what; *w;) *q++ = *w++;
  *q++ = ' '; q = dt_fmt_uint(q, (uint32_t)k); *q++ = '/'; q = dt_fmt_uint(q, P2_RANGES); *q = 0;
  dt_cal_p2_k = (uint8_t)k; dt_render();
}
static void dt_p2_thru_all(void) {                 // the last part of "All bands": the thru of every through range
  int bad = 0;
  for (int r = 0; r < P2_RANGES; r++) {
    p2_err = 9; U.cal_busy = 1;
    dt_p2_progress(TR("MEASURING RANGE", "MESSE BEREICH"), r + 1);
    if (p2_all_thru(r)) bad++;
  }
  dt_cal_p2_k = 0; U.cal_busy = 0; p2_err = 0;
  dt_p2_after_all = 0;
  p2_set_range(0);
  if (bad) dt_toast = TR("THRU FAILED IN SOME RANGES", "DURCHGANG NICHT \212BERALL GEKLAPPT");
  dt_go(V_CAL_DONE, 0);
  U.dirty = true;
}
bool dt_p2_active(void) { return U.active && (U.view == V_PORT2 || U.view == V_PORT2_CAL || (U.view == V_HELP && U.help_from == V_PORT2)); }
// One turn: a few points, stopping at once when the jog or the screen is touched
void dt_p2_run(void) {
  if (U.view != V_PORT2 || p2_hold) { lv_sleep_ms(5); return; }
  for (int i = 0; i < 16; i++) {
    int done = p2_step();
    lv_console_poll();
    if (pc_active() || pc_pending()) return;
    if (U.view != V_PORT2) return;
    if (done) { p2_hold_done(); U.dirty = true; return; }
    input_poll();
    if (operation_requested) return;
  }
}
#endif

static void dt_build_screen(void) {
  memset(&M, 0, sizeof M);
#ifdef DT_LITEVNA
  M.rl_minus = (config._spare & 2) != 0;
#endif
  M.theme = DT_THEME_IDX;
  M.battery = dt_battery_pct();
#ifdef DT_CHARGE_ICON
  M.charging = dt_charge_now();
#endif
  M.cal = -1;
#ifdef DT_LITEVNA
  M.meas = !U.have ? 0 : sweep_failed ? 1 : sweep_doubt * 20u > sweep_points ? 2 : 0;   // a stray doubtful point is not worth a warning
  M.meas_n = sweep_failed ? sweep_failed : sweep_doubt;
#endif
  M.sel = U.sel;
  M.z75 = (DT_CFG_FLAGS & DT_FLAG_Z75) != 0;
  M.help = dt_help_text(U.view) != NULL;
  switch (U.view) {
  case V_HELP:
    M.screen = DT_SCR_HELP; M.title = TR("HELP", "HILFE");
    M.note = dt_help_text(U.help_from);
    M.help = 0;
    dt_set_keys(TR("BACK", "ZUR\212CK"), NULL, NULL, NULL);
    break;
  case V_MENU: {
    static const char *const labels[M_COUNT] = {TR("Antenna Check", "Antennenpr\207fung"), TR("Multi-band Scan", "Multiband-Scan"), TR("SWR Chart", "SWR-Diagramm"), TR("Cable Check", "Kabelpr\207fung"),
                                                TR("Saved Results", "Messwertspeicher"), TR("Calibrate", "Kalibrieren"), TR("Advanced", "Erweitert"), TR("Settings", "Einstellungen")};
    bool any_cal = dt_own_cal();                   // starters alone still say START HERE
    M.screen = DT_SCR_MENU; M.title = TR("MAIN MENU", "HAUPTMEN\212"); M.numbered = 1;
    M.cal = dt_cal_state();
    for (int i = 0; i < M_COUNT; i++) M.items[i].label = labels[i];
    M.items[M_CHECK].value = dt_band >= 0 ? dt_bands[dt_band].name : NULL;
    M.items[M_MULTI].value = TR("all bands", "alle B\205nder");
    M.items[M_CABLE].value = dt_vf_on() ? TR("Custom", "Eigen") : dt_coax[DT_COAX_IDX].name;
    { static char cnt[24]; int n = dt_saved_count();
      if (n) { char *p = dt_fmt_uint(cnt, n); strcpy(p, TR(" saved", " gespeich.")); M.items[M_SAVED].value = cnt; }
      else M.items[M_SAVED].value = TR("none", "leer"); }
    M.items[M_SWR].value = dt_band >= 0 ? dt_bands[dt_band].name : NULL;
    M.items[M_ADV].value = TR("charts, coax", "Kurven, Koax");
    M.items[M_CAL].value = !any_cal ? TR("START HERE", "HIER STARTEN") : dt_cal_state() == 1 ? TR("OK", "OK") : dt_cal_state() == 3 ? TR("BACKUP", "ERSATZ") : TR("NEEDED", "N\211TIG");
    M.items[M_CAL].value_good = any_cal && dt_cal_state() == 1;
    M.items[M_CAL].value_warn = !M.items[M_CAL].value_good;
    M.n_items = M_COUNT;
#if defined(DT_FV2) || defined(DT_SV_FV2)
    if (dt_owner[0]) M.owner = dt_owner;
#endif
    M.note = !any_cal ? (dt_any_cal_slot() >= 0
                          ? TR("Starter calibrations let you measure now, roughly. Calibrate with your kit for real accuracy: about a minute per range.", "Starter-Kalibrierung: grobe Messung sofort m\206glich. F\207r echte Genauigkeit selbst kalibrieren.")
                          : TR("No calibration saved yet. Start with Calibrate: it takes about a minute and you only do it once.", "Noch keine Kalibrierung. Mit Kalibrieren beginnen: etwa eine Minute, nur einmal n\206tig."))
                      : dt_menu_notes[U.sel < M_COUNT ? U.sel : 0];
    dt_set_keys(TR("BACK", "ZUR\212CK"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("OPEN", "\211FFNEN"));
    break;
  }
  case V_ADV: {
    static const char *const labels[A_COUNT] = {TR("Smith Chart", "Smith-Diagramm"), TR("R + jX Chart", "R + jX Diagramm"), TR("Coax Test", "Koax-Test")};
    M.screen = DT_SCR_MENU; M.title = TR("ADVANCED", "ERWEITERT"); M.numbered = 1;
    M.cal = dt_cal_state();
    for (int i = 0; i < A_COUNT; i++) M.items[i].label = labels[i];
    M.items[A_SMITH].value = M.items[A_RX].value = dt_band >= 0 ? dt_bands[dt_band].name : NULL;
    M.items[A_COAXT].value = "Z0, VF";
#ifdef DT_LITEVNA
    M.items[A_PART].label = TR("Part & Match", "Bauteil & Anpassung");
    M.items[A_PART].value = "L, C, Q";
    M.items[A_PORT2].label = TR("Through", "Durchgang");
    M.items[A_PORT2].value = TR("filter, cable, loss", "Filter, Kabel, D\205mpfung");
    M.items[A_FILTER].label = TR("Filter Check", "Filter pr\207fen");
    M.items[A_FILTER].value = TR("passband, 3 dB", "Durchlass, 3 dB");
    M.items[A_CHOKE].label = TR("Choke Check", "Drossel pr\207fen");
    M.items[A_CHOKE].value = TR("blocking, Z", "Sperrung, Z");
#endif
    M.n_items = A_COUNT;
    M.note = dt_adv_notes[U.sel < A_COUNT ? U.sel : 0];
    dt_set_keys(TR("MENU", "MEN\212"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("OPEN", "\211FFNEN"));
    break;
  }
  case V_CHECK: {
    M.screen = DT_SCR_CHECK; M.title = TR("ANTENNA CHECK", "ANTENNENPR\212FUNG");
    M.band = dt_band >= 0 ? dt_bands[dt_band].name : NULL;
    M.cal = dt_cal_state();
    M.uncal = !dt_cal_ok();
    const dt_saved_t *ref = U.cmp_seq ? dt_saved_find(U.cmp_seq) : NULL;
    if (!ref || ref->band != dt_band) { ref = NULL; U.cmp_seq = 0; }
    dt_set_keys(TR("MENU", "MEN\212"), DT_KEY_DOWN, ref ? TR("CLEAR", "LEEREN") : TR("BAND", "BAND"), DT_KEY_UP);
    M.keys[4] = M.uncal ? TR("CAL", "KAL") : TR("SAVE", "SPEICH.");
    if (ref) {
      static char title[24], lbl[32];
      strcpy(title, TR("COMPARE #", "VERGLEICH #")); dt_fmt_uint(title + strlen(title), ref->seq);
      M.title = title;
      strcpy(lbl, TR("saved ", "gespeichert ")); dt_saved_text(lbl + strlen(lbl), ref);
      M.ref_curve = ref->curve; M.ref_n = ref->curve_n; M.ref_f0 = DT_SV_F(ref, f0, 1); M.ref_f1 = DT_SV_F(ref, f1, 2); M.ref_label = lbl;
    }
#ifdef DT_LITEVNA
    if (!ref && (zl_mode == 2 || zl_mode == 3)) {      // say it on the screen: the reading is not what the plain instrument shows
      static char zl[32];
      if (zl_mode == 3) strcpy(zl, TR("with cable", "mit Kabel"));
      else { char *q = dt_cat(zl, TR("cable out ", "Kabel raus ")); q = dt_fmt_fixed(q, zl_len10 / 10.0f, 1); dt_cat(q, " m"); }
      M.ref_label = zl;
    }
#endif
    M.f0 = frequency0; M.f1 = frequency1;
    M.target = dt_target_freq ? dt_target_freq : get_sweep_frequency(ST_CENTER);
    M.mode = dt_band >= 0 ? dt_mode_name(dt_mode) : NULL;
    if (dt_band >= 0) { M.band_lo = dt_band_lo(dt_band); M.band_hi = dt_band_hi(dt_band); }
    if (U.have) {
      M.flags = U.res.flags; M.swr = U.res.swr; M.r = U.res.r; M.x = U.res.x;
      M.f_dip = U.res.f_dip; M.bw = U.res.bw_hi - U.res.bw_lo;
      dt_at_freq(M.target, &M.t_swr, &M.t_r, &M.t_x);
      if (tune_mega) {                                 // giant readout: the SWR at the target, live with every sweep
        M.tune_mega = 1; M.tune_f = M.target; M.tune_best = U.res.swr;
        M.swr = M.t_swr;
      }
      // Stars rate the SWR at the target: that's where you'll operate
      if ((U.res.flags & DTM_VALID) && !(U.res.flags & DTM_OPEN) && !M.uncal) M.stars = dt_stars(M.t_swr);   // no stars for rough readings
      if (M.band_hi > M.band_lo) { M.swr_edge_lo = dt_swr_at_freq(M.band_lo); M.swr_edge_hi = dt_swr_at_freq(M.band_hi); }
      int n = sweep_points < DT_CURVE_MAX ? sweep_points : DT_CURVE_MAX;
      for (int i = 0; i < n; i++) M.curve[i] = dt_swr_point(i * (sweep_points - 1) / (n - 1));
      M.curve_n = n;
    }
    break;
  }
  case V_MULTI:
    M.screen = DT_SCR_BANDS; M.title = TR("MULTI-BAND SCAN", "MULTIBAND-SCAN");
    M.tile = dt_multi_tile; M.tile_val = dt_multi_val; M.n_items = U.multi_n;
    M.note = U.multi_busy ? TR("Scanning, one band at a time...", "Messe ein Band nach dem anderen...")
                          : TR("Best SWR in each band. Tap a band to open it.", "Bestes SWR je Band. Band antippen \206ffnet es.");
    dt_set_keys(TR("MENU", "MEN\212"), TR("SCAN", "SCAN"), NULL, TR("OPEN", "\211FFNEN"));
    break;
  case V_BANDS:
    M.screen = DT_SCR_BANDS; M.title = TR("CHOOSE A BAND", "BAND W\210HLEN");
    M.tile = dt_band_tile; M.n_items = DT_BAND_LISTED;
    dt_set_keys(U.band_menu ? TR("MENU", "MEN\212") : TR("BACK", "ZUR\212CK"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("MEASURE", "MESSEN"));
    break;
  case V_OWN: {
    static char span[28];
    char *p = dt_fmt_fixed(span, config2.user_lo / 1e6f, 2);
    p = dt_cat(p, " \x83 "); p = dt_fmt_fixed(p, config2.user_hi / 1e6f, 2); dt_cat(p, " MHz");
    M.screen = DT_SCR_LIST; M.title = TR("OWN RANGE", "EIGENER BEREICH");
    M.items[0].label = TR("Measure", "Messen"); M.items[0].value = span;
    M.items[1].label = TR("Type a new one", "Neu eingeben");
    M.n_items = 2;
    dt_set_keys(TR("BACK", "ZUR\212CK"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("SELECT", "W\210HLEN"));
    break;
  }
  case V_ASKCAL:
    M.screen = DT_SCR_LIST; M.title = dt_bands[dt_band].name;
    M.note = TR("The calibration for this band is missing. Calibrate now?", "F\207r dieses Band fehlt die Kalibrierung. Jetzt kalibrieren?");
    M.key_wide_last = 1;
    dt_set_keys(TR("BACK", "ZUR\212CK"), TR("CALIBRATE", "KALIBRIEREN"), NULL, NULL);
    break;
  case V_CAL_SETUP:
    M.screen = DT_SCR_LIST; M.title = TR("CALIBRATE", "KALIBRIEREN"); M.cal = dt_cal_ok();
    M.items[0].label = TR("All bands", "Alle B\205nder"); M.items[0].value = TR("in one pass", "in einem Rutsch");
    for (int i = 0; i < DT_CAL_PRESETS; i++) M.items[i + 1].value = dt_cal_ranges[i].span;
    M.items[1].label = TR("HF all bands", "HF alle B\205nder"); M.items[2].label = TR("VHF / UHF", "VHF / UHF"); M.items[3].label = TR("LoRa / 33cm", "LoRa / 33cm");
#ifdef DT_V2
#ifdef DT_SV_FV2
    M.items[4].label = TR("1 to 3 GHz", "1 bis 3 GHz");
#else
    M.items[4].label = TR("1 to 6.3 GHz", "1 bis 6,3 GHz");
#endif
#endif
    M.n_items = DT_CAL_PRESETS + 1;
    {                                                // green where it is calibrated, yellow where not: "All bands" only when every part is
      int allgood = 1;
      for (int i = 0; i < DT_CAL_PRESETS; i++) {
        const properties_t *p = get_properties(dt_cal_ranges[i].slot);
        int ok = p && (p->_cal_status & CALSTAT_APPLY) && p->_cal_frequency0 == dt_cal_ranges[i].lo && p->_cal_frequency1 == dt_cal_ranges[i].hi;
        M.items[i + 1].mark = ok ? 1 : 2;
        if (!ok) allgood = 0;
      }
      for (int pos = 0; pos < DT_BAND_LISTED - 1 && allgood; pos++) if (dt_band_cal_slot(dt_band_at(pos)) < 0) allgood = 0;
      M.items[0].mark = allgood ? 1 : 2;
    }
    if (dt_band >= 0) { M.items[DT_CAL_PRESETS + 1].label = TR("This band only", "Nur dieses Band"); M.items[DT_CAL_PRESETS + 1].value = dt_bands[dt_band].name; M.n_items = DT_CAL_PRESETS + 2; }
#ifdef DT_LITEVNA
    M.items[M.n_items].label = TR("Through", "Filter / Durchgang"); M.items[M.n_items].value = TR("filter, loss", "Filter, D\205mpfung"); M.n_items++;
#endif
    M.note = !U.sel ? TR("Attach OPEN, SHORT and LOAD once each. Every band is then calibrated by itself.", "OFFEN, KURZSCHLUSS und DUMMYLOAD je einmal anschrauben. Danach ist jedes Band einzeln kalibriert.")
           : TR("You need the OPEN, SHORT and LOAD from the kit. Takes about a minute, and every band in the range is then ready to measure.", "Du brauchst OFFEN, KURZSCHLUSS, DUMMYLOAD. Dauert etwa eine Minute, danach sind alle B\205nder des Bereichs bereit.");
    dt_set_keys(TR("MENU", "MEN\212"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("START", "START"));
    break;
#ifdef DT_LITEVNA
  case V_CAL_ALL:
    M.screen = DT_SCR_LIST; M.title = TR("ALL BANDS", "ALLE B\210NDER"); M.cal = dt_cal_ok();
    M.items[0].label = TR("Start", "Start"); M.items[0].value = TR("all bands in one pass", "alle B\205nder in einem Rutsch");
    M.items[1].label = TR("Through", "Filter / Durchgang"); M.items[1].value = dt_cal_p2_on ? TR("measure too", "mitmessen") : TR("leave out", "auslassen");
    M.items[1].mark = dt_cal_p2_on ? 1 : 2; M.items[1].value_good = dt_cal_p2_on;
    M.n_items = 2;
    M.note = dt_cal_p2_on ? TR("OPEN, SHORT and LOAD, then a cable from port 1 to port 2 for the thru. About 5 minutes. Tap Through to leave it out.", "OFFEN, KURZSCHLUSS, DUMMYLOAD, zum Schluss ein Kabel von Port 1 zu Port 2 f\207r den Durchgang. Etwa 5 Minuten. Auf Durchgang tippen, um ihn auszulassen.")
                         : TR("OPEN, SHORT and LOAD only. Tap Through to measure the thru too.", "Nur OFFEN, KURZSCHLUSS und DUMMYLOAD. Auf Durchgang tippen, um ihn mitzumessen.");
    dt_set_keys(TR("BACK", "ZUR\212CK"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("START", "START"));
    break;
#endif
  case V_CAL_STEP:
    M.screen = DT_SCR_CAL_STEP; M.cal_name = dt_cal_name;
    M.cal_step = U.cal_step; M.cal_done_mask = U.cal_done; M.cal_warn = U.cal_warn; M.cal_busy = U.cal_busy; M.meas_n = cal_warn_n;
    if (U.cal_range == DT_CAL_ALL && U.cal_seg < dt_cal_segs()) { M.cal_prog = dt_cal_seg_name(U.cal_seg); M.cal_pct = (uint8_t)(U.cal_seg * 100 / dt_cal_segs()); }
    if (dt_cal_p2_k) { M.cal_prog = dt_cal_p2_txt; M.cal_pct = (uint8_t)(dt_cal_p2_k * 100 / P2_RANGES); }
    M.key_wide_last = 1;
    if (U.cal_busy)      dt_set_keys(TR("BACK", "ZUR\212CK"), TR("MEASURING", "MISST..."), NULL, NULL);
    else if (U.cal_warn == 5 || U.cal_warn == 7) dt_set_keys(TR("BACK", "ZUR\212CK"), TR("MEASURE AGAIN", "NEU MESSEN"), NULL, NULL);
    else if (U.cal_warn == 4) dt_set_keys(TR("BACK", "ZUR\212CK"), TR("IGNORE", "TROTZDEM"), TR("REDO OPEN", "NOCHMAL"), NULL);
    else if (U.cal_warn) dt_set_keys(TR("BACK", "ZUR\212CK"), TR("IGNORE", "TROTZDEM"), TR("MEASURE AGAIN", "NEU MESSEN"), NULL);
    else                 dt_set_keys(TR("BACK", "ZUR\212CK"), TR("MEASURE", "MESSEN"), NULL, NULL);
    break;
  case V_CAL_DONE: {
    M.screen = DT_SCR_CAL_DONE; M.title = TR("CALIBRATE", "KALIBRIEREN"); M.cal = 1; M.cal_save_bad = U.cal_save_bad;
    M.cal_name = dt_cal_name; M.cal_lo = cal_frequency0; M.cal_hi = cal_frequency1; M.cal_points = cal_sweep_points;
    int first = -1, last = -1;
    for (int b = 0; U.cal_range != DT_CAL_ALL && b < DT_BAND_USER && M.cal_band_n < 12; b++)
      if (dt_band_lo(b) >= cal_frequency0 && dt_band_hi(b) <= cal_frequency1) {
        M.cal_band_list[M.cal_band_n++] = dt_bands[b].name;
        if (first < 0) first = b;
        last = b;
      }
    static char span[24];
    if (first >= 0) {
      char *p = span;
      for (const char *s = dt_bands[first].name; *s; ) *p++ = *s++;
      if (last != first) { *p++ = ' '; *p++ = '\x83'; *p++ = ' '; for (const char *s = dt_bands[last].name; *s; ) *p++ = *s++; }
      *p = 0;
      M.cal_bands = span;
    } else M.cal_bands = U.cal_range == DT_CAL_ALL ? TR("all", "alle") : "-";
    M.key_wide_last = 1;
    dt_set_keys(TR("MENU", "MEN\212"), TR("REDO", "NEU"), TR("ANTENNA CHECK", "ANT.-PR\212FUNG"), NULL);
    break;
  }
#ifdef DT_LITEVNA
  case V_PORT2:
  case V_PORT2_CAL: p2_model(); break;
  case V_CLOCK: {
    static char v[5][8];
    static const char *const labels[CK_COUNT] = {TR("Day", "Tag"), TR("Month", "Monat"), TR("Year", "Jahr"), TR("Hour", "Stunde"), "Minute", TR("Set the clock", "Uhr stellen")};
    static const uint8_t at[5] = { 2, 1, 0, 3, 4 };
    M.screen = DT_SCR_LIST; M.title = TR("CLOCK", "UHRZEIT");
    for (int i = 0; i < CK_COUNT; i++) M.items[i].label = labels[i];
    for (int i = 0; i < 5; i++) {
      if (i == CK_YEAR) *dt_fmt_uint(v[i], ck_t[0]) = 0; else dt_2(v[i], ck_t[at[i]]);
      M.items[i].value = v[i];
      M.items[i].value_warn = ck_edit && U.sel == i;
    }
    M.n_items = CK_COUNT;
    M.note = U.sel == CK_SAVE ? TR("Seconds start at zero when you set the clock.", "Die Sekunden starten beim Stellen bei null.")
           : ck_edit ? TR("UP and DOWN change the value. OK when done.", "AUF und AB \205ndern den Wert. Fertig mit OK.")
                     : TR("Pick a line, then change it. The computer can set it too: console command time.", "Zeile w\205hlen, dann \205ndern. Geht auch vom PC: Konsolenbefehl time.");
    dt_set_keys(TR("BACK", "ZUR\212CK"), ck_edit ? "+" : TR("UP", "AUF"), ck_edit ? "-" : TR("DOWN", "AB"), ck_edit ? "OK" : TR("SELECT", "W\210HLEN"));
    break;
  }
#endif
#ifdef DT_LITEVNA
  case V_DEVICE: {
    static char tc[12], vb[16], bt[20];
    M.screen = DT_SCR_LIST; M.title = dv_expert ? TR("EXPERTS", "EXPERTEN") : TR("DEVICE & SD CARD", "GER\212T & SD-KARTE");
    static const char *const lab[D_COUNT] = {TR("Back up calibration", "Kalibrierung sichern"), TR("Restore calibration", "Kalibrierung laden"),
      TR("Update from SD", "Update von SD"), TR("Tidy up SD card", "SD aufr\205umen"), TR("At power-on", "Beim Einschalten"), TR("Experts", "Experten"),
      TR("Back up firmware", "Firmware sichern"), TR("Format SD card", "SD formatieren"),
      TR("Clock correction", "Takt-Korrektur"), TR("Battery correction", "Akku-Korrektur")};
    int dsel = U.sel + (dv_expert ? D_X : 0);
    for (int i = 0; i < D_COUNT; i++) M.items[i].label = lab[i];
    bool msg = U.sd_msg != NULL;
    M.items[D_BACKUP].value  = msg && dsel == D_BACKUP ? U.sd_msg : TR("to SD", "auf SD");
    M.items[D_RESTORE].value = U.sd_armed == D_RESTORE + 1 ? TR("press again", "nochmal dr\207cken") : msg && dsel == D_RESTORE ? U.sd_msg : TR("from SD", "von SD");
    M.items[D_DUMP].value    = msg && dsel == D_DUMP ? U.sd_msg : "FLSH....BIN";
    M.items[D_UPDATE].value  = U.sd_armed == D_UPDATE + 1 ? TR("press again", "nochmal dr\207cken") : dv_edit == 2 ? dv_file.lfn
                             : msg && dsel == D_UPDATE ? U.sd_msg : TR("choose file", "Datei w\205hlen");
    M.items[D_CLEAN].value   = U.sd_armed == D_CLEAN + 1 ? TR("again: delete", "nochmal: l\206schen") : msg && dsel == D_CLEAN ? U.sd_msg : TR("pictures, data", "Bilder, Daten");
    M.items[D_FORMAT].value  = U.sd_armed == D_FORMAT + 1 ? TR("again: all gone", "nochmal: alles weg") : msg && dsel == D_FORMAT ? U.sd_msg : "FAT32";
    for (int i = D_RESTORE; i < D_COUNT; i++) M.items[i].value_warn = U.sd_armed == i + 1;
    if (dv_edit == 2 && dv_kind < 0) M.items[D_UPDATE].value_warn = true;
    { char *q = tc; int32_t v = config2.tcxo_ppb; if (v >= 0) *q++ = '+'; q = dt_fmt_fixed(q, v / 1000.0f, 1); dt_cat(q, " ppm"); }
    { char *q = vb; int v = config2.vbat_mv; if (v >= 0) *q++ = '+'; q = dt_fmt_fixed(q, (float)v, 0); q = dt_cat(q, " mV  ");
      q = dt_fmt_fixed(q, adc_vbat_read() / 1000.0f, 2); dt_cat(q, " V"); }
    M.items[D_TCXO].value = tc; M.items[D_TCXO].value_warn = dv_edit && dsel == D_TCXO;
    M.items[D_VBAT].value = vb; M.items[D_VBAT].value_warn = dv_edit && dsel == D_VBAT;
    M.items[D_START].value = config2.start_mode == START_LAST ? TR("last screen", "letzter Bildschirm") : TR("menu", "Men\207");
    { int total, st, w = boot_info(&total, &st); char *q = bt; (void)w;
      if (!total) dt_cat(bt, TR("none", "keine"));
      else { q = dt_fmt_uint(q, (uint32_t)total); q = dt_cat(q, TR("x, stage ", "x, Stufe ")); dt_fmt_uint(q, (uint32_t)st); }
      M.items[D_BOOT].value = bt; M.items[D_BOOT].value_warn = total > 0; }
    M.items[D_EXPERT].value = TR("for pros", "f\207r Profis");
    if (dv_expert) { for (int i = D_X; i < D_COUNT; i++) M.items[i - D_X] = M.items[i]; M.n_items = D_COUNT - D_X; }
    else M.n_items = D_X;
    M.note = dv_edit == 2 ? dv_note : dv_edit ? TR("UP and DOWN change it. OK keeps it, BACK leaves it as it was.", "AUF und AB \205ndern. OK \207bernimmt, ZUR\212CK l\205sst es wie vorher.")
           : dsel == D_EXPERT ? TR("Rarely needed: firmware backup, formatting, clock and battery correction.", "Selten gebraucht: Firmware sichern, Formatieren, Takt- und Akku-Korrektur.")
           : dsel == D_DUMP ? TR("Bootloader, firmware and settings as a file on the card, for a report or a backup.", "Bootloader, Firmware und Einstellungen als Datei auf der Karte, f\207r Fehlerberichte und als Sicherung.")
           : dsel == D_UPDATE ? TR("Firmware files (.BIN) on the card: SimpleVNA, another LiteVNA firmware or a FLSH backup. Each is checked first.", "Firmware-Dateien (.BIN) auf der Karte: SimpleVNA, andere LiteVNA-Firmware oder eine FLSH-Sicherung. Jede wird vorher gepr\207ft.")
           : dsel == D_CLEAN ? TR("Deletes the saved pictures and measurement files. Calibration and firmware files stay.", "L\206scht die gespeicherten Bilder und Messdateien. Kalibrierung und Firmware-Dateien bleiben.")
           : dsel == D_FORMAT ? TR("Erases everything on the card and makes it FAT32 again.", "L\206scht alles auf der Karte und richtet sie neu mit FAT32 ein.")
           : dsel == D_TCXO ? TR("Only if a known frequency reads off: + if the unit reads too low. 0 = as built.", "Nur wenn eine bekannte Frequenz falsch angezeigt wird. 0 = wie gebaut.")
           : dsel == D_VBAT ? TR("Only if the battery reading differs from a meter. 0 = as built.", "Nur wenn die Akkuanzeige von einem Messger\205t abweicht. 0 = wie gebaut.")
           : dsel == D_START ? TR("Last screen: power-on goes back to Antenna Check, Tune or the chart you used last.", "Letzter Bildschirm: nach dem Einschalten geht es dort weiter (Antenne, Abstimmen, Diagramm).")
           : dsel == D_BOOT ? TR("Restarts after a hang since power-on, and how far the start had got. 0 is normal.", "Neustarts nach H\205ngern seit dem Einschalten und bis wohin der Start kam. 0 ist normal.")
           : TR("Calibrations as DTSLOT files on a FAT32 card. Restore puts them back.", "Kalibrierungen als DTSLOT-Dateien auf FAT32-Karte. Laden holt sie zur\207ck.");
    dt_set_keys(TR("BACK", "ZUR\212CK"), dv_edit == 1 ? "+" : TR("UP", "AUF"), dv_edit == 1 ? "-" : TR("DOWN", "AB"), dv_edit ? "OK" : TR("SELECT", "W\210HLEN"));
    break;
  }
  case V_PART: {
    static char rows[8][28]; static char mt[2][28];
    M.screen = DT_SCR_LIST; M.title = TR("PART & MATCH", "BAUTEIL & ANPASSUNG");
    M.sel = 0xFF;
    float f = (float)U.tune_f, w = 2.0f * VNA_PI * f, z0 = dt_port_z(), r = U.tune_r, x = U.tune_x;
    static const char *const lab[8] = {TR("Frequency", "Frequenz"), TR("Impedance", "Impedanz"), "SWR", TR("As series", "Als Serie"),
      TR("As parallel", "Als Parallel"), TR("Quality Q", "G\207te Q"), TR("Match 1", "Anpassung 1"), TR("Match 2", "Anpassung 2")};
    for (int i = 0; i < 8; i++) { M.items[i].label = lab[i]; M.items[i].value = rows[i]; rows[i][0] = 0; }
    { char *q = dt_fmt_freq(rows[0], U.tune_f); *q++ = ' '; dt_cat(q, TR("(step ", "(Schritt ")); q = rows[0] + strlen(rows[0]); q = dt_fmt_freq(q, dt_tune_steps[U.tune_step]); dt_cat(q, ")"); }
    M.n_items = 8;
    bool ok = U.tune_have && U.tune_cal >= 0 && U.tune_swr < 50.0f && r == r && x == x;
    if (ok) {
      char *q = rows[1]; q = dt_fmt_fixed(q, r, r < 100 ? 1 : 0); q = dt_cat(q, x < 0 ? " - j" : " + j"); q = dt_fmt_fixed(q, x < 0 ? -x : x, 1); dt_cat(q, " " OHM);
      dt_fmt_fixed(rows[2], U.tune_swr, 2);
      q = dt_fmt_fixed(rows[3], r, 1); q = dt_cat(q, " " OHM ", "); if (x >= 0) dv_eng(q, x / w, "H"); else dv_eng(q, -1.0f / (w * x), "F");
      float m = r * r + x * x;
      q = dv_eng(rows[4], m / r, OHM); q = dt_cat(q, ", ");
      if (x > 0.001f || x < -0.001f) { float xp = m / x; if (xp > 0) dv_eng(q, xp / w, "H"); else dv_eng(q, -1.0f / (w * xp), "F"); } else dt_cat(q, "--");
      dt_fmt_fixed(rows[5], (x < 0 ? -x : x) / r, 1);
      if (U.tune_swr < 1.05f) { dt_cat(rows[6], TR("already matched", "schon angepasst")); dt_cat(rows[7], "--"); }
      else if (dv_match(r, x, z0, w, mt)) { strcpy(rows[6], mt[0]); strcpy(rows[7], mt[1]); }
      else { dt_cat(rows[6], "--"); dt_cat(rows[7], "--"); }
    } else {
      for (int i = 1; i < 8; i++) dt_cat(rows[i], "--");
      M.items[1].value = U.tune_cal < 0 ? TR("calibrate first", "erst kalibrieren") : !U.tune_have ? TR("measuring...", "misst...") : TR("open / no reading", "offen / kein Wert");
      M.items[1].value_warn = 1;
    }
    M.note = r > z0 ? TR("S = in series, P = across. R above Z0: P at the load, then S towards the radio. Values for this frequency only.",
                         "S = in Reihe, P = parallel. R \207ber Z0: P an die Last, dann S zum Sender. Werte gelten nur f\207r diese Frequenz.")
                    : TR("S = in series, P = across. R below Z0: S at the load, then P towards the radio. Values for this frequency only.",
                         "S = in Reihe, P = parallel. R unter Z0: S an die Last, dann P zum Sender. Werte gelten nur f\207r diese Frequenz.");
    dt_set_keys(TR("BACK", "ZUR\212CK"), TR("STEP", "SCHRITT"), "\x81", "+");
    break;
  }
#endif
  case V_SETTINGS: {
    static char bright[8];
    char *p = dt_fmt_uint(bright, config._brightness); p[0] = '%'; p[1] = 0;
    M.screen = DT_SCR_LIST; M.title = TR("SETTINGS", "EINSTELLUNGEN");
    M.items[S_THEME].label = TR("Theme", "Farbschema");               M.items[S_THEME].value = dt_themes[M.theme].name;
    M.items[S_BRIGHT].label = TR("Brightness", "Helligkeit");         M.items[S_BRIGHT].value = bright;
#ifdef DT_BEEP
    M.items[S_SOUND].label = TR("Tuning tone", "Abstimmton");         M.items[S_SOUND].value = (config._spare & 4) ? TR("Off", "Aus") : TR("On", "Ein");
#endif
#ifdef LV_FAST
    M.items[S_TEMPO].label = TR("Power", "Energie");                  M.items[S_TEMPO].value = (config._spare & 1) ? "Eco" : "Normal";
    if ((config._spare & 1) && config._brightness > 25) M.items[S_BRIGHT].value = "25% (Eco)";
#endif
#ifdef DT_V2
    // The SAA-2N's panel sits the other way round from the H4's: its upright
    // view is the alternative rotation, which the V2 host sets as its default
    M.items[S_SCREEN].label = TR("Screen", "Anzeige");             M.items[S_SCREEN].value = (DT_CFG_FLAGS & DT_FLAG_ROT_ALT) ? TR("Normal", "Normal") : TR("Flipped", "Gedreht");
#else
    M.items[S_SCREEN].label = TR("Screen", "Anzeige");             M.items[S_SCREEN].value = (DT_CFG_FLAGS & DT_FLAG_ROT_ALT) ? TR("Flipped", "Gedreht") : TR("Ports on top", "Anschl. oben");
#endif
    M.items[S_JOG].label = TR("Jog direction", "Tasterrichtung");         M.items[S_JOG].value = (DT_CFG_FLAGS & DT_FLAG_JOG_REV) ? TR("Reversed", "Umgekehrt") : TR("Normal", "Normal");
#if defined(DT_FV2) || defined(DT_SV_FV2)
    M.items[S_TOUCH].label = TR("Touch calibration", "Touch-Kalibrierung");   M.items[S_TOUCH].value = TR("3 crosses", "3 Kreuze");
#else
    M.items[S_TOUCH].label = TR("Touch calibration", "Touch-Kalibrierung");   M.items[S_TOUCH].value = TR("landscape", "Querformat");
#endif
#ifdef DT_LITEVNA
    { static char now[16]; int t[6];
      M.items[S_CLOCK].label = TR("Clock", "Uhrzeit");
      if (lv_clock_get(t) == 1) { char *q = dt_2(now, t[2]); *q++ = '.'; q = dt_2(q, t[1]); *q++ = '.'; *q++ = ' '; q = dt_2(q, t[3]); *q++ = ':'; dt_2(q, t[4]); M.items[S_CLOCK].value = now; }
      else M.items[S_CLOCK].value = TR("not set", "nicht gestellt"); }
    M.items[S_DEVICE].label = TR("Device & SD card", "Ger\205t & SD-Karte");   M.items[S_DEVICE].value = TR("tools", "Werkzeuge");
#else
    M.items[S_BACKUP].label = "Back up to SD";       M.items[S_BACKUP].value = U.sel == S_BACKUP && U.sd_msg ? U.sd_msg : "calibrations";
    M.items[S_RESTORE].label = "Restore from SD";    M.items[S_RESTORE].value = U.sd_armed ? "press again" :
                                                     U.sel == S_RESTORE && U.sd_msg ? U.sd_msg : "replaces slots";
    M.items[S_RESTORE].value_warn = U.sd_armed;
#endif
    M.items[S_REF].label = TR("Reference", "Referenz");             M.items[S_REF].value = (DT_CFG_FLAGS & DT_FLAG_Z75) ? "75 " OHM : "50 " OHM;
    M.items[S_ITU].label = TR("ITU region", "ITU-Region");            M.items[S_ITU].value = dt_itu_name(dt_itu);
#ifdef DT_LITEVNA
    M.items[S_UNIT].label = TR("Length unit", "L\205ngeneinheit");  M.items[S_UNIT].value = DT_METRES ? TR("Metres", "Meter") : TR("Feet", "Fu\213");
    M.items[S_ZL].label = TR("Antenna feed line", "Antennenzuleitung");
    M.items[S_ZL].value = zl_mode == 0 ? TR("not set", "nicht gew\205hlt") : zl_mode == 1 ? TR("direct", "direkt") : zl_mode == 2 ? dt_coax[zl_c()].name : TR("ignored", "ignoriert");
    M.items[S_RL].label = TR("Return loss", "R\207ckflussd\205mpfung");   M.items[S_RL].value = (config._spare & 2) ? TR("with minus", "mit Minus") : TR("positive", "positiv");
#endif
#ifndef DT_LITEVNA                                 // no such choice here, and no room for its row
    { static const char *const gen[3] = {"Si5351", "MS5351", "SWC5351"};
      M.items[S_GEN].label = TR("Generator chip", "Generatorchip");      M.items[S_GEN].value = gen[config._band_mode < 3 ? config._band_mode : 0]; }
#endif
    M.items[S_DFU].label = TR("Firmware update", "Firmware-Update");       
#ifdef DT_SV_FV2
    M.items[S_DFU].value = U.dfu_armed ? TR("press again", "nochmal dr\207cken") : TR("U-disk", "USB-Laufwerk");
#else
    M.items[S_DFU].value = U.dfu_armed ? TR("press again", "nochmal dr\207cken") : TR("DFU mode", "DFU-Modus");
#endif
    M.items[S_DFU].value_warn = U.dfu_armed;
    M.items[S_ABOUT].label = TR("About", "Info");
    M.n_items = S_COUNT;
#ifdef DT_LITEVNA
    M.note = U.sel == S_DEVICE
           ? TR("Calibrations and firmware to and from the card, formatting, clock and battery correction.", "Kalibrierung und Firmware sichern/laden, SD formatieren, Takt- und Akku-Korrektur.")
#else
    M.note = U.sel == S_BACKUP || U.sel == S_RESTORE
           ? "Calibrations go to the card's DIPSTICK folder, one file per slot. Restore puts them back."
#endif
#ifdef LV_FAST
           : U.sel == S_TEMPO ? TR("Eco: slower processor, brightness 25%, saves battery.", "Eco: weniger Takt, Helligkeit 25%, schont den Akku.")
#endif
           : U.sel == S_GEN ? "Must match the H4's oscillator chip (most new ones are MS5351). Wrong = bad readings above 300 MHz."
           : U.sel == S_DFU ? 
#ifdef DT_SV_FV2
           TR("Press twice, then hold the middle key: the unit restarts as a USB drive, copy the firmware file there as update.bin.", "Zweimal dr\207cken und die mittlere Taste halten: das Ger\205t startet als USB-Laufwerk, dort die Firmware als update.bin ablegen.")
#else
           TR("Press twice: the screen goes dark, ready for a new firmware over USB. Switch off and on to cancel.", "Zweimal dr\207cken: Bildschirm wird dunkel, bereit f\207r neue Firmware per USB. Aus/ein bricht ab.")
#endif
           : U.sel == S_REF ? "75 " OHM TR(" for TV coax and 75 ", " f\207r TV-Koax und 75-") OHM TR(" antennas. Calibrate with the usual 50 ", "-Antennen. Wie gewohnt mit 50-") OHM TR(" LOAD.", "-Dummyload kalibrieren.")
           : U.sel == S_ITU ? TR("IARU Region 1 Europe/Africa, 2 Americas, 3 Asia-Pacific. Sets Antenna Check MODE targets and band edges.", "IARU Region 1 Europa/Afrika, 2 Amerika, 3 Asien-Pazifik. Bestimmt Zielfrequenzen und Bandkanten.")
           : U.sel == S_TOUCH ? TR("Use the stylus or a fingernail, not a fingertip. A fingertip gives a rough calibration, and taps then land a little off.", "Stift oder Fingernagel benutzen, keine Fingerkuppe. Sonst wird die Kalibrierung ungenau.")
#if defined(DT_FV2)
           : "CHANGE steps through each setting. Jog direction swaps what the left and right keys do.";
#elif defined(DT_V2)
           : TR("CHANGE steps through each setting. Screen: change it if the picture is upside down.", "\210NDERN schaltet weiter. Anzeige: \205ndern, falls das Bild auf dem Kopf steht.");
#else
           : "CHANGE steps through each setting. Screen: pick Flipped if the picture is upside down with the ports on top.";
#endif
    dt_set_keys(TR("MENU", "MEN\212"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("CHANGE", "\210NDERN"));
    break;
  }
  case V_ABOUT:
    M.screen = DT_SCR_ABOUT; M.title = TR("ABOUT", "INFO");
    M.about_scroll = U.about_scroll;
    M.stamp = U.about_taps >= 5;                     // easter egg: tap the About screen 5 times
#if defined(DT_FV2)
    M.version = dt_fv2_about[0] ? dt_fv2_about : DT_VERSION " \x80 " DT_FV2_NAME DT_FV2_VERSION;
#elif defined(DT_LITEVNA)
    M.version = "Firmware " DT_LITEVNA_VERSION TR(" \x80 " DT_SV_BOARD, " \x80 " DT_SV_BOARD " DE");
#elif defined(DT_V2)
    M.version = DT_VERSION " \x80 V2_2 / SAA-2N port";
#else
    M.version = DT_VERSION " \x80 NanoVNA-D 1.2.52";
#endif
    dt_set_keys(TR("BACK", "ZUR\212CK"), DT_KEY_DOWN, DT_KEY_UP, NULL);
    break;
  case V_TUNE:
    M.screen = DT_SCR_TUNE; M.title = TR("TUNE", "ABSTIMMEN");
    M.cal = U.tune_cal >= 0;
    M.uncal = U.tune_cal < 0;
    for (int b = 0; b < DT_BAND_USER; b++)
      if (U.tune_f >= dt_band_lo(b) && U.tune_f <= dt_band_hi(b)) { M.band = dt_bands[b].name; break; }
    M.tune_f = U.tune_f; M.tune_step = dt_tune_steps[U.tune_step];
    M.tune_mega = tune_mega;
    if (U.tune_have) {
      M.flags = DTM_VALID | (U.tune_swr > 50.0f || U.tune_swr != U.tune_swr ? DTM_OPEN : 0);
      M.swr = U.tune_swr; M.r = U.tune_r; M.x = U.tune_x;
      M.tune_best = U.tune_best;
      if (!(M.flags & DTM_OPEN) && !M.uncal) M.stars = dt_stars(U.tune_swr);
    }
    dt_set_keys(TR("MENU", "MEN\212"), TR("STEP", "SCHRITT"), "\x81", "+");
    M.keys[4] = "FREQ";
    break;
  case V_CHART: {
    static const char *const titles[DT_CHART_COUNT] = {TR("SWR CHART", "SWR-DIAGRAMM"), TR("SMITH CHART", "SMITH-DIAGRAMM"), TR("R + jX CHART", "R + jX DIAGRAMM")};
    M.screen = DT_SCR_CHART; M.title = titles[U.chart];
    M.chart = U.chart;
    M.band = dt_band >= 0 ? dt_bands[dt_band].name : NULL;
    M.cal = dt_cal_state();
    M.f0 = frequency0; M.f1 = frequency1;
    if (dt_band >= 0) { M.band_lo = dt_band_lo(dt_band); M.band_hi = dt_band_hi(dt_band); }
    if (U.have && sweep_points >= 2) {
      int n = DT_CHART_MAX, best = 0;
      float bs = INFINITY;
      for (int i = 0; i < n; i++) {
        int k = i * (sweep_points - 1) / (n - 1);
        float gr, gi, r, x;
        dt_point(k, &gr, &gi, &r, &x);
        float s = dt_swr_point(k);
        if (s < bs) { bs = s; best = i; }
        if (U.chart == DT_CHART_SWR)        { M.ca[i] = s; M.cb[i] = 0; }
        else if (U.chart == DT_CHART_SMITH) { M.ca[i] = gr; M.cb[i] = gi; }
        else                                { M.ca[i] = r; M.cb[i] = x; }
      }
      M.chart_n = n;
      if (!U.mk_set) U.mk = best;                  // until moved, the marker follows the dip
      if (U.mk >= n) U.mk = n - 1;
      M.mk = U.mk;
      int k = U.mk * (sweep_points - 1) / (n - 1);
      float gr, gi;
      dt_point(k, &gr, &gi, &M.r, &M.x);
      M.swr = dt_swr_point(k);
      M.mk_f = getFrequency(k);
    }
    #ifdef DT_LITEVNA
    M.note = !M.cal ? TR("NO CAL: readings are rough", "OHNE KAL: Werte nur grob") : TR("Jog: marker. Hold right: next chart", "Kippen: Marker. Rechts halten: Diagramm");
#else
    M.note = !M.cal ? TR("NO CAL: readings are rough", "OHNE KAL: Werte nur grob") : TR("Jog moves the marker. Push: next chart", "Kippen: Marker. Dr\207cken: n\205chstes Diagramm");
#endif
#ifdef DT_LITEVNA
    dt_set_keys(U.chart_adv ? TR("BACK", "ZUR\212CK") : TR("MENU", "MEN\212"), DT_KEY_DOWN, DT_KEY_UP, "SD");
    M.keys[4] = TR("CHART", "DIAGR.");   // SD: this measurement as S1P file and picture on the card
#else
    dt_set_keys(U.chart_adv ? TR("BACK", "ZUR\212CK") : TR("MENU", "MEN\212"), DT_KEY_DOWN, DT_KEY_UP, TR("CHART", "DIAGR."));
#endif
    break;
  }
  case V_CABLE: {
    // The list previews length from the highlighted cable. Otherwise a saved
    // custom velocity factor wins over the named coax.
    int ci = U.cab_pick ? U.cab_pick_sel : DT_COAX_IDX;
    if (ci < 0 || ci >= DT_COAX_COUNT) ci = 0;
    float vf = dt_coax[ci].vf;
    const char *cname = dt_coax[ci].name;
    if (!U.cab_pick && !U.vf_edit && dt_vf_on()) { vf = dt_vf_hh() / 100.0f; cname = TR("Custom", "Eigen"); }
    M.screen = DT_SCR_CABLE; M.title = U.vf_edit ? TR("CUSTOM VF", "EIGENER VF") : TR("CABLE CHECK", "KABELPR\212FUNG");
    M.cal = dt_any_cal_slot() >= 0;
    M.cab_busy = U.cab_busy; M.cab_nocal = U.cab_nocal;
    M.cab_flags = U.cab.flags;
    M.cab_len = DT_C_MPS * vf * U.cab.delay / 2;
    M.cab_vf = vf; M.cab_coax = cname;
    M.cab_feet = !DT_METRES;
    M.cab_loss_hf = U.cab_loss_hf; M.cab_loss_vhf = U.cab_loss_vhf;
    if (U.cab_band >= 0 && U.cab_loss_band >= 0) {
      M.cab_band = dt_bands[U.cab_band].name; M.cab_loss_band = U.cab_loss_band;
      M.cab_band_hf = dt_band_hi(U.cab_band) < 45000000;
    }
    M.coax_open = U.cab_pick && !U.vf_edit;
    M.coax_n = DT_COAX_COUNT < DT_COAX_LIST_MAX ? DT_COAX_COUNT : DT_COAX_LIST_MAX;
    M.coax_sel = ci;
    for (int i = 0; i < M.coax_n; i++) { M.coax_name[i] = dt_coax[i].name; M.coax_vf[i] = dt_coax[i].vf; }
    M.vf_edit = U.vf_edit; M.vf_n = U.vf_n; M.vf_d0 = U.vf_d0; M.vf_d1 = U.vf_d1;
    M.vf_key = U.vf_key; M.vf_err = U.vf_err;
    if (U.vf_edit)       dt_set_keys(TR("CANCEL", "ABBRUCH"), "OK", NULL, NULL);
    else if (U.cab_pick) dt_set_keys(TR("CANCEL", "ABBRUCH"), TR("CUSTOM", "EIGEN"), TR("SELECT", "W\210HLEN"), NULL);
    else                 dt_set_keys(TR("MENU", "MEN\212"), TR("COAX", "KOAX"), TR("TABLE", "LISTE"), TR("MEASURE", "MESSEN"));
    M.key_wide_last = 1;
    break;
  }
#ifdef DT_LITEVNA
  case V_ZL: {
    static char lv[12];
    int n = 0;
    M.screen = DT_SCR_LIST; M.title = TR("FEED LINE", "ZULEITUNG");
    M.items[n].label = TR("Antenna is", "Antenne h\205ngt");
    M.items[n].value = zl_mode == 0 ? TR("choose", "bitte w\205hlen") : zl_mode == 1 ? TR("direct", "direkt am Ger\205t")
                     : zl_mode == 2 ? TR("remove cable", "Kabel rausrechnen") : TR("ignore cable", "Kabel ignorieren");
    M.items[n].value_warn = zl_mode == 0; n++;
    if (zl_mode == 2) {
      M.items[n].label = TR("Cable", "Kabel"); M.items[n].value = dt_coax[zl_c()].name; n++;
      { char *q = dt_fmt_fixed(lv, zl_len10 / 10.0f, 1); q = dt_cat(q, " m"); (void)q; }
      M.items[n].label = TR("Length", "L\205nge"); M.items[n].value = lv; n++;
      M.items[n].label = TR("Measure length", "L\205nge messen"); M.items[n].value = TR("antenna stays on", "Antenne bleibt dran"); n++;
    }
    M.items[n].label = TR("Continue", "Weiter"); M.items[n].value = ""; n++;
    M.n_items = n;
    M.note = zl_msg[0] ? zl_msg
           : zl_mode == 0 ? TR("A long cable makes the SWR look better than the antenna is. Pick how the antenna is connected.", "Ein langes Kabel macht das SWR besser, als die Antenne ist. Bitte w\205hlen, wie die Antenne h\205ngt.")
           : zl_mode == 2 ? TR("The cable's loss and delay are taken out of every antenna reading.", "Verlust und Laufzeit des Kabels werden aus jeder Antennenmessung herausgerechnet.")
           : zl_mode == 3 ? TR("Readings include the cable: what arrives at the radio.", "Die Messung enth\205lt das Kabel: so viel kommt am Funkger\205t an.")
                          : TR("Readings are the antenna itself.", "Die Messung ist die Antenne selbst (Kalibrierung am Kabelende oder direkt).");
    dt_set_keys(TR("BACK", "ZUR\212CK"), TR("UP", "AUF"), TR("DOWN", "AB"), TR("CHANGE", "\210NDERN"));
    break;
  }
#endif
  case V_COAXT: {
    static char len[12], stepv[12];
    bool feet = !DT_METRES;
    M.screen = DT_SCR_COAXT; M.title = TR("COAX TEST", "KOAX-TEST");
    M.cx_step = U.cx_step; M.cx_busy = U.cx_busy;
    M.cx_unit = feet ? "ft" : "m";
    if (U.cx_len10) { dt_fmt_fixed(len, U.cx_len10 / 10.0f, 1); M.cx_len = len; }
    { static const char *const st[3] = {"0.1", "1", "10"}; char *p = dt_cat(stepv, st[U.cx_lstep % 3]); p = dt_cat(p, " "); dt_cat(p, M.cx_unit); M.cx_stepv = stepv; }
    static const char *const msgs[] = {NULL,
      TR("No reading: calibrate HF all bands first (and VHF/UHF for short cables).", "Keine Messung: erst HF alle B\205nder kalibrieren (kurze Kabel: auch VHF/UHF)."),
      TR("Most of the signal is soaked up at the far end: take the antenna or load off.", "Fernes Ende schluckt fast alles: Antenne oder Last abziehen."),
      TR("Too long for this sweep to measure.", "Zu lang f\207r diese Messung."),
      TR("The far end doesn't read as a short. Check the short and press MEASURE again.", "Fernes Ende ist kein Kurzschluss. Pr\207fen und erneut MESSEN."),
      TR("The far end reads as a short. Open it (if it is open, the cable has a fault) and press MEASURE again.", "Fernes Ende ist kurzgeschlossen. \211ffnen (ist es offen, hat das Kabel einen Fehler) und erneut MESSEN.")};
    M.cx_msg = U.cx_err < 6 ? msgs[U.cx_err] : NULL;
    M.cx_z0 = U.cx_z0; M.cx_delay = U.cx.delay / 2;
    float lm = dt_cx_len_m();
    M.cx_vf = lm > 0 && U.cx.delay > 0 ? 2.0f * lm / (DT_C_MPS * U.cx.delay) : 0;
    if (U.cx_step == 0)      { dt_set_keys(TR("BACK", "ZUR\212CK"), TR("STEP", "SCHRITT"), "\x81", "+"); M.keys[4] = TR("NEXT", "WEITER"); }
    else if (U.cx_step < 3)  { dt_set_keys(TR("BACK", "ZUR\212CK"), TR("MEASURE", "MESSEN"), NULL, NULL); M.key_wide_last = 1; }
    else if (dt_cx_vf_ok())  dt_set_keys(TR("BACK", "ZUR\212CK"), TR("AGAIN", "NEU"), TR("USE VF", "VF NUTZEN"), NULL);
    else                     dt_set_keys(TR("BACK", "ZUR\212CK"), TR("AGAIN", "NEU"), NULL, NULL);
    break;
  }
  case V_CABLE_TBL: {
    static char txt[DT_LOSS_TBL][32];
    float vf_now = dt_vf_on() ? dt_vf_hh() / 100.0f : dt_coax[DT_COAX_IDX].vf;
    float len = DT_C_MPS * vf_now * U.cab.delay / 2;
    bool feet = !DT_METRES;
    bool ok = (U.cab.flags & DT_CABLE_VALID) && !(U.cab.flags & DT_CABLE_LOADED) && !(U.cab.flags & DT_CABLE_ALIAS) && len > 0.5f;
    M.screen = DT_SCR_LIST; M.title = TR("CABLE LOSS", "KABELD\210MPFUNG");
    for (int i = 0; i < DT_LOSS_TBL; i++) {
      M.items[i].label = dt_loss_tbl[i].name;
      if (U.cab_tbl[i] < 0 || !U.cab.flags || (U.cab.flags & DT_CABLE_LOADED)) { M.items[i].value = "-"; continue; }
      char *p = dt_fmt_fixed(txt[i], U.cab_tbl[i], 2); p = dt_cat(p, " dB");
      if (ok) {                                    // per 100 ft / 100 m, from the measured length
        float per = U.cab_tbl[i] * 100.0f / (feet ? len * 3.28084f : len);
        p = dt_cat(p, "  " MDOT "  "); p = dt_fmt_fixed(p, per, per < 10 ? 2 : 1); dt_cat(p, feet ? "/100ft" : "/100m");
      }
      M.items[i].value = txt[i];
      M.items[i].value_warn = U.cab_tbl[i] > 3.0f;   // half the power gone
    }
    M.n_items = DT_LOSS_TBL;
    M.sel = 0xFF;                                  // nothing to select
    dt_set_keys(TR("BACK", "ZUR\212CK"), NULL, NULL, NULL);
    break;
  }
  case V_KEYPAD:
    M.screen = DT_SCR_KEYPAD; M.title = U.kp_target == 2 ? TR("RANGE: FROM", "BEREICH: VON") : U.kp_target == 3 ? TR("RANGE: TO", "BEREICH: BIS") : U.kp_target ? TR("ENTER TARGET", "ZIELFREQUENZ") : TR("ENTER FREQUENCY", "FREQUENZEINGABE");
    M.kp_text = U.kp;
    M.kp_err = U.kp_err;
    if (U.kp_target == 1) dt_set_keys(TR("BACK", "ZUR\212CK"), TR("RESET", "RESET"), "kHz", "MHz");      // RESET: the target back to the MODE's frequency
    else             dt_set_keys(TR("BACK", "ZUR\212CK"), "kHz", "MHz", "GHz");
    break;
  case V_SAVED: {
    static char lbl[DT_SAVED_MAX][20];
    int n = dt_saved_count();
    M.screen = DT_SCR_LIST; M.title = TR("SAVED RESULTS", "MESSWERTSPEICHER");
    for (int i = 0; i < n; i++) {
      const dt_saved_t *r = &DT_SAVED_AREA[i];
      char *p = lbl[i]; *p++ = '#'; p = dt_fmt_uint(p, r->seq); *p++ = ' '; *p++ = ' ';
      strcpy(p, dt_bands[r->band].name);
      M.items[i].label = lbl[i];
      dt_saved_text(dt_multi_txt[i], r);
      M.items[i].value = dt_multi_txt[i];
      M.items[i].stars = dt_stars(r->swr100 / 100.0f);
      M.items[i].value_good = r->swr100 <= 150;
      M.items[i].value_warn = r->swr100 > 200;
    }
    M.n_items = n;
    M.note = n ? TR("COMPARE lays the saved curve under a live sweep of the same band. The newest 10 are kept.", "VERGLEICH legt die Kurve unter die Live-Messung desselben Bandes. Die neuesten 10 bleiben.")
               : TR("Nothing saved yet. In Antenna Check, press SAVE to keep a result to compare against later.", "Noch nichts gespeichert. In der Antennenpr\207fung mit SPEICH. eine Messung sichern.");
    M.key_wide_last = 1;
    if (n) dt_set_keys(TR("MENU", "MEN\212"), U.del_armed ? TR("DELETE?", "SICHER?") : TR("DELETE", "L\211SCHEN"), TR("COMPARE", "VERGLEICH"), NULL);
    else   dt_set_keys(TR("MENU", "MEN\212"), NULL, NULL, NULL);
    break;
  }
  }
}

//------------------------------------------------------------------------------
// Drawing
//------------------------------------------------------------------------------
#ifdef DT_DEBUG
static uint16_t dt_dbg_renders, dt_dbg_flushes, dt_dbg_sweeps, dt_dbg_trace = 3;   // step-log the first 3 renders
#define DT_STEP(...) do { if (dt_dbg_trace) DT_LOG(__VA_ARGS__); } while (0)
#else
#define DT_STEP(...) do {} while (0)
#endif

static void dt_flush(int y, int h, const uint16_t *buf) {
  (void)buf;                       // buf is spi_buffer, which lcd_bulk sends
#ifdef DT_DEBUG
  if (dt_dbg_trace && y == 0) DT_LOG(" flush y0 h%d", h);
  dt_dbg_flushes++;
#endif
  lcd_bulk(0, y, DT_DW, h);   // real pixels (the same as DT_W on the H4)
}

static void dt_build_model(void) {
  dt_build_screen();
#ifdef DT_LITEVNA
  if (dt_toast) M.title = dt_toast;
  { static char hm[8]; int t[6];
    ck_shown = -1;
    if (lv_clock_get(t) == 1) { char *q = dt_2(hm, t[3]); *q++ = ':'; dt_2(q, t[4]); M.clock = hm; ck_shown = (int8_t)t[4]; } }
#endif
}

static void dt_render(void) {
  // DipStick's own drawing memory. (It used to borrow the classic plot's
  // trace_index, but that shrinks with the point count: about 4 KB at 201.)
  // 8020 bytes on the H4; a 64-bit host (the simulator) has bigger primitives
  // (pointers), so it gets the same room for points and text
  static uint32_t dt_gfx_mem[(8020 + (sizeof(void *) - 4) * 2 * 150) / 4];
  DT_STEP("render v%d", U.view);
  dt_gfx_set_memory(dt_gfx_mem, sizeof dt_gfx_mem);
  dt_build_model();
  DT_STEP(" model ok scr%d stars%d", M.screen, M.stars);
  dt_screen_build(&M);
  DT_STEP(" built %d prims ovf%d", dt_gfx_prim_count(), dt_gfx_overflow());
  #ifdef DT_LITEVNA
  dt_gfx_render(0, DT_H, spi_buffer, SPI_BUFFER_SIZE, dt_out ? dt_out : dt_flush);
#else
  dt_gfx_render(0, DT_H, spi_buffer, SPI_BUFFER_SIZE, dt_flush);
#endif
  DT_STEP(" rendered");
#ifdef DT_DEBUG
  dt_dbg_renders++;
  if (dt_dbg_trace) dt_dbg_trace--;
#endif
  U.dirty = false;
}

bool dt_ui_draw(uint16_t redraw) {
#ifdef DT_DEBUG
  { static systime_t last; systime_t now = chVTGetSystemTimeX();
    if (redraw & REDRAW_PLOT) dt_dbg_sweeps++;
    if (now - last > MS2ST(30000)) { last = now;
      DT_LOG("alive act%d v%d sweeps%u renders%u flushes%u", U.active, U.view, dt_dbg_sweeps, dt_dbg_renders, dt_dbg_flushes); } }
#endif
  if (!U.active) return false;
  if (redraw & REDRAW_PLOT) {            // a sweep finished
    dt_analyze(&U.res);
    U.have = true;
    if (U.view == V_CHECK || U.view == V_CHART) U.dirty = true;
    // Save the band picked with the arrows once it has stayed for 5 s, so
    // stepping through several bands is one flash write, not one per press
    if (U.band_save && dt_band >= 0 && chVTGetSystemTimeX() - U.band_time >= MS2ST(5000)) {
      U.band_save = 0;
      if (DT_BAND_NUM != dt_band + 1) { DT_SET_BAND(dt_band + 1); dt_save_config(); }
    }
#ifdef DT_LITEVNA
    if (U.view == V_TUNE && config2.start_mode == START_LAST && config2.tune_f != U.tune_f && chVTGetSystemTimeX() - dv_tune_time >= MS2ST(5000)) dv_remember(V_TUNE);
    if (U.view == V_TUNE || U.view == V_PART) {
#else
    if (U.view == V_TUNE) {
#endif
      dt_tune_read(&U.tune_swr, &U.tune_r, &U.tune_x);
#ifdef DT_BEEP
      if (!(config._spare & 4) && U.view == V_TUNE && U.tune_swr >= 1.0f && U.tune_swr < 50.0f) {   // the better the match, the higher the tone (like the PC program)
        float sq = U.tune_swr * __builtin_sqrtf(U.tune_swr);
        lv_beep((int)(250.0f + 1750.0f / sq), 120);
      }
#endif
      if (U.tune_swr < 50.0f && (!U.tune_best || U.tune_swr < U.tune_best)) U.tune_best = U.tune_swr;
      U.tune_have = 1;
      U.dirty = true;
    }
  }
  if (U.dirty) dt_render();
  return true;
}

//------------------------------------------------------------------------------
// Enter / leave
//------------------------------------------------------------------------------
//------------------------------------------------------------------------------
// Built-in starter calibrations: a range with no calibration at all gets one in
// its preset slot (only if that slot is free). Calibrating the range replaces it.
//------------------------------------------------------------------------------
#ifndef DT_V2
#include "dt_starter.c"

static void dt_install_starters(void) {
  bool any = false;
  for (int k = 0; k < DT_STARTER_COUNT; k++) {
    const dt_starter_t *s = &dt_starters[k];
    const properties_t *p = get_properties(s->slot);
    // A starter from DT-1.02 or earlier had OPEN and SHORT swapped: replace it
    bool stale = p && p->_reserved == DT_CAL_STARTER && p->_cal_data[CAL_SHORT][0][0] != s->e[2][0][0];
    if (!stale && (dt_cal_slot_for(s->f0, s->f1) >= 0 || p != NULL)) continue;
    cal_frequency0 = s->f0;
    cal_frequency1 = s->f1;
    cal_sweep_points = DT_STARTER_POINTS;
    cal_status = CALSTAT_ED | CALSTAT_ES | CALSTAT_ER | CALSTAT_APPLY;
    for (int i = 0; i < DT_STARTER_POINTS; i++) {
      for (int t = 0; t < 3; t++) { cal_data[t][i][0] = s->e[t][i][0]; cal_data[t][i][1] = s->e[t][i][1]; }
      cal_data[CAL_THRU][i][0] = 1; cal_data[CAL_THRU][i][1] = 0;     // ET
      cal_data[CAL_ISOLN][i][0] = 0; cal_data[CAL_ISOLN][i][1] = 0;   // EX
    }
    current_props._reserved = DT_CAL_STARTER;
    caldata_save(s->slot);
    DT_LOG("starter cal -> slot %d", s->slot);
    any = true;
  }
  if (any) { int sl = dt_any_cal_slot(); if (sl >= 0) load_properties(sl); }
}
#endif // !DT_V2

void dt_ui_enter(void) {
  U.active = true;
  dt_apply_rotation();
  dt_go(V_MENU, dt_own_cal() ? M_CHECK : M_CAL);   // first run: point at Calibrate
}

void dt_ui_start(void) {
  DT_LOG("dt start flags %x band %d", DT_CFG_FLAGS, DT_CFG_BAND);
  dt_itu_apply(dt_itu_load());                     // band edges + MODE table for the saved region
  // Once: bring over calibrations from the stock layout (factory or DipStick 0.6)
  if (!(DT_CFG_FLAGS & DT_FLAG_IMPORTED)) {
    DT_CFG_FLAGS |= DT_FLAG_IMPORTED;              // marked first: never retried, even if it fails
    dt_save_config();
    dt_import_old_cal();
  }
  // Nothing calibrated at all: starter calibrations from the card, if there are any
  if (dt_any_cal_slot() < 0) { int n = dt_sd_restore(DT_CAL_FROM_SD); DT_LOG("sd starter %d", n); (void)n; }
#ifndef DT_V2
  // Ranges still with nothing: the built-in starter calibrations
  dt_install_starters();
#endif
  dt_ui_enter();
  // Power up on the last band used, if its calibration is still there
  int b = (int)DT_BAND_NUM - 1;
  if (b >= 0 && b < DT_BAND_COUNT && dt_band_cal_slot(b) >= 0) {
    dt_select_band(b);
#ifndef DT_LITEVNA                                 // here power-on always starts at the main menu
    dt_go(V_CHECK, 0);
#endif
  }
#ifdef DT_LITEVNA
  dv_restore_start();                              // unless Settings > Device says: the last screen
#endif
}

//------------------------------------------------------------------------------
// Calibration wizard
//------------------------------------------------------------------------------
static const uint8_t dt_cal_type[3] = {CAL_OPEN, CAL_SHORT, CAL_LOAD};

static void dt_cal_begin(uint8_t range) {
  freq_t lo, hi;
  U.cal_range = range;
  U.cal_seg = U.cal_ignore = 0;
  if (range == DT_CAL_ALL) {
    int bank;
    brec_newest(&bank);
    U.cal_bank = !bank;                             // the older bank is written
    dt_cal_tag = lv_ms() | 1u;
    memset(dt_cal_sd_mask, 0, sizeof dt_cal_sd_mask);
    { static const uint8_t probe[32] = {0x4B}; dt_cal_sd_on = lv_sd_write("KBPROBE.CAL", probe, sizeof probe) == 0; }   // a card that takes a file
    lo = FREQUENCY_MIN; hi = FREQUENCY_MAX;
    strcpy(dt_cal_name, TR("ALL BANDS", "ALLE B\210NDER"));
  } else if (range < DT_CAL_PRESETS) {
    lo = dt_cal_ranges[range].lo; hi = dt_cal_ranges[range].hi;
    strcpy(dt_cal_name, dt_cal_ranges[range].name);
  } else {
    dt_view_range(dt_band, &lo, &hi);
    strcpy(dt_cal_name, dt_bands[dt_band].name);
  }
  set_sweep_points(SWEEP_POINTS_MAX);
  set_sweep_frequency(ST_START, lo);
  set_sweep_frequency(ST_STOP, hi);
  cal_status = 0;
  U.cal_step = U.cal_done = U.cal_warn = U.cal_busy = 0;
  dt_go(V_CAL_STEP, 0);
}


// What the part just measured on PORT 1 looks like, 0 if it looks right;
// 4 = the SHORT step shows the earlier OPEN was really a LOAD.
// Open and short read 180 degrees apart at every frequency (internal wiring
// shifts both equally), and a load reads far smaller than either.
// How strong the raw signal reads differs from unit to unit and falls off above
// 300 MHz (the generator runs on harmonics), so an OPEN on one unit can read as
// small as a LOAD does on another. With nothing to compare against yet, the
// OPEN step is never judged alone: the SHORT step compares the two (issue #45).
// Did the right part go on? Judged from the raw readings, by shape and not by size, so it holds on
// every band and on units with a weak signal (issue #45 showed that size alone does not):
//  - a real OPEN and SHORT are close to equal and opposite, so |o + s| is small next to |o - s|
//    (0.05 to 0.2 measured on an H4 from 1.5 MHz to 1 GHz; 0.8 or more with a LOAD in either place);
//  - a real LOAD sits well away from both (0.4 to 0.5 of the distance between them, measured).
// The OPEN step cannot be judged alone; a wrong part there shows up at the SHORT step.
// Between a clear pair (0.4 or less) and a clear wrong part (over 0.9) the SHORT step says nothing:
// a weak 2.8" H near 1 GHz read a correct pair as high as 0.58 (issue #72, measured on Lite, same
// rule), while another unit reads a LOAD at the OPEN step as low as 0.59. The LOAD step settles it:
// a LOAD that reads the same as the OPEN step did means one of the two was the wrong part.
static uint8_t dt_cal_check(uint8_t step) {
  int n = sweep_points, votes_load = 0, votes_open = 0, votes_short = 0, votes_open_load = 0, judged = 0;
  if (step == 0) return 0;
  for (int i = 0; i < n; i++) {
    const float *o = cal_data[CAL_OPEN][i], *s = cal_data[CAL_SHORT][i], *l = cal_data[CAL_LOAD][i];
    judged++;
    if (step == 1) {
      float sum2 = (o[0] + s[0]) * (o[0] + s[0]) + (o[1] + s[1]) * (o[1] + s[1]);
      float dif2 = (o[0] - s[0]) * (o[0] - s[0]) + (o[1] - s[1]) * (o[1] - s[1]);
      if (sum2 <= 0.81f * dif2) continue;                              // |o + s| <= 0.9 |o - s|: not clearly wrong
      float mo2 = o[0] * o[0] + o[1] * o[1], ms2 = s[0] * s[0] + s[1] * s[1];
      if (s[0] * o[0] + s[1] * o[1] > 0 && mo2 < 4 * ms2 && ms2 < 4 * mo2) votes_open++;   // the same part twice
      else if (ms2 < mo2) votes_load++;                                // this step read far smaller: a load
      else votes_open_load++;                                          // the OPEN step read far smaller
    } else {
      float span2 = (o[0] - s[0]) * (o[0] - s[0]) + (o[1] - s[1]) * (o[1] - s[1]);
      float dopen = (l[0] - o[0]) * (l[0] - o[0]) + (l[1] - o[1]) * (l[1] - o[1]);
      float dshort = (l[0] - s[0]) * (l[0] - s[0]) + (l[1] - s[1]) * (l[1] - s[1]);
      if (dopen < dshort) {                                            // within a quarter of the way: that part again
        if (dopen < 0.0625f * span2) {
          float sum2 = (o[0] + s[0]) * (o[0] + s[0]) + (o[1] + s[1]) * (o[1] + s[1]);
          if (sum2 <= 0.16f * span2) votes_open++;                     // OPEN and SHORT were a clear pair: this is the OPEN again
          else votes_open_load++;                                      // not clear which of the two was wrong
        }
      }
      else if (dshort < 0.0625f * span2) votes_short++;
    }
  }
  int half = judged / 2;
  if (!judged) return 0;
  if (step == 2 && votes_open + votes_open_load > half) return votes_open_load > votes_open ? 4 : 1;
  if (votes_open_load > half) return 4;
  if (votes_load > half) return 3;
  if (votes_open > half) return 1;
  if (votes_short > half) return 2;
  return 0;
}

// Where the readings of a segment lie in flash, taken with part p (0 open, 1 short, 2 load)
static uint32_t dt_cal_seg_addr(int band, int p, int n) {
  return band < 0 ? STAGE_ADDR(-1 - band, p) : BREC_ADDR(U.cal_bank, dt_brec_of(band)) + sizeof(brec_t) + (uint32_t)(p * n * 8);
}
static void dt_cal_seg_load(int band, int parts, int n) {
  for (int p = 0; p < parts; p++) memcpy(cal_data[dt_cal_type[p]], (const void *)dt_cal_seg_addr(band, p, n), (uint32_t)n * 8);
}
// Keep the reading just taken. A sector written before is erased first, with the parts before this one put back
static bool dt_cal_seg_store(int band, int step, int n) {
  uint32_t len = (uint32_t)n * 8, a = dt_cal_seg_addr(band, step, n);
  int from = step;
  if (!flash_blank(a, len) || (band >= 0 && !step)) {
    if (!lv_flash_erase(a & ~(LV_FLASH_SECTOR - 1), LV_FLASH_SECTOR)) return false;
    if (band >= 0) from = 0;
  }
  for (int p = from; p <= step; p++)
    if (!lv_flash_write(dt_cal_seg_addr(band, p, n), cal_data[dt_cal_type[p]], len)) return false;
  return true;
}
static int dt_sd_backup(void);
static bool dt_cal_all_save(void) {
  freq_t lo, hi;
  int n, bank, segs = dt_cal_segs();
  uint32_t seq = brec_newest(&bank) + 1;
  bool good = true;
  memset(sd_hdr_ok, 0, sizeof sd_hdr_ok);        // this pass replaces what was on the card
  for (int k = 0; k < segs; k++) {                 // the bands first, the whole range last
    int b = dt_cal_seg((k + STAGE_WIDE) % segs, &lo, &hi, &n);
    set_sweep_points(n);
    set_sweep_frequency(ST_START, lo);
    set_sweep_frequency(ST_STOP, hi);
    if (b > DT_BAND_USER) {                        // card only: the header stays in RAM and in KBHDR.CAL
      int k = b - DT_BAND_USER - 1;
      sd_hdr[k] = (brec_t){BREC_MAGIC, frequency0, frequency1, frequency0, frequency1, CALSTAT_LOAD | CALSTAT_OPEN | CALSTAT_SHORT | CALSTAT_APPLY,
                           (uint16_t)n, (uint16_t)n, 0, 1, seq, dt_cal_tag, 0};
      sd_hdr_ok[k] = dt_cal_sd_mask[BREC_COUNT + k] == 7;
      if (!sd_hdr_ok[k]) good = false;
    } else if (b >= 0) {
      int i = dt_brec_of(b);
      int fine = dt_cal_sd_mask[i] == 7 ? dt_cal_sd_n(frequency0, frequency1, n) : n;   // all three parts are on the card
      brec_t h = {BREC_MAGIC, frequency0, frequency1, frequency0, frequency1, CALSTAT_LOAD | CALSTAT_OPEN | CALSTAT_SHORT | CALSTAT_APPLY,
                  (uint16_t)n, (uint16_t)n, 0, (uint8_t)(fine > n ? (fine - 1) / (n - 1) : 0), seq, fine > n ? dt_cal_tag : 0, 0};
      h.checksum = brec_sum(&h, (const void *)dt_cal_seg_addr(b, 0, n));
      if (!lv_flash_write(BREC_ADDR(U.cal_bank, i), &h, sizeof h) || !brec_at(U.cal_bank, i)) good = false;
    } else {
      dt_cal_seg_load(b, 3, n);
      cal_frequency0 = frequency0; cal_frequency1 = frequency1; cal_sweep_points = sweep_points;
      cal_status = CALSTAT_LOAD | CALSTAT_OPEN | CALSTAT_SHORT;
      cal_done();
      current_props._reserved = 0;
      if (caldata_save(-1 - b) != 0 || !caldata_verify(-1 - b)) good = false;
    }
  }
  sdhdr_save();                                  // the card's list of its bands (nothing happens without a card)
  return good;
}

#ifdef DT_LITEVNA
// the three parts (open, short, load) also for the six through ranges, kept on the card until the thru comes
static void dt_cal_p2_std(int step) {
  for (int r = 0; r < P2_RANGES; r++) {
    U.cal_busy = 1;
    dt_p2_progress(TR("THRU RANGE", "DURCHGANG-BEREICH"), r + 1);
    if (p2_all_std(r, step) != 0) { dt_cal_p2_on = 0; dt_toast = TR("THRU LEFT OUT", "DURCHGANG AUSGELASSEN"); break; }
  }
  dt_cal_p2_k = 0; U.cal_busy = 0;
  set_sweep_points(SWEEP_POINTS_MAX); set_sweep_frequency(ST_START, FREQUENCY_MIN); set_sweep_frequency(ST_STOP, FREQUENCY_MAX);
}
#endif
static void dt_cal_advance(void) {
  U.cal_warn = 0;
#ifdef DT_LITEVNA
  if (U.cal_range == DT_CAL_ALL && dt_cal_p2_on) dt_cal_p2_std(U.cal_step);
#endif
  U.cal_seg = U.cal_ignore = 0;
  U.cal_done |= 1 << U.cal_step;
  if (U.cal_step < 2) { U.cal_step++; U.dirty = true; return; }
  if (U.cal_range == DT_CAL_ALL) {
    U.cal_save_bad = !dt_cal_all_save();
    if (!U.cal_save_bad) dt_sd_backup();           // a copy on the card, if there is one; without a card nothing is said
    if (U.cal_save_bad) DT_LOG("cal save all did not verify%s", "");
#ifdef DT_LITEVNA
    if (dt_cal_p2_on && !U.cal_save_bad) { p2_hold = p2_hold_req = 0; p2_open(); p2_step_no = 3; p2_err = 0; dt_p2_after_all = 1; dt_go(V_PORT2_CAL, 0); return; }
#endif
    dt_go(V_CAL_DONE, 0);
    return;
  }
  // All three done: compute and save
  cal_done();
  dt_cal_repair();                           // spikes where the generator changes mode
#ifdef DT_V2
  int slot = U.cal_range < DT_CAL_PRESETS ? dt_cal_ranges[U.cal_range].slot : DT_CAL_BAND_SLOT;
#else
  int slot = U.cal_range < DT_CAL_PRESETS ? dt_cal_ranges[U.cal_range].slot : 3 + (dt_band & 3);
#endif
  current_props._reserved = 0;               // a new calibration is never "imported"
  U.cal_save_bad = caldata_save(slot) != 0 || !caldata_verify(slot);
  if (U.cal_save_bad) DT_LOG("cal save %d did not verify", slot);
  else brec_drop(cal_frequency0, cal_frequency1);
  dt_go(V_CAL_DONE, 0);
}

// The SHORT step showed the OPEN was really a LOAD: back to step 1
static void dt_cal_redo_open(void) {
  U.cal_step = 0; U.cal_done = 0; U.cal_warn = 0; U.cal_seg = U.cal_ignore = 0;
  U.dirty = true;
}

static void dt_touch_wait_up(void);
static void dt_touch_to_portrait(int lx, int ly, int *x, int *y);
static void dt_back(void);
// BACK touched while the pass runs? Anything else is let go and the segment measured again
static bool dt_cal_all_stop(void) {
  int lx, ly, x, y;
  bool back = false;
  if (touch_check() != EVT_TOUCH_NONE) {
    touch_position(&lx, &ly);
    dt_touch_to_portrait(lx, ly, &x, &y);
    back = y >= DT_KEYS_Y && dt_key_at(&M, x) == 0;
    dt_touch_wait_up();
  }
  while (lv_keys()) chThdSleepMilliseconds(10);
  operation_requested = 0;
  return back;
}

static void dt_cal_measure_all(void) {
  int step = U.cal_step, type = dt_cal_type[step], segs = dt_cal_segs();
  uint32_t t0 = lv_ms();
  uint16_t failed = 0, doubt = 0;
  uint32_t total = 0;
  U.cal_seg = 0; U.cal_busy = 1; U.cal_warn = 0;
  dt_touch_wait_up();                              // the tap that started it
  while (lv_keys()) chThdSleepMilliseconds(10);
  operation_requested = 0;
  while (U.cal_seg < segs) {
    freq_t lo, hi;
    int n, b = dt_cal_seg(U.cal_seg, &lo, &hi, &n);
    int nsd = b >= 0 ? dt_cal_sd_n(lo, hi, n) : n;     // measured finer for the card, kept coarser in flash
    dt_render();
    set_sweep_points(nsd);
    set_sweep_frequency(ST_START, lo);
    set_sweep_frequency(ST_STOP, hi);
    bool stopped = false;
    for (int tries = 0; tries < 3; tries++) {      // one bad moment must not cost the whole pass
      sweep_stopped = false; sweep_stoppable = true;
      cal_collect(type);
      sweep_stoppable = false;
      stopped = sweep_stopped;
      if (stopped || (!sweep_failed && !sweep_doubt)) break;
    }
    if (stopped) {
      if (!dt_cal_all_stop()) continue;
      U.cal_busy = 0; last_button = 0;
      dt_back();
      return;
    }
    failed += sweep_failed; doubt += sweep_doubt; total += (uint32_t)nsd;
    if (b > DT_BAND_USER) {                        // a band that lives on the card only: nothing goes to flash
      int rec = dt_brec_of(b);
      if (!step) dt_cal_sd_mask[rec] = 0;
      if (ksd_write(rec, step, dt_cal_tag, lo, hi, nsd, cal_data[type])) { U.cal_warn = 5; failed = (uint16_t)n; break; }
      dt_cal_sd_mask[rec] |= (uint8_t)(1 << step);
      U.cal_seg++;
      continue;
    }
    if (nsd != n) {                                // the fine readings go to the card, then every stride-th point stays for flash
      int rec = dt_brec_of(b), stride = (nsd - 1) / (n - 1);
      if (!step) dt_cal_sd_mask[rec] = 0;
      if (!ksd_write(rec, step, dt_cal_tag, lo, hi, nsd, cal_data[type])) dt_cal_sd_mask[rec] |= (uint8_t)(1 << step);
      for (int k = 1; k < n; k++) { cal_data[type][k][0] = cal_data[type][k * stride][0]; cal_data[type][k][1] = cal_data[type][k * stride][1]; }
    }
    dt_cal_seg_load(b, step, n);                   // the parts before this one, to compare with
    if (!U.cal_seg && step == 2) {                 // a LOAD reads far below an OPEN (about 0.16 against 1): this one reads like an open end
      float sum = 0;
      for (int i = 0; i < n; i++) sum += sqrtf(cal_data[CAL_LOAD][i][0] * cal_data[CAL_LOAD][i][0] + cal_data[CAL_LOAD][i][1] * cal_data[CAL_LOAD][i][1]);
      if (sum / n > 0.5f) { U.cal_warn = 7; break; }          // never stored, and not to be waved through
    }
    if (!U.cal_seg && !U.cal_ignore && (U.cal_warn = dt_cal_check(step)) != 0) break;
    if (!dt_cal_seg_store(b, step, n)) { U.cal_warn = 5; failed = (uint16_t)n; break; }
    U.cal_seg++;
  }
  U.cal_busy = 0;
  last_button = 0;
  cal_pass_ms = lv_ms() - t0;
  sweep_failed = failed; sweep_doubt = doubt;
  cal_warn_n = failed ? failed : doubt;
  // over all bands a few doubtful points are normal (weak reference at the top of the range): one in twenty is not
  if (!U.cal_warn) U.cal_warn = failed ? 5 : doubt * 20u > total ? 6 : 0;
  if (!U.cal_warn) dt_cal_advance();
  U.dirty = true;
}
// The warning is waved through: on with the pass, or with the next part if the pass was complete
static void dt_cal_go_on(void) {
  if (U.cal_range == DT_CAL_ALL && U.cal_seg < dt_cal_segs()) { U.cal_ignore = 1; dt_cal_measure_all(); }
  else dt_cal_advance();
}

static void dt_cal_measure(void) {
  if (U.cal_range == DT_CAL_ALL) { U.cal_ignore = 0; dt_cal_measure_all(); return; }
  U.cal_busy = 1; U.cal_warn = 0;
  dt_render();                                     // show "measuring" first
  last_button = 0;
  cal_collect(dt_cal_type[U.cal_step]);
  U.cal_busy = 0;
  U.cal_warn = dt_cal_check(U.cal_step);
#ifdef DT_LITEVNA
  if (sweep_failed) U.cal_warn = 5;                 // never stored
  else if (!U.cal_warn && sweep_doubt) U.cal_warn = 6;
#endif
  if (!U.cal_warn) dt_cal_advance();
  U.dirty = true;
}

//------------------------------------------------------------------------------
// Multi-band scan: each band of the group, with its own saved calibration
//------------------------------------------------------------------------------
static const char *dt_multi_val(int pos, int *level) {   // 1 good, 2 fine, 3 high, 4 bad, 0 none
  *level = 0;
  switch (U.multi_state[pos]) {
    case 1: {
      float s = U.multi_swr[pos];
      if (!(s < 5.0f)) { *level = 4; return TR("HIGH", "HOCH"); }
      *level = s <= 1.5f ? 1 : s <= 2.0f ? 2 : s <= 3.0f ? 3 : 4;
      static char t[8];                                // drawn at once, so one buffer does
      dt_fmt_fixed(t, s, 2);
      return t;
    }
    case 2: *level = 3; return TR("no cal", "ohne Kal");
    case 3: return "...";
    default: return "-";
  }
}
static void dt_multi_reset(void) {
  U.multi_n = DT_MULTI_N;
  for (int i = 0; i < U.multi_n; i++) U.multi_state[i] = 0;
}

//------------------------------------------------------------------------------
// Cable Check: sweep with the HF calibration (long cables, loss at 28 MHz), with
// the VHF/UHF one for short cables (finer) and loss at 146 MHz, and with the
// LoRa one, when there is one, for loss at 868 and 915 MHz
//------------------------------------------------------------------------------
// Loss at every table band, and the band in use, that this sweep covers
static void dt_cable_losses(void) {
  for (int i = 0; i < DT_LOSS_TBL; i++)
    if (dt_loss_tbl[i].f >= frequency0 && dt_loss_tbl[i].f <= frequency1) U.cab_tbl[i] = dt_cable_loss_at(dt_loss_tbl[i].f);
  if (dt_band >= 0) {
    freq_t f = dt_band_center(dt_band);
    if (f >= frequency0 && f <= frequency1) { U.cab_loss_band = dt_cable_loss_at(f); U.cab_band = dt_band; }
  }
}

static void dt_cable_measure(void) {
  int sa = dt_cal_slot_for(3000000, 28000000), sb = dt_cal_slot_for(50000000, 200000000);
  int sc = dt_cal_slot_for(860000000, 930000000);
  if (sc == sa || sc == sb) sc = -1;              // already swept
  U.cab.flags = 0; U.cab_loss_hf = U.cab_loss_vhf = U.cab_loss_band = -1; U.cab_band = -1;
  for (int i = 0; i < DT_LOSS_TBL; i++) U.cab_tbl[i] = -1;
  U.cab_nocal = sa < 0 && sb < 0 && sc < 0;
  if (U.cab_nocal) { U.dirty = true; return; }
  U.cab_busy = 1;
  dt_render();
  dt_cable_t a = {0}, b = {0}, c = {0};
  if (sa >= 0) {
    load_properties(sa);
    dt_sweep_now(cal_frequency0, cal_frequency1, SWEEP_POINTS_MAX);
    dt_cable_analyze(&a, 3600000, 28000000);
    if (!(a.flags & DT_CABLE_LOADED)) { U.cab_loss_hf = a.loss_hi; dt_cable_losses(); }
  }
  float len_a = DT_C_MPS * 0.66f * a.delay / 2;
  if (sb >= 0) {
    load_properties(sb);
    dt_sweep_now(cal_frequency0, cal_frequency1, SWEEP_POINTS_MAX);
    dt_cable_analyze(&b, 50000000, 146000000);
    if (!(b.flags & DT_CABLE_LOADED)) { U.cab_loss_vhf = b.loss_hi; dt_cable_losses(); }
  }
  if (sc >= 0) {                                  // LoRa: loss only (too fine to follow long cables)
    load_properties(sc);
    dt_sweep_now(cal_frequency0, cal_frequency1, SWEEP_POINTS_MAX);
    dt_cable_analyze(&c, 868000000, 915000000);
    if (!(c.flags & DT_CABLE_LOADED)) dt_cable_losses();
  }
  // Short cables: the VHF sweep turns the phase further, so it is finer.
  // Long ones: only the HF sweep can follow the phase without skipping turns.
  bool a_ok = (a.flags & DT_CABLE_VALID) && !(a.flags & DT_CABLE_ALIAS);
  bool b_ok = (b.flags & DT_CABLE_VALID) && !(b.flags & DT_CABLE_ALIAS);
  U.cab = b_ok && (!a_ok || len_a < 15.0f) ? b : a_ok ? a : (a.flags ? a : b.flags ? b : c);
  U.cab_busy = 0;
  last_button = 0;
  if (dt_band >= 0) dt_select_band(dt_band);
  else { int sl = dt_any_cal_slot(); if (sl >= 0) load_properties(sl); }
  U.dirty = true;
  DT_LOG("cable flags %x delay %d ps", U.cab.flags, (int)(U.cab.delay * 1e12f));
}

static void dt_vf_clear(void) {
  DT_CFG_FLAGS &= (uint8_t)~(DT_FLAG_VF_CUSTOM | DT_FLAG_VF_B4);
  DT_CFG_BAND &= (uint8_t)~DT_BAND_VF_MASK;
}

static void dt_vf_save(int hh) {
  if (hh < 0) hh = 0;
  if (hh > 99) hh = 99;
  DT_CFG_THEME = (uint8_t)((DT_CFG_THEME & 0x0F) | ((hh & 0x0F) << 4));
  if (hh & 0x10) DT_CFG_FLAGS |= DT_FLAG_VF_B4; else DT_CFG_FLAGS &= (uint8_t)~DT_FLAG_VF_B4;
  DT_CFG_FLAGS |= DT_FLAG_VF_CUSTOM;
  uint8_t band = (uint8_t)(DT_CFG_BAND & (uint8_t)~DT_BAND_VF_MASK);
  if (hh & 0x20) band |= 0x20;
  if (hh & 0x40) band |= 0x40;
  DT_CFG_BAND = band;
  dt_save_config();
}

static void dt_coax_set(int c) {
  if (c < 0 || c >= DT_COAX_COUNT) return;
  if (!dt_vf_on() && c == DT_COAX_IDX) return;
  dt_vf_clear();
  DT_CFG_THEME = (uint8_t)((DT_CFG_THEME & 0x0F) | (c << 4));
  dt_save_config();
}

static void dt_coax_open(void) {
  if (U.cab_busy) return;
  U.cab_pick = 1;
  U.vf_edit = 0;
  U.cab_pick_sel = dt_vf_on() ? 0 : DT_COAX_IDX;   // the saved nibble is not a cable while custom is on
  U.dirty = true;
}

static void dt_coax_close(void) {
  U.cab_pick = 0;
  U.dirty = true;
}

static void dt_coax_choose(int c) {
  U.cab_pick = 0;
  U.vf_edit = 0;
  dt_coax_set(c);
  U.dirty = true;
}

// Custom velocity factor: the box shows a fixed "0." and two blank digits.
static void dt_vf_open(void) {
  U.vf_edit = 1;
  U.vf_n = 0;
  U.vf_d0 = 0;
  U.vf_d1 = 0;
  U.vf_key = 0;
  U.vf_err = 0;
  U.dirty = true;
}

static void dt_vf_digit(int d) {
  U.vf_err = 0;
  if (U.vf_n >= 2) return;                 // both digits are in: backspace first
  if (U.vf_n == 0) U.vf_d0 = (uint8_t)d;
  else U.vf_d1 = (uint8_t)d;
  U.vf_n++;
  U.dirty = true;
}

static void dt_vf_bs(void) {
  U.vf_err = 0;
  if (U.vf_n > 0) U.vf_n--;
  U.dirty = true;
}

static void dt_vf_commit(void) {
  if (U.vf_n == 0) {                       // nothing typed: keep the cable already chosen
    U.vf_edit = 0;
    U.cab_pick = 0;
    U.vf_err = 0;
    U.dirty = true;
    return;
  }
  if (U.vf_n < 2) { U.vf_err = 1; U.dirty = true; return; }
  if (U.vf_d0 * 10 + U.vf_d1 < DT_VF_MIN) { U.vf_err = 2; U.dirty = true; return; }   // no real coax is that slow
  dt_vf_save(U.vf_d0 * 10 + U.vf_d1);
  U.vf_edit = 0;
  U.cab_pick = 0;
  U.vf_err = 0;
  U.dirty = true;
}

// Keypad order: 1 2 3 / 4 5 6 / 7 8 9 / backspace 0 OK
static void dt_vf_fire(int key) {
  static const int8_t act[12] = {1, 2, 3, 4, 5, 6, 7, 8, 9, -1, 0, -2};
  if (key < 0 || key > 11) return;
  U.vf_key = (uint8_t)key;
  int v = act[key];
  if (v >= 0) dt_vf_digit(v);
  else if (v == -1) dt_vf_bs();
  else dt_vf_commit();
}

static void dt_vf_nudge(int dir) {
  int hh = dt_vf_hh() + (dir > 0 ? 1 : -1);
  if (hh < DT_VF_MIN || hh > 99 || hh == dt_vf_hh()) { U.dirty = true; return; }
  dt_vf_save(hh);
  U.dirty = true;
}

static void dt_multi_scan(void) {
  int loaded = -1;
  dt_multi_reset();
  U.multi_busy = 1;
  for (int i = 0; i < U.multi_n; i++) {
    int b = dt_band_at(i), slot = dt_band_cal_slot(b);
    if (slot < 0) { U.multi_state[i] = 2; continue; }
    U.multi_state[i] = 3;
    dt_render();
    if (slot != loaded) { load_properties(slot); loaded = slot; }
    dt_sweep_now(dt_band_lo(b), dt_band_hi(b), 51);
    float smin = INFINITY;
    for (int k = 0; k < sweep_points; k++) {
      float s = dt_swr_point(k);
      if (s < smin) smin = s;
    }
    U.multi_swr[i] = smin;
    U.multi_state[i] = 1;
  }
  U.multi_busy = 0;
  last_button = 0;
  // Back to the band in use, if any, so Antenna Check carries on where it was
  if (dt_band >= 0) dt_select_band(dt_band);
  U.dirty = true;
}

//------------------------------------------------------------------------------
// Actions
//------------------------------------------------------------------------------
static int dt_list_len(void) {
  switch (U.view) {
    case V_MENU:      return M_COUNT;
    case V_ADV:       return A_COUNT;
    case V_MULTI:     return U.multi_n;
    case V_BANDS:     return DT_BAND_LISTED;
    case V_OWN:       return 2;
#ifdef DT_LITEVNA
    case V_CAL_SETUP: return (dt_band >= 0 ? DT_CAL_PRESETS + 2 : DT_CAL_PRESETS + 1) + 1;
    case V_CAL_ALL:   return 2;
#else
    case V_CAL_SETUP: return dt_band >= 0 ? DT_CAL_PRESETS + 2 : DT_CAL_PRESETS + 1;
#endif
    case V_SETTINGS:  return S_COUNT;
#ifdef DT_LITEVNA
    case V_ZL:        return zl_mode == 2 ? 5 : 2;
    case V_CLOCK:     return CK_COUNT;
    case V_DEVICE:    return dv_expert ? D_COUNT - D_X : D_X;
#endif
    case V_SAVED:     return dt_saved_count();
  }
  return 0;
}

//------------------------------------------------------------------------------
// Coax Test (measurement shared with DipStick Lite, in dt_analyzer.c)
//------------------------------------------------------------------------------
#define DT_CX_NOCAL   1
#define DT_CX_LOADED  2
#define DT_CX_LONG    3
#define DT_CX_NOSHORT 4
#define DT_CX_SHORTED 5
static const int16_t dt_cx_steps[3] = {1, 10, 100};   // 0.1, 1, 10 ft or m

static float dt_cx_len_m(void) {
  float v = U.cx_len10 / 10.0f;
  return DT_METRES ? v : v / 3.28084f;
}
static void dt_cx_restore(void) {
  U.cx_busy = 0;
  last_button = 0;
  if (dt_band >= 0) dt_select_band(dt_band);
  else { int sl = dt_any_cal_slot(); if (sl >= 0) load_properties(sl); }
  U.dirty = true;
}
static void dt_cx_open(void) {
  U.cx_busy = 1; U.cx_err = 0;
  dt_render();
  if (dt_coaxtest_open(&U.cx) < 0 || !(U.cx.flags & DT_CABLE_VALID)) U.cx_err = DT_CX_NOCAL;
  else if (U.cx.flags & DT_CABLE_LOADED) U.cx_err = DT_CX_LOADED;
  else if (U.cx.flags & DT_CABLE_ALIAS) U.cx_err = DT_CX_LONG;
  else if (U.cx.flags & DT_CABLE_SHORT) U.cx_err = DT_CX_SHORTED;
  else U.cx_step = 2;
  dt_cx_restore();
}
static void dt_cx_short(void) {
  U.cx_busy = 1; U.cx_err = 0;
  dt_render();
  dt_cable_t c;
  float z = dt_coaxtest_z0(&c);
  if (z < 0) U.cx_err = DT_CX_NOSHORT;
  else { U.cx_z0 = z; U.cx_step = 3; }
  dt_cx_restore();
}
// A measured VF that Cable Check can keep (0.30 to 0.99)
static bool dt_cx_vf_ok(void) {
  float lm = dt_cx_len_m();
  if (lm <= 0 || U.cx.delay <= 0 || U.cx_step != 3) return false;
  int hh = (int)(200.0f * lm / (DT_C_MPS * U.cx.delay) + 0.5f);
  return hh >= DT_VF_MIN && hh <= 99;
}
static void dt_cx_use_vf(void) {
  float lm = dt_cx_len_m();
  if (lm <= 0 || U.cx.delay <= 0) return;
  int hh = (int)(200.0f * lm / (DT_C_MPS * U.cx.delay) + 0.5f);
  if (hh < DT_VF_MIN || hh > 99) return;
  dt_vf_save(hh);
  dt_go(V_CABLE, 0);
}

// The band list, on the band in use
static void dt_bands_open(bool menu) {
  U.band_menu = menu;
  dt_go(V_BANDS, dt_band >= 0 ? dt_band_pos(dt_band) : 0);
}

static void dt_back(void) {
  switch (U.view) {
    case V_MENU:      dt_go(V_CHECK, 0); break;
    case V_CHECK:     dt_go(V_MENU, M_CHECK); break;
    case V_MULTI:     dt_go(V_MENU, M_MULTI); break;
    case V_BANDS:     if (U.band_menu) dt_go(V_MENU, M_CHECK); else dt_go(V_CHECK, 0); break;
    case V_OWN:       dt_go(V_BANDS, DT_BAND_LISTED - 1); break;
    case V_ASKCAL:    dt_go(V_BANDS, dt_band_pos(dt_band)); break;
    case V_CAL_SETUP: dt_go(V_MENU, M_CAL); break;
#ifdef DT_LITEVNA
    case V_CAL_ALL:   dt_go(V_CAL_SETUP, 0); break;
#endif
    case V_CAL_STEP:  dt_go(V_CAL_SETUP, U.cal_range == DT_CAL_ALL ? 0 : U.cal_range + 1); break;
    case V_CAL_DONE:  dt_go(V_MENU, M_CHECK); break;
    case V_SETTINGS:  dt_go(V_MENU, M_SETTINGS); break;
#ifdef DT_LITEVNA
    case V_ZL:        dt_go(V_MENU, zl_then); break;
#endif
    case V_ABOUT:     dt_go(V_SETTINGS, S_ABOUT); break;
#ifdef DT_LITEVNA
    case V_CLOCK:     if (ck_edit) { ck_edit = 0; U.dirty = true; } else dt_go(V_SETTINGS, S_CLOCK); break;
#endif
    case V_SAVED:     dt_go(V_MENU, M_SAVED); break;
    case V_TUNE:      dt_go(V_CHECK, 0); break;
    case V_KEYPAD:    if (U.kp_target > 1) dt_go(V_BANDS, DT_BAND_LISTED - 1); else dt_go(U.kp_target ? V_CHECK : V_TUNE, 0); break;
    case V_CHART:                                  // back to the menu it was opened from
      if (U.chart_adv) dt_go(V_ADV, U.chart == DT_CHART_RX ? A_RX : A_SMITH);
      else             dt_go(V_MENU, M_SWR);
      break;
    case V_ADV:       dt_go(V_MENU, M_ADV); break;
#ifdef DT_LITEVNA
    case V_PORT2:     dt_go(V_ADV, p2_mode == 1 ? A_FILTER : p2_mode == 2 ? A_CHOKE : A_PORT2); break;
    case V_DEVICE:    dv_back(); break;
    case V_PART:      dt_go(V_ADV, A_PART); break;
    case V_PORT2_CAL: if (dt_p2_after_all) { dt_p2_after_all = 0; dt_go(V_CAL_DONE, 0); } else dt_go(V_CAL_SETUP, 0); break;
#endif
    case V_CABLE:
      if (U.vf_edit) { U.vf_edit = 0; U.vf_err = 0; U.dirty = true; break; }
      if (U.cab_pick) { dt_coax_close(); break; }
      dt_go(V_MENU, M_CABLE); break;
    case V_CABLE_TBL: dt_go(V_CABLE, 0); break;
    case V_HELP:      dt_go(U.help_from, U.help_sel); break;
    case V_COAXT:
      if (U.cx_step == 1 || U.cx_step == 2) { U.cx_step--; U.cx_err = 0; U.dirty = true; break; }
      dt_go(V_ADV, A_COAXT); break;
  }
}

// SWR, Smith or R/X chart of the band in use (pick one first if there is none)
static void dt_chart_open(int chart) {
  U.chart = chart; U.mk_set = 0;
  if (dt_band < 0) { dt_bands_open(true); return; }
  dt_select_band(dt_band);
  U.have = false;
  dt_go(V_CHART, 0);
}

static void dt_open_check(void) {
#ifdef DT_LITEVNA
  U.have = false;                                  // what is there was measured for something else
#endif
  if (dt_band >= 0) dt_select_band(dt_band);       // reloads the best calibration for the band
  else dt_enter();
  dt_go(V_CHECK, 0);
}

static void dt_open_band(int b) {
  U.cmp_seq = 0;
#ifdef DT_LITEVNA
  U.have = false;                                  // old band's sweep is not this band's
#endif
  if (dt_band_cal_slot(b) < 0) {                   // no calibration covers it: offer one
    dt_band = b;
    dt_go(V_ASKCAL, 0);
  } else {
    dt_select_band(b);
    dt_go(V_CHECK, 0);
  }
  if (DT_BAND_NUM != b + 1) { DT_SET_BAND(b + 1); dt_save_config(); }   // power up on this band next time
}

// BAND up / down on Antenna Check: the next band of the list above or below this one.
// A band with no calibration still opens, showing NO CAL and a CAL key.
static int dt_band_step_target(int dir) {
  if (dt_band < 0 || dt_band == DT_BAND_USER) return -1;
  int pos = dt_band_pos(dt_band) + (dir > 0 ? 1 : -1);
  return pos < 0 || pos >= DT_BAND_LISTED - 1 ? -1 : dt_band_at(pos);
}

static void dt_band_step(int dir) {
  int b = dt_band_step_target(dir);
  if (b < 0) return;                               // already at the end
  U.cmp_seq = 0;
  U.have = false;                                  // old band's sweep is not this band's
  dt_select_band(b);
  U.band_save = 1;                                 // remembered for power-up once it has settled
  U.band_time = chVTGetSystemTimeX();
  U.dirty = true;
}

// Antenna Check on a saved result's band, with the saved curve under the live one
static void dt_saved_compare(int i) {
  if (i >= dt_saved_count()) return;
  const dt_saved_t *r = &DT_SAVED_AREA[i];
  dt_open_band(r->band);
  if (U.view == V_CHECK) U.cmp_seq = r->seq;      // not when the band still needs calibrating
}

//------------------------------------------------------------------------------
// SD card: every calibration slot as DIPSTICK/SLOTn.CAL (the same format as the
// NanoVNA-D's SAVE CAL, so stock firmware can load them too). The card's file
// buffers live in spi_buffer, so nothing is drawn while a file is open.
//------------------------------------------------------------------------------
#ifdef __USE_SD_CARD__
static void dt_sd_name(char *n, int id) { strcpy(n, "DIPSTICK/SLOT0.CAL"); n[13] = '0' + id; }

// Returns the number of slots written, or -1 with no card
static int dt_sd_backup(void) {
  char name[20];
  if (f_mount(fs_volume, "", 1) != FR_OK) return -1;
  f_mkdir("DIPSTICK");                             // fine if it is already there
  int n = 0;
  for (int id = 0; id < SAVEAREA_MAX; id++) {
    const properties_t *p = get_properties(id);
    dt_sd_name(name, id);
    if (!p) { f_unlink(name); continue; }          // empty slot: no stale file
    UINT w = 0;
    if (f_open(fs_file, name, FA_CREATE_ALWAYS | FA_WRITE) != FR_OK) continue;
    f_write(fs_file, p, sizeof(properties_t), &w);
    if (f_close(fs_file) == FR_OK && w == sizeof(properties_t)) n++;
  }
  DT_LOG("sd backup %d", n);
  return n;
}

// Each valid DIPSTICK/SLOTn.CAL goes back into slot n; mark != 0 labels them.
// Returns the number restored, or -1 with no card
static int dt_sd_restore(uint8_t mark) {
  char name[20];
  if (f_mount(fs_volume, "", 1) != FR_OK) return -1;
  int n = 0;
  for (int id = 0; id < SAVEAREA_MAX; id++) {
    UINT r = 0;
    dt_sd_name(name, id);
    if (f_open(fs_file, name, FA_READ) != FR_OK) continue;
    bool ok = f_size(fs_file) == sizeof(properties_t) &&
              f_read(fs_file, &current_props, sizeof(properties_t), &r) == FR_OK && r == sizeof(properties_t);
    f_close(fs_file);
    ok = ok && current_props.magic == PROPERTIES_MAGIC &&
         dt_old_checksum((const uint32_t *)&current_props, sizeof(properties_t) - 4) == current_props.checksum &&
         (current_props._cal_status & CALSTAT_APPLY) && current_props._cal_sweep_points >= 2 &&
         current_props._cal_sweep_points <= SWEEP_POINTS_MAX;
    DT_LOG("sd restore %d: %s", id, ok ? "ok" : "skip");
    if (!ok) continue;
    if (mark) current_props._reserved = mark;
    caldata_save(id);
    n++;
  }
  // Back to a calibration that matches what is on screen
  if (dt_band >= 0) dt_select_band(dt_band);
  else { int sl = dt_any_cal_slot(); if (sl >= 0) load_properties(sl); }
  return n;
}
#elif defined(DT_LITEVNA)
// Each calibration slot as DTSLOTn.CAL in the card's root (this port's own format)
static void dt_sd_name(char *n, int id) { strcpy(n, "DTSLOT0.CAL"); n[6] = '0' + id; }
// Each band's own calibration, four to a file: DTBAND0.CAL to DTBAND6.CAL (read through the drawing buffer)
#ifndef DT_SD_PERFILE
#define DT_SD_PERFILE   4
#endif
#define DT_SD_BANDFILES ((BREC_COUNT + DT_SD_PERFILE - 1) / DT_SD_PERFILE)
static void dt_sd_band_name(char *n, int f) { strcpy(n, "DTBAND0.CAL"); n[6] = '0' + f; }
static uint32_t dt_sd_band_len(int f) {
  int left = BREC_COUNT - f * DT_SD_PERFILE;
  return (uint32_t)(left < DT_SD_PERFILE ? left : DT_SD_PERFILE) * LV_FLASH_SECTOR;
}
_Static_assert(DT_SD_PERFILE * LV_FLASH_SECTOR <= (2u * SPI_BUFFER_SIZE), "one file's records");

// Returns the number of calibrations written, or a negative card error
static int dt_sd_backup(void) {
  char name[16];
  int n = 0;
  for (int id = 0; id < SAVEAREA_MAX; id++) {
    const properties_t *p = get_properties(id);
    if (!p) continue;
    dt_sd_name(name, id);
    int e = lv_sd_write(name, p, sizeof(properties_t));
    if (e) return e;
    n++;
  }
  int bank;
  if (!brec_newest(&bank)) return n;                // no band calibrated by itself
  for (int f = 0; f < DT_SD_BANDFILES; f++) {
    dt_sd_band_name(name, f);
    int e = lv_sd_write(name, (const void *)BREC_ADDR(bank, f * DT_SD_PERFILE), dt_sd_band_len(f));
    if (e) return e;
  }
  return n + 1;
}

// Each valid file goes back into its slot. Returns the number restored, or a negative card error
static int dt_sd_restore(uint8_t mark) {
  char name[16];
  int n = 0, err = 0;
  (void)mark;
  for (int id = 0; id < SAVEAREA_MAX; id++) {
    dt_sd_name(name, id);
    int e = lv_sd_read(name, &current_props, sizeof(properties_t));
    if (e == -1 || e == -2) { err = e; break; }     // no card, or one that cannot be read
    if (e) continue;
    if (current_props.magic != LV_CALMAGIC ||
        current_props.checksum != checksum(&current_props, offsetof(properties_t, checksum)) ||
        !(current_props._cal_status & CALSTAT_APPLY) || current_props._cal_sweep_points < 2 ||
        current_props._cal_sweep_points > SWEEP_POINTS_MAX) continue;
    if (caldata_save(id) == 0) n++;
  }
  int bank, bands = 0;
  uint32_t seq = brec_newest(&bank) + 1;
  bank = !bank;
  for (int f = 0; f < DT_SD_BANDFILES && !err; f++) {
    dt_sd_band_name(name, f);
    uint8_t *sd_recs = (uint8_t *)spi_buffer;        // nothing is drawn meanwhile
    if (lv_sd_read(name, sd_recs, dt_sd_band_len(f))) continue;
    for (int j = 0; j < DT_SD_PERFILE && f * DT_SD_PERFILE + j < BREC_COUNT; j++) {
      brec_t *r = (brec_t *)(sd_recs + j * LV_FLASH_SECTOR);
      if (r->magic != BREC_MAGIC || r->_cal_sweep_points < 2 || r->_cal_sweep_points > BREC_POINTS || r->checksum != brec_sum(r, r + 1)) continue;
      r->seq = seq;
      r->checksum = brec_sum(r, r + 1);
      uint32_t a = BREC_ADDR(bank, f * DT_SD_PERFILE + j);
      if (lv_flash_erase(a, LV_FLASH_SECTOR) && lv_flash_write(a, r, LV_FLASH_SECTOR)) bands++;
    }
  }
  if (bands) n++;
  // Back to a calibration that matches what is on screen, or none
  cal_status = 0;
  if (dt_band >= 0) dt_select_band(dt_band);
  else { int sl = dt_any_cal_slot(); if (sl >= 0) load_properties(sl); }
  return err ? err : n;
}
#else
static int dt_sd_backup(void) { return -1; }
static int dt_sd_restore(uint8_t mark) { (void)mark; return -1; }
#endif

static void dt_sd_result(int n, const char *what) {
  static char msg[16];
#ifdef DT_LITEVNA
  if (n < 0) { U.sd_msg = n == -1 ? TR("no card", "keine Karte") : n == -2 ? TR("not FAT32", "nicht FAT32") : TR("card error", "Kartenfehler"); return; }
#else
  if (n < 0) { U.sd_msg = TR("no card", "keine SD"); return; }
#endif
  char *p = dt_fmt_uint(msg, n); strcpy(p, what);
  U.sd_msg = msg;
}

//------------------------------------------------------------------------------
// Tune mode
//------------------------------------------------------------------------------
static void dt_tune_apply(void) {
#ifdef DT_LITEVNA
  dv_tune_time = chVTGetSystemTimeX();
#endif
  U.tune_cal = dt_tune_set(U.tune_f);
  U.tune_have = 0; U.tune_best = 0;               // a new frequency starts a new best
  U.dirty = true;
}

static void dt_tune_open(void) {
  freq_t f = 14200000;
  if (dt_band >= 0) {
    f = dt_target_freq ? dt_target_freq : dt_band_center(dt_band);
    if (U.have && (U.res.flags & DTM_VALID) && !(U.res.flags & DTM_OPEN) &&
        U.res.f_dip >= frequency0 && U.res.f_dip <= frequency1) f = U.res.f_dip;   // start at the dip
  }
  U.tune_step = f >= 100000000 ? 3 : 2;            // 100 kHz on VHF and up, else 10 kHz
  freq_t st = dt_tune_steps[U.tune_step];
  U.tune_f = (f + st / 2) / st * st;
  dt_enter();
  dt_tune_reset();
  dt_tune_apply();
  dt_go(V_TUNE, 0);
}

static void dt_tune_move(int dir) {
  freq_t st = dt_tune_steps[U.tune_step], f = U.tune_f;
  if (dir > 0 && f + st <= FREQUENCY_MAX) f += st;
  if (dir < 0 && f >= FREQUENCY_MIN + st) f -= st;
  if (f != U.tune_f) { U.tune_f = f; dt_tune_apply(); }
}

// Back to a full sweep: the band in use, or the first calibration
static void dt_tune_leave(void) {
#ifdef DT_LITEVNA
  U.have = false;
#endif
  set_sweep_points(SWEEP_POINTS_MAX);
  if (dt_band >= 0) dt_select_band(dt_band);
  else { int s = dt_any_cal_slot(); if (s >= 0) load_properties(s); }
}

// Frequency keypad: digits and one decimal point, then kHz or MHz
static void dt_kp_open(void) {
  U.kp[0] = 0; U.kp_err = NULL; U.kp_target = 0;
  dt_go(V_KEYPAD, 0);
}
// The same keypad from Antenna Check: the typed frequency becomes the TARGET (issue #68)
static void dt_kp_open_target(void) {
  U.kp[0] = 0; U.kp_err = NULL; U.kp_target = 1;
  dt_go(V_KEYPAD, 0);
}

// ... and for the band list's own range: first its lower end, then its upper
static void dt_kp_open_own(uint8_t end) {
  U.kp[0] = 0; U.kp_err = NULL; U.kp_target = end;
  dt_go(V_KEYPAD, 0);
}

static void dt_kp_press(char c) {
  int n = strlen(U.kp);
  U.kp_err = NULL;
  if (c == '<') { if (n) U.kp[n - 1] = 0; }
  else if (c == '.' ? !strchr(U.kp, '.') && n < DT_KP_LEN : n < DT_KP_LEN) { U.kp[n] = c; U.kp[n + 1] = 0; }
  U.dirty = true;
}

// Typed text times unit (1000, 1000000 or 1000000000) in Hz; 0 if empty, above the limit if too big
static freq_t dt_kp_value(uint32_t unit) {
  uint64_t whole = 0, frac = 0, div = 1;
  bool point = false, digits = false;
  for (const char *s = U.kp; *s; s++) {
    if (*s == '.') { point = true; continue; }
    digits = true;
    if (!point) whole = whole * 10 + (*s - '0');
    else if (div < 1000000) { frac = frac * 10 + (*s - '0'); div *= 10; }
    if (whole > 100000000ULL) return FREQUENCY_MAX + 1;   // far too big: "too high", not "too low"
  }
  if (!digits) return 0;
  uint64_t hz = whole * unit + frac * unit / div;
  return (freq_t)hz;
}

static void dt_kp_enter(uint32_t unit) {
  freq_t f = dt_kp_value(unit);
  if (U.kp_target > 1) {
    if (f < DT_KP_MIN) U.kp_err = TR("50 kHz or more", "Ab 50 kHz");
    else if (f > FREQUENCY_MAX) U.kp_err = TR("Too high for this unit", "Zu hoch f\207r dieses Ger\205t");
    else if (U.kp_target == 3 && f <= U.own_lo) U.kp_err = TR("Must be above the start", "Muss h\206her als der Anfang sein");
    if (U.kp_err) { U.dirty = true; return; }
    if (U.kp_target == 2) { U.own_lo = f; dt_kp_open_own(3); return; }
    config2.user_lo = U.own_lo; config2.user_hi = f;
    config2_save();
    dt_open_band(DT_BAND_USER);
    return;
  }
  if (U.kp_target) {                               // Antenna Check's TARGET: anywhere in the sweep on screen
    if (!U.kp[0]) { dt_go(V_CHECK, 0); return; }   // nothing typed: back unchanged
    if (f < frequency0 || f > frequency1) { U.kp_err = TR("Outside this band's sweep", "Au\213erhalb des Messbereichs"); U.dirty = true; return; }
    dt_target_freq = f;
    dt_go(V_CHECK, 0);
    return;
  }
  if (!U.kp[0]) { dt_go(V_TUNE, 0); return; }      // nothing typed: back unchanged
  if (f < DT_KP_MIN || f > FREQUENCY_MAX) {
#ifdef DT_V2
    #ifdef DT_LITEVNA
    U.kp_err = f && f < DT_KP_MIN ? TR("Too low: 50 kHz or more", "Zu niedrig: ab 50 kHz") : TR("Too high for this unit", "Zu hoch f\207r dieses Ger\205t");
#else
    U.kp_err = f && f < DT_KP_MIN ? TR("Too low: 10 kHz or more", "Zu niedrig: ab 10 kHz") : TR("Too high for this unit", "Zu hoch f\207r dieses Ger\205t");
#endif
#else
    U.kp_err = f && f < DT_KP_MIN ? TR("Too low: 10 kHz or more", "Zu niedrig: ab 10 kHz") : TR("Too high for the H4", "Zu hoch f\207r den H4");
#endif
    U.dirty = true;
    return;
  }
  U.tune_f = f;
  while (U.tune_step > 0 && dt_tune_steps[U.tune_step] > f / 10) U.tune_step--;   // a step that fits
  dt_go(V_TUNE, 0);
  dt_tune_apply();
}

// Wait until nothing touches the screen
static void dt_touch_wait_up(void) {
  while (touch_check() != EVT_TOUCH_NONE) chThdSleepMilliseconds(10);
}
// After a tap has been handled. A console command waiting for this thread ends the wait: with a
// touch sent over USB, the `release` that lifts it may be queued behind that command (issue #93).
// Nothing acts on a touch that is still down, only on a new press, so leaving early is safe.
// For the same reason the wait gives up after 2 seconds: a panel that reads pressed for good
// (stuck, or squeezed by its case) no longer freezes the screen, and the jog keeps working
// (suggested by Specter242, pull request #37).
#define DT_TOUCH_WAIT_TICKS 200   // x 10 ms
static void dt_touch_wait_up_or_cmd(void) {
  for (int t = 0; t < DT_TOUCH_WAIT_TICKS && touch_check() != EVT_TOUCH_NONE && !dt_console_waiting(); t++)
    chThdSleepMilliseconds(10);
}

static void dt_touch_calibrate(void) {
  // Started by a tap, the finger is still on the row: let it lift first, or the
  // routine takes that same tap as its first point and shows only the second
  // (issue #19)
  dt_touch_wait_up();
  ui_touch_cal_exec();    // turns the screen to landscape and back (ui.c)
}

#ifdef DT_LITEVNA
// Settings > Device & SD card: SELECT on a row
// The file shown under Update from SD: what it is, in the note under the list
static void dv_fw_check(void) {
  U.sd_armed = 0; U.sd_msg = NULL;
  dv_ver[0] = 0;
  dv_kind = lv_fw_check(&dv_file, dv_ver);
  char *q = dv_note;
  if (dv_nfiles > 1) { q = dt_fmt_uint(q, (uint32_t)(dv_fi + 1)); q = dt_cat(q, TR(" of ", " von ")); q = dt_fmt_uint(q, (uint32_t)dv_nfiles); q = dt_cat(q, ": "); }
  if (dv_kind == LV_FW_SIMPLE) q = dt_cat(q, "SimpleVNA");
  else if (dv_kind == LV_FW_OTHER) q = dt_cat(q, TR("Other LiteVNA firmware", "Andere LiteVNA-Firmware"));
  else if (dv_kind == LV_FW_BACKUP) q = dt_cat(q, TR("Backup, its firmware", "Sicherung, daraus die Firmware"));
  else { q = dt_cat(q, TR("Not usable: ", "Nicht verwendbar: ")); dt_cat(q, dv_err(dv_kind)); return; }
  if (dv_ver[0]) { q = dt_cat(q, " "); q = dt_cat(q, dv_ver); }
  dt_cat(q, dv_kind == LV_FW_OTHER
    ? TR(". Back to SimpleVNA only if it can update from SD itself, else with the PC. OK twice installs it.", ". Zur\207ck zu SimpleVNA nur, wenn sie selbst von SD updaten kann, sonst per PC. 2x OK spielt sie auf.")
    : TR(". OK twice installs it. Battery charged, do not switch off.", ". 2x OK spielt sie auf. Akku laden, nicht ausschalten."));
}
static void dv_fw_open(void) {
  int n = lv_fw_pick(0, &dv_file);
  if (n <= 0) { U.sd_msg = dv_err(n < 0 ? n : -11); return; }
  dv_nfiles = (int8_t)n; dv_fi = 0; dv_edit = 2;
  dv_fw_check();
}
#define DV_SEL (U.sel + (dv_expert ? D_X : 0))
static void dv_select(void) {
  int r = DV_SEL;
  if (r == D_EXPERT) { dv_expert = 1; U.sel = 0; U.sd_msg = NULL; U.sd_armed = 0; U.dirty = true; return; }
  if (r == D_UPDATE) {                             // choose a file, then OK twice
    if (dv_edit != 2) { U.sd_msg = NULL; dv_fw_open(); U.dirty = true; return; }
    if (dv_kind < 0) return;
    if (U.sd_armed != D_UPDATE + 1) { U.sd_armed = D_UPDATE + 1; U.dirty = true; return; }
    U.sd_armed = 0; dv_edit = 0;
    dv_begin(TR("Update from SD", "Update von SD"));
    int e = lv_fw_install(&dv_file, dv_progress);   // comes back only if it could not start
    U.sd_msg = dv_err(e);
    request_to_redraw(REDRAW_ALL);
    U.dirty = true;
    return;
  }
  if (r == D_RESTORE || r == D_FORMAT || r == D_CLEAN) {           // these ask first: press again
    if (U.sd_armed != r + 1) { U.sd_armed = (uint8_t)(r + 1); U.sd_msg = NULL; U.dirty = true; return; }
  }
  U.sd_armed = 0; U.sd_msg = NULL;
  static char name[13];
  int e;
  switch (r) {
    case D_BACKUP:  dt_sd_result(dt_sd_backup(), TR(" saved", " gesichert")); break;
    case D_RESTORE: dt_sd_result(dt_sd_restore(0), TR(" restored", " geladen")); break;
    case D_DUMP:
      dv_begin(TR("Backing up firmware", "Firmware sichern"));
      e = lv_fw_dump(name, dv_progress);
      U.sd_msg = e ? dv_err(e) : name;
      request_to_redraw(REDRAW_ALL);
      break;
    case D_CLEAN: {
      int c = lv_sd_clean();
      if (c < 0) U.sd_msg = dv_err(c);
      else { static char cm[24]; char *q = dt_fmt_uint(cm, (uint32_t)c); dt_cat(q, TR(" deleted", " gel\206scht")); U.sd_msg = cm; }
      break;
    }
    case D_FORMAT:
      dv_begin(TR("Formatting SD card", "SD-Karte formatieren"));
      e = lv_sd_format(dv_progress);
      U.sd_msg = e ? dv_err(e) : TR("done", "fertig");
      request_to_redraw(REDRAW_ALL);
      break;
    case D_TCXO: case D_VBAT:
      if (!dv_edit) { dv_edit = 1; dv_old = r == D_TCXO ? config2.tcxo_ppb : config2.vbat_mv; }
      else { dv_edit = 0; config2_save(); }
      break;
    case D_START:
      config2.start_mode = config2.start_mode == START_LAST ? START_MENU : START_LAST;
      config2.last_view = LAST_NONE;
      config2_save();
      break;
  }
  U.dirty = true;
}
// UP/DOWN while a correction row is being changed: 0.1 ppm or 10 mV a step, used at once
static void dv_step(int d) {
  if (dv_edit == 2) {                              // the next or the previous file
    dv_fi = (int8_t)((dv_fi + (d > 0 ? 1 : -1) + dv_nfiles) % dv_nfiles);
    int n = lv_fw_pick(dv_fi, &dv_file);
    if (n <= 0) { dv_edit = 0; U.sd_msg = dv_err(n < 0 ? n : -11); U.dirty = true; return; }
    if (dv_fi >= n) { dv_fi = 0; lv_fw_pick(0, &dv_file); }
    dv_nfiles = (int8_t)(n > 99 ? 99 : n);
    dv_fw_check();
    U.dirty = true;
    return;
  }
  if (DV_SEL == D_TCXO) {
    int32_t v = config2.tcxo_ppb + d * 100;
    config2.tcxo_ppb = v > 50000 ? 50000 : v < -50000 ? -50000 : v;
  } else {
    int v = config2.vbat_mv + d * 10;
    config2.vbat_mv = (int16_t)(v > 500 ? 500 : v < -500 ? -500 : v);
  }
  config2_apply();
  if (DV_SEL == D_TCXO) dt_tune_reset();           // the next sweep is tuned afresh
  U.dirty = true;
}
static void dv_back(void) {
  if (dv_edit == 2) { dv_edit = 0; U.sd_armed = 0; U.dirty = true; return; }
  if (dv_edit) {                                   // leave the value as it was
    if (DV_SEL == D_TCXO) config2.tcxo_ppb = dv_old; else config2.vbat_mv = (int16_t)dv_old;
    config2_apply();
    dv_edit = 0; U.dirty = true;
    return;
  }
  if (dv_expert) { dv_expert = 0; U.sel = D_EXPERT; U.sd_msg = NULL; U.sd_armed = 0; U.dirty = true; return; }   // back to the list
  dt_go(V_SETTINGS, S_DEVICE);
}
// Advanced > Part & Match: Tune Mode's live reading at one frequency, worked out as parts
static void dv_part_open(void) {
  dt_tune_open();
  U.view = V_PART; U.sel = 0; U.dirty = true;
}
// "At power-on: last screen": remember where the user is (only then, to spare the flash)
static void dv_remember(uint8_t view) {
  if (config2.start_mode != START_LAST) return;
  uint8_t v = view == V_CHECK ? LAST_CHECK : view == V_TUNE ? LAST_TUNE : view == V_CHART ? LAST_CHART : LAST_NONE;
  if (v == LAST_NONE) return;
  if (v == config2.last_view && (v != LAST_CHART || config2.last_chart == U.chart) && (v != LAST_TUNE || config2.tune_f == U.tune_f)) return;
  config2.last_view = v; config2.last_chart = U.chart; if (v == LAST_TUNE) config2.tune_f = U.tune_f;
  config2_save();
}
static void dt_chart_open(int chart);
static void dv_restore_start(void) {
  if (config2.start_mode != START_LAST) return;
  if (config2.last_view == LAST_CHECK && dt_band >= 0 && dt_band_cal_slot(dt_band) >= 0) dt_go(V_CHECK, 0);
  else if (config2.last_view == LAST_TUNE && config2.tune_f >= FREQUENCY_MIN && config2.tune_f <= FREQUENCY_MAX) {
    dt_tune_open();
    U.tune_f = config2.tune_f; dt_tune_apply();
  } else if (config2.last_view == LAST_CHART && dt_band >= 0) { U.chart_adv = config2.last_chart != DT_CHART_SWR; dt_chart_open(config2.last_chart % DT_CHART_COUNT); }
}
#endif

#ifdef DT_LITEVNA
static void dt_select(void);
static void dt_zl_measure(void) {
  static const char m_run[] = "...";
  strcpy(zl_msg, TR("Measuring, about half a minute ...", "Messe, etwa eine halbe Minute ..."));
  U.dirty = true; dt_render();
  dt_cable_measure();
  zl_msg[0] = 0;
  if (U.cab_nocal) { strcpy(zl_msg, TR("Calibrate HF first (Calibrate in the menu).", "Erst HF kalibrieren (Men\207 Kalibrieren).")); return; }
  bool ok = (U.cab.flags & DT_CABLE_VALID) && !(U.cab.flags & DT_CABLE_ALIAS);
  float len = ok ? DT_C_MPS * dt_coax[zl_c()].vf * U.cab.delay / 2 : 0;
  if (!ok || len < 0.3f || len > 150.0f) {
    strcpy(zl_msg, TR("No sure cable end. Enter the length, or unscrew the antenna and use Cable Check.", "Kein sicheres Kabelende. L\205nge selbst w\205hlen, oder Antenne abschrauben und Kabelpr\207fung nutzen."));
    return;
  }
  zl_len10 = (uint16_t)(len * 10.0f + 0.5f);
  char *q = dt_cat(zl_msg, TR("Measured about ", "Gemessen etwa ")); q = dt_fmt_fixed(q, zl_len10 / 10.0f, 1);
  dt_cat(q, TR(" m. Roughly right?", " m. Stimmt das ungef\205hr?"));
  (void)m_run;
}
static void dt_zl_select(void) {
  int row = zl_mode == 2 ? U.sel : (U.sel ? 4 : 0);   // rows: 0 how, 1 cable, 2 length, 3 measure, 4 continue
  zl_msg[0] = 0;
  switch (row) {
    case 0: zl_mode = zl_mode >= 3 ? 1 : zl_mode + 1; if (U.sel > 1) U.sel = 1; break;
    case 1: zl_coax = (uint8_t)((zl_c() + 1) % DT_COAX_COUNT); break;
    case 2: {
      static const uint16_t pre[] = {10, 20, 30, 50, 70, 100, 150, 200, 250, 300, 400, 500, 750, 1000};
      uint16_t nx = pre[0];
      for (unsigned i = 0; i < sizeof pre / sizeof pre[0]; i++) if (pre[i] > zl_len10) { nx = pre[i]; break; }
      zl_len10 = nx; break;
    }
    case 3: dt_zl_measure(); break;
    default:
      if (!zl_mode) { strcpy(zl_msg, TR("Please pick first.", "Bitte erst w\205hlen.")); break; }
      dt_go(V_MENU, zl_then); dt_select(); return;
  }
  U.dirty = true;
}
#endif
static void dt_select(void) {
  switch (U.view) {
#ifdef DT_LITEVNA
  case V_PORT2: p2_hold_toggle(); return;
  case V_PORT2_CAL: p2_cal_next(); return;
  case V_ZL: dt_zl_select(); return;
#endif
  case V_HELP: dt_back(); break;
  case V_CABLE_TBL: dt_back(); break;
  case V_MENU:
    switch (U.sel) {
      case M_CHECK:    if (dt_zl_gate(M_CHECK)) break; dt_bands_open(true); break;
      case M_MULTI:    if (dt_zl_gate(M_MULTI)) break; dt_multi_reset(); dt_go(V_MULTI, 0); dt_multi_scan(); break;
      case M_CABLE:    dt_go(V_CABLE, 0); break;
      case M_SAVED:    U.del_armed = 0; { int n = dt_saved_count(); dt_go(V_SAVED, n ? n - 1 : 0); } break;
      case M_CAL:      dt_go(V_CAL_SETUP, 0); break;
      case M_SETTINGS: dt_go(V_SETTINGS, 0); break;
      case M_SWR:      if (dt_zl_gate(M_SWR)) break; U.chart_adv = 0; dt_chart_open(DT_CHART_SWR); break;
      case M_ADV:      dt_go(V_ADV, 0); break;
    }
    break;
#ifdef DT_LITEVNA
  case V_DEVICE: dv_select(); break;
  case V_PART:   U.tune_step = (U.tune_step + 1) % DT_TUNE_STEPS; U.dirty = true; break;   // jog push: next step
#endif
  case V_ADV:
    if (U.sel == A_COAXT) { U.cx_step = 0; U.cx_err = 0; if (!U.cx_lstep) U.cx_lstep = 1; dt_go(V_COAXT, 0); }
#ifdef DT_LITEVNA
    else if (U.sel == A_PORT2 || U.sel == A_FILTER || U.sel == A_CHOKE) { p2_mode = U.sel == A_FILTER ? 1 : U.sel == A_CHOKE ? 2 : 0; dt_p2_enter(); }
    else if (U.sel == A_PART) dv_part_open();
#endif
    else if (U.sel < A_COAXT) { U.chart_adv = 1; dt_chart_open(DT_CHART_SMITH + U.sel - A_SMITH); }
    break;
  case V_MULTI:
    if (U.sel < U.multi_n && dt_bands[dt_band_at(U.sel)].lo <= FREQUENCY_MAX) dt_open_band(dt_band_at(U.sel));   // a band the unit cannot tune stays closed
    break;
  case V_BANDS: {
    int b = dt_band_at(U.sel);
    if (b != DT_BAND_USER && dt_bands[b].lo > FREQUENCY_MAX) break;
    if (b != DT_BAND_USER) dt_open_band(b);
    else if (config2.user_hi) dt_go(V_OWN, 0);
    else dt_kp_open_own(2);
    break;
  }
  case V_OWN:       if (U.sel) dt_kp_open_own(2); else dt_open_band(DT_BAND_USER); break;
  case V_ASKCAL:    dt_go(V_CAL_SETUP, 0); break;
  case V_CAL_SETUP:
#ifdef DT_LITEVNA
    if (U.sel == (dt_band >= 0 ? DT_CAL_PRESETS + 2 : DT_CAL_PRESETS + 1)) { p2_hold = p2_hold_req = 0; p2_open(); p2_step_no = 0; p2_err = 0; dt_go(V_PORT2_CAL, 0); break; }
    if (!U.sel) { dt_go(V_CAL_ALL, 0); break; }      // "All bands": first the choice of the thru
#endif
    dt_cal_begin(U.sel ? U.sel - 1 : DT_CAL_ALL); break;
#ifdef DT_LITEVNA
  case V_CAL_ALL:   if (U.sel) { dt_cal_p2_on = !dt_cal_p2_on; U.sel = 0; U.dirty = true; } else dt_cal_begin(DT_CAL_ALL); break;   // after the choice the cursor is on START
#endif
  case V_CAL_STEP:  if (!U.cal_busy) dt_cal_measure(); break;
  case V_CAL_DONE:  dt_open_check(); break;
#ifdef DT_LITEVNA
  case V_CLOCK:
    if (U.sel == CK_SAVE) {
      int e = lv_clock_set(ck_t);
      if (e) { ck_t[2] = 28; U.sel = CK_DAY; }        // not a date (30.02. ...): back to the day
      else { dt_go(V_SETTINGS, S_CLOCK); return; }
    } else ck_edit = !ck_edit;
    U.dirty = true;
    return;
#endif
  case V_SETTINGS:
    switch (U.sel) {
      case S_THEME:  DT_CFG_THEME = (DT_CFG_THEME & 0xF0) | ((DT_THEME_IDX + 1) % DT_THEME_COUNT); break;
#ifdef LV_FAST
      case S_BRIGHT: {                       // test build: extra low steps 1, 5, 10, 15
                     int b = config._brightness;
                     config._brightness = b >= 100 ? 1 : b < 5 ? 5 : b < 15 ? b + 5 : b < 25 ? 25 : b + 25 - b % 25;
                     }
#else
      case S_BRIGHT: config._brightness = config._brightness >= 100 ? 25 : config._brightness + 25 - config._brightness % 25;
#endif
#ifdef __LCD_BRIGHTNESS__
                     lcd_setBrightness(config._brightness);
#endif
                     break;
#ifdef LV_FAST
      case S_TEMPO:  config._spare ^= 1; lv_tempo(config._spare & 1); lcd_setBrightness(config._brightness); break;
#endif
      case S_SCREEN: DT_CFG_FLAGS ^= DT_FLAG_ROT_ALT; dt_apply_rotation(); break;
      case S_JOG:    DT_CFG_FLAGS ^= DT_FLAG_JOG_REV; break;
      case S_TOUCH:  dt_touch_calibrate(); break;
      case S_REF:    DT_CFG_FLAGS ^= DT_FLAG_Z75; break;
#ifdef DT_LITEVNA
      case S_UNIT:   DT_CFG_FLAGS ^= DT_FLAG_METRES; break;
      case S_ZL:     zl_then = M_CHECK; zl_msg[0] = 0; if (zl_coax == 255) zl_coax = (uint8_t)DT_COAX_IDX; dt_go(V_ZL, 0); return;
#ifdef DT_BEEP
      case S_SOUND:  config._spare ^= 4; if (!(config._spare & 4)) lv_beep(900, 150); break;   // a short sample when it goes on
#endif
      case S_RL:     config._spare ^= 2; break;                 // return loss as 26 dB or as -26 dB: the same measurement
#endif
      case S_ITU: {
        int r = dt_itu >= DT_ITU_R3 ? DT_ITU_R1 : dt_itu + 1;
        dt_itu_store(r);
        dt_itu_apply(r);
        if (dt_band >= 0) dt_select_band(dt_band);   // refresh sweep to the region's band edges
        break;
      }
      case S_GEN:    if (++config._band_mode >= 3) config._band_mode = 0;
                     si5351_set_band_mode(config._band_mode); break;
      case S_DFU:
        if (!U.dfu_armed) { U.dfu_armed = 1; U.dirty = true; return; }   // first press asks
#ifdef __DFU_SOFTWARE_MODE__
        ui_enter_dfu();
#endif
        return;
      case S_CLOCK: dt_clock_open(); return;
#ifdef DT_LITEVNA
      case S_DEVICE: dv_expert = 0; dv_edit = 0; U.sd_armed = 0; U.sd_msg = NULL; dt_go(V_DEVICE, 0); return;
#endif
      case S_BACKUP:  U.sd_armed = 0; dt_sd_result(dt_sd_backup(), TR(" saved", " gesichert")); U.dirty = true; return;
      case S_RESTORE:
        if (!U.sd_armed) { U.sd_armed = 1; U.sd_msg = NULL; U.dirty = true; return; }   // first press asks
        U.sd_armed = 0; dt_sd_result(dt_sd_restore(0), TR(" restored", " geladen")); U.dirty = true; return;
      case S_ABOUT:  dt_go(V_ABOUT, 0); return;
    }
    dt_save_config();
    U.dirty = true;
    break;
  case V_ABOUT: dt_back(); break;
  case V_SAVED: dt_saved_compare(U.sel); break;
  case V_TUNE:  U.tune_step = (U.tune_step + 1) % DT_TUNE_STEPS; U.dirty = true; break;   // jog push: next step
  case V_CHART: U.chart = (U.chart + 1) % DT_CHART_COUNT; U.dirty = true; break;          // jog push: next chart
  case V_CABLE:
    if (U.vf_edit) dt_vf_fire(U.vf_key);
    else if (U.cab_pick) dt_coax_choose(U.cab_pick_sel);
    else dt_cable_measure();
    break;
  case V_KEYPAD: dt_kp_enter(1000000); break;      // jog push: MHz
  case V_COAXT:                                    // jog push: the main key
    if (U.cx_busy) break;
    if (U.cx_step == 0) { U.cx_step = 1; U.dirty = true; }
    else if (U.cx_step == 1) dt_cx_open();
    else if (U.cx_step == 2) dt_cx_short();
    else dt_back();
    break;
  }
}

static void dt_about_step(int dir);
static void dt_move(int dir) {
  if (U.view == V_ABOUT) { dt_about_step(dir > 0 ? 1 : -1); return; }
#ifdef DT_LITEVNA
  if (U.view == V_CLOCK && ck_edit) { dt_clock_step(-dir); return; }
  if (U.view == V_DEVICE && dv_edit) { dv_step(-dir); return; }
  if (U.view == V_PART) { dt_tune_move(dir); return; }
  if (U.view == V_PORT2_CAL) return;
  if (U.view == V_PORT2) {
    int v = p2_mk + (dir > 0 ? 1 : -1);
    p2_mk = (uint16_t)(v < 0 ? 0 : v >= P2_POINTS ? P2_POINTS - 1 : v);
    U.dirty = true; return;
  }
#endif
  if (U.view == V_TUNE) { dt_tune_move(dir); return; }
  if (U.view == V_COAXT) {                         // jog sets the real length
    if (U.cx_step != 0) return;
    int v = U.cx_len10 + (dir > 0 ? 1 : -1) * dt_cx_steps[U.cx_lstep % 3];
    if (v < 0) v = 0;
    if (v > 9999) v = 9999;
    U.cx_len10 = (int16_t)v; U.dirty = true;
    return;
  }
  if (U.view == V_CABLE && U.vf_edit) {            // jog walks the keypad; push activates the key
    U.vf_key = (uint8_t)((U.vf_key + 12 + (dir > 0 ? 1 : -1)) % 12);
    U.dirty = true;
    return;
  }
  if (U.view == V_CABLE && U.cab_pick) {           // jog moves the highlight; SELECT saves it
    U.cab_pick_sel = (U.cab_pick_sel + DT_COAX_COUNT + (dir > 0 ? 1 : -1)) % DT_COAX_COUNT;
    U.dirty = true;
    return;
  }
  if (U.view == V_CABLE && dt_vf_on()) { dt_vf_nudge(dir); return; }   // don't wipe a typed VF by stepping cables
  if (U.view == V_CABLE) {                         // list closed: jog still steps the coax type
    int c = (DT_COAX_IDX + (dir > 0 ? 1 : DT_COAX_COUNT - 1)) % DT_COAX_COUNT;
    dt_coax_set(c);
    U.dirty = true;
    return;
  }
  if (U.view == V_CHART) {                         // jog moves the marker
    int mk = U.mk + dir;
    if (mk >= 0 && mk < DT_CHART_MAX) U.mk = mk;
    U.mk_set = 1; U.dirty = true;
    return;
  }
  if (U.view == V_CHECK) {                         // jog nudges the target frequency
    freq_t span = dt_band >= 0 ? dt_band_hi(dt_band) - dt_band_lo(dt_band) : frequency1 - frequency0;
    freq_t step = span / 50 ? span / 50 : 1;
    freq_t t = dt_target_freq ? dt_target_freq : get_sweep_frequency(ST_CENTER);
    if (dir > 0 && t + step <= frequency1) t += step;
    if (dir < 0 && t >= frequency0 + step) t -= step;
    dt_target_freq = t;
    U.dirty = true;
    return;
  }
  int n = dt_list_len();
  if (!n) return;
  U.del_armed = 0; U.sd_armed = 0; U.sd_msg = NULL; U.dfu_armed = 0;
  U.sel = (U.sel + n + (dir > 0 ? 1 : -1)) % n;
  U.dirty = true;
}

// About screen: scroll by one block (keys and jog)
static void dt_about_step(int dir) {
  dt_build_model();
  int v = (int)U.about_scroll + dir, mx = dt_about_max(&M);
  if (v < 0) v = 0;
  if (v > mx) v = mx;
  if (v != U.about_scroll) { U.about_scroll = (uint8_t)v; U.dirty = true; }
}

// Soft key k pressed on the current view
static void dt_key(int k) {
  switch (U.view) {
#ifdef DT_LITEVNA
  case V_PORT2:
    if (k == 0) dt_back();
    if (k == 1) { p2_set_range(p2_range() + 1); p2_hold = p2_hold_req = 0; U.dirty = true; }
    if (k == 2) dt_toast = TR("CALIBRATE: MENU, CALIBRATE", "KALIBRIEREN: MEN\212 KALIBRIEREN");
    if (k == 3) dt_sd_save(2, 0);
    if (k == 4) p2_hold_toggle();
    break;
  case V_PORT2_CAL:
    if (k == 0) dt_back();
    { bool rng = !dt_p2_after_all && p2_step_no == 0;   // first step: BACK, RANGE, MEASURE
      int km = rng ? 2 : 1;
      if (k == km && dt_p2_after_all) dt_p2_thru_all();
      else if (k == km) p2_cal_next();
      if (rng && k == 1) { p2_set_range(p2_range() + 1); p2_err = 0; U.dirty = true; } }
    break;
  case V_PART:                                     // BACK, STEP, -, +
    if (k == 0) dt_back();
    if (k == 1) { U.tune_step = (U.tune_step + 1) % DT_TUNE_STEPS; U.dirty = true; }
    if (k == 2) dt_tune_move(-1);
    if (k == 3) dt_tune_move(1);
    break;
#endif
  case V_CHECK:                                    // MENU, down, BAND or CLEAR, up, SAVE or CAL
    if (k == 0) dt_go(V_MENU, M_CHECK);
    if (k == 1) dt_band_step(-1);
    if (k == 2) {
      if (U.cmp_seq) { U.cmp_seq = 0; U.dirty = true; }   // CLEAR the saved curve
      else dt_bands_open(false);
    }
    if (k == 3) dt_band_step(1);
    if (k == 4) {
      if (!dt_cal_ok()) {                           // CAL: calibrate this band's range
        dt_go(V_CAL_SETUP, 0);
      } else {                                      // SAVE, then show it in the list
        int i = dt_saved_add();
#ifdef DT_LITEVNA
        if (i >= 0) {                               // and, with a card in, as a file and a picture there too
          dt_sd_save(1, 1);                         // no card or no signal: the save in the unit is what counts
        }
#endif
        if (i >= 0) { U.del_armed = 0; dt_go(V_SAVED, i); }
      }
    }
    break;
  case V_ASKCAL:
    if (k == 0) dt_back();
    if (k == 1) dt_select();
    break;
  case V_MULTI:
    if (U.multi_busy) break;
    if (k == 0) dt_back();
    if (k == 1) dt_multi_scan();
    if (k == 3) dt_select();
    break;
  case V_CAL_STEP:
    if (U.cal_busy) break;
    if (k == 0) dt_back();
    else if (U.cal_warn && U.cal_warn != 5 && U.cal_warn != 7 && k == 1) dt_cal_go_on();
    else if (U.cal_warn == 4) dt_cal_redo_open();
    else dt_cal_measure();
    break;
  case V_CAL_DONE:
    if (k == 0) dt_go(V_MENU, M_CHECK);
    if (k == 1) dt_cal_begin(U.cal_range);
    if (k == 2) dt_open_check();
    break;
  case V_ABOUT:
    if (k == 0) dt_back();
    else dt_about_step(k == 1 ? 1 : -1);
    break;
  case V_SAVED:
    if (!dt_saved_count() || k == 0) { dt_back(); break; }
    if (k == 1) {
      if (!U.del_armed) U.del_armed = 1;            // first press asks, second deletes
      else {
        U.del_armed = 0;
        dt_saved_delete(U.sel);
        int n = dt_saved_count();
        if (U.sel >= n) U.sel = n ? n - 1 : 0;
      }
      U.dirty = true;
    }
    if (k == 2) dt_saved_compare(U.sel);
    break;
  case V_TUNE:
    if (k == 0) dt_go(V_CHECK, 0);
    if (k == 1) { U.tune_step = (U.tune_step + 1) % DT_TUNE_STEPS; U.dirty = true; }
    if (k == 2) dt_tune_move(-1);
    if (k == 3) dt_tune_move(1);
    if (k == 4) dt_kp_open();
    break;
  case V_CHART:
    if (k == 0) dt_back();
    if (k == 1) { dt_band_step(-1); U.mk_set = 0; }
    if (k == 2) { dt_band_step(1); U.mk_set = 0; }
#ifdef DT_LITEVNA
    if (k == 3) dt_sd_save(1, 0);
    if (k == 4) { U.chart = (U.chart + 1) % DT_CHART_COUNT; U.dirty = true; }
#else
    if (k == 3) { U.chart = (U.chart + 1) % DT_CHART_COUNT; U.dirty = true; }
#endif
    break;
  case V_CABLE:
    if (U.cab_busy) break;
    if (U.vf_edit) {
      if (k == 0) { U.vf_edit = 0; U.vf_err = 0; U.dirty = true; }
      if (k == 1) dt_vf_commit();
      break;
    }
    if (U.cab_pick) {
      if (k == 0) dt_coax_close();
      if (k == 1) dt_vf_open();
      if (k == 2) dt_coax_choose(U.cab_pick_sel);
      break;
    }
    if (k == 0) dt_go(V_MENU, M_CABLE);
    if (k == 1) dt_coax_open();
    if (k == 2) dt_go(V_CABLE_TBL, 0);
    if (k == 3) dt_cable_measure();
    break;
  case V_CABLE_TBL:
    if (k == 0) dt_back();
    break;
  case V_KEYPAD:
    if (k == 0) dt_back();
    else if (U.kp_target == 1) {                   // BACK, RESET, kHz, MHz
      if (k == 1) { dt_mode_apply(); dt_go(V_CHECK, 0); }
      if (k == 2) dt_kp_enter(1000);
      if (k == 3) dt_kp_enter(1000000);
    } else {                                       // BACK, kHz, MHz, GHz
      if (k == 1) dt_kp_enter(1000);
      if (k == 2) dt_kp_enter(1000000);
      if (k == 3) dt_kp_enter(1000000000);
    }
    break;
  case V_HELP:
    if (k == 0) dt_back();
    break;
  case V_COAXT:
    if (U.cx_busy) break;
    if (U.cx_step == 0) {                          // BACK, STEP, -, +, NEXT
      if (k == 0) dt_back();
      if (k == 1) { U.cx_lstep = (U.cx_lstep + 1) % 3; U.dirty = true; }
      if (k == 2) dt_move(-1);
      if (k == 3) dt_move(1);
      if (k == 4) dt_select();
    } else if (U.cx_step < 3) {
      if (k == 0) dt_back();
      if (k == 1) dt_select();
    } else {
      bool use = dt_cx_vf_ok();                    // BACK, M or FT, AGAIN, USE VF
      if (k == 0) dt_go(V_ADV, A_COAXT);
      if (k == 1) { U.cx_step = 0; U.dirty = true; }
      if (k == 2 && use) dt_cx_use_vf();
    }
    break;
  default:                                         // lists: BACK or MENU, UP, DOWN, SELECT
    if (k == 0) dt_back();
    if (k == 1) dt_move(-1);
    if (k == 2) dt_move(1);
    if (k == 3) dt_select();
    break;
  }
}

//------------------------------------------------------------------------------
// Input
//------------------------------------------------------------------------------
// Landscape touch coordinates (from the touch calibration) to portrait screen coordinates
static void dt_touch_to_portrait(int lx, int ly, int *x, int *y) {
  if (DT_CFG_FLAGS & DT_FLAG_ROT_ALT) { *x = ly; *y = LCD_WIDTH - 1 - lx; }
  else                                { *x = LCD_HEIGHT - 1 - ly; *y = lx; }
}

static void dt_help_open(void) {
  if (!dt_help_text(U.view)) return;
  U.help_from = U.view; U.help_sel = U.sel;
  dt_go(V_HELP, 0);
}

static void dt_touch(int lx, int ly) {
  int x, y;
  dt_touch_to_portrait(lx, ly, &x, &y);
  if (U.view == V_TUNE && tune_mega) { dt_go(V_CHECK, 0); return; }   // giant readout of the fast single-point measurement: back to the band measurement
  if (U.view == V_CHECK && tune_mega) { tune_mega = 0; U.dirty = true; return; }   // any tap leaves the giant readout
  if (y < DT_STATUS_H && x < DT_W / 2) { dt_help_open(); return; }   // tap the title: help
#ifdef DT_LITEVNA
  if (y < DT_STATUS_H) { dt_sd_save(0, 0); return; }   // tap the status bar on the right: screenshot to SD
#endif
  if (y >= DT_KEYS_Y) {
    dt_build_model();                              // key layout for this view
    int k = dt_key_at(&M, x);
    if (k >= 0) dt_key(k);
    return;
  }
  if ((U.view == V_BANDS || U.view == V_MULTI) && y >= DT_STATUS_H) {     // two columns
    int r = (y - DT_STATUS_H) / DT_TILE_ROW_H, i = (x >= DT_W / 2 ? DT_TILE_ROWS : 0) + r;
    if (U.view == V_MULTI && U.multi_busy) return;
    if (r < DT_TILE_ROWS && i < (U.view == V_MULTI ? U.multi_n : DT_BAND_LISTED)) { U.sel = i; dt_select(); }
    return;
  }
  int row_h = U.view == V_MENU || U.view == V_ADV ? DT_MENU_ROW_H : DT_LIST_ROW_H;
  if (dt_list_len() && y >= DT_STATUS_H) {
    // A long list is drawn with tighter rows (build_list): use the same height
    // here, or taps further down the list land on the row above
    if (dt_list_len() * row_h > DT_KEYS_Y - DT_STATUS_H) row_h = (DT_KEYS_Y - DT_STATUS_H) / dt_list_len();
    int i = (y - DT_STATUS_H) / row_h;
    if (i < dt_list_len()) {
#ifdef DT_LITEVNA
      if (U.view == V_CLOCK && i != U.sel) ck_edit = 0;
      if (U.view == V_DEVICE && i != U.sel && dv_edit) dv_back();
#endif
      U.sel = i; dt_select();
    }
    return;
  }
  if (U.view == V_ABOUT) {                       // easter egg: 5 taps on the screen
    if (U.about_taps < 5 && ++U.about_taps == 5) U.dirty = true;
    return;
  }
  if (U.view == V_CHECK && y < DT_STATUS_H + 100) {   // tap the SWR: giant readout, measured fast at the target only
    freq_t t = dt_target_freq ? dt_target_freq : get_sweep_frequency(ST_CENTER);
    dt_tune_open();
    if (t >= FREQUENCY_MIN && t <= FREQUENCY_MAX) { U.tune_f = t; dt_tune_apply(); }
    tune_mega = 1; U.dirty = true;
    return;
  }   // tap the SWR: giant readout (MENU key opens the menu)
  if (U.view == V_CHECK && y >= DT_CHECK_TARGET_Y && y < DT_CHECK_TARGET_Y + DT_CHECK_ROW_H) {   // tap TARGET: type it
    dt_kp_open_target();
    return;                                        // this tap is not also a key on the keypad
  }
  if (U.view == V_CHECK && y >= DT_CHECK_MODE_Y && y < DT_CHECK_MODE_Y + DT_CHECK_MODE_H) {   // tap MODE: next band-plan segment
    dt_mode_cycle(1);
    U.dirty = true;
  }
  if (U.view == V_TUNE && y < DT_STATUS_H + 100) { tune_mega = 1; U.dirty = true; return; }   // tap the big SWR: giant readout
  if (U.view == V_TUNE && y >= DT_STATUS_H + 100 && y < DT_STATUS_H + 100 + DT_CHECK_ROW_H) dt_kp_open();   // tap FREQUENCY
  if (U.view == V_TUNE && y >= DT_STATUS_H + 100 + DT_CHECK_ROW_H && y < DT_KEYS_Y) { tune_mega = 1; U.dirty = true; }
  if (U.view == V_CABLE && !U.cab_busy) {
    if (U.vf_edit) {
      int vk = dt_vf_key_at(x, y);
      if (vk >= 0) dt_vf_fire(vk);
      return;
    }
    if (U.cab_pick) {
      dt_build_model();
      int hit = dt_coax_hit(&M, x, y);
      if (hit >= 0) dt_coax_choose(hit);             // tap a cable
      else if (hit < -1) dt_coax_close();            // tap the length card, or beside the box
      return;
    }
    if (y >= DT_CABLE_COAX_Y && y < DT_CABLE_COAX_Y + DT_CHECK_ROW_H) { dt_coax_open(); return; }
  }
#ifdef DT_LITEVNA
  if (U.view == V_PORT2 && y >= DT_P2_Y1 && y <= DT_P2_Y2 + DT_P2_H) {   // tap a graph: marker there
    int i = ((x - DT_P2_X) * (P2_POINTS - 1) + DT_P2_W / 2) / DT_P2_W;
    p2_mk = (uint16_t)(i < 0 ? 0 : i >= P2_POINTS ? P2_POINTS - 1 : i);
    U.dirty = true;
  }
#endif
  if (U.view == V_KEYPAD) { char c = dt_kp_key_at(x, y); if (c) dt_kp_press(c); }
  if (U.view == V_CHART) {                         // tap the chart: marker there
    dt_build_model();
    int i = dt_chart_hit(&M, x, y);
    if (i >= 0) { U.mk = i; U.mk_set = 1; U.dirty = true; }
  }
}

// Jog held up or down: keep moving until it is let go. Starts after 0.4 s,
// then about 8 steps a second, speeding up the longer it is held. The screen
// updates every step; sweeps wait until the jog is released.
#define DT_HOLD_DELAY   MS2ST(400)
static void dt_jog_hold(int d) {
  if (U.view == V_CABLE && !U.cab_pick) return;    // each saved coax or custom VF step: no repeat. The list and keypad may scroll.
  systime_t t0 = chVTGetSystemTimeX(), last = t0;
  int n = 0;
  if (U.dirty) dt_render();
  while (get_buttons() & (BUTTON_UP | BUTTON_DOWN)) {
    chThdSleepMilliseconds(10);
    systime_t now = chVTGetSystemTimeX();
    if (now - t0 < DT_HOLD_DELAY) continue;
    if (now - last < (n < 8 ? MS2ST(120) : MS2ST(60))) continue;
    last = now;
    int steps = n < 24 ? 1 : n < 48 ? 3 : 8;      // faster after 2 s, faster still after 4 s
    for (int i = 0; i < steps; i++) dt_move(d);
    n++;
    if (U.dirty) dt_render();
  }
  last_button = get_buttons();                     // the release is not a new press
  last_button_down_ticks = chVTGetSystemTimeX();
}

static void dt_ui_input(void) {
#ifdef DT_LITEVNA
  if (dt_toast && operation_requested) { dt_toast = NULL; U.dirty = true; }
  { static uint32_t next; int t[6];                 // the clock in the status bar: look once a second
    if ((int32_t)(lv_ms() - next) >= 0) { next = lv_ms() + 1000; if (lv_clock_get(t) == 1 && t[4] != ck_shown) U.dirty = true; } }
#endif
  if (operation_requested & OP_LEVER) {
    uint16_t status = btn_check();
    if (status & EVT_BUTTON_SINGLE_CLICK) {
      if (btn_wait_release() == EVT_BUTTON_DOWN_LONG) dt_back();
      else if (U.view == V_CHECK) { dt_mode_cycle(1); U.dirty = true; }   // jog push: next MODE (hold or MENU: back)
      else if (U.view == V_CAL_STEP && U.cal_warn == 4) dt_cal_redo_open();
      else if (U.view == V_CAL_STEP && U.cal_warn) dt_cal_measure();
      else dt_select();
    }
    // The jog's UP/DOWN are for the landscape screen. Turned on its side with the
    // ports on top, rolling the wheel up sends DOWN, so swap them; the flipped
    // screen turns the H4 over and swaps them back. Settings > Jog reverses both.
    int d = (status & EVT_UP) ? 1 : (status & EVT_DOWN) ? -1 : 0;
    if (DT_CFG_FLAGS & DT_FLAG_ROT_ALT) d = -d;
    if (DT_CFG_FLAGS & DT_FLAG_JOG_REV) d = -d;
    if (d) { dt_move(d); dt_jog_hold(d); }
  }
  if (operation_requested & OP_TOUCH) {
    int status = touch_check();
    if (status == EVT_TOUCH_PRESSED) {
      int lx, ly;
      touch_position(&lx, &ly);
      dt_touch(lx, ly);
      dt_touch_wait_up_or_cmd();   // (not "until RELEASED": a routine run by the tap may have seen the release already)
    }
  }
  if (U.dirty && U.active) dt_render();
}
#endif // __DT_UI__
