/* Bedienung: Wippschalter (PA1 unten, PA2 druecken, PA3 oben) und resistives Beruehrfeld (PA6/PA7 analog, PB0/PB1 Treiber). */
#include "regs2.h"
#include "vna.h"
#include "input.h"

#define ADC_BASE 0x40012400u
#define ADC_ISR  R32(ADC_BASE + 0x00)
#define ADC_CR   R32(ADC_BASE + 0x08)
#define ADC_CFGR1 R32(ADC_BASE + 0x0C)
#define ADC_CFGR2 R32(ADC_BASE + 0x10)
#define ADC_SMPR R32(ADC_BASE + 0x14)
#define ADC_CHSELR R32(ADC_BASE + 0x28)
#define ADC_DR   R32(ADC_BASE + 0x40)

static uint16_t adc_lesen(int kanal) {
    ADC_CHSELR = 1u << kanal;
    ADC_ISR = 0x0C;                         /* EOC, EOSEQ loeschen */
    ADC_CR |= 4;                            /* Start */
    while (!(ADC_ISR & 4)) { }
    return (uint16_t)ADC_DR;
}

void eingabe_init(void) {
    RCC_AHBENR |= (1u << 17) | (1u << 18);                 /* GPIOA, GPIOB */
    RCC_APB2ENR |= (1u << 9);                              /* ADC */
    G_PUPDR(GPIOA) = (G_PUPDR(GPIOA) & ~((3u << 2) | (3u << 4) | (3u << 6))) | (2u << 2) | (2u << 4) | (2u << 6);   /* Wippe: Pull-down */
    pin_mode(GPIOA, 1, 0); pin_mode(GPIOA, 2, 0); pin_mode(GPIOA, 3, 0);
    ADC_CFGR2 = 2u << 30;                                  /* Takt: Bustakt / 4 = 12 MHz */
    ADC_SMPR = 7;                                          /* 239,5 Zyklen, wegen hochohmigem Feld */
    if (ADC_CR & 1) { ADC_CR |= 2; while (ADC_CR & 1) { } }
    ADC_CR |= 0x80000000u; while (ADC_CR & 0x80000000u) { }   /* Eigenabgleich */
    ADC_ISR = 1; ADC_CR |= 1; while (!(ADC_ISR & 1)) { }
}

int taste_lesen(void) { return (G_IDR(GPIOA) >> 1) & 7; }   /* Bit0 unten, Bit1 Druck, Bit2 oben */

static void touch_ruhe(void) {                             /* Beruehrung erkennen: X-Seite hoch, Y-Seite mit Pull-down */
    pin_mode(GPIOB, 1, 0);                                 /* YN hochohmig */
    G_PUPDR(GPIOA) = (G_PUPDR(GPIOA) & ~(3u << 14)) | (2u << 14);
    pin_mode(GPIOA, 7, 0);
    pin_hi(GPIOB, 0); pin_hi(GPIOA, 6);
    pin_mode(GPIOB, 0, 1); pin_mode(GPIOA, 6, 1);
}

int touch_lesen(int *x, int *y) {
    touch_ruhe();
    warte_us(100);
    pin_mode(GPIOA, 7, 3);
    if (adc_lesen(7) < 2000) { touch_ruhe(); return 0; }
    pin_mode(GPIOA, 7, 0);
    touch_ruhe(); warte_us(100);
    /* Y messen: XN tief, XP hoch, YP analog */
    pin_lo(GPIOB, 0); pin_hi(GPIOA, 6);
    pin_mode(GPIOB, 1, 0); pin_mode(GPIOA, 7, 3);
    warte_us(100);
    int ya = adc_lesen(7);
    /* X messen: YN hoch, YP tief, XN hochohmig, XP analog */
    pin_hi(GPIOB, 1); pin_lo(GPIOA, 7);
    pin_mode(GPIOB, 1, 1); pin_mode(GPIOA, 7, 1);
    pin_mode(GPIOB, 0, 0); pin_mode(GPIOA, 6, 3);
    warte_us(100);
    int xa = adc_lesen(6);
    touch_ruhe();
    warte_us(100);
    pin_mode(GPIOA, 7, 3);
    int noch = adc_lesen(7) >= 2000;
    pin_mode(GPIOA, 7, 0);
    if (!noch) return 0;
    *x = xa; *y = ya;
    return 1;
}
