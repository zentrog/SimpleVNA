/* Schreibhelfer fuer den NanoVNA-F V2 (AT32F403A), laeuft im RAM, vom ST-Link gestartet.
   r0 = Zieladresse im Flash (Vielfaches von 0x800), r1 = Quelle im RAM, r2 = Laenge (Vielfaches von 2).
   Schreibt nur 0x08010000..0x0807FFFF (Anwendung und Hersteller-Einstellungen), nie den Bootloader.
   Ergebnis in r0: 0 = in Ordnung, sonst Fehlernummer. Danach Haltepunkt. */
#include <stdint.h>
#define R(a) (*(volatile uint32_t*)(a))
#define STS R(0x4002200C)
#define CTRL R(0x40022010)
#define ADR R(0x40022014)
#define KEY R(0x40022004)
static void wait(void){ while(STS&1) R(0x40003000)=0xAAAA; }
uint32_t __attribute__((section(".text.run"),noinline)) work(uint32_t addr, const uint8_t *src, uint32_t len){
  if((addr&0x7FF)||(len&1)||addr<0x08010000u||addr+len>0x08080000u) return 1;
  if(CTRL&0x80){ KEY=0x45670123u; KEY=0xCDEF89ABu; }
  for(uint32_t a=addr;a<addr+len;a+=0x800){
    wait(); STS=0x34; CTRL|=2; ADR=a; CTRL|=0x40; wait(); CTRL&=~2u;
    if(STS&0x14){ return 2; }
    for(uint32_t k=0;k<0x800;k+=4) if(R(a+k)!=0xFFFFFFFFu) return 3;
  }
  for(uint32_t i=0;i<len;i+=2){
    uint16_t v=src[i]|(src[i+1]<<8);
    if(v==0xFFFF) continue;
    wait(); STS=0x34; CTRL|=1; *(volatile uint16_t*)(addr+i)=v; wait(); CTRL&=~1u;
    if(STS&0x14) return 4;
    if(*(volatile uint16_t*)(addr+i)!=v) return 5;
  }
  CTRL|=0x80;
  return 0;
}
void __attribute__((noreturn,section(".text.run"))) run(uint32_t a,const uint8_t*s,uint32_t n){
  uint32_t r=work(a,s,n);
  __asm volatile("mov r0,%0\n bkpt 0"::"r"(r));
  for(;;);
}
