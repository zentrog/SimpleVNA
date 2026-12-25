/*
 * DipStick for the DeepVNA 101 (Deepelec, HW3.2): signal source, receiver and sampling.
 * Written for DipStick. GPL v3 or later, like DipStick.
 *
 * The DeepVNA 101 is the original NanoVNA design by edy555 grown up: one Si5351 makes both the
 * test signal and the receiver's local oscillator, two mixers bring the reference and the
 * reflected signal down to 6 kHz, and a TLV320AIC3204 codec samples both at once (left =
 * reference, right = reflection) and hands the samples to the processor over I2S.
 * The board facts below come from the published NanoVNA-F source (flyoob/NanoVNA-F, GPL) and
 * from what Deepelec's stock firmware 1.0.5 sends to the chips, recorded in an emulator.
 *
 *   I2C (bit-banged, open drain)  SCL PB8, SDA PB9: Si5351 (0x60, 26 MHz crystal) and codec (0x18)
 *   Codec reset                   PB11, low = reset
 *   I2S2 (processor is master)    WS PB12, CK PB13, SD PB15 (in), MCK PC6 -> codec MCLK 12.288 MHz
 *   Si5351 outputs                CLK0 = local oscillator (f + 6 kHz), CLK1 = test signal (f)
 *
 * Frequency plan (the stock firmware's, checked point by point in the emulator):
 *   up to 100 MHz    PLL A fixed at 832 MHz, fractional output dividers (R divider below 4 MHz)
 *   100 - 280 MHz    fixed even output dividers, fractional PLLs (A for the LO, B for the test signal)
 *   280 - 840 MHz    test signal at f/3 (3rd harmonic), LO at (f + 6 kHz)/5 (5th harmonic)
 *   840 - 1400 MHz   5th and 7th harmonics
 *   above 1400 MHz   7th and 9th harmonics
 * The weaker harmonics get more codec gain, in the stock firmware's steps.
 */
#include <stdint.h>
#include <math.h>
#include "hw.h"
#include "rf.h"

#define RCC_AHBENR  REG(0x40021014)
#define RCC_APB1ENR REG(0x4002101C)
#define RCC_APB2ENR REG(0x40021018)
#define SPI2_CR2    REG(0x40003804)
#define SPI2_I2SCFGR REG(0x4000381C)
#define SPI2_I2SPR  REG(0x40003820)
#define SPI2_DR_ADDR 0x4000380Cu
#define DMA1_CCR4   REG(0x40020044)
#define DMA1_CNDTR4 REG(0x40020048)
#define DMA1_CPAR4  REG(0x4002004C)
#define DMA1_CMAR4  REG(0x40020050)

#define IF_HZ    6000u               /* LO above the test signal by this much, as stock */
#define FS_HZ    48000u              /* 73.728 MHz / 1536: I2S with master clock, divider 3 (12.288 MHz crystal) */
#define IF_PERIOD 8u                 /* 6 kHz at 48 kHz: exactly one cycle every 8 samples */

/* ---------------- I2C, bit-banged on PB8 (SCL) / PB9 (SDA), open drain ---------------- */
#define SCL 8
#define SDA 9
static void i2c_dly(void) { udelay(2); }
static int sda_in(void) { return (G_IDR(GPIOB) >> SDA) & 1; }
static void i2c_start(void) {
  PIN_HI(GPIOB, SDA); PIN_HI(GPIOB, SCL); i2c_dly();
  PIN_LO(GPIOB, SDA); i2c_dly();
  PIN_LO(GPIOB, SCL); i2c_dly();
}
static void i2c_stop(void) {
  PIN_LO(GPIOB, SDA); i2c_dly();
  PIN_HI(GPIOB, SCL); i2c_dly();
  PIN_HI(GPIOB, SDA); i2c_dly();
}
static int i2c_byte(uint8_t b) {                /* returns 1 if the chip answered (ACK) */
  for (int i = 7; i >= 0; i--) {
    PIN_SET(GPIOB, SDA, (b >> i) & 1); i2c_dly();
    PIN_HI(GPIOB, SCL); i2c_dly();
    PIN_LO(GPIOB, SCL);
  }
  PIN_HI(GPIOB, SDA); i2c_dly();
  PIN_HI(GPIOB, SCL); i2c_dly();
  int ack = !sda_in();
  PIN_LO(GPIOB, SCL); i2c_dly();
  return ack;
}
/* write n bytes starting at register reg (both chips step the register on their own) */
static int i2c_write(uint8_t addr, uint8_t reg, const uint8_t *d, int n) {
  i2c_start();
  int ok = i2c_byte((uint8_t)(addr << 1)) && i2c_byte(reg);
  for (int i = 0; ok && i < n; i++) ok = i2c_byte(d[i]);
  i2c_stop();
  return ok;
}
static int i2c_reg(uint8_t addr, uint8_t reg, uint8_t v) { return i2c_write(addr, reg, &v, 1); }
static void i2c_init(void) {
  PIN_HI(GPIOB, SCL); PIN_HI(GPIOB, SDA);
  pin_mode(GPIOB, SCL, PM_OD50); pin_mode(GPIOB, SDA, PM_OD50);
  for (int i = 0; i < 9; i++) { PIN_LO(GPIOB, SCL); i2c_dly(); PIN_HI(GPIOB, SCL); i2c_dly(); }  /* free a stuck bus */
  i2c_stop();
}

/* ---------------- the codec (TLV320AIC3204) ---------------- */
#define AIC 0x18
static const uint8_t aic_init_regs[][2] = {
  /* What the stock firmware sends, in order: page 0 reset, clock dividers for a 12 MHz MCLK from the
     processor (ADC: NADC 1, MADC 2, AOSR 128 = MCLK / 256), I2S slave, analog power, the ADC's
     band-pass filter around 6 kHz (pages 8 and 9: two biquads a channel), MicPGA set-up, and the
     reference input (IN2) on the left channel. 0xFF = wait, value in ms (not sent). */
  {0x00, 0x00}, {0x01, 0x01}, {0xFF, 5},
  {0x0B, 0x81}, {0x0C, 0x82}, {0x0D, 0x00}, {0x0E, 0x80}, {0x3C, 0x08}, {0x1B, 0x00},
  {0x1E, 0x88}, {0x25, 0xEE}, {0x00, 0x01}, {0x01, 0x08}, {0x02, 0x01}, {0x7B, 0x01}, {0x0A, 0x33},
  {0x00, 0x00}, {0x12, 0x81}, {0x13, 0x82}, {0x14, 0x80}, {0x3D, 0x01}, {0x3D, 0x02},
  {0x00, 0x08}, {0x24, 0x13}, {0x25, 0xD8}, {0x26, 0x6B}, {0x28, 0x13}, {0x29, 0xD8}, {0x2A, 0x6B},
  {0x2C, 0x13}, {0x2D, 0xD8}, {0x2E, 0x6B}, {0x30, 0x27}, {0x31, 0xB0}, {0x32, 0xD7}, {0x34, 0xE1},
  {0x35, 0x3C}, {0x36, 0xA3}, {0x38, 0x58}, {0x39, 0x3A}, {0x3A, 0x4A}, {0x3C, 0xA7}, {0x3D, 0xC5},
  {0x3E, 0xB6}, {0x40, 0x58}, {0x41, 0x3A}, {0x42, 0x4A}, {0x44, 0x51}, {0x45, 0xE4}, {0x46, 0xAB},
  {0x48, 0xC2}, {0x49, 0xE0}, {0x4A, 0x2C},
  {0x00, 0x09}, {0x2C, 0x13}, {0x2D, 0xD8}, {0x2E, 0x6B}, {0x30, 0x13}, {0x31, 0xD8}, {0x32, 0x6B},
  {0x34, 0x13}, {0x35, 0xD8}, {0x36, 0x6B}, {0x38, 0x27}, {0x39, 0xB0}, {0x3A, 0xD7}, {0x3C, 0xE1},
  {0x3D, 0x3C}, {0x3E, 0xA3}, {0x40, 0x58}, {0x41, 0x3A}, {0x42, 0x4A}, {0x44, 0xA7}, {0x45, 0xC5},
  {0x46, 0xB6}, {0x48, 0x58}, {0x49, 0x3A}, {0x4A, 0x4A}, {0x4C, 0x51}, {0x4D, 0xE4}, {0x4E, 0xAB},
  {0x50, 0xC2}, {0x51, 0xE0}, {0x52, 0x2C},
  {0x00, 0x01}, {0x3D, 0x00}, {0x47, 0x32}, {0x7B, 0x01}, {0x34, 0x10}, {0x36, 0x10},
  /* the reflection input (IN3) on the right channel: the stock firmware's "reflection" setting */
  {0x37, 0x04}, {0x38, 0x00}, {0x39, 0x04},
  {0xFF, 40},                                      /* let the reference voltage charge */
  {0x00, 0x00}, {0x51, 0xC2}, {0x52, 0x00}, {0x00, 0x01},
};
static int aic_ok;
static uint8_t aic_gain = 0xFF;                    /* MicPGA gain now set, 0.5 dB steps */
static int aic_set_gain(uint8_t g) {             /* page 1 stays selected after start-up */
  if (g == aic_gain) return 1;
  uint8_t d[2] = {g, g};
  if (!i2c_write(AIC, 0x3B, d, 2)) { aic_gain = 0xFF; return 0; }
  aic_gain = g;
  return 1;
}
static int aic_init(void) {
  PIN_LO(GPIOB, 11); pin_mode(GPIOB, 11, PM_OUT2);
  delay_ms(5);
  PIN_HI(GPIOB, 11);
  delay_ms(5);
  int ok = 1;
  for (unsigned i = 0; i < sizeof aic_init_regs / sizeof aic_init_regs[0]; i++) {
    if (aic_init_regs[i][0] == 0xFF) { delay_ms(aic_init_regs[i][1]); continue; }
    ok &= i2c_reg(AIC, aic_init_regs[i][0], aic_init_regs[i][1]);
  }
  aic_gain = 0xFF;
  ok &= aic_set_gain(0);
  return ok;
}

/* ---------------- Si5351 ---------------- */
#define SI 0x60
#define XTAL 26000000u
static int si_ok;
static uint32_t gcd32(uint32_t a, uint32_t b) { while (b) { uint32_t t = a % b; a = b; b = t; } return a; }

/* Multisynth or PLL parameter block: value = a + b / c, written as P1, P2, P3 at reg (8 bytes) */
static void si_params(uint8_t reg, uint32_t a, uint32_t b, uint32_t c, uint8_t rdiv, int divby4) {
  uint32_t p1, p2, p3;
  if (divby4) { p1 = 0; p2 = 0; p3 = 1; }
  else {
    uint32_t f = (uint32_t)((uint64_t)128 * b / c);
    p1 = 128 * a + f - 512;
    p2 = 128 * b - c * f;
    p3 = c;
  }
  uint8_t d[8] = {
    (uint8_t)(p3 >> 8), (uint8_t)p3,
    (uint8_t)((rdiv << 4) | (divby4 ? 0x0C : 0) | ((p1 >> 16) & 3)), (uint8_t)(p1 >> 8), (uint8_t)p1,
    (uint8_t)(((p3 >> 12) & 0xF0) | ((p2 >> 16) & 0x0F)), (uint8_t)(p2 >> 8), (uint8_t)p2,
  };
  si_ok &= i2c_write(SI, reg, d, 8);
}
/* a + num/den with den reduced below 2^20 */
static void si_frac(uint8_t reg, uint32_t a, uint32_t num, uint32_t den, uint8_t rdiv) {
  uint32_t g = num ? gcd32(num, den) : den;
  num /= g; den /= g;
  while (den >= (1u << 20)) { num >>= 1; den >>= 1; }
  if (!den) den = 1;
  si_params(reg, a, num, den, rdiv, 0);
}
#define SI_PLLA 26
#define SI_PLLB 34
#define SI_MS0  42
#define SI_MS1  50
/* PLL at exactly pll Hz (fractional) */
static void si_pll(uint8_t reg, uint32_t pll) {
  uint32_t a = pll / XTAL;
  si_frac(reg, a, pll - a * XTAL, XTAL, 0);
}
/* output divider giving fout from a PLL of pll Hz (fractional, at least 8) */
static void si_ms_frac(uint8_t reg, uint32_t pll, uint32_t fout, uint8_t rdiv) {
  uint32_t a = pll / fout;
  si_frac(reg, a, pll - a * fout, fout, rdiv);
}
static void si_ms_int(uint8_t reg, uint32_t div) {
  if (div == 4) si_params(reg, 0, 0, 1, 0, 1);
  else si_params(reg, div, 0, 1, 0, 0);
}
/* An even integer output divider that keeps the PLL near 600 - 900 MHz, as the stock firmware does */
static uint32_t si_even_div(uint32_t fout) {
  if (fout >= 225000000u) return 4;                 /* the PLL runs above 900 MHz here, as in the stock firmware */
  uint32_t d = (600000000u + fout - 1) / fout;
  if (d & 1) d++;
  if (d < 4) d = 4;
  return d;
}

enum { BAND_F0, BAND_F1, BAND_H3, BAND_H5, BAND_H7 };
static int si_band = -1;
static uint32_t si_d_lo, si_d_tx;                   /* integer output dividers now set (bands F1 and up) */
static int band_of(uint32_t f) {
  if (f <= 100000000u) return BAND_F0;
  if (f <= 280000000u) return BAND_F1;
  if (f <= 840000000u) return BAND_H3;
  if (f <= 1400000000u) return BAND_H5;
  return BAND_H7;
}
static int si_init(void) {
  /* Every write is checked (SP6VWN's RC1). Its status-register waits (SYS_INIT here, PLL lock
     around each reading) are left out until they have been tried on a unit: some DeepVNAs carry an
     MS5351, and the PLLs run past their rating in the harmonic bands, so a status bit could flag a
     band that measures correctly today. */
  si_ok = i2c_reg(SI, 3, 0xFF);                             /* outputs off */
  uint8_t pd[3] = {0x80, 0x80, 0x80};
  si_ok &= i2c_write(SI, 16, pd, 3);                         /* CLK0-2 powered down */
  si_ok &= i2c_reg(SI, 183, 0x40);                           /* crystal load, as stock */
  si_ok &= i2c_reg(SI, 3, 0xF8);                             /* CLK0 and CLK1 enabled */
  si_band = -1;
  return si_ok;
}

/* Returns 1 when the band changed (the caller waits longer then) */
static int si_set(uint32_t f) {
  uint32_t lo = f + IF_HZ;
  int band = band_of(f);
  int changed = band != si_band;
  uint8_t ctl0, ctl1;
  uint32_t d_lo = 0, d_tx = 0;
  int h_tx = 1, h_lo = 1;
  if (band == BAND_H3) { h_tx = 3; h_lo = 5; }
  else if (band == BAND_H5) { h_tx = 5; h_lo = 7; }
  else if (band == BAND_H7) { h_tx = 7; h_lo = 9; }
  if (band != BAND_F0) {
    /* the fundamentals the chip makes; their harmonics land on f and f + 6 kHz */
    d_lo = si_even_div(lo / (uint32_t)h_lo);
    d_tx = si_even_div(f / (uint32_t)h_tx);
    if (d_lo != si_d_lo || d_tx != si_d_tx) changed = 1;   /* a new divider: treated as a band change, as stock does */
  }
  si_ok = 1;
  if (changed) si_ok &= i2c_reg(SI, 3, 0x03);                /* CLK0, CLK1 off while the PLLs move */
  if (band == BAND_F0) {
    uint8_t rdiv = 0;
    uint32_t m = 1;
    if (f <= 500000u) { rdiv = 6; m = 64; }         /* R = 64 */
    else if (f <= 4000000u) { rdiv = 3; m = 8; }    /* R = 8 */
    if (changed) { si_pll(SI_PLLA, 832000000u); si_pll(SI_PLLB, 832000000u); }
    si_ms_frac(SI_MS0, 832000000u, lo * m, rdiv);
    si_ms_frac(SI_MS1, 832000000u, f * m, rdiv);
    ctl0 = 0x0F; ctl1 = 0x0F;                       /* PLL A, multisynth, 8 mA */
    si_d_lo = si_d_tx = 0;
  } else {
    /* PLL = divider x fundamental = divider x f / harmonic, kept as an exact fraction of the crystal */
    uint64_t pll_lo = (uint64_t)lo * d_lo, pll_tx = (uint64_t)f * d_tx;  /* x harmonic */
    uint32_t a_lo = (uint32_t)(pll_lo / ((uint64_t)XTAL * h_lo));
    uint64_t r_lo = pll_lo - (uint64_t)a_lo * XTAL * h_lo;     /* remainder over XTAL x h */
    uint32_t a_tx = (uint32_t)(pll_tx / ((uint64_t)XTAL * h_tx));
    uint64_t r_tx = pll_tx - (uint64_t)a_tx * XTAL * h_tx;
    /* XTAL x h fits in 32 bits (26 MHz x 9 = 234 MHz) */
    si_frac(SI_PLLA, a_lo, (uint32_t)r_lo, XTAL * (uint32_t)h_lo, 0);
    si_frac(SI_PLLB, a_tx, (uint32_t)r_tx, XTAL * (uint32_t)h_tx, 0);
    if (changed) { si_ms_int(SI_MS0, d_lo); si_ms_int(SI_MS1, d_tx); si_d_lo = d_lo; si_d_tx = d_tx; }
    ctl0 = band == BAND_H3 ? 0x4E : 0x4F;           /* integer, PLL A, 6 mA (H3) or 8 mA */
    ctl1 = 0x6F;                                    /* integer, PLL B, 8 mA */
  }
  if (changed) {
    uint8_t ctl[2] = {ctl0, ctl1};
    si_ok &= i2c_write(SI, 16, ctl, 2);
    si_ok &= i2c_reg(SI, 177, 0xAC);                         /* reset both PLLs */
    si_ok &= i2c_reg(SI, 3, 0xF8);
    si_band = band;
  }
  switch (band) {                                   /* the stock firmware's codec gains */
  case BAND_F0: case BAND_F1: aic_ok &= aic_set_gain(0x00); break;
  case BAND_H3: aic_ok &= aic_set_gain(f <= 600000000u ? 0x28 : 0x32); break;   /* 20 / 25 dB */
  case BAND_H5: aic_ok &= aic_set_gain(0x46); break;          /* 35 dB */
  default:      aic_ok &= aic_set_gain(0x55); break;          /* 42.5 dB */
  }
  if (!si_ok) si_band = -1;
  return changed;
}

/* ---------------- I2S + DMA: the codec's samples, left = reference, right = reflection ---------------- */
#define RING_FRAMES 512u            /* 10.9 ms of samples */
static volatile int16_t ring[RING_FRAMES * 2];
static uint32_t rd_total;                  /* frames read so far */
static uint32_t wr_last, wr_total;         /* DMA position at the last look, and frames written in all */
static int i2s_running;

static uint32_t frames_written(void) {
  uint32_t pos = (RING_FRAMES * 2u - DMA1_CNDTR4) / 2u;   /* frames into the ring */
  if (pos >= RING_FRAMES) pos = 0;
  wr_total += (pos - wr_last + RING_FRAMES) % RING_FRAMES;
  wr_last = pos;
  return wr_total;
}
static void i2s_start(void) {
  RCC_AHBENR |= 1u;                         /* DMA1 */
  RCC_APB1ENR |= 1u << 14;                  /* SPI2 / I2S2 */
  pin_mode(GPIOB, 12, PM_AF50);             /* WS */
  pin_mode(GPIOB, 13, PM_AF50);             /* CK */
  pin_mode(GPIOB, 15, PM_IN);               /* SD in */
  pin_mode(GPIOC, 6, PM_AF50);              /* MCK out */
  SPI2_I2SCFGR = 0;
  DMA1_CCR4 = 0;
  DMA1_CPAR4 = SPI2_DR_ADDR;
  DMA1_CMAR4 = (uint32_t)ring;
  DMA1_CNDTR4 = RING_FRAMES * 2u;
  DMA1_CCR4 = (1u << 10) | (1u << 8) | (1u << 7) | (1u << 5) | 1u;   /* 16-bit, memory steps, circular, on */
  SPI2_I2SPR = (1u << 9) | 3u;              /* master clock out, divider 3: 73.728 MHz / 1536 = 48 kHz */
  SPI2_I2SCFGR = (1u << 11) | (3u << 8);    /* I2S, master receive, Philips, 16 bits */
  SPI2_CR2 = 1u;                            /* RX DMA */
  SPI2_I2SCFGR |= 1u << 10;                 /* go */
  wr_last = 0; wr_total = 0; rd_total = 0;
  uint32_t t0 = now_ms();
  while (frames_written() < 64 && now_ms() - t0 < 50) {}
  i2s_running = frames_written() >= 64;
}

/* reference tables: one 6 kHz cycle over 8 samples, Q14 */
static int16_t tab_c[IF_PERIOD], tab_s[IF_PERIOD];
static void tables(void) {
  for (uint32_t n = 0; n < IF_PERIOD; n++) {
    float a = 2.0f * 3.14159265358979f * (float)IF_HZ * (float)n / (float)FS_HZ;
    tab_c[n] = (int16_t)lrintf(16384.0f * cosf(a));
    tab_s[n] = (int16_t)lrintf(16384.0f * sinf(a));
  }
}

static uint32_t settle_frames;
void rf_set_freq(uint32_t hz) {
  if (hz < 10000u) hz = 10000u;
  if (!i2s_running) i2s_start();
  if (!aic_ok || !si_ok) i2c_init();
  if (!aic_ok) aic_ok = aic_init();
  if (!si_ok && !si_init()) return;
  int changed = si_set(hz);
  /* the codec's filters and the mixers need a moment; more after the PLLs were reset */
  settle_frames = changed ? FS_HZ / 50u : FS_HZ * 3u / 1000u;   /* 20 ms or 3 ms */
}

void rf_measure(rf_meas_t *m, uint32_t nsamp) {
  m->ok = 0; m->lo = 32767; m->hi = -32768;
  m->ref.re = m->ref.im = m->dut.re = m->dut.im = m->aux.re = m->aux.im = 0;
  if (!i2s_running || !si_ok || !aic_ok) return;
  if (nsamp < IF_PERIOD) nsamp = IF_PERIOD;
  nsamp -= nsamp % IF_PERIOD;                       /* whole IF cycles */
  uint32_t start = frames_written() + settle_frames;
  settle_frames = 0;
  int64_t rc = 0, rs = 0, sc = 0, ss = 0;
  uint32_t k = 0, t0 = now_ms();
  int lo = 32767, hi = -32768;
  while (k < nsamp) {
    if (now_ms() - t0 > 200 + nsamp / 40u) { i2s_running = 0; return; }
    uint32_t w = frames_written();
    int32_t ahead = (int32_t)(w - (start + k));      /* frames written but not yet read */
    if (ahead <= 0) {
      continue;
    }
    if (ahead > (int32_t)RING_FRAMES - 32) {          /* fell behind and the ring wrapped: start again */
      rc = rs = sc = ss = 0; lo = 32767; hi = -32768;
      start = w - 64; k = 0;
      continue;
    }
    uint32_t avail = (uint32_t)ahead;
    while (avail-- && k < nsamp) {
      uint32_t idx = (start + k) % RING_FRAMES;
      int32_t r = ring[idx * 2], s = ring[idx * 2 + 1];
      uint32_t t = k % IF_PERIOD;
      rc += r * tab_c[t]; rs += r * tab_s[t];
      sc += s * tab_c[t]; ss += s * tab_s[t];
      if (r < lo) lo = r;
      if (r > hi) hi = r;
      k++;
    }
  }
  float sc_ = 1.0f / (16384.0f * (float)nsamp);
  m->ref.re = (float)rc * sc_; m->ref.im = (float)rs * sc_;
  m->dut.re = (float)sc * sc_; m->dut.im = (float)ss * sc_;
  m->lo = lo; m->hi = hi;
  m->ok = 1;
}

/* edy555's gamma: reflection phasor over reference phasor, phasor = cos sum + j sin sum */
int rf_measure_s11(cf_t *g, uint32_t nsamp) {
  rf_meas_t m;
  rf_measure(&m, nsamp);
  float rr = m.ref.re * m.ref.re + m.ref.im * m.ref.im;
  if (!m.ok || !(rr > 0) || !isfinite(rr)) { g->re = g->im = 0; return 0; }
  g->re = (m.dut.re * m.ref.re + m.dut.im * m.ref.im) / rr;
  g->im = (m.dut.im * m.ref.re - m.dut.re * m.ref.im) / rr;
  return isfinite(g->re) && isfinite(g->im);
}

float rf_level_db(const cf_t *z, uint32_t nsamp) {
  (void)nsamp;
  float a = sqrtf(z->re * z->re + z->im * z->im) * 2.0f / 32768.0f;   /* amplitude over full scale */
  return a > 0 ? -20.0f * log10f(a) : 120.0f;
}

int rf_init(void) {
  int flags = 0;
  tables();
  i2c_init();
  aic_ok = aic_init();
  if (si_init()) flags |= RF_SI5351_FOUND;
  i2s_start();
  if (i2s_running) flags |= RF_ADC_RUNNING;
  if (!aic_ok) flags |= RF_CODEC_MISSING;
  rf_set_freq(14000000u);
  return flags;
}
