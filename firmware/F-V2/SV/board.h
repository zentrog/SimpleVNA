/*
 * DipStick for the LiteVNA 64: what DipStick asks of the board.
 *
 * The hardware layer itself (clocks, USB, synthesizers, sampling, screen) is
 * AetherVNA's, kept unchanged in aether/. Its headers define names DipStick
 * also uses (W, H, CAL_OPEN ...), so dipstick.c sees the board only through
 * this file and board.c is the one file that includes both.
 *
 * GPL v3 or later, like DipStick and AetherVNA.
 */
#pragma once
#include <stdint.h>

#define LV_W 480                       /* the panel, upright */
#define LV_H 800

/* Where settings and calibrations live: the area AetherVNA keeps for saved
 * data, above the program and clear of Zeenko's bootloader. 2 KB sectors. */
#ifdef DT_FV2_REVC
#define LV_FLASH_BASE   0x08048000u        /* Rev.C: no second bank; the space after the program (hw.h FLASH2_BASE) */
#define LV_FLASH_END    0x0807F800u        /* the last page holds the owner text */
#else
#define LV_FLASH_BASE   0x08090000u        /* F V2: second flash bank, which the original firmware leaves empty */
#define LV_FLASH_END    0x080D0000u
#endif
#define LV_X0 ((LV_W - 320) / 2)       /* the layout of the start screens is 320 x 480: centred on the panel */
#define LV_Y0 ((LV_H - 480) / 2)
#define LV_P2_CAL_BASE (LV_FLASH_END - 0xA000u)   /* five ranges, 8 KB each, at the top */
#define LV_FLASH_SECTOR 0x800u

#define LV_NO_CLOCK 1                  /* lv_init: the 24 MHz reference did not start */
#define LV_NO_SYNTH 2                  /* lv_init: the low-band signal source does not answer */
int  lv_init(void);

uint32_t lv_ms(void);                  /* milliseconds since power-on; also keeps USB and the watchdog served */
void lv_sleep_ms(uint32_t ms);
int  lv_usb_busy(void);                /* a computer is setting up the USB link: nothing may block for now */

/* Raw reflection at hz (test port / reference). 0 = good, > 0 = measured with
 * a warning (clipping, weak reference), < 0 = no reading (re, im are 0). */
int  lv_measure_s11(uint64_t hz, float *re, float *im);
void lv_sweep_begin(void);
void lv_set_averaging(int n);          /* captures per point; 0 = by frequency */

void lv_lcd_rotation(int alt);         /* 0: ports on top, 1: turned half a turn */
void lv_blit_swapped(int x, int y, int w, int h, uint16_t *px);   /* px: bytes swapped, as DipStick draws; changed in place */
void lv_fill(int x, int y, int w, int h, uint16_t c);
void lv_text(int x, int y, const char *s, uint16_t fg, uint16_t bg, int scale);
int  lv_text_width(const char *s, int scale);
/* The microSD card, one file in its root. 0 done, -1 no card, -2 not FAT32, -3 card error, -4 no such file */
int  lv_sd_write(const char *name, const void *data, uint32_t len);
int  lv_sd_read(const char *name, void *data, uint32_t len);
void dipstick_p2(int range);            /* console `p2` */
void dipstick_p2_report(void);
void dipstick_tap(int x, int y, int ms);   /* LAB (adaptive build): press the screen from the console */
void dipstick_save(int what);          /* console `s1p` / `s2p` / `shot` */
void dipstick_sd(int restore);         /* console `sdsave` / `sdload` */
void lv_console_poll(void);            /* run a command the computer has sent, if any */
void lv_console(const char *s);        /* text to the USB console */
void lv_console_bytes(const void *p, int n);
void lv_capture(int on);               /* copy everything drawn to the USB console (a screenshot) */
void lv_backlight(int percent);
void lv_tempo(int eco);
void lv_beep(int hz, int ms);   /* buzzer (PA10): tone of hz for ms milliseconds, returns at once */
int  lv_callsign(char *out, int max);   /* owner text: the stored one, else callsign.txt of the USB drive (F V2); length, 0 = none */
int  lv_owner_set(const char *text);    /* store the owner text (at most 50 printable characters, "" clears): 1 = done and read back right */
int  lv_owner_stored(char *out, int max);

#define LV_KEY_LEFT  1
#define LV_KEY_RIGHT 2
#define LV_KEY_PUSH  4
#define P_JOG_PUSH   0x1C              /* PB12 (port * 16 + pin, as in aether/hw.h): the jog push, low when pressed (DipStick #338) */
int  lv_keys(void);                    /* jog directions and the push held now */
int  lv_touch_raw(int *a, int *b);     /* 1 if pressed, with the controller's two 12-bit readings */
int  lv_vbat_mv(void);

/* A new file STEMnnnn.EXT, written piece by piece. 0 done, errors as lv_sd_write */
int  lv_sd_new(const char *stem, const char *ext, char name[13]);
void lv_sd_put(const void *data, uint32_t len);
int  lv_sd_end(void);
void lv_sd_dump(const char *name);     /* console `sdget` */
int  lv_sd_clean(void);               /* delete all BILDnnnn.BMP and MESSnnnn.S1P/S2P; count or error */
void lv_sd_ls(void);                   /* console `sdls`: the card's files for the computer */
void lv_sd_cmd(const char *cmd, char *args);   /* console `sdput`, `w`, `sddel` */
void pc_hold(void);                    /* pc.c: the computer works with the card, the unit keeps out of the way */

/* The clock: t = { year, month, day, hour, minute, second } */
int  lv_clock_get(int t[6]);           /* 1 set, 0 not set yet, -1 no 32 kHz crystal */
int  lv_clock_set(const int t[6]);     /* 0 done, -1 no clock or not a date */

int  lv_flash_erase(uint32_t addr, uint32_t len);                   /* both: 1 = done and read back right */
int  lv_flash_write(uint32_t addr, const void *data, uint32_t len);
void lv_bootloader(void);              /* restart in Zeenko's bootloader, ready for a firmware file */

/* SimpleVNA: firmware and card tools (Settings > Device). prog(0..100) is called now and then */
void boot_stage(int s);                /* aether/main.c: start-up milestone, kept over a watchdog reset */
int  boot_info(int *total, int *stage); /* 1 if this start followed a watchdog reset; resets since power-on, stage of the last */
int  lv_flash_kb(void);                /* size of the chip's flash in KB (1024 on the LiteVNA 64) */
int  lv_fw_dump(char name[13], void (*prog)(int pct));   /* whole flash to FLSHnnnn.BIN; 0 done, errors as lv_sd_write */
int  lv_fw_update(void (*prog)(int pct));   /* UPDATE.BIN from the card, as lv_fw_install */
/* Firmware files (*.BIN) in the card's root: short name to open it, long name to show it */
#define LV_LFN_MAX 28
typedef struct { char name[13]; char lfn[LV_LFN_MAX]; uint32_t size; } lv_file_t;
enum { LV_FW_SIMPLE = 1, LV_FW_OTHER = 2, LV_FW_BACKUP = 3 };
int  lv_fw_pick(int i, lv_file_t *out);   /* number of .BIN files (max 16), the i-th in out; < 0 as lv_sd_read */
/* What the file is: LV_FW_SIMPLE (SimpleVNA), LV_FW_OTHER (another LiteVNA firmware), LV_FW_BACKUP
 * (firmware part of a FLSH backup); ver gets a version text if one is found. Refused: -1..-4 as
 * lv_sd_read, -6 no LiteVNA firmware, -9 clock above 240 MHz, -10 named for the LiteVNA 62/67 */
int  lv_fw_check(const lv_file_t *f, char ver[12]);
int  lv_fw_install(const lv_file_t *f, void (*prog)(int pct));   /* restarts when done; returns only on a fault:
                                          as lv_fw_check, -7 no room (512 KB flash), -8 staging failed */
int  lv_sd_format(void (*prog)(int pct));   /* new FAT32 on the whole card: 0 done, -1 no card, -3 card error, -5 too small */
extern int32_t tcxo_ppb;               /* aether/vna.c: reference error, parts per billion (Settings > Device) */
extern int16_t vbat_offset_mv;         /* aether/lcd.c: battery reading correction */

/* port2.c: S11 and S21 up to 6.3 GHz, apart from DipStick's one-port code */
#ifdef LV_ADAPT_RAM
#undef P2_POINTS
#define P2_POINTS_MAX 401              /* the 224 KB equipment: 401 points; 96 KB units stay at 161 */
extern int p2_points;                  /* port2.c: the points in use (161 or 401) */
#define P2_POINTS p2_points
#else
#ifndef P2_POINTS
#define P2_POINTS 161
#endif
#define P2_POINTS_MAX P2_POINTS
#endif
#define P2_RANGES 5
#define DT_P2_NAMES { TR("0.05 - 3000 MHz", "0,05 - 3000 MHz"), "1 - 60 MHz", "50 - 200 MHz", "380 - 520 MHz", "2300 - 2600 MHz" }
void p2_open(void);                    /* loads the saved calibration the first time */
int  p2_range(void);
void p2_set_range(int r);
uint64_t p2_freq(int i);
int  p2_step(void);                    /* one point; 1 when a sweep is complete */
int  p2_have(void);                    /* a complete sweep is there */
int  p2_next(void);                    /* the point to be measured next */
int  p2_bad(void);                     /* points without a usable reading in the last sweep */
void p2_get(int i, float v[4]);        /* S11 re, im, S21 re, im; corrected if calibrated */
int  p2_cal_ok(void);
int  p2_all_std(int range, int which);  /* all bands in one pass: 0 open, 1 short, 2 load of one range to the card; < 0 failed */
int  p2_all_thru(int range);          /* its thru: measures, solves, saves; < 0 failed */
int  p2_cal_measure(int step);         /* 0 open, 1 short, 2 load, 3 thru (solves and saves); < 0 failed */

/* pc.c: measuring for a computer */
int  pc_active(void);                 /* a computer is using the unit */
int  pc_pending(void);                /* it is waiting for points or a screenshot */
int  pc_take_shot(void);
void pc_battery(int mv);
void pc_screen_reset(void);
int  pc_theme(void);                  /* dipstick.c: the unit's colour scheme, so that the computer screen matches it */
void pc_run(void);

/* dipstick.c */
void dipstick_poll(void);              /* one turn of DipStick: draw, sweep, read the inputs */
void dipstick_screenshot(void);
void dipstick_sweep_report(void);
void dipstick_lab_brecs(void);   /* LABOR: console `brecs` */
void dipstick_lab_sweep(uint64_t lo, uint64_t hi);   /* LABOR: console `lsweep LO HI` */
void dipstick_calinfo(void);
void dipstick_erase_all(void);
void dipstick_correction(int vbat, int set, int32_t v);   /* console `tcxo` / `vbatofs` */
void dipstick_setting(char *args);   /* console `get` / `set` */
void dipstick_own(char *args);       /* console `own` */
void dipstick_device(int what);        /* console: 0 `fwdump`, 1 `sdformat yes`, 2 `sdupdate yes` */
