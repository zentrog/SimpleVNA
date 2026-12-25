/* AetherVNA firmware: start-up, clocks, watchdog, boot guard, main loop.
 * Copyright (C) 2026 the AetherSDR project. SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Runs at 0x08004000 behind Zeenko's bootloader, which is never written.
 * Safety, in order of what runs first:
 *  - The watchdog starts at reset (about 2 s), so any hang reboots the chip.
 *  - Boot guard: after two watchdog resets in a row the firmware writes the
 *    bootloader magic and resets, so Zeenko's bootloader stays in update mode
 *    and a broken image can be replaced from the host without hands.
 *  - The USB console comes up on the internal oscillator before anything
 *    else; the TCXO, synthesizers and display start on demand.
 */
#include "hw.h"
#include "vna.h"
#include "ui.h"

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _estack;
int main(void);
void reset_handler(void);

/* Faults must NOT feed the watchdog: let it reset the chip. */
static void fault_handler(void) { for (;;) ; }

__attribute__((section(".vectors"), used))
static void (*const vectors[16 + 68])(void) = {
    (void (*)(void))&_estack, reset_handler,
    [2 ... 16 + 67] = fault_handler,
};

/* Survives resets (not cleared by start-up): boot-guard counter. */
__attribute__((section(".noinit"))) static volatile uint32_t guard_magic, guard_count;
/* SimpleVNA: how far the last start got (boot_stage), and the watchdog resets since power-on
 * with the stage each of them hit. Shown at start-up after a watchdog reset and by `boot`. */
__attribute__((section(".noinit"))) static volatile uint32_t boot_stage_v, wdt_total, wdt_stage, boot_was_wdt;
void boot_stage(int s) { boot_stage_v = (uint32_t)s; }
int boot_info(int *total, int *stage) { *total = (int)wdt_total; *stage = (int)wdt_stage; return (int)boot_was_wdt; }
#define GUARD_MAGIC 0x4C564E41u          /* "LVNA" */
#define BOOTLOAD_MAGIC 0xDEADBABEu

static void start(void);
#ifdef LV_ADAPT_RAM
/* One image for 96 KB and 224 KB units: runs on a safe stack at the 96 KB top, decides, then moves
 * the stack. EOPB0 (0x1FFFF810) 0xFE = 224 KB SRAM; anything else, or a failing pattern test of
 * the upper 128 KB, keeps the stack at 96 KB (the link step guarantees the image fits there). */
__attribute__((used)) static uint32_t ram_top(void)
{
#ifdef LV_FORCE96
    return 0x20018000u;   /* test build: behave like a 96 KB unit */
#endif
    if (*(volatile uint8_t *)0x1FFFF810u != 0xFE) return 0x20018000u;
    volatile uint32_t *p = (volatile uint32_t *)0x20018000u;
    for (uint32_t k = 0; k < 0x20000u / 4u; k += 0x100u / 4u * 16u + 1u) {
        uint32_t a = 0x55AA33CCu ^ k, b = ~a;
        p[k] = a; if (p[k] != a) return 0x20018000u;
        p[k] = b; if (p[k] != b) return 0x20018000u;
    }
    p[0x20000u / 4u - 1u] = 0xA5A5F00Fu; if (p[0x20000u / 4u - 1u] != 0xA5A5F00Fu) return 0x20018000u;
    return 0x20038000u;
}
__attribute__((naked, noreturn)) void reset_handler(void)
{
    __asm volatile("cpsid i\n movw r0, #0x8000\n movt r0, #0x2001\n msr msp, r0\n bl ram_top\n msr msp, r0\n b start\n");
}
#else
__attribute__((naked, noreturn)) void reset_handler(void)
{
    __asm volatile("cpsid i\n movw r0, #:lower16:_estack\n movt r0, #:upper16:_estack\n msr msp, r0\n b start\n");
}
#endif

static void watchdog_start(void)
{
    WDT_CMD = 0x5555;                    /* unlock DIV/RLD */
    WDT_DIV = 4;                         /* LICK (~40 kHz) / 64 -> 0.625 kHz */
    WDT_RLD = 1250;                      /* ~2 s */
    WDT_CMD = 0xAAAA;
    WDT_CMD = 0xCCCC;                    /* start */
}
void wdt_feed(void) { WDT_CMD = 0xAAAA; }

static void boot_guard(void)
{
    uint32_t sts = CRM_CTRLSTS;
    int wdt_reset = (sts >> 29) & 1;     /* WDTRSTF */
    CRM_CTRLSTS = sts | (1u << 24);      /* clear reset flags */
    int por = (sts >> 27) & 1;           /* PORRSTF: power-on, RAM content is random */
    if (guard_magic != GUARD_MAGIC || por) { guard_magic = GUARD_MAGIC; guard_count = 0; wdt_total = 0; wdt_stage = 0; boot_stage_v = 0; }
    guard_count = wdt_reset ? guard_count + 1 : 0;
    boot_was_wdt = (uint32_t)wdt_reset;
    if (wdt_reset) { wdt_total++; wdt_stage = boot_stage_v; }
    boot_stage_v = 1;
    if (guard_count >= 2) {              /* repeated hangs: hand over to the bootloader */
        guard_count = 0;
        REG(0x20000000 + 48 * 1024 - 4) = BOOTLOAD_MAGIC;
        REG(0x20000000 + 96 * 1024 - 4) = BOOTLOAD_MAGIC;
        SCB_AIRCR = 0x05FA0004;
        for (;;) ;
    }
}

__attribute__((noreturn, used)) static void start(void)
{
    SCB_VTOR = 0x08004000;
    watchdog_start();
    for (uint32_t *s = &_sidata, *d = &_sdata; d < &_edata;) *d++ = *s++;
    for (uint32_t *d = &_sbss; d < &_ebss;) *d++ = 0;
#ifdef LV_ADAPT_RAM
    {   /* the stack is at 224 KB only when ram_top() found the upper RAM: then the big tables move up there too */
        extern int p2_points;
        uint32_t sp; __asm volatile("mov %0, sp" : "=r"(sp));
        if (sp > 0x20018000u) { vna_use_hiram(); p2_points = 401; }
    }
#endif
    SCB_CPACR |= 0xFu << 20;             /* FPU on */
    __asm volatile("dsb\n isb");
    boot_guard();
    main();
    for (;;) ;
}

void *memset(void *d, int c, unsigned n) { uint8_t *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned n) { uint8_t *p = d; const uint8_t *q = s; while (n--) *p++ = *q++; return d; }

/* ---- clocks ---- */
static uint32_t core_hz = 48000000;
#ifdef LV_FAST
uint32_t lv_mult = 1;
#endif
void delay_cycles(uint32_t n) { n = CYC(n); uint32_t t0 = DWT_CYCCNT; while (DWT_CYCCNT - t0 < n) ; }
void delay_us(uint32_t us)
{
    while (us > 10000) { delay_cycles(48000000 / 100); us -= 10000; wdt_feed(); }
    delay_cycles(us * 48);
}

static void clocks_init(void)
{
    SYST_CSR = 0;
    for (int i = 0; i < 8; i++) { NVIC_ICER(i) = 0xFFFFFFFF; NVIC_ICPR(i) = 0xFFFFFFFF; }
    CRM_CTRL |= 1;
    while (!(CRM_CTRL & 2)) ;
    CRM_CFG &= ~3u;
    while (CRM_CFG & 0xC) ;
    CRM_CFG = 0;
    CRM_CTRL &= ~(1u << 24);
    CRM_CLKINT = 0x00BF0000;
    CRM_APB2RST = 0xFFFFFFFF; CRM_APB2RST = 0;
    CRM_APB1RST = 0xFFFFFFFF & ~(1u << 11); CRM_APB1RST = 0;   /* not the watchdog's bus bit */
    CRM_AHBRST  = 0xFFFFFFFF; CRM_AHBRST  = 0;
    CRM_MISC1 |= 1u << 25;               /* HICK 48 MHz */
    CRM_MISC3 |= (1u << 9) | (1u << 8);  /* to SCLK and USB */
    DEMCR |= 1u << 24; DWT_CYCCNT = 0; DWT_CTRL |= 1;
}

int clock_on_tcxo(void) { return ((CRM_CFG >> 2) & 3) == 2; }

/* Core from the 24 MHz TCXO on the HEXT pins through the PLL x2 (48 MHz), so
 * ADC sampling is coherent with the synthesizers. Never touches a running PLL. */
int clock_use_tcxo(void)
{
    if (clock_on_tcxo()) return 1;
    CRM_CTRL |= 1u << 16;
    for (uint32_t t = 0; !(CRM_CTRL & (1u << 17)); t++) { if (t > 2000000) { CRM_CTRL &= ~(1u << 16); return 0; } wdt_feed(); }
    CRM_CTRL &= ~(1u << 24);
    while (CRM_CTRL & (1u << 25)) ;
    uint32_t cfg = CRM_CFG & ~((3u << 29) | (0xFu << 18) | (1u << 17) | (1u << 16) | (1u << 31));
#ifdef LV_FAST
    /* PLL = 24 MHz x8 = 192 MHz; APB1 and APB2 /4 stay at 48 MHz, so ADC and SPI keep their clocks */
    cfg &= ~((7u << 8) | (7u << 11) | (3u << 14) | (1u << 28));
    /* LABOR: APB2 96 MHz (/2) with the ADC divider /4: the ADC keeps 24 MHz, SPI can reach 48 MHz */
    CRM_CFG = cfg | (1u << 16) | (6u << 18) | (1u << 31) | (5u << 8) | (4u << 11) | (1u << 14);
#else
    CRM_CFG = cfg | (1u << 16);
#endif
    CRM_CTRL |= 1u << 24;
    for (uint32_t t = 0; !(CRM_CTRL & (1u << 25)); t++) { if (t > 2000000) { CRM_CTRL &= ~(1u << 24); return 0; } wdt_feed(); }
#ifdef LV_FAST
    CRM_MISC3 |= 3u << 4;                /* step the clock up (needed above 108 MHz) */
#endif
    CRM_CFG = (CRM_CFG & ~3u) | 2u;
    while (((CRM_CFG >> 2) & 3) != 2) ;
#ifdef LV_FAST
    CRM_MISC3 &= ~(3u << 4);
    core_hz = 192000000; lv_mult = 4;
#endif
    return 1;
}

/* ---- jog safety: a reset with the jog held starts Artery's ROM bootloader ---- */
/* The ladder (PB1) idles at 2.5-2.8 V, only ~0.3 V above the digital-high
 * threshold, so it is read with the ADC: left pulls it to 0 V. */
int jog_left(void) { return adc_single(9) < 1000; }          /* below ~0.8 V */
int jog_pressed(void)
{
    if (!pin_read(P_JOG_RIGHT)) return 1;
    return jog_left();
}

void enter_bootloader(void)
{
    con_flush();
    REG(0x20000000 + 48 * 1024 - 4) = BOOTLOAD_MAGIC;
    REG(0x20000000 + 96 * 1024 - 4) = BOOTLOAD_MAGIC;
    REG(USB_BASE_CTRL) = 0x0003;
    SCB_AIRCR = 0x05FA0004;
    for (;;) ;
}

/* ---- main loop ---- */
volatile uint32_t ms_ticks;
static uint32_t last_cyc;

#ifdef LV_FAST
/* Power saving: only the AHB divider moves (core 192 or 48 MHz). APB1 and APB2 stay
 * at 48 MHz and the PLL keeps running, so ADC, SPI and USB do not notice. */
void lv_tempo(int eco)
{
    if (!clock_on_tcxo() || (eco ? 1u : 4u) == lv_mult) return;
    uint32_t cfg = CRM_CFG & ~((0xFu << 4) | (7u << 8) | (7u << 11));
    if (eco) {
        CRM_CFG = cfg | (9u << 4);                               /* AHB /4, APB /1 */
        core_hz = 48000000; lv_mult = 1;
    } else {
        CRM_CFG = cfg | (8u << 4) | (4u << 8) | (4u << 11);      /* AHB /2, APB /2 */
        delay_cycles(48000);
        CRM_CFG = cfg | (5u << 8) | (5u << 11);                  /* AHB /1, APB /4 */
        core_hz = 192000000; lv_mult = 4;
    }
    last_cyc = DWT_CYCCNT;
}
#endif
static void tick(void)
{
    uint32_t now = DWT_CYCCNT, per = core_hz / 1000;
    while (now - last_cyc >= per) { last_cyc += per; ms_ticks++; }
}

void service(void)
{
    wdt_feed();
    tick();
    usb_poll();
}

int main(void)
{
    clocks_init();
    gpio_init();
    boot_stage(2);
    clock_use_tcxo();               /* before USB: it then runs from the TCXO PLL (usb.c), not the untrimmed HICK */
    boot_stage(3);
    usb_init();
    boot_stage(4);
    vna_init();
    store_boot();                   /* config and slot 0, if saved */
    boot_stage(5);
    last_cyc = DWT_CYCCNT;
    int was_configured = 0;
    uint32_t host_since = 0; int host_timing = 0;   /* since a host was first seen, not boot: a hot plug after a battery boot gets its 10 s too */
    for (;;) {
        service();
        if (usb_configured()) was_configured = 1;
        else if (!was_configured && usb_host_seen) {     /* host present, no console for 10 s: hand over */
            if (!host_timing) { host_timing = 1; host_since = ms_ticks; }
            else if (ms_ticks - host_since > 10000) enter_bootloader();
        } else if (!was_configured) host_timing = 0;
        if (guard_count && ms_ticks > 30000) guard_count = 0;   /* ran 30 s: a later hang is a new one, not "in a row" */
        usb_take_line();
        temp_tick();                    /* the MCU sensor every 2 s, between sweep points */
        vna_background();               /* continuous sweep when running */
        ui_background();
    }
}
