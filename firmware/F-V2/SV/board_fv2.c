/*
 * SimpleVNA fuer den NanoVNA-F V2: Geraeteschicht fuer die SimpleVNA-Oberflaeche (SV/dipstick.c, vna_modules/).
 *
 * dipstick.c sieht das Geraet nur ueber board.h (wie beim LiteVNA 64). Hier stehen die Antworten dieses
 * Geraets: Bildschirm, Tasten, Touch, Akku, Flash und die Messung selbst (hw.c und rf.c aus
 * NANOVNA_F_V2). Eine SD-Karte und eine Uhr gibt es auf dem F V2 nicht.
 * GPL v3 oder neuer, wie DipStick.
 */
#include <stdint.h>
#include <string.h>
#include "board.h"
#include "hw.h"
#include "rf.h"
#include "usb.h"

#define SCB_VTOR (*(volatile uint32_t *)0xE000ED08)
#define NVIC_ICER(n) (*(volatile uint32_t *)(0xE000E180 + 4 * (n)))
#define NVIC_ICPR(n) (*(volatile uint32_t *)(0xE000E280 + 4 * (n)))
#define SYST_CSR (*(volatile uint32_t *)0xE000E010)

/* Zeichenband und Aufnahmepuffer der Oberflaeche teilen sich diesen Platz (dipstick.c): gemessen wird nie waehrend gezeichnet wird */
#ifdef DT_FV2_REVC
uint16_t adc_buf[3264];                        /* Rev.C: 64 KB RAM, the band is smaller (dipstick.c) */
#else
uint16_t adc_buf[6144];
#endif

int32_t tcxo_ppb;
int16_t vbat_offset_mv;

/* ---------------- Zeit ---------------- */
uint32_t lv_ms(void) { return now_ms(); }
void lv_sleep_ms(uint32_t ms) { uint32_t t0 = now_ms(); do usb_poll(); while (now_ms() - t0 < ms); }   /* waiting never blocks the USB */
int  lv_usb_busy(void) { return 0; }

/* ---------------- Messung ---------------- */
#ifdef DT_FV2_REVC
#define NSAMP_SWEEP 360u                       /* 0,6 ms je Wert (Rev.C: 600 kHz Abtastung) */
#define NSAMP_CAL   1200u                      /* 2 ms je Wert beim Kalibrieren */
#else
#define NSAMP_SWEEP 900u                       /* 0,6 ms je Wert (Rev.D) */
#define NSAMP_CAL   3000u                      /* 2 ms je Wert beim Kalibrieren */
#endif
static uint32_t nsamp = NSAMP_SWEEP;
void lv_set_averaging(int n) { nsamp = n >= 2 ? NSAMP_CAL : NSAMP_SWEEP; }
void lv_sweep_begin(void) {}
int  lv_measure_s11(uint64_t hz, float *re, float *im) {
  cf_t g;
  if (hz < 50000u) hz = 50000u;
  if (hz > 3000000000ull) hz = 3000000000ull;
  usb_poll();                                    /* between two points the USB is served: enumeration needs an answer within milliseconds */
  rf_set_freq((uint32_t)hz);
  if (!rf_measure_s11(&g, nsamp) || !(g.re == g.re) || !(g.im == g.im)) { *re = *im = 0; return -1; }
  *re = g.re; *im = g.im;
  return 0;
}

/* ---------------- Bildschirm ---------------- */
/* Die Oberflaeche ist 480 x 798 Bildpunkte auf einem 480 x 800 Bildschirm: mittig, die Randfarbe wird in die Zeilen darueber/darunter gezogen */
#define UI_H 798
#define UI_Y0 ((LCD_H - UI_H) / 2)
static uint16_t unswap(uint16_t v) { return (uint16_t)((v >> 8) | (v << 8)); }
static uint8_t capturing;
void lv_capture(int on) { capturing = (uint8_t)on; }
void lv_lcd_rotation(int alt) { (void)alt; }
void lv_blit_swapped(int x, int y, int w, int h, uint16_t *px) {
  if (capturing) {                                   /* console `shot`: a copy of the picture goes to the computer, as hex */
    con_puts("B "); con_dec(x); con_putc(' '); con_dec(y); con_putc(' '); con_dec(w); con_putc(' '); con_dec(h); con_puts("\r\n");
    for (int i = 0; i < w * h; i++) { con_hex(px[i], 4); if ((i & 63) == 63) con_puts("\r\n"); }
    con_puts("\r\n");
  }
  if (y == 0) fill(0, 0, LCD_W, UI_Y0, unswap(px[w - 1]));
  lcd_blit_swapped(x, UI_Y0 + y, w, h, px);
  if (y + h >= UI_H) fill(0, UI_Y0 + UI_H, LCD_W, LCD_H - UI_Y0 - UI_H, unswap(px[w * h - 1]));
}
void lv_fill(int x, int y, int w, int h, uint16_t c) {
  if (capturing == 2) { con_puts("F "); con_dec(x); con_putc(' '); con_dec(y); con_putc(' '); con_dec(w); con_putc(' '); con_dec(h); con_putc(' '); con_dec(c); con_puts("\r\n"); }
  fill(x, y, w, h, c);
}
/* die einfachen Schriften der Start- und Fehlerbilder: Stufe 1 klein, 2 gross, ab 3 Titel */
static const dt_font_t *font_of(int scale) { return scale <= 1 ? &dt_font_body : scale == 2 ? &dt_font_big : &dt_font_title; }
void lv_text(int x, int y, const char *s, uint16_t fg, uint16_t bg, int scale) {
  if (capturing == 2) { con_puts("T "); con_dec(x); con_putc(' '); con_dec(y); con_putc(' '); con_dec(fg); con_putc(' '); con_dec(scale); con_putc(' '); con_dec(text_width(font_of(scale), s)); con_putc(' '); con_puts(s); con_puts("\r\n"); }
  text(x, y, font_of(scale), fg, bg, 0, s);
}
int  lv_text_width(const char *s, int scale) { return text_width(font_of(scale), s); }

/* Helligkeit: PA10, Zeitgeber 1 Kanal 3 (wie die Originalfirmware, 1 kHz) */
#define TIM1_CR1   REG(0x40012C00)
#define TIM1_EGR   REG(0x40012C14)
#define TIM1_CCMR2 REG(0x40012C1C)
#define TIM1_CCER  REG(0x40012C20)
#define TIM1_PSC   REG(0x40012C28)
#define TIM1_ARR   REG(0x40012C2C)
#define TIM1_CCR3  REG(0x40012C3C)
#define TIM1_BDTR  REG(0x40012C44)
#define RCC_APB2ENR_ REG(0x40021018)
/* Helligkeit: PA2, Zeitgeber 2 Kanal 3, 500 Hz wie die Originalfirmware (Rev.D). PA10 ist der SUMMER und bleibt auf Low. */
#define TIM2_CR1_  REG(0x40000000)
#define TIM2_EGR_  REG(0x40000014)
#define TIM2_CCMR2_ REG(0x4000001C)
#define TIM2_CCER_ REG(0x40000020)
#define TIM2_PSC_  REG(0x40000028)
#define TIM2_ARR_  REG(0x4000002C)
#define TIM2_CCR3_ REG(0x4000003C)
#define RCC_APB1ENR_ REG(0x4002101C)
void lv_backlight(int pct) {
#ifdef DT_FV2_REVC
  (void)pct; return;       /* Rev.C: the backlight pin is not known for sure; the bootloader's setting (full on) stays */
#endif
  PIN_LO(GPIOA, 10); pin_mode(GPIOA, 10, PM_OUT2);        /* Summer stumm */
  if (pct >= 100) { TIM2_CCER_ = 0; TIM2_CR1_ = 0; pin_mode(GPIOA, 2, PM_OUT50); PIN_HI(GPIOA, 2); return; }
  if (pct < 10) pct = 10;
  RCC_APB1ENR_ |= 1u;
  pin_mode(GPIOA, 2, PM_AF50);
  TIM2_CR1_ = 0;
  TIM2_PSC_ = cpu_hz / 1000000u - 1u;
  TIM2_ARR_ = 1999;
  TIM2_CCR3_ = (uint32_t)(20 * pct);
  TIM2_CCMR2_ = 0x68;
  TIM2_CCER_ = 1u << 8;
  TIM2_EGR_ = 1;
  TIM2_CR1_ = 0x81;
}
void lv_tempo(int eco) { (void)eco; }

/* Summer an PA10 (passiv, braucht ein Signal): Zeitgeber 1 Kanal 3, 50 % Tastverhaeltnis; wird in lv_keys() wieder abgeschaltet */
static uint32_t beep_until; static int beep_on;
static void beep_off(void) { TIM1_CCER = 0; TIM1_CR1 = 0; PIN_LO(GPIOA, 10); pin_mode(GPIOA, 10, PM_OUT2); beep_on = 0; }
void lv_beep(int hz, int ms) {
  if (hz < 100) hz = 100;
  if (hz > 8000) hz = 8000;
  RCC_APB2ENR_ |= 1u << 11;
  pin_mode(GPIOA, 10, PM_AF50);
  TIM1_CR1 = 0;
  TIM1_PSC = cpu_hz / 1000000u - 1u;
  TIM1_ARR = 1000000u / (uint32_t)hz - 1u;
  TIM1_CCR3 = TIM1_ARR / 2;
  TIM1_CCMR2 = 0x68;
  TIM1_CCER = 1u << 8;
  TIM1_BDTR = 1u << 15;
  TIM1_EGR = 1;
  TIM1_CR1 = 0x81;
  beep_on = 1; beep_until = now_ms() + (uint32_t)ms;
}

/* ---------------- Tasten, Touch, Akku ---------------- */
/* Labor: `key l|r|p [ms]` und `tap X Y [ms]` an der Konsole druecken Taste und Bildschirm ohne Hand (zum Pruefen der Bildschirme) */
static int inj_keys; static uint32_t inj_key_until;
static int inj_ra, inj_rb; static uint32_t inj_touch_until;
void lv_inject_key(int mask, int ms) { inj_keys = mask; inj_key_until = now_ms() + (uint32_t)ms; }
void lv_inject_raw_touch(int a, int b, int ms) { inj_ra = a; inj_rb = b; inj_touch_until = now_ms() + (uint32_t)ms; }
int lv_keys(void) {
  if (beep_on && (int32_t)(now_ms() - beep_until) >= 0) beep_off();
  if ((int32_t)(inj_key_until - now_ms()) > 0) return inj_keys;
  int b = buttons();
  return (b & BTN_LEFT ? LV_KEY_LEFT : 0) | (b & BTN_RIGHT ? LV_KEY_RIGHT : 0) | (b & BTN_MID ? LV_KEY_PUSH : 0);
}
int lv_touch_raw(int *a, int *b) {
  if ((int32_t)(inj_touch_until - now_ms()) > 0) { *a = inj_ra; *b = inj_rb; return 1; }
  return touch_raw(a, b);
}
int lv_vbat_mv(void) { return bat_pin_mv() * 2 + vbat_offset_mv; }

/* ---------------- Flash (zweite Bank, die Originalfirmware benutzt sie nicht) ---------------- */
int lv_flash_erase(uint32_t addr, uint32_t len) {
  if (addr < LV_FLASH_BASE || addr + len > LV_FLASH_END) return 0;
  return flash2_erase(addr, len);
}
int lv_flash_write(uint32_t addr, const void *data, uint32_t len) {
  if (addr < LV_FLASH_BASE || addr + len > LV_FLASH_END) return 0;
  return flash2_write(addr, data, len);
}
int lv_flash_kb(void) { return 1024; }
void lv_config_clear(void) {
  lv_flash_erase(LV_FLASH_BASE, 2048);
  *(volatile uint32_t *)0xE000ED0C = 0x05FA0004;
  for (;;) {}
}

void lv_bootloader(void) {
  /* Das Hersteller-Ladeprogramm (0x08000000) wird nur beim Einschalten/Reset mit gehaltener mittlerer Taste zum USB-Laufwerk.
     Darum ein sauberer System-Reset; die Taste haelt der Bediener (der Bildschirm sagt es). */
  __asm volatile ("cpsid i");
  *(volatile uint32_t *)0xE000ED0C = 0x05FA0004;   /* SCB->AIRCR: SYSRESETREQ */
  for (;;) {}
}

/* Besitzertext (Rufzeichen): eigene 2-KB-Seite hinter dem Kalibrierbereich, 0x080D0000. Aufbau: "OWN1", Laenge (1 Byte), Text, Rest 0xFF.
   Die Originalfirmware und der Hersteller-Ladeprogramm benutzen den Bereich nicht. */
#ifdef DT_FV2_REVC
#define LV_OWNER_ADDR 0x0807F800u
#else
#define LV_OWNER_ADDR 0x080D0000u
#endif
static int drive_callsign(char *out, int max);
int lv_owner_stored(char *out, int max) {
  const uint8_t *p = (const uint8_t *)LV_OWNER_ADDR;
  if (p[0] != 'O' || p[1] != 'W' || p[2] != 'N' || p[3] != '1' || p[4] > 50) return 0;
  int n = 0;
  for (; n < p[4] && n < max - 1; n++) { char c = (char)p[5 + n]; if (c < 32 || c > 126) break; out[n] = c; }
  out[n] = 0;
  return n;
}
int lv_owner_set(const char *text) {          /* "" loescht; 1 = gespeichert und zurueckgelesen */
  uint8_t b[56]; memset(b, 0xFF, sizeof b);
  int n = 0;
  while (text[n] && n < 50) { char c = text[n]; if (c < 32 || c > 126) return 0; n++; }
  if (text[n]) return 0;                        /* laenger als 50 Zeichen */
  if (!flash2_erase(LV_OWNER_ADDR, 2048)) return 0;
  if (!n) return 1;
  b[0] = 'O'; b[1] = 'W'; b[2] = 'N'; b[3] = '1'; b[4] = (uint8_t)n;
  memcpy(b + 5, text, (size_t)n);
  if (!flash2_write(LV_OWNER_ADDR, b, 56)) return 0;
  char t[52]; return lv_owner_stored(t, sizeof t) == n && !memcmp(t, text, (size_t)n);
}
int lv_callsign(char *out, int max) {         /* gespeicherter Text, sonst callsign.txt vom Laufwerk */
  int n = lv_owner_stored(out, max);
  return n ? n : drive_callsign(out, max);
}

/* callsign.txt aus dem USB-Laufwerk (FAT16 im SPI-Flash, wie die Originalfirmware): Text fuer das Startbild, hoechstens 50 Zeichen */
static int drive_callsign(char *out, int max) {
  uint8_t b[32];
  spi_flash_read(0, b, 32);
  unsigned bps = b[11] | b[12] << 8, spc = b[13], rsv = b[14] | b[15] << 8, nfat = b[16], rent = b[17] | b[18] << 8, spf = b[22] | b[23] << 8;
  if (bps != 512 || !spc || !nfat || !spf || rent > 512 || rent < 16) return 0;
  uint32_t root = (rsv + nfat * spf) * 512u, data = root + rent * 32u;
  for (unsigned i = 0; i < rent; i++) {
    spi_flash_read(root + i * 32u, b, 32);
    if (b[0] == 0) return 0;                                   /* end of the directory */
    if (b[0] == 0xE5 || b[11] == 0x0F || (b[11] & 0x18)) continue;
    if (memcmp(b, "CALLSIGNTXT", 11)) continue;
    uint32_t cl = b[26] | b[27] << 8, size = b[28] | b[29] << 8 | b[30] << 16 | (uint32_t)b[31] << 24;
    if (cl < 2 || !size) return 0;
    if (size > 50) size = 50;
    if (size > (uint32_t)max - 1) size = (uint32_t)max - 1;
    spi_flash_read(data + (cl - 2) * spc * 512u, (uint8_t *)out, size);
    int n = 0;
    for (uint32_t k = 0; k < size; k++) { char c = out[k]; if (c < 32 || c > 126) break; out[n++] = c; }
    while (n && out[n - 1] == ' ') n--;
    out[n] = 0;
    return n;
  }
  return 0;
}

/* ---------------- SD-Karte, Uhr, Firmware-Werkzeuge: gibt es hier nicht ---------------- */
int lv_sd_write(const char *name, const void *data, uint32_t len) { (void)name; (void)data; (void)len; return -1; }
int lv_sd_read(const char *name, void *data, uint32_t len) { (void)name; (void)data; (void)len; return -1; }
int lv_sd_new(const char *stem, const char *ext, char name[13]) { (void)stem; (void)ext; (void)name; return -1; }
void lv_sd_put(const void *data, uint32_t len) { (void)data; (void)len; }
int lv_sd_end(void) { return -1; }
int lv_sd_clean(void) { return -1; }
int lv_sd_format(void (*prog)(int pct)) { (void)prog; return -1; }
int lv_clock_get(int t[6]) { (void)t; return -1; }
int lv_clock_set(const int t[6]) { (void)t; return -1; }
int lv_fw_dump(char name[13], void (*prog)(int pct)) { (void)name; (void)prog; return -1; }
int lv_fw_update(void (*prog)(int pct)) { (void)prog; return -1; }
int lv_fw_pick(int i, lv_file_t *out) { (void)i; (void)out; return -1; }
int lv_fw_check(const lv_file_t *f, char ver[12]) { (void)f; (void)ver; return -1; }
int lv_fw_install(const lv_file_t *f, void (*prog)(int pct)) { (void)f; (void)prog; return -1; }
void boot_stage(int s) { (void)s; }
int boot_info(int *total, int *stage) { *total = 0; *stage = 0; return 0; }

/* ---------------- Konsole und Rechner ---------------- */
void lv_console(const char *s) { con_puts(s); }
void lv_console_bytes(const void *p, int n) { con_write((const char *)p, n); }
void lv_console_poll(void) { usb_poll(); usb_take_line(); }

int  pc_active(void) { return 0; }
int  pc_pending(void) { return usb_line_pending(); }
int  pc_take_shot(void) { return 0; }
volatile int g_vbat_mv;
void pc_battery(int mv) { g_vbat_mv = mv; }
void pc_screen_reset(void) {}
void pc_run(void) {}

/* ---------------- Start ---------------- */
int lv_init(void) {
  int flags = 0;
  int rf = rf_init();
  if (!(rf & RF_ADC_RUNNING)) flags |= LV_NO_CLOCK;
  if (!(rf & RF_SI5351_FOUND)) flags |= LV_NO_SYNTH;
  return flags;
}

/* Absturz: Ort und Ursache auf den Bildschirm (zum Abfotografieren) */
__attribute__((noreturn)) void fault_show(const uint32_t *frame) {
  char b[40] = "at ", *p = b + 3;
  if ((uint32_t)frame >= 0x20000000u && (uint32_t)frame <= 0x2000FFE0u) p = fmt_hex(p, frame[6], 8);
  memcpy(p, "  cause ", 8);
  fmt_hex(p + 8, REG(0xE000ED28), 8);
  fill(0, 0, LCD_W, LCD_H, 0);
  text(LCD_W / 2, 300, &dt_font_big, 0xFA28, 0, 1, "SimpleVNA ABGESTUERZT");
  text(LCD_W / 2, 340, &dt_font_body, 0xFFFF, 0, 1, b);
  for (;;) { usb_poll(); }
}
void spurious_irq(uint32_t n) { (void)n; }

void dipstick_poll(void);
int main(void) {
#ifndef DT_FV2_REVC
  *(volatile uint32_t *)0xE000ED88 |= 0xFu << 20;   /* the floating-point unit: the whole build uses it (Rev.C: Cortex-M3, none) */
  __asm volatile ("dsb\n isb");
#endif
  __asm volatile ("cpsid i");
  for (int n = 0; n < 8; n++) { NVIC_ICER(n) = 0xFFFFFFFF; NVIC_ICPR(n) = 0xFFFFFFFF; }
  SYST_CSR = 0;
  SCB_VTOR = 0x08010000;
  hw_clock_init();
  hw_gpio_init();
  lcd_init();
#ifdef DT_FV2_REVC
  /* Schutz: diese Datei ist fuer den Cortex-M3 der Rev.C. Auf einem Cortex-M4 (Rev.D, C3) sagt sie es auf dem Bildschirm statt falsch zu messen. */
  if (((*(volatile uint32_t *)0xE000ED00u) >> 4 & 0xFFFu) != 0xC23u) {
    fill(0, 0, LCD_W, LCD_H, 0);
    text(LCD_W / 2, 250, &dt_font_big, 0xFA28, 0, 1, "Falsche Datei");
    text(LCD_W / 2, 300, &dt_font_body, 0xFFFF, 0, 1, "Diese Datei ist nur fuer die Rev. C");
    text(LCD_W / 2, 330, &dt_font_body, 0xFFFF, 0, 1, "(Prozessor Cortex-M3). Dein Geraet");
    text(LCD_W / 2, 360, &dt_font_body, 0xFFFF, 0, 1, "hat einen anderen Prozessor: bitte die");
    text(LCD_W / 2, 390, &dt_font_body, 0xFFFF, 0, 1, "Rev.-D-Datei nehmen.");
    text(LCD_W / 2, 450, &dt_font_body, 0xFFFF, 0, 1, "Zurueck: Mitteltaste halten, einschalten,");
    text(LCD_W / 2, 480, &dt_font_body, 0xFFFF, 0, 1, "Originaldatei als update.bin kopieren.");
    for (;;) { usb_poll(); }
  }
#endif
  time_init();
  bat_init();
  touch_init();
  usb_init();
  fill(0, 0, LCD_W, LCD_H, 0);
  for (;;) { usb_poll(); dipstick_poll(); }
}
