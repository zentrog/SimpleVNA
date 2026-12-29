/* Eigene, knappe Registerbeschreibung fuer den STM32F072 (nach Referenzhandbuch RM0091). */
#ifndef REGS_H
#define REGS_H
#include <stdint.h>
#define R32(a) (*(volatile uint32_t *)(a))
#define R16(a) (*(volatile uint16_t *)(a))
#define R8(a)  (*(volatile uint8_t *)(a))

/* RCC */
#define RCC_CR      R32(0x40021000)
#define RCC_CFGR    R32(0x40021004)
#define RCC_AHBENR  R32(0x40021014)
#define RCC_APB2ENR R32(0x40021018)
#define RCC_APB1ENR R32(0x4002101C)
#define RCC_CFGR3   R32(0x40021030)
#define RCC_CR2     R32(0x40021034)
#define FLASH_ACR   R32(0x40022000)
/* CRS (Feinabgleich HSI48 ueber USB-Rahmen) */
#define CRS_CR      R32(0x40006C00)
#define CRS_CFGR    R32(0x40006C04)

/* GPIO */
#define GPIOA 0x48000000u
#define GPIOB 0x48000400u
#define GPIOC 0x48000800u
#define G_MODER(p)   R32((p) + 0x00)
#define G_OTYPER(p)  R32((p) + 0x04)
#define G_OSPEEDR(p) R32((p) + 0x08)
#define G_PUPDR(p)   R32((p) + 0x0C)
#define G_IDR(p)     R32((p) + 0x10)
#define G_BSRR(p)    R32((p) + 0x18)
#define G_AFRL(p)    R32((p) + 0x20)
#define G_AFRH(p)    R32((p) + 0x24)
static inline void pin_mode(uint32_t p, int n, uint32_t m) { G_MODER(p) = (G_MODER(p) & ~(3u << (n * 2))) | (m << (n * 2)); }
static inline void pin_hi(uint32_t p, int n) { G_BSRR(p) = 1u << n; }
static inline void pin_lo(uint32_t p, int n) { G_BSRR(p) = 1u << (n + 16); }

/* SPI1 */
#define SPI1_CR1 R32(0x40013000)
#define SPI1_CR2 R32(0x40013004)
#define SPI1_SR  R32(0x40013008)
#define SPI1_DR8 R8(0x4001300C)

/* SysTick */
#define STK_CTRL R32(0xE000E010)
#define STK_LOAD R32(0xE000E014)
#define STK_VAL  R32(0xE000E018)
#define SCB_VTOR R32(0xE000ED08)

/* USB */
#define USB_EPR(n)  R16(0x40005C00 + (n) * 4)
#define USB_CNTR    R16(0x40005C40)
#define USB_ISTR    R16(0x40005C44)
#define USB_DADDR   R16(0x40005C4C)
#define USB_BTABLE  R16(0x40005C50)
#define USB_BCDR    R16(0x40005C58)
#define USB_PMA     0x40006000u
#endif
