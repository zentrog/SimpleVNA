#ifndef KAL_H
#define KAL_H
#include <stdint.h>
typedef struct { float r, i; } cz;
#define UN 101
extern cz kal_a[UN], kal_b[UN], kal_c[UN], kal_t[UN];   /* nach der Rechnung: e00, e11, Spurfolge, Durchgang */
extern int kal_s11, kal_s21;                             /* S11-Fehlerterme / Durchgang vorhanden */
void kal_rechne(int n);                                  /* aus Offen (a), Kurz (b), Last (c) die Fehlerterme */
cz kal_s11_an(int i, cz m);
cz kal_s21_an(int i, cz m);
float db10(float p);                                     /* 10 * log10(p) */
float wurzel(float x);
cz kdiv(cz a, cz b);
int kal_suche(uint32_t start, uint32_t stop, int n);     /* laedt einen passenden Platz, 1 = gefunden */
int kal_speichere(uint32_t start, uint32_t stop, int n); /* 0 = ok */
void kal_loesche(uint32_t start, uint32_t stop, int n);
typedef struct { uint32_t magic; int32_t tx0, ty0, tx1, ty1; int32_t modus; } einst_t;
int einst_lade(einst_t *e);
int einst_speichere(const einst_t *e);
#endif
