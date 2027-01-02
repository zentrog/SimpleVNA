/*
 * SimpleVNA fuer den NanoVNA-F V2: Textkonsole ueber USB (Befehle wie bei der Hersteller-Firmware, damit
 * SimpleVNA PC und NanoVNA-Saver das Geraet erkennen). Die Konsole liefert ROHWERTE ohne Kalibrierung im Geraet
 * (die Kalibrierung macht das Programm auf dem Rechner); die Bedienung am Geraet rechnet weiter wie bisher.
 * GPL v3 oder neuer.
 */
#include <string.h>
#include "hw.h"
#include "rf.h"
#include "usb.h"

#ifndef SV_VERSION
#define SV_VERSION "0.1"
#endif
#define CON_PTS_MAX 301u
#define F_MIN 50000u
#define F_MAX 3000000000u

static uint32_t sw_start = 50000, sw_stop = 3000000000u, sw_n = 101;
static float sdat[2][CON_PTS_MAX][2];
static int sdat_ok;
#ifdef DT_FV2_REVC
static uint32_t nsamp = 360;
#else
static uint32_t nsamp = 900;
#endif           /* Abtastwerte je Messung: 0,6 ms bei 1,5 MHz Abtastrate */

static int ieq(const char *a, const char *b) { for (; *a && *b; a++, b++) { char x = *a, y = *b; if (x >= 'A' && x <= 'Z') x += 32; if (y >= 'A' && y <= 'Z') y += 32; if (x != y) return 0; } return *a == *b; }
static int64_t num(const char *s) {
  int64_t v = 0; int neg = 0;
  if (*s == '-') { neg = 1; s++; }
  while (*s >= '0' && *s <= '9') v = v * 10 + (*s++ - '0');
  if (*s == 'k' || *s == 'K') v *= 1000; else if (*s == 'M') v *= 1000000; else if (*s == 'G') v *= 1000000000;
  return neg ? -v : v;
}
static uint32_t freq_clamp(int64_t f) { return f < F_MIN ? F_MIN : f > F_MAX ? F_MAX : (uint32_t)f; }
static uint32_t freq_nr(uint32_t i) { return sw_n < 2 ? sw_start : (uint32_t)(sw_start + (uint64_t)(sw_stop - sw_start) * i / (sw_n - 1)); }

static void put_freq(uint32_t f) { con_udec(f); }
static void put_pair(float a, float b) { con_float(a, 6); con_putc(' '); con_float(b, 6); }
/* eine Messzeile: mask Bit 0 Frequenz, Bit 1 S11, Bit 2 S21 */
static void line_out(uint32_t f, uint32_t mask, const float *r) {
  if (mask & 1) { put_freq(f); con_putc(' '); }
  if (mask & 2) { put_pair(r[0], r[1]); con_putc(' '); }
  if (mask & 4) { put_pair(r[2], r[3]); con_putc(' '); }
  con_puts("\r\n");
}
static void measure_point(uint32_t f, uint32_t mask, float *r) {
  cf_t g;
  rf_set_freq(f);
  r[0] = r[1] = r[2] = r[3] = 0;
  if (mask & 2) { if (rf_measure_s11(&g, nsamp)) { r[0] = g.re; r[1] = g.im; } }
  if (mask & 4) { if (rf_measure_s21(&g, nsamp)) { r[2] = g.re; r[3] = g.im; } }
}
static void measure_all(void) {
  for (uint32_t i = 0; i < sw_n; i++) {
    float r[4]; measure_point(freq_nr(i), 6, r);
    sdat[0][i][0] = r[0]; sdat[0][i][1] = r[1]; sdat[1][i][0] = r[2]; sdat[1][i][1] = r[3];
    usb_poll();
  }
  sdat_ok = 1;
}
static uint32_t uid_word(int i) { return REG(0x1FFFF7E8 + 4 * i); }

#ifdef SV_HOST
/* ---- Update ohne Taste: update.bin in das USB-Laufwerk (FAT16 im SPI-Flash) schreiben. Der Hersteller-Lader sucht bei jedem normalen
   Start dort nach update.bin, schreibt sie auf 0x08010000, loescht sie und startet die Anwendung. Der Lader selbst bleibt unberuehrt.
   Ablauf: upd b <Groesse> <crc32>  (Platz suchen und loeschen), upd d <Versatz> <hex>  (Daten, je 64 Byte), upd e  (pruefen, dann erst
   FAT und Verzeichniseintrag schreiben). Erst der letzte Schritt macht die Datei sichtbar; ein abgebrochener Versuch hinterlaesst nichts. ---- */
#define UPD_MAX     (224u * 1024u)
#define UPD_CHIP    0x200000u
static struct { uint32_t size, crc, c0, ncl, root, data, fat, dir_slot; uint8_t open; } upd;
static uint32_t crc32_upd(uint32_t c, const uint8_t *p, uint32_t n) {
  c = ~c;
  while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u))); }
  return ~c;
}
static int hexv(char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; }
/* Bytes im Chip aendern: jeder betroffene 4-KB-Block wird gelesen, geaendert, geloescht und zurueckgeschrieben (Messpuffer als Zwischenspeicher) */
static int sf_patch(uint32_t addr, const uint8_t *d, uint32_t n) {
  uint8_t *buf = (uint8_t *)sdat; sdat_ok = 0;
  while (n) {
    uint32_t base = addr & ~0xFFFu, off = addr - base, m = 4096u - off; if (m > n) m = n;
    spi_flash_read(base, buf, 4096);
    memcpy(buf + off, d, m);
    if (!spi_flash_erase4k(base)) return 0;
    for (uint32_t p = 0; p < 4096; p += 256) {
      uint32_t k = 0; while (k < 256 && buf[p + k] == 0xFF) k++;
      if (k < 256 && !spi_flash_program(base + p, buf + p, 256)) return 0;
    }
    uint8_t chk[64];
    for (uint32_t p = 0; p < m; p += 64) {
      uint32_t l = m - p < 64 ? m - p : 64; spi_flash_read(addr + p, chk, l);
      if (memcmp(chk, d + p, l)) return 0;
    }
    addr += m; d += m; n -= m;
  }
  return 1;
}
static void upd_cmd(int n, char **arg) {
  uint8_t b[64];
  if (n >= 2 && arg[1][0] == 'b' && n >= 4) {
    uint32_t size = (uint32_t)num(arg[2]), crc = 0; for (const char *q = arg[3]; *q; q++) { int v = hexv(*q); if (v < 0) break; crc = crc << 4 | (uint32_t)v; }
    upd.open = 0;
    if (!size || size > UPD_MAX) { con_puts("error size\r\n"); return; }
    if (spi_flash_status() & 0x1C) { con_puts("error protected\r\n"); return; }
    spi_flash_read(0, b, 64);
    unsigned bps = b[11] | b[12] << 8, spc = b[13], rsv = b[14] | b[15] << 8, nfat = b[16], rent = b[17] | b[18] << 8, spf = b[22] | b[23] << 8;
    if (bps != 512 || spc != 1 || nfat != 1 || !spf || rent != 512) { con_puts("error drive\r\n"); return; }
    uint8_t sg[2]; spi_flash_read(510, sg, 2); if (sg[0] != 0x55 || sg[1] != 0xAA) { con_puts("error drive\r\n"); return; }
    upd.size = size; upd.crc = crc; upd.ncl = (size + 511) / 512; upd.fat = rsv * 512u; upd.root = (rsv + nfat * spf) * 512u; upd.data = upd.root + rent * 32u;
    uint32_t last = (UPD_CHIP - upd.data) / 512u + 1u;                      /* hoechste Clusternummer */
    /* Verzeichnis: Platz fuer update.bin (vorhandener Eintrag wird ersetzt, sonst der erste freie) */
    upd.dir_slot = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < rent; i++) {
      spi_flash_read(upd.root + i * 32u, b, 32);
      if (!memcmp(b, "UPDATE  BIN", 11)) { upd.dir_slot = i; break; }
      if ((b[0] == 0 || b[0] == 0xE5) && upd.dir_slot == 0xFFFFFFFFu) { upd.dir_slot = i; if (b[0] == 0) break; }
    }
    if (upd.dir_slot == 0xFFFFFFFFu) { con_puts("error dir\r\n"); return; }
    /* ab Cluster 8 (4-KB-Grenze), freie Strecke suchen */
    uint32_t run = 0, c0 = 0;
    for (uint32_t c = 8; c <= last; c++) {
      uint8_t e[2]; spi_flash_read(upd.fat + 2u * c, e, 2);
      if (e[0] == 0 && e[1] == 0) { if (!run) { if ((c & 7u) != 0) continue; c0 = c; } if (++run >= upd.ncl) break; } else run = 0;
    }
    if (run < upd.ncl) { con_puts("error full\r\n"); return; }
    upd.c0 = c0;
    uint32_t a = upd.data + (c0 - 2u) * 512u, end = a + ((upd.ncl * 512u + 4095u) & ~4095u);
    for (; a < end; a += 4096) if (!spi_flash_erase4k(a)) { con_puts("error erase\r\n"); return; }
    upd.open = 1; con_puts("ok\r\n"); return;
  }
  if (n >= 4 && arg[1][0] == 'd') {
    uint32_t off = (uint32_t)num(arg[2]); const char *h = arg[3]; int len = 0;
    if (!upd.open || off >= upd.size) { con_puts("error state\r\n"); return; }
    while (h[0] && h[1] && len < 64) { int x = hexv(h[0]), y = hexv(h[1]); if (x < 0 || y < 0) break; b[len++] = (uint8_t)(x << 4 | y); h += 2; }
    if (!len || (off & 255u) + (uint32_t)len > 256u || off + (uint32_t)len > upd.ncl * 512u) { con_puts("error data\r\n"); return; }
    if (!spi_flash_program(upd.data + (upd.c0 - 2u) * 512u + off, b, (uint32_t)len)) { con_puts("error write\r\n"); return; }
    con_puts("ok\r\n"); return;
  }
  if (n >= 2 && arg[1][0] == 'e') {
    if (!upd.open) { con_puts("error state\r\n"); return; }
    uint32_t crc = 0, a = upd.data + (upd.c0 - 2u) * 512u;
    for (uint32_t i = 0; i < upd.size; i += 64) { uint32_t l = upd.size - i < 64 ? upd.size - i : 64; spi_flash_read(a + i, b, l); crc = crc32_upd(crc, b, l); usb_poll(); }
    if (crc != upd.crc) { upd.open = 0; con_puts("error crc\r\n"); return; }
    /* erst die FAT-Kette, dann der Verzeichniseintrag */
    uint8_t fe[2 * 448]; if (upd.ncl > 448) { con_puts("error size\r\n"); return; }
    for (uint32_t i = 0; i < upd.ncl; i++) { uint32_t nx = i + 1 < upd.ncl ? upd.c0 + i + 1 : 0xFFFFu; fe[2 * i] = (uint8_t)nx; fe[2 * i + 1] = (uint8_t)(nx >> 8); }
    if (!sf_patch(upd.fat + 2u * upd.c0, fe, 2u * upd.ncl)) { upd.open = 0; con_puts("error fat\r\n"); return; }
    uint8_t de[32]; memset(de, 0, sizeof de); memcpy(de, "UPDATE  BIN", 11); de[11] = 0x20;
    de[16] = 0x99; de[17] = 0x5D; de[24] = 0x99; de[25] = 0x5D;               /* 25.12.2026 */
    de[26] = (uint8_t)upd.c0; de[27] = (uint8_t)(upd.c0 >> 8);
    de[28] = (uint8_t)upd.size; de[29] = (uint8_t)(upd.size >> 8); de[30] = (uint8_t)(upd.size >> 16); de[31] = (uint8_t)(upd.size >> 24);
    if (!sf_patch(upd.root + upd.dir_slot * 32u, de, 32)) { upd.open = 0; con_puts("error dir\r\n"); return; }
    upd.open = 0; con_puts("ok\r\n"); return;
  }
  con_puts("usage: upd b <size> <crc32> | upd d <offset> <hex> | upd e\r\n");
}
#endif

void console_line(char *c) {
  char *arg[6]; int n = 0;
  for (char *p = c; *p && n < 6;) { while (*p == ' ') *p++ = 0; if (!*p) break; arg[n++] = p; while (*p && *p != ' ') p++; }
  if (!n) return;
  const char *k = arg[0];
  if (ieq(k, "version")) { con_puts("0.6.5-SimpleVNA " SV_VERSION "\r\n"); return; }
  if (ieq(k, "info")) {
    con_puts("Model:        NanoVNA-F_V2\r\n");
    con_puts("Frequency:    50k ~ 3GHz\r\n");
#ifdef DT_FV2_REVC
    con_puts("Hardware:     Rev.C\r\n");
#else
    con_puts("Hardware:     Rev.D\r\n");
#endif
    con_puts("Chip-ID:      DBGMCU "); con_hex(REG(0xE0042000), 8); con_puts(" CPUID "); con_hex(REG(0xE000ED00), 8); con_puts("\r\n");
    con_puts("Firmware:     SimpleVNA F V2 " SV_VERSION " (Konsole liefert Rohwerte) [p:" "301" "]\r\n");
    con_puts("Build time:   " __DATE__ " - " __TIME__ "\r\n");
    return;
  }
  if (ieq(k, "help")) {
    con_puts("commands: help version info SN vbat LCD_ID resolution sweep scan frequencies data cwfreq cal pause resume reset meas p2var upd fr\r\n");
    return;
  }
  if (ieq(k, "SN")) { uint8_t r[33]; if (sn_chip_read(r)) { for (int i = 3; i < 11; i++) con_hex(r[i], 2); con_puts("\r\n"); return; } }   /* the serial number chip, like the stock firmware; the chip's unique ID if it does not answer */
  if (ieq(k, "SN")) { for (int i = 2; i >= 0; i--) con_hex(uid_word(i), 8); con_puts("\r\n"); return; }
  if (ieq(k, "vbat")) { con_dec(bat_pin_mv() * 2); con_puts(" mV\r\n"); return; }
  if (ieq(k, "LCD_ID")) { for (int i = 0; i < 3; i++) con_hex(lcd_id[i], 2); con_puts("\r\n"); return; }
  if (ieq(k, "resolution")) { con_dec(LCD_W); con_putc(','); con_dec(LCD_H); con_puts("\r\n"); return; }
  if (ieq(k, "reset")) { con_flush(); REG(0xE000ED0C) = 0x05FA0004; for (;;) {} }
  if (ieq(k, "sweep")) {
    if (n >= 3) {
      uint32_t a = freq_clamp(num(arg[1])), b = freq_clamp(num(arg[2]));
      if (b < a) { uint32_t t = a; a = b; b = t; }
      sw_start = a; sw_stop = b;
      if (n >= 4) { int64_t p = num(arg[3]); sw_n = p < 1 ? 1 : p > (int64_t)CON_PTS_MAX ? CON_PTS_MAX : (uint32_t)p; }
      sdat_ok = 0;
    } else { con_udec(sw_start); con_putc(' '); con_udec(sw_stop); con_putc(' '); con_udec(sw_n); con_puts("\r\n"); }
    return;
  }
  if (ieq(k, "frequencies")) { for (uint32_t i = 0; i < sw_n; i++) { con_udec(freq_nr(i)); con_puts("\r\n"); } return; }
  if (ieq(k, "scan")) {
    if (n < 4) { con_puts("usage: scan {start(Hz)} {stop(Hz)} [points] [outmask]\r\n"); return; }
    uint32_t a = freq_clamp(num(arg[1])), b = freq_clamp(num(arg[2]));
    int64_t p = num(arg[3]); uint32_t m = n >= 5 ? (uint32_t)num(arg[4]) : 3;
    if (b < a) { uint32_t t = a; a = b; b = t; }
    sw_start = a; sw_stop = b; sw_n = p < 1 ? 1 : p > (int64_t)CON_PTS_MAX ? CON_PTS_MAX : (uint32_t)p;
    sdat_ok = 0;
    for (uint32_t i = 0; i < sw_n; i++) {
      float r[4];
      measure_point(freq_nr(i), m, r);
      line_out(freq_nr(i), m, r);
      usb_poll();
    }
    return;
  }
  if (ieq(k, "data")) {
    int ch = n >= 2 ? (int)num(arg[1]) : 0;
    if (ch == 0 || !sdat_ok) measure_all();
    if (ch == 0 || ch == 1) for (uint32_t i = 0; i < sw_n; i++) { float r[4] = {sdat[ch][i][0], sdat[ch][i][1], 0, 0}; line_out(0, 2, r); }
    return;
  }
  if (ieq(k, "cwfreq")) { if (n >= 2) rf_set_freq(freq_clamp(num(arg[1]))); return; }
  if (ieq(k, "meas")) {      /* Fehlersuche: Pegel (dB unter Vollaussteuerung) von Referenz, Messtor 1 und Tor 2 bei einer Frequenz */
    uint32_t f = freq_clamp(n >= 2 ? num(arg[1]) : 10000000);
    rf_meas_t m; rf_set_freq(f); rf_measure(&m, nsamp);
    con_puts("ref "); con_dec((int32_t)rf_level_db(&m.ref, nsamp)); con_puts(" dut "); con_dec((int32_t)rf_level_db(&m.dut, nsamp));
    con_puts(" aux "); con_dec((int32_t)rf_level_db(&m.aux, nsamp)); con_puts(" lo "); con_dec(m.lo); con_puts(" hi "); con_dec(m.hi); con_puts("\r\n");
    return;
  }
#ifdef SV_HOST
  if (ieq(k, "key")) { extern void lv_inject_key(int, int); int m = n < 2 ? 4 : arg[1][0] == 'l' ? 1 : arg[1][0] == 'r' ? 2 : 4; lv_inject_key(m, n >= 3 ? (int)num(arg[2]) : 150); con_puts("ok\r\n"); return; }
  if (ieq(k, "tapraw")) { extern void lv_inject_raw_touch(int, int, int); lv_inject_raw_touch((int)num(arg[1]), (int)num(arg[2]), n >= 4 ? (int)num(arg[3]) : 200); con_puts("ok\r\n"); return; }
  if (ieq(k, "touchcal")) { extern void lv_config_clear(void); con_puts("ok\r\n"); lv_config_clear(); return; }   /* settings erased: restart asks for the 3 crosses */
  if (ieq(k, "logo")) { extern void dipstick_logo_trace(void); dipstick_logo_trace(); con_puts("E\r\n"); return; }
  if (ieq(k, "upd")) { upd_cmd(n, arg); return; }
  if (ieq(k, "fr")) {                         /* eigenen Programmspeicher lesen (Sicherung): fr <hex-Adresse> <Laenge>, nur 0x08010000..0x08047FFF, Zeilen zu 64 Byte */
    uint32_t a0 = 0, len = n >= 3 ? (uint32_t)num(arg[2]) : 0;
    for (const char *q = n >= 2 ? arg[1] : ""; *q; q++) { int v = hexv(*q); if (v < 0) break; a0 = a0 << 4 | (uint32_t)v; }
    if (a0 < 0x08010000u || len == 0 || len > 4096u || a0 + len > 0x08048000u || (len & 63u)) { con_puts("error range\r\n"); return; }
    for (uint32_t i = 0; i < len; i += 64) { const uint8_t *p = (const uint8_t *)(a0 + i); for (int j = 0; j < 64; j++) con_hex(p[j], 2); con_puts("\r\n"); usb_poll(); }
    con_puts("ok\r\n"); return;
  }
  if (ieq(k, "snraw")) { uint8_t r[33]; int ok = sn_chip_read(r); con_puts(ok ? "" : "no answer"); for (int i = 0; ok && i < 33; i++) con_hex(r[i], 2); con_puts("\r\n"); return; }
  if (ieq(k, "beep")) { extern void lv_beep(int, int); lv_beep(n >= 2 ? (int)num(arg[1]) : 1000, n >= 3 ? (int)num(arg[2]) : 300); con_puts("ok\r\n"); return; }
  if (ieq(k, "owner")) {                      /* owner text (call sign): `owner` shows it, `owner TEXT` stores it, `owner -` clears it */
    extern int lv_owner_set(const char *); extern int lv_callsign(char *, int); extern void dt_owner_set(const char *);
    char t[56]; int m = 0;
    if (n >= 2) {
      for (int i = 1; i < n; i++) { if (i > 1 && m < 50) t[m++] = ' '; for (const char *q = arg[i]; *q && m < 50; q++) t[m++] = *q; }
      t[m] = 0;
      if (m == 1 && t[0] == '-') t[0] = 0;
      if (!lv_owner_set(t)) { con_puts("error\r\n"); return; }
      dt_owner_set(t);
    }
    m = lv_callsign(t, sizeof t); con_puts(m > 0 ? t : ""); con_puts("\r\n"); return;
  }
  if (ieq(k, "callsign")) { extern int lv_callsign(char *, int); char t[52]; int n = lv_callsign(t, sizeof t); con_puts(n > 0 ? t : "(none)"); con_puts("\r\n"); return; }
  if (ieq(k, "shot")) { extern void dipstick_screenshot(void); dipstick_screenshot(); con_puts("E\r\n"); return; }
#endif
  if (ieq(k, "p2var")) { extern int rf_p2_var; if (n >= 2) rf_p2_var = (int)num(arg[1]); con_dec(rf_p2_var); con_puts("\r\n"); return; }
  if (ieq(k, "cal") || ieq(k, "pause") || ieq(k, "resume") || ieq(k, "save") || ieq(k, "recall") || ieq(k, "saveconfig") ||
      ieq(k, "clearconfig") || ieq(k, "trace") || ieq(k, "marker") || ieq(k, "edelay") || ieq(k, "touchcal") ||
      ieq(k, "touchtest") || ieq(k, "beep") || ieq(k, "pwm") || ieq(k, "lcd") || ieq(k, "capture")) return;
  con_puts(k); con_puts("?\r\n");
}
