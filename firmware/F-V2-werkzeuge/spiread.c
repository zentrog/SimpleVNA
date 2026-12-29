/* Lesehilfe fuer den SPI-Flash W25Q16 des NanoVNA-F V2: laeuft im RAM, vom ST-Link gestartet.
   r0=Adresse, r1=Zielpuffer, r2=Laenge. Liest per SPI1 (remap PB3/PB4/PB5), CS=PE1. Nur Lesen (Befehl 0x03). */
#include <stdint.h>
#define SPI1 0x40013000u
#define R(a) (*(volatile uint32_t*)(a))
#define SR (SPI1+8)
#define DR (SPI1+0x0C)
static inline uint8_t x(uint8_t b){ while(!(R(SR)&2)); R(DR)=b; while(!(R(SR)&1)); return (uint8_t)R(DR); }
void __attribute__((noreturn,section(".text.run"))) run(uint32_t addr, uint8_t *buf, uint32_t n){
  R(SPI1)=0x34C|0x08; /* MSTR,SSM,SSI,SPE, BR=/4 -> Mode 0 */
  R(0x40011800+0x10)=1u<<(1+16); /* CS (PE1) low */
  x(0x03); x(addr>>16); x(addr>>8); x(addr);
  for(uint32_t i=0;i<n;i++) buf[i]=x(0);
  R(0x40011800+0x10)=1u<<1;      /* CS high */
  for(;;) __asm volatile("bkpt 0");
}
