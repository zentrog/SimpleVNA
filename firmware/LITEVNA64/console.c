/*
 * DipStick for the LiteVNA 64: the USB console (a serial port, plain text).
 * AetherVNA's usb.c hands each line typed to console_line(). Only what a
 * DipStick user or tester needs is here; AetherVNA's measurement commands
 * belong to AetherVNA's own firmware.
 * GPL v3 or later, like DipStick and AetherVNA.
 */
#include "aether/hw.h"
#include "aether/vna.h"
#include "board.h"

void sd_bench(void);   /* labor */
void sd_bench2(void);
void sd_bench3(void);
void lab_takt(void);
void lab_sdtime(const char *name, uint32_t len);
void lv_spi_set(int d);
void lv_spi_test(void);
#ifndef DT_BUILD
#define DT_BUILD "unknown"
#endif

static void clock_line(void)
{
    int t[6], r = lv_clock_get(t);
    if (r < 0) { con_puts("error: no clock crystal\r\n"); return; }
    if (!r) { con_puts("time not set; use: time 2026-12-31 23:59:00\r\n"); return; }
    char s[] = "0000-00-00 00:00:00\r\n";
    static const uint8_t at[6] = { 0, 5, 8, 11, 14, 17 };
    for (int i = 0; i < 6; i++) for (int k = (i ? 1 : 3), v = t[i]; k >= 0; k--, v /= 10) s[at[i] + k] = (char)('0' + v % 10);
    con_puts(s);
}
/* "2026-12-31 23:59[:00]": numbers in order, anything else separates them */
static void clock_set(const char *a)
{
    int t[6] = { 0 }, n = 0;
    while (*a && n < 6) {
        if (*a < '0' || *a > '9') { a++; continue; }
        int v = 0; while (*a >= '0' && *a <= '9' && v < 100000) v = v * 10 + (*a++ - '0');
        t[n++] = v;
    }
    if (n < 5 || lv_clock_set(t)) con_puts("error: use: time 2026-12-31 23:59:00\r\n");
    else clock_line();
}

static int streq(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }

/* "-1234" -> 1, *v = -1234; nothing there -> 0 */
static int int_arg(const char *a, int32_t *v)
{
    while (*a == ' ') a++;
    int neg = *a == '-'; if (*a == '-' || *a == '+') a++;
    if (*a < '0' || *a > '9') return 0;
    int32_t x = 0; while (*a >= '0' && *a <= '9' && x < 10000000) x = x * 10 + (*a++ - '0');
    *v = neg ? -x : x;
    return 1;
}
static const char *const stage_name[10] = { "-", "reset", "clocks", "reference clock", "USB", "synthesizers", "screen",
                                            "settings", "screens", "running" };
static void boot_line(void)
{
    int total, st, w = boot_info(&total, &st);
    con_puts(w ? "this start followed a watchdog reset\r\n" : "this start was normal\r\n");
    con_puts("watchdog resets since power-on: "); con_udec((uint32_t)total);
    if (total) { con_puts(", the last at stage "); con_udec((uint32_t)st); con_puts(" ("); con_puts(stage_name[st % 10]); con_puts(")"); }
    con_puts("\r\nreference clock: "); con_puts(clock_on_tcxo() ? "TCXO 24 MHz\r\n" : "internal (emergency mode, no measuring)\r\n");
    con_puts("low-band chip set up again: "); con_udec(ms_retries); con_puts("\r\n");
}

void console_line(char *line)
{
    while (*line == ' ') line++;
    char *e = line;
    while (*e && *e != ' ') e++;
    char *args = *e ? e + 1 : e;
    *e = 0;
    if (!*line) return;
    if (streq(line, "help")) {
        con_puts("version     what is running\r\n"
                 "capture     the screen as text (AetherVNA's host/screenshot.py makes a PNG)\r\n"
                 "usb         what the USB link has been through\r\n"
                 "time        clock: \"time\" shows it, \"time 2026-12-31 23:59:00\" sets it\r\n"
                 "sweep       failed and doubtful points of the last sweep\r\n"
                 "calinfo    the calibration in use, and each band's own record\r\n"
                 "p2 [0-5]    open the two-port screen (with a range)\r\n"
                 "p2info      its readings\r\n"
                 "s1p | s2p   measurement as a Touchstone file on the SD card\r\n"
                 "shot        screenshot (BMP) on the SD card\r\n"
                 "sdget NAME  a file from the card, as hex, then its CRC-32\r\n"
                 "sdls        the card's files, free space\r\n"
                 "sdput NAME SIZE  a file to the card: lines \"w <hex>\", then \"sdput end <crc32>\"\r\n"
                 "sddel NAME  delete a file on the card\r\n"
                 "sdsave      calibrations to the SD card\r\n"
                 "sdload      calibrations from the SD card\r\n"
                 "boot        watchdog resets, start-up stage, reference clock\r\n"
                 "tcxo [ppb]  reference correction (show, or set and keep)\r\n"
                 "vbatofs [mV] battery reading correction (show, or set and keep)\r\n"
                 "get | set NAME N  the Settings screen from the PC: theme bright eco screen jog z0 itu rl\r\n"
                 "own [LO HI]  the band list's own range in Hz (own 0 removes it)\r\n"
                 "fwdump      the whole flash to FLSHnnnn.BIN on the SD card\r\n"
                 "sdformat yes  new FAT32 on the SD card (everything on it is lost)\r\n"
                 "sdupdate yes  install UPDATE.BIN from the SD card and restart\r\n"
                 "erase       forget every SimpleVNA setting and calibration\r\n"
                 "bootloader  restart ready for a firmware file\r\n"
                 "reset       restart\r\n");
    }
    else if (streq(line, "version")) con_puts("SimpleVNA for LiteVNA 64 (DO1ANB, based on DipStick) " DT_BUILD " " __DATE__ " " __TIME__ " (hardware layer: AetherVNA)\r\n");
    else if (streq(line, "usb")) usb_report();
    else if (streq(line, "time")) { while (*args == ' ') args++; if (*args) clock_set(args); else clock_line(); }
    else if (streq(line, "sweep")) dipstick_sweep_report();
    else if (streq(line, "lsweep")) {
        uint64_t v[2] = {0, 0};
        for (int k = 0; k < 2; k++) { while (*args == ' ') args++; while (*args >= '0' && *args <= '9') v[k] = v[k] * 10 + (uint64_t)(*args++ - '0'); }
        dipstick_lab_sweep(v[0], v[1]);
    }
    else if (streq(line, "calinfo")) dipstick_calinfo();
    else if (streq(line, "p2")) { while (*args == ' ') args++; dipstick_p2(*args >= '0' && *args <= '5' ? *args - '0' : -1); }
    else if (streq(line, "p2info")) dipstick_p2_report();
    else if (streq(line, "s1p")) dipstick_save(1);
    else if (streq(line, "s2p")) dipstick_save(2);
    else if (streq(line, "shot")) dipstick_save(0);
    else if (streq(line, "sdget")) { while (*args == ' ') args++; lv_sd_dump(args); }
    else if (streq(line, "sdls")) lv_sd_ls();
    else if (streq(line, "sdbench")) { pc_hold(); sd_bench(); }
    else if (streq(line, "sdbench2")) { pc_hold(); sd_bench2(); }
    else if (streq(line, "sdbench3")) { pc_hold(); sd_bench3(); }
    else if (streq(line, "takt")) { pc_hold(); lab_takt(); }
    else if (streq(line, "sdtime")) { uint32_t n = 0; char *q = args; while (*q == ' ') q++; char *nm = q; while (*q && *q != ' ') q++; if (*q) *q++ = 0; while (*q >= '0' && *q <= '9') n = n * 10 + (uint32_t)(*q++ - '0'); pc_hold(); lab_sdtime(nm, n); }
    else if (streq(line, "spitest")) { lv_spi_test(); }
    else if (streq(line, "brecs")) { dipstick_lab_brecs(); }
    else if (streq(line, "spidiv")) { while (*args == ' ') args++; lv_spi_set(*args - '0'); }
    else if (streq(line, "sdput") || streq(line, "w") || streq(line, "sddel")) lv_sd_cmd(line, args);
    else if (streq(line, "sdsave")) dipstick_sd(0);
    else if (streq(line, "sdload")) dipstick_sd(1);
    else if (streq(line, "capture")) dipstick_screenshot();
    else if (streq(line, "boot")) boot_line();
    else if (streq(line, "get")) dipstick_setting("");
    else if (streq(line, "set")) dipstick_setting(args);
    else if (streq(line, "own")) dipstick_own(args);
    else if (streq(line, "tcxo") || streq(line, "vbatofs")) { int32_t v = 0; int set = int_arg(args, &v); dipstick_correction(streq(line, "vbatofs"), set, v); }
    else if (streq(line, "fwdump")) dipstick_device(0);
    else if (streq(line, "sdformat") || streq(line, "sdupdate")) {
        while (*args == ' ') args++;
        if (!streq(args, "yes")) con_puts("add \"yes\" to go ahead\r\n");
        else dipstick_device(streq(line, "sdformat") ? 1 : 2);
    }
    else if (streq(line, "erase")) { dipstick_erase_all(); con_puts("erased; restart to begin afresh\r\n"); }
    else if (streq(line, "bootloader") || streq(line, "reset")) {
        if (jog_pressed()) { con_puts("error: the jog is pressed; a reset now would start the ROM bootloader\r\n"); return; }
        if (streq(line, "bootloader")) { con_puts("entering bootloader\r\n"); enter_bootloader(); }
        con_flush(); SCB_AIRCR = 0x05FA0004;
    }
#ifdef LV_INFO_ONLY
    else if (streq(line, "dump")) {                  // info file only: dump <hex address> <hex length>, flash and option bytes, read only
        uint32_t v[2] = {0, 0};
        for (int i = 0; i < 2; i++) {
            while (*args == ' ') args++;
            for (; *args && *args != ' '; args++) {
                char c = *args; uint32_t d = c >= '0' && c <= '9' ? (uint32_t)(c - '0') : c >= 'a' && c <= 'f' ? (uint32_t)(c - 'a' + 10) : c >= 'A' && c <= 'F' ? (uint32_t)(c - 'A' + 10) : 0;
                v[i] = (v[i] << 4) | d;
            }
        }
        uint32_t a = v[0], end = v[0] + v[1];
        int in_flash = a >= 0x08000000u && end <= 0x08100000u && end >= a, in_ob = a >= 0x1FFFF800u && end <= 0x1FFFF830u && end >= a;
        if (!in_flash && !in_ob) { con_puts("error: outside the flash and the option bytes\r\n"); return; }
        static const char hex[] = "0123456789abcdef";
        while (a < end) {
            char out[70]; int n = 0;
            for (int i = 0; i < 32 && a < end; i++, a++) { uint8_t b = *(volatile uint8_t *)a; out[n++] = hex[b >> 4]; out[n++] = hex[b & 15]; }
            out[n++] = '\r'; out[n++] = '\n'; out[n] = 0;
            con_puts(out); con_flush(); wdt_feed();
        }
        con_puts("end\r\n");
    }
#endif
    else { con_puts(line); con_puts("?\r\n"); }
}
