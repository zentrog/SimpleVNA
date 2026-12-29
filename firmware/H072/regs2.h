/* Weitere Register: I2C1, SPI2 (I2S), DMA1 */
#ifndef REGS2_H
#define REGS2_H
#include "regs.h"
#define I2C1_CR1     R32(0x40005400)
#define I2C1_CR2     R32(0x40005404)
#define I2C1_TIMINGR R32(0x40005410)
#define I2C1_ISR     R32(0x40005418)
#define I2C1_ICR     R32(0x4000541C)
#define I2C1_TXDR    R32(0x40005428)
#define SPI2_CR2     R32(0x40003804)
#define SPI2_I2SCFGR R32(0x4000381C)
#define SPI2_I2SPR   R32(0x40003820)
#define DMA1_ISR     R32(0x40020000)
#define DMA1_IFCR    R32(0x40020004)
#define DMA1_C4CCR   R32(0x40020044)
#define DMA1_C4CNDTR R32(0x40020048)
#define DMA1_C4CPAR  R32(0x4002004C)
#define DMA1_C4CMAR  R32(0x40020050)
static inline void pin_af(uint32_t p, int n, uint32_t af) {
    pin_mode(p, n, 2);
    if (n < 8) G_AFRL(p) = (G_AFRL(p) & ~(15u << (n * 4))) | (af << (n * 4));
    else       G_AFRH(p) = (G_AFRH(p) & ~(15u << ((n - 8) * 4))) | (af << ((n - 8) * 4));
}
#endif
