/*
 * DipStick for NanoVNA-F V2: board support (screen, clock, buttons, battery).
 * Written from scratch for this board. GPL v3 or later, like DipStick.
 *
 * Board facts (found by measurement and testing on a Rev.D unit):
 *   MCU      Artery AT32F403A, 12 MHz crystal, 168 MHz
 *   Screen   OTM8009A 480x800 on the parallel bus (FSMC NE1, RS = A16); other units have other
 *            panels, told apart by the screen ID (see lcd_init and lcd_panels.h)
 *   Keys     left PC9, middle PC8, right PC7 (pressed = high)
 *   Touch    XPT2046 type, SCK PB3, MISO PB4, MOSI PB5, CS PD6
 *   Battery  PC0 (ADC channel 10), half the battery voltage
 *   Flash    1 MB in two banks; the second bank (0x08080000) is free for us
 *
 * Rev.C (DT_FV2_REVC): GigaDevice Cortex-M3 (very likely a GD32F103VE) at 84 MHz, 512 KB flash,
 * 64 KB RAM, another screen (ID 008000). The Artery-only register bits must not be used there.
 *
 * Original NanoVNA-F (DT_F1, built with DT_FV2_REVC from ../NANOVNA_F): NEVER RUN ON A REAL UNIT. From
 * the maker's public source (github.com/flyoob/NanoVNA-F, GPL v3): STM32F103VE, 12.288 MHz crystal,
 * the same screen bus, screen reset, keys, touch pins and battery pin as the F V2; backlight PA2 on
 * timer 2, buzzer PA10. The screen is left as the bootloader set it up, as on Rev.C.
 *
 * NanoVNA-F V3 (DT_FV3): NEVER RUN ON A REAL UNIT. From the maker's stock firmware (App v0.6.0): the
 * same processor family, clock, screen bus, panels, keys, touch pins and battery pin as the F V2.
 * Different: the backlight is on PA2 and PA10 is the buzzer; the screen is always reset (PD13)
 * before its ID is read; settings go in the space after the program, as on Rev.C, because
 * the size of this unit's flash is not known.
 *
 * DeepVNA 101, HW3.2 (DT_DEEPVNA, not DT_F1): run on a real unit (screen ID 00 07 00). Deepelec's
 * NanoVNA-F descendant: the same screen bus, touch, flash-chip and battery pins as the F V2, a
 * 512 KB part at 73.728 MHz from a 12.288 MHz crystal (checked at start-up, see hw_clock_init),
 * a rotary encoder instead of three keys (A PC7, B PC9 to ground, push PC8 to 3.3 V), the
 * backlight on PA2, PA15 high (it switches the battery divider on), and its own three screen
 * panels (deepvna_lcd.h), from what the stock firmware 1.0.5 sends, recorded in an emulator.
 */
#include <string.h>
#include "hw.h"
#ifdef SV_HOST
#include "usb.h"
#endif
#if defined(DT_DEEPVNA)
#include "deepvna_lcd.h"
#elif !defined(DT_FV2_REVC)
#include "otm8009a_init.h"
#include "lcd_panels.h"
#endif

#define RCC_CR      REG(0x40021000)
#define RCC_CFGR    REG(0x40021004)
#define RCC_CIR     REG(0x40021008)
#define RCC_AHBENR  REG(0x40021014)
#define RCC_APB2ENR REG(0x40021018)
#define RCC_MISC2   REG(0x40021054)   /* Artery: bits 5:4 = smooth clock switching */
#define FLASH_ACR   REG(0x40022000)
#define AFIO_MAPR   REG(0x40010004)
#define IWDG_KR     REG(0x40003000)
#define SYST_CSR    REG(0xE000E010)
#define SYST_RVR    REG(0xE000E014)
#define SYST_CVR    REG(0xE000E018)
#define FSMC_BCR1   REG(0xA0000000)
#define FSMC_BTR1   REG(0xA0000004)
#define FSMC_BWTR1  REG(0xA0000104)
#define LCD_CMD (*(volatile uint16_t *)0x60000000)
#define LCD_DAT (*(volatile uint16_t *)0x60020000)

uint32_t cpu_hz = 8000000;
int hw_xtal_khz;

#ifdef DT_DEEPVNA
/* The crystal's frequency in kHz, from the core clock (PLL = mul x crystal) counted against the
   internal 8 MHz oscillator: the clock output (MCO, PA8) gives out the internal oscillator and
   timer 1 counts it on its channel 1 input, which is the same pin. PA8 is an LED on the
   NanoVNA-F; it flickers for a millisecond. 0 = could not tell. */
#define RCC_APB2ENR_ REG(0x40021018)
#define TIM1_CR1   REG(0x40012C00)
#define TIM1_SMCR  REG(0x40012C08)
#define TIM1_CCMR1 REG(0x40012C18)
#define TIM1_CCER  REG(0x40012C20)
#define TIM1_CNT   REG(0x40012C24)
#define TIM1_PSC   REG(0x40012C28)
#define TIM1_ARR   REG(0x40012C2C)
#define TIM1_EGR   REG(0x40012C14)
static int xtal_khz(int mul) {
  RCC_APB2ENR_ |= (1u << 11) | (1u << 2) | 1u;     /* TIM1, GPIOA, AFIO */
  pin_mode(GPIOA, 8, PM_AF50);
  RCC_CFGR = (RCC_CFGR & ~(7u << 24)) | (5u << 24); /* MCO = internal oscillator */
  TIM1_CR1 = 0;
  TIM1_PSC = 0; TIM1_ARR = 0xFFFF;
  TIM1_CCMR1 = 1;                                   /* channel 1 = input TI1, no filter */
  TIM1_CCER = 0;                                    /* rising edges */
  TIM1_SMCR = (5u << 4) | 7u;                       /* clocked by TI1FP1 */
  TIM1_EGR = 1;
  TIM1_CR1 = 1;
  /* 36000 core clocks: 0.5 ms at 72 MHz */
  uint32_t c0 = TIM1_CNT & 0xFFFF;
  SYST_CVR = 0;
  uint32_t s0 = SYST_CVR, n = 0, last = s0, rvr = SYST_RVR + 1;
  while (n < 36000u) { uint32_t now = SYST_CVR; n += last >= now ? last - now : last + rvr - now; last = now; }
  uint32_t edges = ((TIM1_CNT & 0xFFFF) - c0) & 0xFFFF;
  TIM1_CR1 = 0; TIM1_SMCR = 0;
  RCC_CFGR &= ~(7u << 24);                          /* MCO off */
  PIN_LO(GPIOA, 8); pin_mode(GPIOA, 8, PM_OUT2);
  if (edges < 500u) return 0;
  /* core clock = mul x crystal; edges = 8 MHz x 36000 / core clock */
  uint32_t core_khz = 8000u * 36000u / edges;       /* in kHz */
  return (int)(core_khz / (uint32_t)mul);
}
#endif

#ifdef DT_F1
/* ---- the knob on hardware 3.2 (DeepVNA 101) ----
 * Hardware 2.2 and 3.1 have three keys on PC9, PC8 and PC7 that switch to 3.3 V, read with pull-downs.
 * Hardware 3.2 keeps the press on PC8 but has a rotary encoder on PC7 and PC9 that switches to ground:
 * owners' probe 3 showed PC7 and PC9 moving only while pulled up (issue #52). With pull-downs a turn
 * can never show. The 3.2 board also has a different processor (its ID reads 410FC24x, a Cortex-M4,
 * where the 3.1 reads 411FC231), and that is how the two are told apart here.
 *
 * Up to test 4 the two contacts were sampled only where the firmware waits and where the keys are
 * read, and owners found that a fast spin lost steps (a sweep or a redraw leaves long gaps). Now
 * the SysTick interrupt samples them once a millisecond, on hardware 3.2 only: every other board
 * runs with interrupts off, as before. A turn is counted when both contacts are back at rest
 * after at least half a cycle one way, and is handed on as a short press of the left or right key,
 * which is what the screens already understand. */
#define SCB_CPUID_F1 REG(0xE000ED00)
#define SCB_ICSR_F1  REG(0xE000ED04)
static uint8_t  enc_on, enc_prev = 3, enc_vkey;
static int8_t   enc_acc;
#define ENC_QUEUE 1                                  /* steps that may wait: 1 x 80 ms at most after the knob stops */
static volatile int8_t enc_pending;                  /* written by the interrupt and by buttons() */
static uint32_t enc_t;
static void enc_sample(void) {
  uint32_t idr = G_IDR(GPIOC);
  uint8_t cur = (uint8_t)((((idr >> 7) & 1) << 1) | ((idr >> 9) & 1));     /* 3 = both contacts open */
  if (cur == enc_prev) return;
  static const int8_t step[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};
  enc_acc = (int8_t)(enc_acc + step[(enc_prev << 2) | cur]);
  enc_prev = cur;
  if (cur == 3) {
    /* At most ENC_QUEUE steps wait to be handed on, so the screen stops within a fraction of a second
       of the knob stopping (test 5 kept up to 8, 80 ms each: owners saw it carry on, issue #53; test 6
       kept 2, and owners still saw two steps after they stopped, issue #52). A turn the other way drops
       what was waiting and counts from there. */
    if (enc_acc >= 2) enc_pending = enc_pending < 0 ? 1 : (enc_pending < ENC_QUEUE ? enc_pending + 1 : ENC_QUEUE);
    else if (enc_acc <= -2) enc_pending = enc_pending > 0 ? -1 : (enc_pending > -ENC_QUEUE ? enc_pending - 1 : -ENC_QUEUE);
    enc_acc = 0;
  }
}
void SysTick_Handler(void) { enc_sample(); }         /* its vector is in startup.c; enabled for hardware 3.2 only */
#endif

void usb_poll(void);
void delay_ms(uint32_t ms) {
  while (ms--) {
    usb_poll();                      /* SysTick wraps once per millisecond; poll its flag */
    SYST_CVR = 0;
    while (!(SYST_CSR & (1u << 16))) {}
    IWDG_KR = 0xAAAA;                 /* feed the watchdog in case the bootloader started it */
  }
}

void udelay(uint32_t us) {
  uint32_t ticks = us * (cpu_hz / 1000000u), rvr = SYST_RVR + 1, last = SYST_CVR, el = 0;
  while (el < ticks) {
    uint32_t now = SYST_CVR;
    el += last >= now ? last - now : last + rvr - now;
    last = now;
  }
}

void pin_mode(uint32_t port, int pin, uint32_t mode) {
  volatile uint32_t *cr = pin < 8 ? &G_CRL(port) : &G_CRH(port);
  int sh = (pin & 7) * 4;
  *cr = (*cr & ~(0xFu << sh)) | (mode << sh);
}

static int wait_set(volatile uint32_t *r, uint32_t mask, uint32_t want, uint32_t tries) {
  while (tries--) if ((*r & mask) == want) return 1;
  return 0;
}

static void systick(uint32_t hz) {
  cpu_hz = hz;
  SYST_RVR = hz / 1000 - 1;
  SYST_CVR = 0;
  SYST_CSR = 5;                                 /* core clock, counter on, no interrupt */
}

int hw_clock_init(void) {
  /* Back to the internal oscillator, whatever the bootloader left running */
  RCC_CR |= 1;
  wait_set(&RCC_CR, 2, 2, 2000000);
  RCC_CFGR &= ~3u;
  wait_set(&RCC_CFGR, 0xC, 0, 2000000);
  RCC_CR &= ~(1u << 24);                        /* PLL off */
  wait_set(&RCC_CR, 1u << 25, 0, 2000000);
  RCC_CIR = 0x009F0000;
  FLASH_ACR = 0x12;
  RCC_CR |= 1u << 16;                           /* crystal on */
  if (wait_set(&RCC_CR, 1u << 17, 1u << 17, 3000000)) {
#if defined(DT_DEEPVNA)
    /* 12.288 MHz x 6 = 73.728 MHz, the stock clock plan (the maker's source: HSE_VALUE 12288000,
       PLL x 6); APB1 /2, APB2 /1, ADC = APB2 /6 = 12.3 MHz. The codec's 48 kHz comes from this
       clock, so the crystal is checked against the internal 8 MHz oscillator (+-3 %): anything
       far from 12.288 MHz stops at start-up instead of measuring wrong. */
    RCC_CFGR = (4u << 18) | (1u << 16) | (4u << 8) | (2u << 14);
    RCC_CR |= 1u << 24;
    if (wait_set(&RCC_CR, 1u << 25, 1u << 25, 3000000)) {
      RCC_CFGR |= 2;
      if (wait_set(&RCC_CFGR, 0xC, 8, 3000000)) {
        systick(73728000);
        int k = xtal_khz(6);
        hw_xtal_khz = k ? k : 12288;
        if (k == 0 || (k > 11900 && k < 12700)) return 1;   /* not measurable: trust the stock plan */
      }
      RCC_CFGR &= ~3u;
      wait_set(&RCC_CFGR, 0xC, 0, 2000000);
    }
#elif defined(DT_F1)
    /* Original NanoVNA-F: 12.288 MHz x 6 = 73.728 MHz, APB1 /2, APB2 /2, ADC = APB2 /4 = 9.2 MHz,
       the stock firmware's own clock plan (public source, main.c) */
    RCC_CFGR = (4u << 18) | (1u << 16) | (4u << 8) | (4u << 11) | (1u << 14);
    RCC_CR |= 1u << 24;
    if (wait_set(&RCC_CR, 1u << 25, 1u << 25, 3000000)) {
      RCC_CFGR |= 2;
      if (wait_set(&RCC_CFGR, 0xC, 8, 3000000)) { systick(73728000); return 1; }
      RCC_CFGR &= ~3u;
    }
#elif defined(DT_FV2_REVC)
    /* 12 MHz x 6 = 72 MHz (the most an STM32F103 is specified for), APB1 /2, APB2 /1, ADC = APB2 /6 = 12 MHz; sampling 7.5 + 12.5 = 20 clocks = 600 kHz, exactly 4 samples to the 150 kHz cycle (rf.c) */
    RCC_CFGR = (4u << 18) | (1u << 16) | (4u << 8) | (2u << 14);
    RCC_CR |= 1u << 24;
    if (wait_set(&RCC_CR, 1u << 25, 1u << 25, 3000000)) {
      RCC_CFGR |= 2;
      if (wait_set(&RCC_CFGR, 0xC, 8, 3000000)) { systick(72000000); return 1; }
      RCC_CFGR &= ~3u;
    }
#else
    /* 12 MHz x 14 = 168 MHz (bit 31 = PLL range above 72 MHz), APB1 /2, APB2 /2, ADC = APB2 /4 = 21 MHz */
    RCC_CFGR = (1u << 31) | (0xCu << 18) | (1u << 16) | (4u << 8) | (4u << 11) | (1u << 14);
    RCC_CR |= 1u << 24;
    if (wait_set(&RCC_CR, 1u << 25, 1u << 25, 3000000)) {
      RCC_MISC2 |= 0x30;                        /* step the clock up smoothly */
      RCC_CFGR = (RCC_CFGR & ~3u) | 2;
      if (wait_set(&RCC_CFGR, 0xC, 8, 3000000)) {
        for (volatile int i = 0; i < 20000; i++) {}
        RCC_MISC2 &= ~0x30u;
        systick(168000000);
        return 1;
      }
      RCC_CFGR &= ~3u;
      RCC_MISC2 &= ~0x30u;
    }
#endif
    RCC_CR &= ~(1u << 24);
    wait_set(&RCC_CR, 1u << 25, 0, 2000000);
  }
  /* Fallback: internal 8 MHz / 2 x 16 = 64 MHz. Screen and keys work, RF timing does not. */
  RCC_CFGR = (0xEu << 18) | (4u << 8) | (2u << 14);
  RCC_CR |= 1u << 24;
  wait_set(&RCC_CR, 1u << 25, 1u << 25, 3000000);
  RCC_CFGR |= 2;
  wait_set(&RCC_CFGR, 0xC, 8, 3000000);
  systick(64000000);
  return 0;
}

void hw_gpio_init(void) {
  RCC_APB2ENR |= 1 | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5) | (1 << 6);  /* AFIO, GPIOA-E */
  RCC_AHBENR |= 1 << 8;                                                    /* FSMC */
  AFIO_MAPR = (AFIO_MAPR & ~(7u << 24)) | (2u << 24);   /* SWD on, JTAG off: frees PB3, PB4 */
  /* Screen bus: D0-D15, NOE, NWE, NE1, A16 (RS) */
  static const uint8_t pd[] = {0, 1, 4, 5, 7, 8, 9, 10, 11, 14, 15};
  for (unsigned i = 0; i < sizeof pd; i++) pin_mode(GPIOD, pd[i], PM_AF50);
  for (int p = 7; p <= 15; p++) pin_mode(GPIOE, p, PM_AF50);
  FSMC_BCR1 = 0x00001011;
  FSMC_BTR1 = 0x0FF00FF6;
  FSMC_BWTR1 = 0x0FFFFFFF;
#if defined(DT_DEEPVNA)
  /* Backlight PA2 (timer 2 channel 3 in the stock firmware): on; backlight_set() dims it */
  PIN_HI(GPIOA, 2); pin_mode(GPIOA, 2, PM_OUT2);
  /* PD12: the stock firmware runs timer 4 channel 1 there, very likely the buzzer: held low */
  PIN_LO(GPIOD, 12); pin_mode(GPIOD, 12, PM_OUT2);
  /* Outputs the stock firmware sets at start-up and leaves that way (what they do is not known):
     PB0 high, PB1 low, PC5 low; PA15 high: it switches the battery divider's ground leg on (found by the DipStick project, issue #52). PA8 is the NanoVNA-F's LED. */
  PIN_HI(GPIOB, 0); pin_mode(GPIOB, 0, PM_OUT2);
  PIN_LO(GPIOB, 1); pin_mode(GPIOB, 1, PM_OUT2);
  PIN_LO(GPIOC, 5); pin_mode(GPIOC, 5, PM_OUT2);
  PIN_HI(GPIOA, 15); pin_mode(GPIOA, 15, PM_OUT2);
  PIN_LO(GPIOA, 8); pin_mode(GPIOA, 8, PM_OUT2);
  /* Encoder A PC7 and B PC9 with pull-ups (to ground when closed); push PC8 with pull-down (pressed = high) */
  G_BSRR(GPIOC) = (1u << 7) | (1u << 9) | (1u << (8 + 16));
  pin_mode(GPIOC, 7, PM_IN_PUD); pin_mode(GPIOC, 8, PM_IN_PUD); pin_mode(GPIOC, 9, PM_IN_PUD);
  /* Touch chip select PD6 and flash chip select PE1: both idle (high) */
  PIN_HI(GPIOD, 6); pin_mode(GPIOD, 6, PM_OUT2);
  PIN_HI(GPIOE, 1); pin_mode(GPIOE, 1, PM_OUT2);
  return;
#elif defined(DT_F1)
  /* Original NanoVNA-F: the backlight (PA2, dimmed by timer 2 in the stock firmware) is left exactly as
     the bootloader set it. PA10 is the buzzer: kept low. */
  PIN_LO(GPIOA, 10); pin_mode(GPIOA, 10, PM_OUT2);
#elif defined(DT_FV3)
  /* Backlight PA2 on (the stock firmware dims it with a timer; full on here). PA10 is the buzzer: kept low */
  PIN_LO(GPIOA, 10); pin_mode(GPIOA, 10, PM_OUT2);
  PIN_HI(GPIOA, 2); pin_mode(GPIOA, 2, PM_OUT2);
#else
  /* Backlight PA10 on */
  PIN_HI(GPIOA, 10); pin_mode(GPIOA, 10, PM_OUT50);
#endif
  /* Keys PC7, PC8, PC9: inputs with pull-down */
  G_BSRR(GPIOC) = (1u << (7 + 16)) | (1u << (8 + 16)) | (1u << (9 + 16));
  pin_mode(GPIOC, 7, PM_IN_PUD); pin_mode(GPIOC, 8, PM_IN_PUD); pin_mode(GPIOC, 9, PM_IN_PUD);
#ifdef DT_F1
  if ((SCB_CPUID_F1 & 0xFFF0u) == 0xC240u) {          /* hardware 3.2: encoder contacts to ground, pulled up */
    PIN_HI(GPIOC, 7); PIN_HI(GPIOC, 9);
    enc_on = 1;
    delay_ms(2);                                       /* let the pull-ups settle before the first sample */
    enc_prev = (uint8_t)((((G_IDR(GPIOC) >> 7) & 1) << 1) | ((G_IDR(GPIOC) >> 9) & 1));
    SYST_CSR |= 2;                                     /* SysTick interrupt: once a millisecond */
    /* The bootloader can leave its timer tick or its task switch pending, and either would run the
       moment interrupts go on (found by inksmudge16 on a DeepVNA 101, issue #52, pull request #299).
       Clear both; anything else that still turns up is switched off and ignored (startup.c). */
    SCB_ICSR_F1 = (1u << 25) | (1u << 27);             /* PENDSTCLR, PENDSVCLR */
    __asm volatile ("cpsie i");                        /* main() cleared every other interrupt source */
  }
#endif
  /* Touch chip select PD6 and flash chip select PE1: both idle (high) */
  PIN_HI(GPIOD, 6); pin_mode(GPIOD, 6, PM_OUT2);
  PIN_HI(GPIOE, 1); pin_mode(GPIOE, 1, PM_OUT2);
}

#ifdef DT_DEEPVNA
/* ---- the rotary encoder: an interrupt on each edge of A (PC7) and B (PC9) ---- */
#define EXTI_IMR  REG(0x40010400)
#define EXTI_RTSR REG(0x40010408)
#define EXTI_FTSR REG(0x4001040C)
#define EXTI_PR   REG(0x40010414)
#define AFIO_EXTICR2 REG(0x4001000C)
#define AFIO_EXTICR3 REG(0x40010010)
#define NVIC_ISER0 REG(0xE000E100)
#define ENC_QUEUE 1                           /* clicks that may wait, as in the DT_F1 test 7 build: with 2, as in
                                                 test 6, owners still saw two steps after they stopped (issue #52) */
static volatile int8_t enc_steps;
static uint8_t enc_prev = 3;
static int8_t enc_acc;
void EXTI9_5_IRQHandler(void) {
  EXTI_PR = 0x3E0u;                           /* lines 9..5: only 7 and 9 are enabled, but clear them all */
  uint32_t idr = G_IDR(GPIOC);
  uint8_t ab = (uint8_t)(((idr >> 7) & 1) | (((idr >> 9) & 1) << 1));
  /* quarter steps: +1 one way, -1 the other, 0 for no change or a skipped state */
  static const int8_t q[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};
  enc_acc += q[(enc_prev << 2) | ab];
  enc_prev = ab;
  if (ab == 3) {                              /* both open: the detent */
    /* at most ENC_QUEUE clicks wait; a turn the other way drops what was waiting */
    if (enc_acc >= 2) enc_steps = enc_steps < 0 ? 1 : (enc_steps < ENC_QUEUE ? enc_steps + 1 : ENC_QUEUE);
    else if (enc_acc <= -2) enc_steps = enc_steps > 0 ? -1 : (enc_steps > -ENC_QUEUE ? enc_steps - 1 : -ENC_QUEUE);
    enc_acc = 0;
  }
}
void encoder_init(void) {
  RCC_APB2ENR |= 1;                           /* AFIO */
  AFIO_EXTICR2 = (AFIO_EXTICR2 & ~(0xFu << 12)) | (2u << 12);   /* EXTI7 = PC7 */
  AFIO_EXTICR3 = (AFIO_EXTICR3 & ~(0xFu << 4)) | (2u << 4);     /* EXTI9 = PC9 */
  enc_prev = (uint8_t)(((G_IDR(GPIOC) >> 7) & 1) | (((G_IDR(GPIOC) >> 9) & 1) << 1));
  EXTI_RTSR |= (1u << 7) | (1u << 9);
  EXTI_FTSR |= (1u << 7) | (1u << 9);
  EXTI_PR = (1u << 7) | (1u << 9);
  EXTI_IMR = (1u << 7) | (1u << 9);
  NVIC_ISER0 = 1u << 23;                      /* EXTI lines 9..5 */
}
/* Each encoder step is shown to DipStick as a short press of the left or right key: held for
   30 ms, then let go for 30 ms (DipStick reads keys with a 20 ms debounce). Timed, so it does
   not matter how often this is called. */
int buttons(void) {
  static uint32_t t_start;
  static int cur;                             /* BTN_LEFT / BTN_RIGHT being "pressed", or 0 */
  int b = (G_IDR(GPIOC) >> 8) & 1 ? BTN_MID : 0;
  uint32_t now = now_ms();
  if (cur) {
    uint32_t el = now - t_start;
    if (el < 30) return b | cur;
    if (el < 60) return b;
    cur = 0;
  }
  int8_t st = enc_steps;
  if (st) {
    __asm volatile ("cpsid i");
    if (enc_steps > 0) { enc_steps--; cur = BTN_RIGHT; } else if (enc_steps < 0) { enc_steps++; cur = BTN_LEFT; }
    __asm volatile ("cpsie i");
    t_start = now;
    return b | cur;
  }
  return b;
}
#else
int buttons(void) {
  uint32_t idr = G_IDR(GPIOC);
#ifdef DT_F1
  if (enc_on) {                                       /* a counted turn becomes a 40 ms key press, then 40 ms apart */
    uint32_t t = now_ms();
    if (enc_vkey) { if (t - enc_t >= 40) { enc_vkey = 0; enc_t = t; } }
    else if (enc_pending && t - enc_t >= 40) {
      __asm volatile ("cpsid i");                      /* the interrupt changes enc_pending too */
      if (enc_pending > 0) { enc_vkey = BTN_RIGHT; enc_pending--; } else { enc_vkey = BTN_LEFT; enc_pending++; }
      __asm volatile ("cpsie i");
      enc_t = t;
    }
    return ((idr >> 8) & 1 ? BTN_MID : 0) | enc_vkey;
  }
#endif
  return ((idr >> 9) & 1 ? BTN_LEFT : 0) | ((idr >> 8) & 1 ? BTN_MID : 0) | ((idr >> 7) & 1 ? BTN_RIGHT : 0);
}
#endif

/* ---- screen ---- */
static void lcd_reg(uint16_t r, uint16_t v) { LCD_CMD = r; LCD_DAT = v; }

/* The screen's ID, read the way the stock firmware reads it (the bootloader shows the same six
   digits as "LCD:"). 00 40 00 is the panel this port was written on. */
uint8_t lcd_id[3];
uint8_t lcd_alt;                                     /* 1 = the right key was held at power-on (see lcd_init) */

#if defined(DT_DEEPVNA)
/* The DeepVNA's three panels (deepvna_lcd.h). Two take 16-bit register numbers with one value
   each, like the F V2's; the third (ID read 0x0A = 8) takes 8-bit commands with several values. */
static uint8_t lcd_hx;
uint8_t lcd_flipped;
static void lcd_send_seq(const uint16_t *t, unsigned words) {
  for (unsigned i = 0; i + 1 < words;) {
    uint16_t cmd = t[i++], n = t[i++];
    if (cmd == 0xFFFF) { delay_ms(n); continue; }
    LCD_CMD = cmd;
    for (unsigned k = 0; k < n && i < words; k++) LCD_DAT = t[i++];
  }
}
#define LCD_SEQ(t) lcd_send_seq(t, sizeof t / sizeof t[0])
static uint16_t lcd_read2(uint16_t cmd) {   /* a dummy read, then the value, as the stock firmware reads */
  LCD_CMD = cmd;
  volatile uint16_t d = LCD_DAT; (void)d;
  return LCD_DAT;
}
static void lcd_madctl(void) {
  uint8_t v = lcd_flipped ? 0xC0 : 0x00;     /* native portrait; 0xC0 turns it 180 degrees */
  if (lcd_hx) { LCD_CMD = 0x36; LCD_DAT = v; } else lcd_reg(0x3600, v);
}
void lcd_set_flipped(int on) { lcd_flipped = on ? 1 : 0; lcd_madctl(); }

static void lcd_read_id(void) {}

void lcd_init(void) {
  /* As the stock firmware: reset (PD13), then read 0x0A: 8 = the 8-bit-command panel; otherwise
     read 0x3A00: 0x77 = the second NT35510-type set, anything else the first. */
  PIN_HI(GPIOD, 13); pin_mode(GPIOD, 13, PM_OUT50);
  delay_ms(2);
  PIN_LO(GPIOD, 13); delay_ms(10);
  PIN_HI(GPIOD, 13); delay_ms(10);
  uint16_t a = lcd_read2(0x000A), b = 0;
  lcd_hx = a == 8;
  if (!lcd_hx) b = lcd_read2(0x3A00);
  lcd_id[0] = (uint8_t)a; lcd_id[1] = (uint8_t)b;
  if (lcd_hx)         { lcd_id[2] = 2; LCD_SEQ(deepvna_lcd_hx); }
  else if (b == 0x77) { lcd_id[2] = 1; LCD_SEQ(deepvna_lcd_nt77); }
  else                { lcd_id[2] = 0; LCD_SEQ(deepvna_lcd_nt); }
  /* the common ending: 16-bit colour, sleep out, display on, DipStick's orientation */
  if (lcd_hx) { LCD_CMD = 0x3A; LCD_DAT = 0x55; LCD_CMD = 0x11; delay_ms(120); LCD_CMD = 0x29; }
  else { lcd_reg(0x3500, 0x00); lcd_reg(0x3A00, 0x55); LCD_CMD = 0x1100; delay_ms(120); LCD_CMD = 0x2900; }
  lcd_madctl();
  delay_ms(10);
}

static void lcd_window(int x, int y, int w, int h) {
  int x1 = x + w - 1, y1 = y + h - 1;
  if (lcd_hx) {
    LCD_CMD = 0x2A; LCD_DAT = (uint16_t)(x >> 8); LCD_DAT = (uint16_t)(x & 0xFF); LCD_DAT = (uint16_t)(x1 >> 8); LCD_DAT = (uint16_t)(x1 & 0xFF);
    LCD_CMD = 0x2B; LCD_DAT = (uint16_t)(y >> 8); LCD_DAT = (uint16_t)(y & 0xFF); LCD_DAT = (uint16_t)(y1 >> 8); LCD_DAT = (uint16_t)(y1 & 0xFF);
    LCD_CMD = 0x2C;
    return;
  }
  lcd_reg(0x2A00, x >> 8); lcd_reg(0x2A01, x & 0xFF); lcd_reg(0x2A02, x1 >> 8); lcd_reg(0x2A03, x1 & 0xFF);
  lcd_reg(0x2B00, y >> 8); lcd_reg(0x2B01, y & 0xFF); lcd_reg(0x2B02, y1 >> 8); lcd_reg(0x2B03, y1 & 0xFF);
  LCD_CMD = 0x2C00;
}

/* ---- backlight: PA2, timer 2 channel 3, 200 Hz as the stock firmware runs it ---- */
#define RCC_APB1ENR_BL REG(0x4002101C)
#define TIM2_CR1   REG(0x40000000)
#define TIM2_EGR   REG(0x40000014)
#define TIM2_CCMR2 REG(0x4000001C)
#define TIM2_CCER  REG(0x40000020)
#define TIM2_PSC   REG(0x40000028)
#define TIM2_ARR   REG(0x4000002C)
#define TIM2_CCR3  REG(0x4000003C)
void backlight_set(int pct) {
  if (pct < 10) pct = 10;
  if (pct > 100) pct = 100;
  RCC_APB1ENR_BL |= 1u;
  TIM2_CR1 = 0;
  TIM2_PSC = cpu_hz / 1000000u - 1u;          /* the timer runs at the core clock (APB1 is divided) */
  TIM2_ARR = 4999;
  TIM2_CCR3 = (uint32_t)(5000 * pct / 100);
  TIM2_CCMR2 = 0x68;                          /* channel 3 PWM mode 1, preload */
  TIM2_CCER = 1u << 8;
  TIM2_EGR = 1;
  TIM2_CR1 = 0x81;
  pin_mode(GPIOA, 2, PM_AF50);
}
#else
#ifndef DT_FV2_REVC
static void lcd_send_otm(void) {
  unsigned n = sizeof otm_init / sizeof otm_init[0] - 2;   /* last two words are an end marker */
  for (unsigned i = 0; i < n;) {
    uint16_t reg = otm_init[i++], cnt = otm_init[i++];
    if (reg == 0xFFFF) { delay_ms(otm_init[i]); i += cnt; continue; }
    LCD_CMD = reg;
    for (unsigned k = 0; k < cnt; k++) LCD_DAT = otm_init[i++];
#ifdef DT_FV3
    if (reg == 0xBD01) lcd_reg(0xBD02, 0x28);         /* one more value the V3's stock firmware sends here */
#endif
    if (reg == 0x1100) delay_ms(120);
  }
}

static void lcd_send(const uint16_t *t, unsigned words) {
  for (unsigned i = 0; i + 1 < words; i += 2) {
    uint16_t reg = t[i], v = t[i + 1];
    if (reg == 0xFFFF) delay_ms(v);
    else if (reg == 0xFFFE) {                         /* a command with no data */
      LCD_CMD = v;
      if (v == 0x1100) delay_ms(120);                 /* sleep out: give the panel its full time */
    } else lcd_reg(reg, v);
  }
}
#define LCD_SEND(t) lcd_send(t, sizeof t / sizeof t[0])
#endif

static void lcd_read_id(void) {
  LCD_CMD = 0x0400; lcd_id[0] = (uint8_t)LCD_DAT;
  LCD_CMD = 0x0401; lcd_id[1] = (uint8_t)LCD_DAT;
  LCD_CMD = 0x0402; lcd_id[2] = (uint8_t)LCD_DAT;
}

void lcd_init(void) {
  lcd_read_id();
#ifndef DT_FV2_REVC            /* Rev.C: the bootloader has set the panel up, and that is left as it is */
  lcd_alt = (G_IDR(GPIOC) >> 7) & 1;
#ifdef DT_FV3
  if (0) {                                            /* V3: always reset first, as its stock firmware does */
#else
  if (lcd_id[0] == 0x00 && lcd_id[1] == 0x40 && lcd_id[2] == 0x00) {
#endif
    /* The panel this port was written on. The bootloader has already reset it; send the full
       register set again. */
    lcd_send_otm();
#ifndef DT_FV3
  } else if (!lcd_alt) {
    /* Another panel: leave it exactly as the bootloader set it up, as the Rev.C build does. The
       bootloader draws its own screens on the panel the unit was built with, so it knows that
       panel. A 2026 Rev.D unit (stock v0.6.6, bootloader V2.5) reports 00 80 00 but gets a white
       screen from the v0.6.5 register sets below, and a correct picture when nothing is sent
       here (issue #30, confirmed on that unit with a test build). */
#endif
  } else {
    /* F V2: only with the right key held at power-on, which is what V0.12 to V0.15 always did
       for these panels. V3: always.
       Do what the stock firmware does: reset the panel (PD13), read the ID again, and
       pick the register set by ID with the stock firmware's rules. An ID that is not one of the
       known ones gets the first panel's set, which is what DipStick sent before it knew IDs. */
    PIN_HI(GPIOD, 13); pin_mode(GPIOD, 13, PM_OUT50);
    PIN_LO(GPIOD, 13); delay_ms(10);
    PIN_HI(GPIOD, 13); delay_ms(10);
    lcd_read_id();
    uint8_t a = lcd_id[0], b = lcd_id[1], c = lcd_id[2];
    if (b == 0x82)                                LCD_SEND(lcd_nt_82);
    else if (a == 0xA0 && b == 0x80)              LCD_SEND(lcd_nt_a0);
    else if (a == 0xB0 && b == 0x80 && c == 0x00) LCD_SEND(lcd_nt_b0);
    else if (a == 0x00 && b == 0x80 && c == 0x00) { if (lcd_alt) LCD_SEND(lcd_nt_alt); else LCD_SEND(lcd_nt_default); }
#ifdef DT_FV3                                         /* the V3's stock firmware: first panel by its ID, this set for the rest */
    else if (!(a == 0x00 && b == 0x40 && c == 0x00)) LCD_SEND(lcd_nt_default);
#endif
    else                                          lcd_send_otm();
  }
#endif
  /* DipStick's orientation: native portrait 480 x 800, ports on top. */
  lcd_reg(0x3600, 0x00);
  lcd_reg(0x3A00, 0x55);                              /* 16-bit colour */
  delay_ms(10);
}

static void lcd_window(int x, int y, int w, int h) {
  int x1 = x + w - 1, y1 = y + h - 1;
  lcd_reg(0x2A00, x >> 8); lcd_reg(0x2A01, x & 0xFF); lcd_reg(0x2A02, x1 >> 8); lcd_reg(0x2A03, x1 & 0xFF);
  lcd_reg(0x2B00, y >> 8); lcd_reg(0x2B01, y & 0xFF); lcd_reg(0x2B02, y1 >> 8); lcd_reg(0x2B03, y1 & 0xFF);
  LCD_CMD = 0x2C00;
}

#endif

void fill(int x, int y, int w, int h, uint16_t c) {
  if (x < 0) { w += x; x = 0; }
  if (y < 0) { h += y; y = 0; }
  if (x + w > LCD_W) w = LCD_W - x;
  if (y + h > LCD_H) h = LCD_H - y;
  if (w <= 0 || h <= 0) return;
  lcd_window(x, y, w, h);
  for (int32_t n = (int32_t)w * h; n > 0; n--) LCD_DAT = c;
}

static uint16_t blend(uint16_t fg, uint16_t bg, int a) {   /* a = 0..15 */
  int r = (((fg >> 11) & 31) * a + ((bg >> 11) & 31) * (15 - a)) / 15;
  int g = (((fg >> 5) & 63) * a + ((bg >> 5) & 63) * (15 - a)) / 15;
  int b = ((fg & 31) * a + (bg & 31) * (15 - a)) / 15;
  return (uint16_t)(r << 11 | g << 5 | b);
}

int text_width(const dt_font_t *f, const char *s) {
  int w = 0;
  for (; *s; s++) { uint8_t c = *s; if (c >= f->first && c <= f->last) w += f->g[c - f->first].adv; }
  return w;
}

/* alpha line buffer, so glyphs can overlap without erasing */
#ifdef DT_FV2_REVC
#define TBUF_PX (LCD_W * 40)                /* Rev.C: 64 KB RAM; the tallest text (title font) is 36 rows */
#else
#define TBUF_PX (LCD_W * 48)
#endif
#if defined(DT_FV2_REVC) || defined(DT_DEEPVNA) || defined(SV_HOST)   /* short of RAM: two pixels a byte */
#define TB_PACKED 1
static uint8_t tbuf[TBUF_PX / 2];
#define TB_GET(i) tb_get(i)
static int  tb_get(int i) { return (tbuf[i >> 1] >> ((i & 1) * 4)) & 15; }
static void tb_max(int i, int a) {
  if (a > tb_get(i)) tbuf[i >> 1] = (uint8_t)(i & 1 ? (tbuf[i >> 1] & 0x0F) | (a << 4) : (tbuf[i >> 1] & 0xF0) | a);
}
#else
static uint8_t tbuf[TBUF_PX];
#define TB_GET(i) tbuf[i]
#endif
void text(int x, int y, const dt_font_t *f, uint16_t fg, uint16_t bg, int align, const char *s) {
  if (align == 1) x -= text_width(f, s) / 2;
  if (align == 2) x -= text_width(f, s);
  uint16_t ramp[16];
  for (int a = 0; a < 16; a++) ramp[a] = blend(fg, bg, a);
  int top = 1 << 30, bot = -(1 << 30), lft = 1 << 30, rgt = -(1 << 30), cx = x;
  for (const char *c = s; *c; c++) {                 /* bounding box of the inked area */
    uint8_t ch = *c;
    if (ch < f->first || ch > f->last) continue;
    const dt_glyph_t *g = &f->g[ch - f->first];
    if (g->w && g->h) {
      if (cx + g->xo < lft) lft = cx + g->xo;
      if (cx + g->xo + g->w > rgt) rgt = cx + g->xo + g->w;
      if (y + g->yo < top) top = y + g->yo;
      if (y + g->yo + g->h > bot) bot = y + g->yo + g->h;
    }
    cx += g->adv;
  }
  if (lft < 0) lft = 0;
  if (top < 0) top = 0;
  if (rgt > LCD_W) rgt = LCD_W;
  if (bot > LCD_H) bot = LCD_H;
  int bw = rgt - lft, bh = bot - top;
  if (bw <= 0 || bh <= 0 || bw * bh > TBUF_PX) return;
#ifdef TB_PACKED
  memset(tbuf, 0, (size_t)(bw * bh + 1) / 2);
#else
  memset(tbuf, 0, (size_t)(bw * bh));
#endif
  for (; *s; s++) {
    uint8_t ch = *s;
    if (ch < f->first || ch > f->last) continue;
    const dt_glyph_t *g = &f->g[ch - f->first];
    int w = g->w, h = g->h, gx = x + g->xo - lft, gy = y + g->yo - top;
    x += g->adv;
    const uint8_t *d = f->bits + g->off;
    for (int pos = 0, n = w * h; pos < n;) {
      int a, run;
      if (!f->rle) { a = (pos & 1) ? (d[pos >> 1] & 15) : (d[pos >> 1] >> 4); run = 1; }
      else { uint8_t v = *d++; a = v >> 4; run = (v & 15) + 1; }
      for (int k = 0; k < run && pos < n; k++, pos++) {
        int px = gx + pos % w, py = gy + pos / w;
        if (px >= 0 && px < bw && py >= 0 && py < bh) {
#ifdef TB_PACKED
          tb_max(py * bw + px, a);
#else
          uint8_t *t = &tbuf[py * bw + px];
          if (a > *t) *t = (uint8_t)a;
#endif
        }
      }
    }
  }
  lcd_window(lft, top, bw, bh);
  for (int i = 0; i < bw * bh; i++) LCD_DAT = ramp[TB_GET(i)];
}

void lcd_blit_swapped(int x, int y, int w, int h, const uint16_t *px) {
  lcd_window(x, y, w, h);
  for (int32_t n = (int32_t)w * h; n > 0; n--, px++) LCD_DAT = (uint16_t)((*px >> 8) | (*px << 8));
}

/* ---- clock: timer 6 counts tenths of a millisecond, we add up the steps ---- */
#define RCC_APB1ENR REG(0x4002101C)
#define TIM6_CR1    REG(0x40001000)
#define TIM6_EGR    REG(0x40001014)
#define TIM6_CNT    REG(0x40001024)
#define TIM6_PSC    REG(0x40001028)
#define TIM6_ARR    REG(0x4000102C)
static uint32_t t_acc;       /* tenths of a millisecond since start */
static uint16_t t_last;
void time_init(void) {
  RCC_APB1ENR |= 1u << 4;
  TIM6_CR1 = 0;
  TIM6_PSC = cpu_hz / 10000u - 1;     /* the timer clock equals the core clock here */
  TIM6_ARR = 0xFFFF;
  TIM6_EGR = 1;
  TIM6_CR1 = 1;
  t_last = (uint16_t)TIM6_CNT;
}
uint32_t now_ms(void) {
  uint16_t c = (uint16_t)TIM6_CNT;
  t_acc += (uint16_t)(c - t_last);
  t_last = c;
  return t_acc / 10u;
}

/* ---- touch panel (XPT2046 type), bit-banged: SCK PB3, MISO PB4, MOSI PB5, CS PD6 ---- */
void touch_init(void) {
  PIN_LO(GPIOB, 3); PIN_LO(GPIOB, 5);
  pin_mode(GPIOB, 3, PM_OUT2); pin_mode(GPIOB, 5, PM_OUT2); pin_mode(GPIOB, 4, PM_IN);
}
static uint16_t tp_read(uint8_t cmd) {
  enum { T = 70 };                                /* about 1.5 us a half clock, as slow as the panel likes */
  PIN_LO(GPIOD, 6);
  spin(T);
  for (int b = 7; b >= 0; b--) {
    PIN_SET(GPIOB, 5, (cmd >> b) & 1);
    spin(T); PIN_HI(GPIOB, 3); spin(T); PIN_LO(GPIOB, 3);
  }
  PIN_LO(GPIOB, 5);
  uint32_t r = 0;
  for (int b = 0; b < 16; b++) {
    spin(T); PIN_HI(GPIOB, 3); spin(T);
    r = (r << 1) | ((G_IDR(GPIOB) >> 4) & 1);
    PIN_LO(GPIOB, 3);
  }
  PIN_HI(GPIOD, 6);
  return (uint16_t)((r >> 3) & 0xFFF);
}
/* Pressure. Either reading alone goes blind along one edge of the panel (Z1 falls to nothing at
   one side, Z2 rises to full scale at another), so the two are combined: about 0 untouched. */
#define TOUCH_Z_MIN 120
static int tp_pressure(void) { int z1 = tp_read(0xB1), z2 = tp_read(0xC1); return z1 + 4095 - z2; }
int touch_raw(int *x, int *y) {
  if (tp_pressure() < TOUCH_Z_MIN) return 0;
  int sx = 0, sy = 0;
  for (int k = 0; k < 4; k++) { sx += tp_read(0xD1); sy += tp_read(0x91); }
  sx /= 4; sy /= 4;
  if (tp_pressure() < TOUCH_Z_MIN) return 0;      /* let go while we were reading */
  if (sx <= 30 || sx >= 4070 || sy <= 30 || sy >= 4070) return 0;
  *x = sx; *y = sy;
  return 1;
}

/* ---- the update drive's flash chip (16 MB), on the touch panel's wires with its own select PE1.
   Read (03) is the only command here: DipStick never writes to this chip. ---- */
static uint8_t sf_byte(uint8_t out) {
  enum { T = 20 };                                /* the pins are set to their slow (2 MHz) drive */
  uint8_t in = 0;
  for (int b = 7; b >= 0; b--) {
    PIN_SET(GPIOB, 5, (out >> b) & 1);
    spin(T); PIN_HI(GPIOB, 3); spin(T);
    in = (uint8_t)((in << 1) | ((G_IDR(GPIOB) >> 4) & 1));
    PIN_LO(GPIOB, 3);
  }
  return in;
}
void spi_flash_read(uint32_t addr, uint8_t *buf, uint32_t len) {
  PIN_HI(GPIOD, 6); PIN_LO(GPIOB, 3);             /* touch panel off the wires */
  PIN_LO(GPIOE, 1);
  sf_byte(0x03); sf_byte((uint8_t)(addr >> 16)); sf_byte((uint8_t)(addr >> 8)); sf_byte((uint8_t)addr);
  while (len--) *buf++ = sf_byte(0);
  PIN_HI(GPIOE, 1);
  PIN_LO(GPIOB, 5);
}
#ifdef SV_HOST
/* SimpleVNA: write to that chip (for update.bin on the update drive: the stock loader flashes it at the next start, no key needed) */
static void sf_sel(void) { PIN_HI(GPIOD, 6); PIN_LO(GPIOB, 3); PIN_LO(GPIOE, 1); }
static void sf_desel(void) { PIN_HI(GPIOE, 1); PIN_LO(GPIOB, 5); }
static void sf_cmd(uint8_t c) { sf_sel(); sf_byte(c); sf_desel(); }
uint8_t spi_flash_status(void) { sf_sel(); sf_byte(0x05); uint8_t s = sf_byte(0); sf_desel(); return s; }
static int sf_wait(uint32_t ms) {
  uint32_t t0 = now_ms();
  while (spi_flash_status() & 1) { usb_poll(); if (now_ms() - t0 > ms) return 0; }
  return 1;
}
int spi_flash_erase4k(uint32_t a) {
  sf_cmd(0x06); sf_sel(); sf_byte(0x20); sf_byte((uint8_t)(a >> 16)); sf_byte((uint8_t)(a >> 8)); sf_byte((uint8_t)a); sf_desel();
  return sf_wait(1000);
}
int spi_flash_program(uint32_t a, const uint8_t *d, uint32_t n) {     /* inside one 256 byte page */
  if ((a & 255u) + n > 256u) return 0;
  sf_cmd(0x06); sf_sel(); sf_byte(0x02); sf_byte((uint8_t)(a >> 16)); sf_byte((uint8_t)(a >> 8)); sf_byte((uint8_t)a);
  while (n--) sf_byte(*d++);
  sf_desel();
  return sf_wait(100);
}
#endif

/* ---- the serial number chip (the stock firmware's S/N line): SPI2 wires bit-banged, CS PB12, reset PA9, ready PD12 (found in the stock
   firmware: reset pulse, wait ready high, send 00 05 00 00 00 00 11, wait ready low, read 33 bytes; the number is bytes 35..42 of the stock buffer,
   i.e. bytes 0x16..0x1D of the 33 read here is NOT assumed: all 33 bytes are returned) ---- */
static uint8_t sc_byte(uint8_t out) {
  uint8_t in = 0;
  for (int b = 7; b >= 0; b--) {
    PIN_SET(GPIOB, 15, (out >> b) & 1);
    spin(40); PIN_HI(GPIOB, 13); spin(40);
    in = (uint8_t)((in << 1) | ((G_IDR(GPIOB) >> 14) & 1));
    PIN_LO(GPIOB, 13);
  }
  return in;
}
int sn_chip_read(uint8_t *buf) {
  static const uint8_t cmd[7] = { 0x00, 0x05, 0x00, 0x00, 0x00, 0x00, 0x11 };
  pin_mode(GPIOB, 12, PM_OUT2); pin_mode(GPIOB, 13, PM_OUT2); pin_mode(GPIOB, 15, PM_OUT2); pin_mode(GPIOB, 14, PM_IN);
  pin_mode(GPIOA, 9, PM_OUT2); pin_mode(GPIOD, 12, PM_IN);
  PIN_HI(GPIOB, 12); PIN_LO(GPIOB, 13);
  PIN_HI(GPIOA, 9); delay_ms(10); PIN_LO(GPIOA, 9); delay_ms(10); PIN_HI(GPIOA, 9); delay_ms(10);
  uint32_t n = 0;
  while (!((G_IDR(GPIOD) >> 12) & 1)) { if (++n > 2000) return 0; delay_ms(1); }
  PIN_LO(GPIOB, 12); for (int i = 0; i < 7; i++) sc_byte(cmd[i]); PIN_HI(GPIOB, 12);
  n = 0;
  while ((G_IDR(GPIOD) >> 12) & 1) { if (++n > 2000) return 0; delay_ms(1); }
  PIN_LO(GPIOB, 12); for (int i = 0; i < 33; i++) buf[i] = sc_byte(0); PIN_HI(GPIOB, 12);
  return 1;
}

/* ---- flash for settings and calibrations: the second bank's registers, on Rev.C the only bank's ---- */
#if defined(DT_FV2_REVC) || defined(DT_FV3) || defined(DT_DEEPVNA)
#define FL_UNLOCK2 REG(0x40022004)
#define FL_STS2    REG(0x4002200C)
#define FL_CTRL2   REG(0x40022010)
#define FL_ADDR2   REG(0x40022014)
#else
#define FL_UNLOCK2 REG(0x40022044)
#define FL_STS2    REG(0x4002204C)
#define FL_CTRL2   REG(0x40022050)
#define FL_ADDR2   REG(0x40022054)
#endif
static int fl_wait(void) {
#ifdef TB_PACKED
  __asm volatile ("dsb"); spin(40);               /* the busy flag may come up late */
#endif
  for (uint32_t n = 0; n < 4000000u; n++) {
    uint32_t st = FL_STS2;
    if (!(st & 1)) {                              /* not busy */
      FL_STS2 = 0x34;                             /* clear done and error flags */
      return !(st & 0x14);                        /* no program or protection error */
    }
    if ((n & 0xFFF) == 0) IWDG_KR = 0xAAAA;
  }
  return 0;
}
static void fl_unlock(void) {
  if (FL_CTRL2 & 0x80) { FL_UNLOCK2 = 0x45670123; FL_UNLOCK2 = 0xCDEF89AB; }
}
static int fl_inside(uint32_t addr, uint32_t len) {
#ifdef DT_DEEPVNA
  // Do not allow overflow, cross-region writes or writes to the stock settings.
  return (addr >= FLASH2_BASE && addr < FLASH2_BASE + FLASH2_SIZE &&
          len <= FLASH2_BASE + FLASH2_SIZE - addr) ||
         (addr >= CAL_JOURNAL_BASE && addr < CAL_JOURNAL_BASE + CAL_JOURNAL_SIZE &&
          len <= CAL_JOURNAL_BASE + CAL_JOURNAL_SIZE - addr);
#else
  return addr >= FLASH2_BASE && len <= FLASH2_SIZE && addr + len <= FLASH2_BASE + FLASH2_SIZE;
#endif
}
int flash2_erase(uint32_t addr, uint32_t len) {
#ifdef DT_DEEPVNA
  if (!len || (len & (FLASH2_SECTOR - 1))) return 0;
#endif
  if (!fl_inside(addr, len) || (addr & (FLASH2_SECTOR - 1))) return 0;
  int ok = 1;
  fl_unlock();
  /* whole-register writes: nothing left over from the step before can start an erase */
  for (uint32_t a = addr; a < addr + len && ok; a += FLASH2_SECTOR) {
    FL_CTRL2 = 2;                                 /* sector erase */
    FL_ADDR2 = a;
    FL_CTRL2 = 2 | 0x40;                          /* start */
    ok = fl_wait();
    FL_CTRL2 = 0;
  }
  FL_CTRL2 = 0x80;                                /* lock again */
  for (const uint32_t *p = (const uint32_t *)addr; ok && p < (const uint32_t *)(addr + len); p++) ok = *p == 0xFFFFFFFFu;
  return ok;
}
int flash2_write(uint32_t addr, const void *data, uint32_t len) {
#ifdef DT_DEEPVNA
  if (!len || len == UINT32_MAX || !fl_inside(addr, (len + 1u) & ~1u)) return 0;
#endif
  if (!fl_inside(addr, len) || (addr & 1)) return 0;
  const uint8_t *d = (const uint8_t *)data;
  int ok = 1;
  fl_unlock();
  FL_CTRL2 = 1;                                   /* program */
  for (uint32_t i = 0; i < len && ok; i += 2) {
    uint16_t v = (uint16_t)(d[i] | ((i + 1 < len ? d[i + 1] : 0xFF) << 8));
    *(volatile uint16_t *)(addr + i) = v;
    ok = fl_wait();
  }
  FL_CTRL2 = 0;
  FL_CTRL2 = 0x80;
  for (uint32_t i = 0; ok && i < len; i++) ok = ((const uint8_t *)addr)[i] == d[i];
  return ok;
}

/* ---- battery: PC0 on the second converter, one reading at a time ---- */
#define ADC2_SR    REG(0x40012800)
#define ADC2_CR2   REG(0x40012808)
#define ADC2_SMPR1 REG(0x4001280C)
#define ADC2_SQR1  REG(0x4001282C)
#define ADC2_SQR3  REG(0x40012834)
#define ADC2_DR    REG(0x4001284C)
#ifdef DT_F1
uint16_t bat_sw_mv[2];                                 /* battery pin in mV with PA15 low, and high */
#endif
void bat_init(void) {
  RCC_APB2ENR |= 1u << 10;
  pin_mode(GPIOC, 0, PM_ANALOG);
  ADC2_CR2 = 0; delay_ms(1);
  ADC2_SMPR1 = 7u;                                      /* channel 10: longest sample time */
  ADC2_SQR1 = 0; ADC2_SQR3 = 10;
  ADC2_CR2 = (7u << 17) | (1u << 20) | 1u;
  delay_ms(2);
  ADC2_CR2 |= 1u << 3;
  wait_set(&ADC2_CR2, 1u << 3, 0, 200000);
  ADC2_CR2 |= 1u << 2;
  wait_set(&ADC2_CR2, 1u << 2, 0, 200000);
#ifdef DT_F1
  /* Hardware 3.1 and later: the battery divider goes through a transistor (Q2) that PA15 switches,
   * so it does not drain the cell while the unit is off. Traced on a 3.1 board by Flying-Pit (issue
   * #52). Which level switches it on is not certain: V0.2 test 1 drove PA15 high and two owners
   * still read 0%. So try both and keep the one that gives the higher reading. On hardware 2.2 the
   * divider is wired straight through, PA15 is not connected, and both read the same. */
  PIN_LO(GPIOA, 15); pin_mode(GPIOA, 15, PM_OUT2);
  delay_ms(20);
  bat_sw_mv[0] = (uint16_t)bat_pin_mv();
  PIN_HI(GPIOA, 15);
  delay_ms(20);
  bat_sw_mv[1] = (uint16_t)bat_pin_mv();
  /* Hardware 3.2 (the knob board, told apart by its processor above): PA15 stays high, as the stock
     firmware 1.0.5 drives it (found by inksmudge16, issue #52). Test 6 still picked the higher reading
     there, and an owner saw the gauge stay at 100% (issue #52). */
  if (bat_sw_mv[0] > bat_sw_mv[1] && !enc_on) PIN_LO(GPIOA, 15);
#endif
}
#ifdef DT_F1
int hw_f1_is_32(void) { return enc_on; }
#endif
int bat_pin_mv(void) {
  int sum = 0;
  for (int k = 0; k < 16; k++) {
    ADC2_SR = 0;
    ADC2_CR2 |= 1u << 22;
    wait_set(&ADC2_SR, 2, 2, 200000);
    sum += ADC2_DR & 0xFFF;
  }
  return sum / 16 * 3300 / 4095;
}

/* ---- small number formatting (no printf) ---- */
char *fmt_int(char *b, int32_t v) {
  char t[12]; int n = 0; uint32_t u = v < 0 ? (uint32_t)-v : (uint32_t)v;
  do { t[n++] = (char)('0' + u % 10); u /= 10; } while (u);
  if (v < 0) *b++ = '-';
  while (n) *b++ = t[--n];
  *b = 0;
  return b;
}
char *fmt_fix(char *b, int32_t v, int dec) {
  int32_t p = 1;
  for (int i = 0; i < dec; i++) p *= 10;
  uint32_t u = v < 0 ? (uint32_t)-v : (uint32_t)v;
  if (v < 0) *b++ = '-';
  b = fmt_int(b, (int32_t)(u / (uint32_t)p));
  if (dec) {
    *b++ = '.';
    uint32_t fr = u % (uint32_t)p;
    for (int32_t q = p / 10; q > 0; q /= 10) { *b++ = (char)('0' + fr / (uint32_t)q % 10); }
  }
  *b = 0;
  return b;
}
char *fmt_hex(char *b, uint32_t v, int digits) {
  for (int i = digits - 1; i >= 0; i--) { b[i] = "0123456789ABCDEF"[v & 15]; v >>= 4; }
  b[digits] = 0;
  return b + digits;
}
