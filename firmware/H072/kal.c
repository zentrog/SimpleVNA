/* Kalibrierung im Geraet: 1-Tor Offen/Kurz/Last (ideale Normale) fuer S11, Durchgang (Normierung) fuer S21; zwei Speicherplaetze im Flash. */
#include "kal.h"
#include "flash.h"

cz kal_a[UN], kal_b[UN], kal_c[UN], kal_t[UN];
int kal_s11, kal_s21;
void *memcpy(void *d, const void *s, unsigned n);

cz kdiv(cz a, cz b) {
    float n = b.r * b.r + b.i * b.i;
    if (n < 1e-30f) { cz z = {0, 0}; return z; }
    cz z = {(a.r * b.r + a.i * b.i) / n, (a.i * b.r - a.r * b.i) / n};
    return z;
}
static cz kmul(cz a, cz b) { cz z = {a.r * b.r - a.i * b.i, a.r * b.i + a.i * b.r}; return z; }
static cz kadd(cz a, cz b) { cz z = {a.r + b.r, a.i + b.i}; return z; }
static cz ksub(cz a, cz b) { cz z = {a.r - b.r, a.i - b.i}; return z; }

float wurzel(float x) {
    if (x <= 0) return 0;
    union { float f; uint32_t u; } v = {x};
    v.u = (v.u >> 1) + 0x1FBD1DF5u;
    float y = v.f;
    y = 0.5f * (y + x / y); y = 0.5f * (y + x / y); y = 0.5f * (y + x / y);
    return y;
}
float db10(float p) {
    if (p < 1e-30f) p = 1e-30f;
    union { float f; uint32_t u; } v = {p};
    int e = (int)((v.u >> 23) & 255) - 127;
    v.u = (v.u & 0x7FFFFFu) | 0x3F800000u;
    float m = v.f, t = (m - 1) / (m + 1), t2 = t * t;
    float ln = 2 * t * (1 + t2 * (1.0f / 3 + t2 * (1.0f / 5 + t2 * (1.0f / 7 + t2 / 9))));
    return 10.0f * 0.30103f * (e + ln * 1.442695f);
}

void kal_rechne(int n) {
    for (int i = 0; i < n; i++) {
        cz o = kal_a[i], s = kal_b[i], l = kal_c[i];
        cz a = ksub(o, l), b = ksub(s, l), d = ksub(a, b);
        cz e11 = kdiv(kadd(a, b), d);
        cz ab = kmul(a, b); cz D = kdiv(ab, d); D.r *= -2; D.i *= -2;
        kal_a[i] = l; kal_b[i] = e11; kal_c[i] = D;
    }
    kal_s11 = 1;
}
cz kal_s11_an(int i, cz m) {
    cz x = ksub(m, kal_a[i]);
    cz den = kadd(kal_c[i], kmul(kal_b[i], x));
    return kdiv(x, den);
}
cz kal_s21_an(int i, cz m) { return kdiv(m, kal_t[i]); }

/* Flash-Plaetze: Einstellungen 0x08015800, Platz 1 0x08016000, Platz 2 0x08017000 (je 4 KB) */
#define PLATZ(k) (0x08016000u + (k) * 0x1000u)
#define EINST 0x08015800u
#define MAGIC 0x314E5653u   /* "SVN1" */
typedef struct { uint32_t magic, folge, start, stop, n, flags; } kopf_t;

static const kopf_t *kopf(int k) { return (const kopf_t *)PLATZ(k); }
static int gueltig(int k) { return kopf(k)->magic == MAGIC && kopf(k)->n <= UN; }
static int passt(int k, uint32_t start, uint32_t stop, int n) {
    return gueltig(k) && kopf(k)->start == start && kopf(k)->stop == stop && (int)kopf(k)->n == n;
}

int kal_suche(uint32_t start, uint32_t stop, int n) {
    kal_s11 = kal_s21 = 0;
    for (int k = 0; k < 2; k++) {
        if (!passt(k, start, stop, n)) continue;
        const cz *d = (const cz *)(PLATZ(k) + sizeof(kopf_t));
        memcpy(kal_a, d, n * 8); memcpy(kal_b, d + n, n * 8); memcpy(kal_c, d + 2 * n, n * 8); memcpy(kal_t, d + 3 * n, n * 8);
        kal_s11 = kopf(k)->flags & 1; kal_s21 = (kopf(k)->flags >> 1) & 1;
        return 1;
    }
    return 0;
}
int kal_speichere(uint32_t start, uint32_t stop, int n) {
    int k = -1; uint32_t folge = 0;
    for (int j = 0; j < 2; j++) if (gueltig(j) && kopf(j)->folge > folge) folge = kopf(j)->folge;
    for (int j = 0; j < 2; j++) if (passt(j, start, stop, n)) k = j;
    if (k < 0) {
        if (!gueltig(0)) k = 0; else if (!gueltig(1)) k = 1; else k = kopf(0)->folge < kopf(1)->folge ? 0 : 1;
    }
    kopf_t h = {MAGIC, folge + 1, start, stop, (uint32_t)n, (uint32_t)(kal_s11 | (kal_s21 << 1))};
    int f = flash_loesche(PLATZ(k)) | flash_loesche(PLATZ(k) + 0x800);
    f |= flash_schreibe(PLATZ(k), &h, sizeof h);
    uint32_t a = PLATZ(k) + sizeof h;
    f |= flash_schreibe(a, kal_a, n * 8); a += n * 8;
    f |= flash_schreibe(a, kal_b, n * 8); a += n * 8;
    f |= flash_schreibe(a, kal_c, n * 8); a += n * 8;
    f |= flash_schreibe(a, kal_t, n * 8);
    return f;
}
void kal_loesche(uint32_t start, uint32_t stop, int n) {
    for (int k = 0; k < 2; k++) if (passt(k, start, stop, n)) { flash_loesche(PLATZ(k)); flash_loesche(PLATZ(k) + 0x800); }
    kal_s11 = kal_s21 = 0;
}
int einst_lade(einst_t *e) {
    const einst_t *p = (const einst_t *)EINST;
    if (p->magic != 0x31535653u) return 0;
    *e = *p; return 1;
}
int einst_speichere(const einst_t *e) {
    einst_t t = *e; t.magic = 0x31535653u;
    int f = flash_loesche(EINST);
    f |= flash_schreibe(EINST, &t, sizeof t);
    return f;
}
