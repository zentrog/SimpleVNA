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

int lv_measure_s11(uint32_t hz, float *re, float *im)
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
static void dump_hex(const uint8_t *b, int n, uint32_t size)
{
    static const char hex[] = "0123456789abcdef";
    char line[68]; int k = 0; (void)size;
    for (int i = 0; i < n; i++) { line[k++] = hex[b[i] >> 4]; line[k++] = hex[b[i] & 15]; }
    line[k++] = '\r'; line[k++] = '\n'; line[k] = 0;
    con_puts(line);
    service();
}
void lv_sd_dump(const char *name)                    /* console `sdget`: the file as hex */
{
    int e = sd_file_dump(name, dump_hex);
    con_puts(e ? "sd error\r\n" : "end\r\n");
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

static int fl_wait(void)
{
    for (uint32_t t = 0; FL_STS & 1; t++) if (t > 50000000u) return -1;     /* OBF */
    uint32_t s = FL_STS;
    FL_STS = 0x34;                                   /* clear PRGMERR, EPPERR, ODF */
    return (s & 0x14) ? -1 : 0;
}
static void fl_unlock(void) { if (FL_CTRL & 0x80) { FL_UNLOCK = 0x45670123u; FL_UNLOCK = 0xCDEF89ABu; } }
static void fl_lock(void) { FL_CTRL |= 0x80; }
static int fl_inside(uint32_t addr, uint32_t len)
{
    return addr >= LV_FLASH_BASE && addr <= LV_FLASH_END && len <= LV_FLASH_END - addr;   /* nothing else, ever */
}

int lv_flash_erase(uint32_t addr, uint32_t len)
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
int lv_flash_write(uint32_t addr, const void *data, uint32_t len)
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

/* Is this a SimpleVNA image for the LiteVNA 64? Same stack top, a start address inside it,
 * and the console's version text. 1 yes */
static int image_ok(const uint8_t *img, uint32_t len)
{
    static const char id[] = "SimpleVNA for LiteVNA 64";
    if (len < 4096 || len > APP_MAX) return 0;
    uint32_t sp = img[0] | img[1] << 8 | img[2] << 16 | (uint32_t)img[3] << 24;
    uint32_t pc = img[4] | img[5] << 8 | img[6] << 16 | (uint32_t)img[7] << 24;
    if (sp != 0x20018000u || !(pc & 1) || pc < APP_BASE || pc >= APP_BASE + len) return 0;
    for (uint32_t i = 0; i + sizeof id - 1 <= len; i++) {
        uint32_t k = 0;
        while (k < sizeof id - 1 && img[i + k] == (uint8_t)id[k]) k++;
        if (k == sizeof id - 1) return 1;
        if ((i & 0x3FFF) == 0) service();
    }
    return 0;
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

/* Settings > Device: UPDATE.BIN from the card. Checked, copied to bank 2, compared, and only then
 * written over the running firmware from RAM; the unit restarts with it. Returns only on a fault:
 * -1 no card, -2 not FAT32, -3 card error, -4 no UPDATE.BIN, -6 not a SimpleVNA file for the
 * LiteVNA 64, -7 this unit has no room to stage it (512 KB flash), -8 staging failed. */
int lv_fw_update(void (*prog)(int pct))
{
    uint32_t size;
    if (F_SIZE < 1024) return -7;
    int e = sd_read_open("UPDATE.BIN", &size);
    if (e) return e;
    if (size < 4096 || size > APP_MAX) return -6;
    uint8_t *chunk = (uint8_t *)adc_buf + 1024;      /* the first KB are the card's sector buffers */
    if (!stage_erase((size + LV_FLASH_SECTOR - 1) & ~(LV_FLASH_SECTOR - 1))) return -8;
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t off = 0; off < size; off += 2048u) {
        uint32_t n = size - off < 2048u ? size - off : 2048u;
        if (sd_read_next(chunk, n)) return -3;
        crc = crc32_add(crc, chunk, n);
        if (!stage_write(STAGE_BASE + off, chunk, n)) return -8;
        if (prog) prog((int)((uint64_t)off * 90 / size));
    }
    const uint8_t *img = (const uint8_t *)STAGE_BASE;
    if (crc32_add(0xFFFFFFFFu, img, size) != crc) return -8;     /* bank 2 holds what the card held */
    if (!image_ok(img, size)) { stage_erase(size); return -6; }
    if (prog) prog(95);
    con_flush();
    ram_install(size);                               /* does not come back */
}

/* Settings > Device: format the card. 0 done, -1 no card, -3 card error, -5 too small */
int lv_sd_format(void (*prog)(int pct)) { return sd_format(prog); }
