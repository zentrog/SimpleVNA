#ifndef FLASH_H
#define FLASH_H
#include <stdint.h>
int flash_loesche(uint32_t adr);                       /* eine 2-KB-Seite, 0 = ok */
int flash_schreibe(uint32_t adr, const void *d, int n); /* Halbworte, Seite muss geloescht sein, 0 = ok */
#endif
