/*
 * DipStick for the LiteVNA 64: the board, through AetherVNA's hardware layer.
 *
 * aether/ holds AetherVNA's files unchanged (github.com/aethersdr/AetherVNA):
 * start-up, clocks, watchdog and boot guard (main.c), USB console (usb.c),
 * synthesizers and coherent sampling (vna.c), the panel and touch controller
 * (lcd.c). Its main loop calls store_boot() once and ui_background() on every
 * turn: both are supplied here, so DipStick runs in the place of AetherVNA's
 * own screens.
 *
 * The flash routines follow AetherVNA's store.c (written from the AT32F403A
 * reference manual: unlock keys, sector erase, halfword programming); the
 * touch reading and the backlight follow its ui.c.
 *
 * GPL v3 or later, like DipStick and AetherVNA.
 */
#include "aether/hw.h"
#include "aether/vna.h"
#include "aether/lcd.h"
#include "aether/ui.h"
#include "aether/rtc.h"
#include "board.h"

int sd_file_write(const char *name, const void *data, uint32_t len);
int sd_file_read(const char *name, void *data, uint32_t len);
int sd_stream_new(const char *stem, const char *ext, char name[13]);
void sd_stream_put(const void *p, uint32_t n);
int sd_stream_end(void);
int sd_file_dump(const char *name, void (*out)(const uint8_t *, int, uint32_t));
int sd_read_open(const char *name, uint32_t *size);
int sd_read_next(void *p, uint32_t n);
int sd_format(void (*prog)(int pct));

/* ---------- AetherVNA's main loop ---------- */
void store_boot(void) {}
void ui_background(void) { dipstick_poll(); }

/* ---------- time ---------- */
uint32_t lv_ms(void) { service(); return ms_ticks; }
void lv_sleep_ms(uint32_t ms)
{
    uint32_t t0 = lv_ms();
    while (lv_ms() - t0 < ms) ;
}
int lv_usb_busy(void) { return usb_enumerating(); }

/* ---------- start ---------- */
#define MADCTL_UPRIGHT 0x48            /* MX + BGR: AetherVNA's landscape (0x28) turned a quarter turn */
#define MADCTL_TURNED  0x88            /* MY + BGR: the same, half a turn round */

int lv_init(void)
{
    int r = 0;
    if (!clock_on_tcxo() && !clock_use_tcxo()) r |= LV_NO_CLOCK;
    madctl = MADCTL_UPRIGHT;
    lcd_init();
    pin_input(P_JOG_PUSH, 1);              /* the push: PB12, low when pressed (DipStick #338, found on HW 64-0.3.3) */
    lcd_fill(0, 0, LV_W, LV_H, 0x0000);
    lv_backlight(100);
    vna_adc_init();
    uint8_t v; int ok = 0;
    for (int k = 0; k < 3 && !ok; k++) {    /* the low-band chip: asked three times before it counts as missing */
        ok = ms_read(0, &v, 1);
        if (!ok) delay_us(20000);
    }
    if (!ok) r |= LV_NO_SYNTH;
    return r;
}

/* ---------- measuring ---------- */
void lv_sweep_begin(void) { vna_adc_init(); }
void lv_set_averaging(int n) { sweep_cfg.avg = (uint8_t)n; }

int lv_measure_s11(uint64_t hz, float *re, float *im)
{
    *re = *im = 0;
    if (!clock_on_tcxo()) {                /* running on the internal clock: try the reference again now and then */
        static uint32_t next;
        if ((int32_t)(ms_ticks - next) < 0 || !clock_use_tcxo()) { next = ms_ticks + 5000; return -1; }
    }
    capture_s11_only = 1;                  /* one port: S21 is not used, its IF segment is not captured (DipStick #337) */
    int e = measure_point(0, hz);
    capture_s11_only = 0;                  /* the computer and the two-port screen still get S21 */
    if (e < 0) return -1;
    float a = pts[0].s11.re, b = pts[0].s11.im;
    if (a != a || b != b || a > 1e6f || a < -1e6f || b > 1e6f || b < -1e6f) return -1;   /* no reference signal */
    *re = a; *im = b;
    return pts[0].flags;
}

/* ---------- screen ---------- */
void lv_lcd_rotation(int alt)
{
    uint8_t m = alt ? MADCTL_TURNED : MADCTL_UPRIGHT;
    if (m == madctl) return;
    madctl = m;
    if (lcd_ready) lcd_cmd(0x36, &madctl, 1);
}
void lv_blit_swapped(int x, int y, int w, int h, uint16_t *px)
{
    for (int i = 0; i < w * h; i++) px[i] = (uint16_t)((px[i] >> 8) | (px[i] << 8));
    lcd_blit(x, y, w, h, px);
    service();
}
void lv_fill(int x, int y, int w, int h, uint16_t c) { lcd_fill(x, y, w, h, c); }
void lv_text(int x, int y, const char *s, uint16_t fg, uint16_t bg, int scale) { text(x, y, s, fg, bg, scale); }
int  lv_text_width(const char *s, int scale) { return text_w(s, scale); }
void lv_capture(int on) { lcd_capture(on); }
void lv_console(const char *s) { con_puts(s); }
void lv_console_bytes(const void *p, int n) { con_write(p, n); }
void lv_console_poll(void) { usb_take_line(); }
int lv_sd_write(const char *name, const void *data, uint32_t len) { return sd_file_write(name, data, len); }
int lv_sd_read(const char *name, void *data, uint32_t len) { return sd_file_read(name, data, len); }

/* PA5 is also DAC channel 2: full on as a plain output, below that an analog level. */
void lv_backlight(int percent)
{
    if (percent >= 100) { REG(0x40007400u) &= ~(1u << 16); pin_out(P_BACKLIGHT, 1); return; }
#ifdef LV_FAST
    if (percent < 1) percent = 1;
#else
    if (percent < 10) percent = 10;
#endif
    REG(0x4002101Cu) |= 1u << 29;                    /* DAC clock */
    pin_cfg(P_BACKLIGHT, 0x0);                       /* analog */
    REG(0x40007400u) |= 1u << 16;                    /* channel 2 on */
    uint32_t mv = 600 + (2000 - 600) * (uint32_t)percent / 100;
    REG(0x40007414u) = mv * 4095 / 3300;
}

/* ---------- jog, touch, battery ---------- */
int lv_keys(void)
{
    return (jog_left() ? LV_KEY_LEFT : 0) | (!pin_read(P_JOG_RIGHT) ? LV_KEY_RIGHT : 0) | (!pin_read(P_JOG_PUSH) ? LV_KEY_PUSH : 0);
}
int lv_touch_raw(int *a, int *b)
{
    uint32_t sx = 0, sy = 0; uint16_t lo = 4095, hi = 0;
    if (pin_read(P_TOUCH_IRQ)) return 0;             /* pen up */
    if (tsc_read(0xB0) < 40) return 0;               /* Z1: not pressed firmly */
    for (int k = 0; k < 4; k++) {
        uint16_t p = tsc_read(0xD0), q = tsc_read(0x90);
        sx += p; sy += q; if (p < lo) lo = p; if (p > hi) hi = p;
    }
    if (hi - lo > 80) return 0;                      /* still settling */
    *a = (int)(sx / 4); *b = (int)(sy / 4);
    return 1;
}
int lv_vbat_mv(void) { return (int)(vbat_volts() * 1000.0f); }

/* ---------- files on the SD card ---------- */
int  lv_sd_new(const char *stem, const char *ext, char name[13]) { return sd_stream_new(stem, ext, name); }
void lv_sd_put(const void *p, uint32_t n) { sd_stream_put(p, n); }
int  lv_sd_end(void) { return sd_stream_end(); }
static uint32_t crc32_add(uint32_t c, const uint8_t *p, uint32_t n);
void pc_hold(void);
static uint32_t dump_crc, dump_n;
static void dump_hex(const uint8_t *b, int n, uint32_t size)
{
    static const char hex[] = "0123456789abcdef";
    char line[68]; int k = 0; (void)size;
    for (int i = 0; i < n; i++) { line[k++] = hex[b[i] >> 4]; line[k++] = hex[b[i] & 15]; }
    line[k++] = '\r'; line[k++] = '\n'; line[k] = 0;
    con_puts(line);
    dump_crc = crc32_add(dump_crc, b, (uint32_t)n);
    if ((++dump_n & 63) == 0) pc_hold();             /* a long file: the unit stays out of the way */
    service();
}
void lv_sd_dump(const char *name)                    /* console `sdget`: the file as hex, then "end" and its CRC-32 */
{
    pc_hold();
    dump_crc = 0xFFFFFFFFu; dump_n = 0;
    int e = sd_file_dump(name, dump_hex);
    if (e) { con_puts("sd error\r\n"); return; }
    con_puts("end "); con_hex(dump_crc ^ 0xFFFFFFFFu, 8); con_puts("\r\n");
}

/* ---------- clock ---------- */
static int month_days(int y, int mo)
{
    static const uint8_t n[12] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
    return n[mo - 1] + (mo == 2 && y % 4 == 0);      /* 2000..2099 */
}
int lv_clock_get(int t[6])
{
    if (rtc_start() != 1) return -1;
    if (!rtc_is_set()) { t[0] = 2026; t[1] = 1; t[2] = 1; t[3] = t[4] = t[5] = 0; return 0; }
    rtc_to_date(rtc_get(), &t[0], &t[1], &t[2], &t[3], &t[4], &t[5]);
    return 1;
}
int lv_clock_set(const int t[6])
{
    if (t[0] < 2000 || t[0] > 2099 || t[1] < 1 || t[1] > 12 || t[2] < 1 || t[2] > month_days(t[0], t[1])
        || t[3] < 0 || t[3] > 23 || t[4] < 0 || t[4] > 59 || t[5] < 0 || t[5] > 59) return -1;
    return rtc_set(rtc_from_date(t[0], t[1], t[2], t[3], t[4], t[5]));
}

/* ---------- flash ---------- */
#define FL_UNLOCK REG(0x40022004)
#define FL_STS    REG(0x4002200C)
#define FL_CTRL   REG(0x40022010)
#define FL_ADDR   REG(0x40022014)

/* AT32F403A errata 1.12.2: while the flash is erased, code must not be fetched from the non-zero-wait part (above 0x08020000 in the 224 KB mode).
 * The routines that erase and program therefore sit at the start of the image (link.ld, .zw_first); this firmware runs with interrupts off. */
#define ZW_CODE __attribute__((section(".zw_first")))
ZW_CODE static int fl_wait(void)
{
    for (uint32_t t = 0; FL_STS & 1; t++) if (t > 50000000u) return -1;     /* OBF */
    uint32_t s = FL_STS;
    FL_STS = 0x34;                                   /* clear PRGMERR, EPPERR, ODF */
    return (s & 0x14) ? -1 : 0;
}
ZW_CODE static void fl_unlock(void) { if (FL_CTRL & 0x80) { FL_UNLOCK = 0x45670123u; FL_UNLOCK = 0xCDEF89ABu; } }
ZW_CODE static void fl_lock(void) { FL_CTRL |= 0x80; }
static int fl_inside(uint32_t addr, uint32_t len)
{
    return addr >= LV_FLASH_BASE && addr <= LV_FLASH_END && len <= LV_FLASH_END - addr;   /* nothing else, ever */
}

ZW_CODE int lv_flash_erase(uint32_t addr, uint32_t len)
{
    if (!fl_inside(addr, len) || (addr & (LV_FLASH_SECTOR - 1))) return 0;
    fl_unlock();
    int e = 0;
    for (uint32_t a = addr; a < addr + len && !e; a += LV_FLASH_SECTOR) {
        if (fl_wait()) { e = -1; break; }
        FL_CTRL |= 2; FL_ADDR = a; FL_CTRL |= 0x40;  /* SECERS, ERSTR */
        e = fl_wait();
        FL_CTRL &= ~2u;
        for (uint32_t k = 0; k < LV_FLASH_SECTOR && !e; k += 4) if (*(volatile uint32_t *)(a + k) != 0xFFFFFFFFu) e = -2;
        service();
    }
    fl_lock();
    return e == 0;
}
ZW_CODE int lv_flash_write(uint32_t addr, const void *data, uint32_t len)
{
    const uint8_t *b = data;
    if (!fl_inside(addr, len + (len & 1)) || (addr & 1)) return 0;
    fl_unlock();
    int e = 0;
    for (uint32_t i = 0; i < len && !e; i += 2) {
        uint16_t v = (uint16_t)(b[i] | (i + 1 < len ? b[i + 1] : 0xFF) << 8);
        if (fl_wait()) { e = -1; break; }
        FL_CTRL |= 1;
        *(volatile uint16_t *)(addr + i) = v;
        if (fl_wait()) e = -1;
        FL_CTRL &= ~1u;
        if (*(volatile uint16_t *)(addr + i) != v) e = -2;
        if (!(i & 1023)) service();
    }
    fl_lock();
    return e == 0;
}

void lv_bootloader(void) { enter_bootloader(); }

/* ---------- SimpleVNA: firmware to and from the SD card, formatting ---------- */
/* AT32F403A with 1 MB: the second half is bank 2, with its own registers 0x40 further on. */
#define FL2_UNLOCK REG(0x40022044)
#define FL2_STS    REG(0x4002204C)
#define FL2_CTRL   REG(0x40022050)
#define FL2_ADDR   REG(0x40022054)
#define STAGE_BASE 0x08080000u                       /* bank 2: where a firmware file from the card is put first */
#define APP_BASE   0x08004000u                       /* where Zeenko's bootloader starts the firmware */
#define APP_MAX    (LV_FLASH_BASE - APP_BASE)       /* the image must end below the saved settings */

int lv_flash_kb(void) { return F_SIZE; }

static int fl2_wait(void)
{
    for (uint32_t t = 0; FL2_STS & 1; t++) if (t > 50000000u) return -1;
    uint32_t s = FL2_STS;
    FL2_STS = 0x34;
    return (s & 0x14) ? -1 : 0;
}
/* Bank 2 only, from STAGE_BASE to the end of the flash. 1 = done and read back right */
static int stage_erase(uint32_t len)
{
    if (F_SIZE < 1024 || len > 0x08100000u - STAGE_BASE) return 0;
    if (FL2_CTRL & 0x80) { FL2_UNLOCK = 0x45670123u; FL2_UNLOCK = 0xCDEF89ABu; }
    int e = 0;
    for (uint32_t a = STAGE_BASE; a < STAGE_BASE + len && !e; a += LV_FLASH_SECTOR) {
        int blank = 1;
        for (uint32_t k = 0; k < LV_FLASH_SECTOR && blank; k += 4) if (*(volatile uint32_t *)(a + k) != 0xFFFFFFFFu) blank = 0;
        if (blank) continue;
        if (fl2_wait()) { e = -1; break; }
        FL2_CTRL |= 2; FL2_ADDR = a; FL2_CTRL |= 0x40;
        e = fl2_wait();
        FL2_CTRL &= ~2u;
        for (uint32_t k = 0; k < LV_FLASH_SECTOR && !e; k += 4) if (*(volatile uint32_t *)(a + k) != 0xFFFFFFFFu) e = -2;
        service();
    }
    FL2_CTRL |= 0x80;
    return e == 0;
}
static int stage_write(uint32_t addr, const uint8_t *b, uint32_t len)
{
    if (addr < STAGE_BASE || addr + len > 0x08100000u || (addr & 1)) return 0;
    if (FL2_CTRL & 0x80) { FL2_UNLOCK = 0x45670123u; FL2_UNLOCK = 0xCDEF89ABu; }
    int e = 0;
    for (uint32_t i = 0; i < len && !e; i += 2) {
        uint16_t v = (uint16_t)(b[i] | (i + 1 < len ? b[i + 1] : 0xFF) << 8);
        if (fl2_wait()) { e = -1; break; }
        FL2_CTRL |= 1;
        *(volatile uint16_t *)(addr + i) = v;
        if (fl2_wait()) e = -1;
        FL2_CTRL &= ~1u;
        if (*(volatile uint16_t *)(addr + i) != v) e = -2;
    }
    FL2_CTRL |= 0x80;
    return e == 0;
}

static uint32_t crc32_add(uint32_t c, const uint8_t *p, uint32_t n)
{
    while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u))); }
    return c;
}

/* Runs from RAM: the flash it copies over is the flash this firmware runs from. Erases and
 * programs bank 1 from APP_BASE with the staged image, then restarts. Nothing in here may call
 * code in flash, so the watchdog and the registers are written directly. */
__attribute__((section(".data.ramcode"), noinline, long_call, noreturn))
static void ram_install(uint32_t len)
{
    volatile uint32_t *sts = (volatile uint32_t *)0x4002200Cu, *ctrl = (volatile uint32_t *)0x40022010u, *adr = (volatile uint32_t *)0x40022014u;
    if (*ctrl & 0x80) { *(volatile uint32_t *)0x40022004u = 0x45670123u; *(volatile uint32_t *)0x40022004u = 0xCDEF89ABu; }
    /* Whole pass (erase, program, compare every byte) up to three times. Only a pass without any
     * failure counts. If all three fail, the first page is erased again: an image without a valid
     * stack pointer is never started, the unit stays with the bootloader (jog at power-on). */
    int good = 0;
    for (int pass = 0; pass < 3 && !good; pass++) {
        good = 1;
        for (uint32_t a = APP_BASE; a < APP_BASE + len; a += 0x800u) {
            int blank = 0;
            for (int tries = 0; tries < 3 && !blank; tries++) {
                *(volatile uint32_t *)0x40003000u = 0xAAAA;
                while (*sts & 1) ;
                *sts = 0x34;
                *ctrl |= 2; *adr = a; *ctrl |= 0x40;
                while (*sts & 1) ;
                *ctrl &= ~2u; *sts = 0x34;
                blank = 1;
                for (uint32_t k = 0; k < 0x800u; k += 4) if (*(volatile uint32_t *)(a + k) != 0xFFFFFFFFu) blank = 0;
            }
            if (!blank) good = 0;
        }
        for (uint32_t i = 0; good && i < len; i += 2) {
            uint16_t v = *(volatile uint16_t *)(STAGE_BASE + i);
            int ok = 0;
            for (int tries = 0; tries < 3 && !ok; tries++) {
                if (!(i & 2047)) *(volatile uint32_t *)0x40003000u = 0xAAAA;
                while (*sts & 1) ;
                *sts = 0x34;
                *ctrl |= 1;
                *(volatile uint16_t *)(APP_BASE + i) = v;
                while (*sts & 1) ;
                *ctrl &= ~1u; *sts = 0x34;
                ok = *(volatile uint16_t *)(APP_BASE + i) == v;
            }
            if (!ok) good = 0;
        }
        for (uint32_t i = 0; good && i < len; i += 4) {     /* final compare against the staged copy */
            if (!(i & 2047)) *(volatile uint32_t *)0x40003000u = 0xAAAA;
            if (*(volatile uint32_t *)(APP_BASE + i) != *(volatile uint32_t *)(STAGE_BASE + i)) good = 0;
        }
    }
    if (!good) {
        while (*sts & 1) ;
        *sts = 0x34;
        *ctrl |= 2; *adr = APP_BASE; *ctrl |= 0x40;
        while (*sts & 1) ;
        *ctrl &= ~2u; *sts = 0x34;
    }
    *ctrl |= 0x80;
    __asm volatile("dsb");
    *(volatile uint32_t *)0xE000ED0Cu = 0x05FA0004u;     /* restart: the new firmware starts */
    for (;;) ;
}

/* ---------- firmware files on the card: which they are, and installing one ----------
 * SimpleVNA (any version), another firmware for the LiteVNA (Zeenko's, DipStick's) or the firmware
 * part of a FLSHnnnn.BIN backup. Refused: no LiteVNA image (H4, V2 ...), a clock set above the chip's
 * 240 MHz, files named for the LiteVNA 62 or 67 (their images cannot be told apart from the 64's). */
int sd_list_files(const char *ext, lv_file_t *out, int max);
#define FILE_SCRATCH ((lv_file_t *)((uint8_t *)adc_buf + 12288))   /* room for 64 entries; free while nothing measures */
int lv_fw_pick(int i, lv_file_t *out)
{
    int n = sd_list_files("BIN", FILE_SCRATCH, 16);
    if (n > 0 && i >= 0 && i < n) *out = FILE_SCRATCH[i];
    return n;
}

#define DUMP_APP_END 0x50000u                        /* in a FLSH backup the firmware lies from 0x4000 up to here */
typedef struct { uint8_t simple, lite, clock, backup; char ver[12]; uint32_t sp, pc; } fw_info_t;
static uint32_t rd32le(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static int same(const uint8_t *a, const char *s, uint32_t n) { for (uint32_t k = 0; k < n; k++) if (a[k] != (uint8_t)s[k]) return 0; return 1; }
/* The marks that tell firmware files apart, in one piece of a file: w holds the last 24 bytes of the
 * piece before, then n new bytes. Only texts and one register value are looked for. */
static void fw_scan(fw_info_t *fi, const uint8_t *w, uint32_t n)
{
    static const char simple[] = "SimpleVNA for LiteVNA 64", lite[] = "LiteVNA", fwv[] = "FW Version: ", ours[] = "LiteVNA 64  V";
    uint32_t len = n + 24;
    for (uint32_t i = 0; i < len; i++) {
        const uint8_t *p = w + i; uint32_t r = len - i;
        if (p[0] == 0x01 && r >= 4 && p[1] == 0x25 && p[2] == 0x97 && p[3] == 0xA8) fi->clock = 1;   /* 0xA8972501: 264 MHz */
        if (p[0] == 'S' && r >= sizeof simple - 1 && same(p, simple, sizeof simple - 1)) fi->simple = 1;
        if (p[0] != 'L' && p[0] != 'F') continue;
        if (r >= sizeof lite - 1 && same(p, lite, sizeof lite - 1)) fi->lite = 1;
        const uint8_t *v = 0; uint32_t vl = 0;
        if (r >= sizeof fwv - 1 + 10 && same(p, fwv, sizeof fwv - 1)) { v = p + sizeof fwv - 1; vl = 10; }
        else if (r >= sizeof ours - 1 + 6 && same(p, ours, sizeof ours - 1)) { v = p + sizeof ours - 2; vl = 6; }   /* "V1.9" */
        if (v && !fi->ver[0]) { uint32_t k = 0; while (k < vl && v[k] > ' ' && v[k] < 0x7F && v[k] != '%') { fi->ver[k] = (char)v[k]; k++; } fi->ver[k] = 0; }
    }
}
static int other_model(const char *lfn)               /* "liteVNA62-...", "LiteVNA_67 ..." */
{
    char s[LV_LFN_MAX]; int n = 0;
    for (int i = 0; lfn[i] && n < LV_LFN_MAX - 1; i++) {
        char c = lfn[i];
        if (c >= 'A' && c <= 'Z') c = (char)(c + 32);
        if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) s[n++] = c;
    }
    s[n] = 0;
    for (int i = 0; i + 5 <= n; i++) if (s[i] == 'v' && s[i + 1] == 'n' && s[i + 2] == 'a' && s[i + 3] == '6' && (s[i + 4] == '2' || s[i + 4] == '7')) return 1;
    return 0;
}
/* Reads the firmware part of a file (all of it, or 0x4000..0x50000 of a backup) and looks at it.
 * With stage it also goes to bank 2, checked against the card. 0, or < 0 as lv_fw_check. */
static int fw_stream(const char *name, fw_info_t *fi, uint32_t *len, int stage, void (*prog)(int pct))
{
    uint32_t size;
    int e = sd_read_open(name, &size);
    if (e) return e;
    for (uint32_t k = 0; k < sizeof *fi; k++) ((uint8_t *)fi)[k] = 0;
    uint32_t from = 0, to = size;
    if (size > APP_MAX) {                            /* a whole-flash backup */
        if (size < DUMP_APP_END) return -6;
        from = 0x4000u; to = DUMP_APP_END; fi->backup = 1;
    }
    if (to - from < 4096) return -6;
    *len = to - from;
    if (stage && !stage_erase((*len + LV_FLASH_SECTOR - 1) & ~(LV_FLASH_SECTOR - 1))) return -8;
    uint8_t *w = (uint8_t *)adc_buf + 1024, *chunk = w + 24;   /* adc_buf's first KB are the card's sector buffers */
    for (int k = 0; k < 24; k++) w[k] = 0;
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t off = 0; off < to;) {
        uint32_t n = to - off < 2048u ? to - off : 2048u;
        if (sd_read_next(chunk, n)) return -3;
        if (off >= from) {
            if (off == from) { fi->sp = rd32le(chunk); fi->pc = rd32le(chunk + 4); }
            fw_scan(fi, w, n);
            if (stage) { crc = crc32_add(crc, chunk, n); if (!stage_write(STAGE_BASE + off - from, chunk, n)) return -8; }
            for (int k = 0; k < 24; k++) w[k] = w[n + k];
        }
        off += n;
        service();
        if (prog) prog((int)((uint64_t)off * 90 / to));
    }
    if (stage && crc32_add(0xFFFFFFFFu, (const uint8_t *)STAGE_BASE, *len) != crc) return -8;   /* bank 2 holds what the card held */
    return 0;
}
static int fw_kind(const fw_info_t *fi, uint32_t len, const char *lfn)
{
    if (!(fi->pc & 1) || fi->pc < APP_BASE || fi->pc >= APP_BASE + len) return -6;
    if (fi->sp < 0x20001000u || fi->sp > 0x20038000u || (fi->sp & 3)) return -6;
    if (!fi->lite && !fi->simple) return -6;         /* not a LiteVNA firmware */
    if (fi->clock) return -9;
    if (lfn && other_model(lfn)) return -10;
    return fi->backup ? LV_FW_BACKUP : fi->simple ? LV_FW_SIMPLE : LV_FW_OTHER;
}
int lv_fw_check(const lv_file_t *f, char ver[12])
{
    fw_info_t fi; uint32_t len;
    int e = fw_stream(f->name, &fi, &len, 0, 0);
    if (e) return e;
    for (int k = 0; k < 12; k++) ver[k] = fi.ver[k];
    return fw_kind(&fi, len, f->lfn);
}

/* Settings > Device: the whole flash (bootloader, firmware, settings) as FLSHnnnn.BIN on the card.
 * 0 done, < 0 as lv_sd_write. name gets the file name. */
int lv_fw_dump(char name[13], void (*prog)(int pct))
{
    uint32_t size = (uint32_t)F_SIZE * 1024u;
    if (size < 0x40000u || size > 0x100000u) size = 0x100000u;
    int e = lv_sd_new("FLSH", "BIN", name);
    if (e) return e;
    for (uint32_t a = 0; a < size; a += 4096u) {
        lv_sd_put((const void *)(0x08000000u + a), 4096u);
        if (prog && (a & 0xFFFF) == 0) prog((int)((uint64_t)a * 100 / size));
    }
    if (prog) prog(100);
    return lv_sd_end();
}

/* Settings > Device: a firmware file from the card. Checked, copied to bank 2, compared, and only then
 * written over the running firmware from RAM; the unit restarts with it. Returns only on a fault,
 * as lv_fw_check, or -7 this unit has no room to stage it (512 KB flash), -8 staging failed. */
int lv_fw_install(const lv_file_t *f, void (*prog)(int pct))
{
    if (F_SIZE < 1024) return -7;
    fw_info_t fi; uint32_t len;
    int e = fw_stream(f->name, &fi, &len, 1, prog);
    if (e) return e;
    e = fw_kind(&fi, len, f->lfn);
    if (e < 0) { stage_erase(len); return e; }
    while (len > 4096u && *(volatile uint32_t *)(STAGE_BASE + len - 4) == 0xFFFFFFFFu) len -= 4;   /* a backup's empty end */
    if (prog) prog(95);
    con_flush();
    ram_install(len);                                /* does not come back */
}
/* The console's `sdupdate yes`: UPDATE.BIN */
int lv_fw_update(void (*prog)(int pct))
{
    static const lv_file_t f = { "UPDATE.BIN", "UPDATE.BIN", 0 };
    return lv_fw_install(&f, prog);
}

/* ---------- the card from the computer (SimpleVNA's "SD-Karte" page) ----------
 * sdls: every file in the root ("NAME.EXT size long name"), then "space free_kb total_kb", "end".
 * sdput NAME SIZE, then lines "w <hex>" (up to 64 bytes each), then "sdput end <crc32>": the file
 * is kept only if size and CRC-32 match, and only then replaces an old one. "sdput abort" drops it.
 * sddel NAME. Names are 8.3, upper case. Errors answer "error ..." */
int sd_put_begin(const char *name);
int sd_put_bytes(const uint8_t *p, uint32_t n);
int sd_put_end(int keep);
int sd_delete(const char *name);
int sd_space(uint32_t *free_kb, uint32_t *total_kb);
static void con_err(int e) { con_puts("error "); con_dec(e); con_puts("\r\n"); }
static int streq(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }
static int name83_ok(const char *n)
{
    int i = 0, k = 0;
    for (; n[i] && n[i] != '.'; i++, k++) { char c = n[i]; if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '~')) return 0; }
    if (k < 1 || k > 8) return 0;
    if (!n[i]) return 1;
    for (i++, k = 0; n[i]; i++, k++) { char c = n[i]; if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))) return 0; }
    return k >= 1 && k <= 3;
}
static char *word(char **p)                          /* the next word of a console line */
{
    char *s = *p; while (*s == ' ') s++;
    char *w = s; while (*s && *s != ' ') s++;
    if (*s) *s++ = 0;
    *p = s;
    return w;
}
void lv_sd_ls(void)
{
    pc_hold();
    int n = sd_list_files(0, FILE_SCRATCH, 64);
    if (n < 0) { con_err(n); return; }
    for (int i = 0; i < n; i++) {
        const lv_file_t *f = &FILE_SCRATCH[i];
        con_puts(f->name); con_puts(" "); con_udec(f->size); con_puts(" "); con_puts(f->lfn); con_puts("\r\n");
    }
    uint32_t fr, tot;
    if (!sd_space(&fr, &tot)) { con_puts("space "); if (fr == 0xFFFFFFFFu) con_puts("-1"); else con_udec(fr); con_puts(" "); con_udec(tot); con_puts("\r\n"); }
    con_puts(n >= 64 ? "end more\r\n" : "end\r\n");
}
/* Tidy the card: all numbered pictures (BILDnnnn.BMP) and measurements (MESSnnnn.S1P/S2P) go. Calibration
 * files and firmware backups stay. The list holds 64 names at most, so it is read again until none is left.
 * Returns how many files went, or a negative error. */
static int clean_name(const char *n)
{
    int bild = n[0] == 'B' && n[1] == 'I' && n[2] == 'L' && n[3] == 'D' && n[9] == 'B' && n[10] == 'M' && n[11] == 'P';
    int mess = n[0] == 'M' && n[1] == 'E' && n[2] == 'S' && n[3] == 'S' && n[9] == 'S' && (n[10] == '1' || n[10] == '2') && n[11] == 'P';
    if (!bild && !mess) return 0;
    for (int k = 4; k < 8; k++) if (n[k] < '0' || n[k] > '9') return 0;
    return n[8] == '.';
}
int lv_sd_clean(void)
{
    int total = 0;
    for (int round = 0; round < 60; round++) {
        int n = sd_list_files(0, FILE_SCRATCH, 64), gone = 0;
        if (n < 0) return n;
        for (int i = 0; i < n; i++) {
            char nm[13];
            for (int k = 0; k < 13; k++) nm[k] = FILE_SCRATCH[i].name[k];
            if (clean_name(nm) && !sd_delete(nm)) gone++;
        }
        total += gone;
        if (!gone) break;
    }
    return total;
}
static uint32_t put_size, put_got, put_crc;
static uint8_t put_open;
void lv_sd_cmd(const char *cmd, char *args)
{
    pc_hold();
    if (cmd[0] == 'w' && !cmd[1]) {                  /* a line of the file */
        if (!put_open) { con_puts("error not open\r\n"); return; }
        uint8_t b[64]; uint32_t n = 0;
        char *h = args; while (*h == ' ') h++;
        for (; h[0] && h[1] && n < sizeof b; h += 2) {
            int v = 0;
            for (int k = 0; k < 2; k++) {
                char c = h[k]; int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
                if (d < 0) { put_open = 0; sd_put_end(0); con_puts("error bad line\r\n"); return; }
                v = v << 4 | d;
            }
            b[n++] = (uint8_t)v;
        }
        if (h[0] || put_got + n > put_size) { put_open = 0; sd_put_end(0); con_puts("error bad line\r\n"); return; }
        if (sd_put_bytes(b, n)) { put_open = 0; sd_put_end(0); con_puts("error card\r\n"); return; }
        put_got += n; put_crc = crc32_add(put_crc, b, n);
        return;
    }
    char *a = args, *w1 = word(&a), *w2 = word(&a);
    if (cmd[2] == 'd') {                             /* sddel */
        if (!name83_ok(w1)) { con_puts("error name\r\n"); return; }
        int e = sd_delete(w1);
        if (e) con_err(e); else con_puts("ok\r\n");
        return;
    }
    if (streq(w1, "end") || streq(w1, "abort")) {   /* sdput end <crc> | sdput abort */
        if (!put_open) { con_puts("error not open\r\n"); return; }
        put_open = 0;
        uint32_t want = 0;
        for (char *h = w2; *h; h++) { char c = *h; want = want << 4 | (uint32_t)(c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : 0); }
        int keep = streq(w1, "end") && put_got == put_size && (put_crc ^ 0xFFFFFFFFu) == want;
        int e = sd_put_end(keep);
        if (streq(w1, "abort")) con_puts("ok\r\n");
        else if (!keep) con_puts("error check\r\n");
        else if (e) con_err(e);
        else con_puts("ok\r\n");
        return;
    }
    if (!name83_ok(w1)) { con_puts("error name\r\n"); return; }   /* sdput NAME SIZE */
    uint32_t size = 0;
    for (char *d = w2; *d >= '0' && *d <= '9'; d++) size = size * 10 + (uint32_t)(*d - '0');
    if (!*w2 || size > 0x00F00000u) { con_puts("error size\r\n"); return; }
    if (put_open) { put_open = 0; sd_put_end(0); }
    int e = sd_put_begin(w1);
    if (e) { con_err(e); return; }
    put_open = 1; put_size = size; put_got = 0; put_crc = 0xFFFFFFFFu;
    con_puts("ready\r\n");
}

/* Settings > Device: format the card. 0 done, -1 no card, -3 card error, -5 too small */
int lv_sd_format(void (*prog)(int pct)) { return sd_format(prog); }
