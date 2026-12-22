/* AetherVNA's microSD driver (SPI mode) and minimal FAT32, cut down to what
 * DipStick needs: write and read one file in the root directory.
 * Copyright (C) 2026 the AetherSDR project. SPDX-License-Identifier: GPL-3.0-or-later
 * The slot shares SPI1 with the panel and the touch controller; chip select PB9.
 * Its two sector buffers are borrowed from adc_buf: nothing measures or draws
 * during a call. */
#include "hw.h"
#include "vna.h"
#include "lcd.h"
#include "rtc.h"
#include "../board.h"                                 /* lv_file_t */

static uint8_t sd_cs = 0x19;                         /* PB9 (stage 13); `sd probe` finds it again */
static uint8_t sd_ok, sd_hc;                         /* initialised; block addressing */
#define SEC  ((uint8_t *)adc_buf)                    /* sector buffer */
#define SEC2 (((uint8_t *)adc_buf) + 512)            /* FAT sector buffer */

/* ---------- SPI-mode commands ---------- */
static void deselect(void) { if (sd_cs != 0xFF) pin_set(sd_cs, 1); spi_xfer(0xFF); }
static void select_(void) { pin_set(P_LCD_CS, 1); pin_set(P_TOUCH_CS, 1); if (sd_ok) spi_speed(2); pin_set(sd_cs, 0); spi_xfer(0xFF); }   /* the display runs faster than the card */
static uint8_t crc7(const uint8_t *d, int n)
{
    uint8_t c = 0;
    for (int i = 0; i < n; i++) for (int b = 7; b >= 0; b--) {
        uint8_t bit = ((d[i] >> b) & 1) ^ ((c >> 6) & 1);
        c = (uint8_t)((c << 1) & 0x7F); if (bit) c ^= 0x09;
    }
    return (uint8_t)((c << 1) | 1);
}
static uint8_t cmd(uint8_t idx, uint32_t arg)       /* R1, or 0xFF on timeout; CS left low */
{
    uint8_t f[6] = { (uint8_t)(0x40 | idx), (uint8_t)(arg >> 24), (uint8_t)(arg >> 16), (uint8_t)(arg >> 8), (uint8_t)arg, 0 };
    f[5] = crc7(f, 5);
    for (int t = 0; t < 50000 && spi_xfer(0xFF) != 0xFF; t++) ;   /* not busy */
    for (int i = 0; i < 6; i++) spi_xfer(f[i]);
    uint8_t r = 0xFF;
    for (int i = 0; i < 10 && (r = spi_xfer(0xFF)) & 0x80; i++) ;
    return r;
}
static uint8_t acmd(uint8_t idx, uint32_t arg) { cmd(55, 0); return cmd(idx, arg); }
static int wait_token(void)
{
    uint32_t t0 = ms_ticks; uint8_t b;
    while ((b = spi_xfer(0xFF)) == 0xFF) { if (ms_ticks - t0 > 200) return -1; service(); }
    return b == 0xFE ? 0 : -2;
}
static int read_data(uint8_t *buf, int n)
{
    if (wait_token()) return -1;
    for (int i = 0; i < n; i++) buf[i] = spi_xfer(0xFF);
    spi_xfer(0xFF); spi_xfer(0xFF);                  /* CRC16, not checked */
    return 0;
}

static int sd_init(void)
{
    sd_ok = 0;
    if (!spi_ready) spi_init();
    pin_set(P_LCD_CS, 1); pin_set(P_TOUCH_CS, 1);
    pin_out(sd_cs, 1);
    spi_speed(1);
    for (int i = 0; i < 10; i++) spi_xfer(0xFF);
    select_();
    uint8_t r = cmd(0, 0);
    if (r != 0x01) { deselect(); spi_speed(2); return -1; }
    int v2 = 0; uint8_t r7[4];
    r = cmd(8, 0x1AA);
    if (!(r & 0x04)) { for (int i = 0; i < 4; i++) r7[i] = spi_xfer(0xFF); v2 = 1; if (r7[3] != 0xAA) { deselect(); spi_speed(2); return -1; } }
    uint32_t t0 = ms_ticks;
    do { r = acmd(41, v2 ? 0x40000000u : 0); service(); } while (r == 0x01 && ms_ticks - t0 < 1500);
    if (r != 0x00) { deselect(); spi_speed(2); return -1; }
    uint8_t ocr[4] = { 0 };
    if (v2) { r = cmd(58, 0); for (int i = 0; i < 4; i++) ocr[i] = spi_xfer(0xFF); }
    sd_hc = v2 && (ocr[0] & 0x40);
    if (!sd_hc) cmd(16, 512);
    deselect();
    spi_speed(2);                                    /* 12 MHz from here */
    sd_ok = 1;
    return 0;
}
static int sd_read(uint32_t lba, uint8_t *buf)
{
    select_();
    uint8_t r = cmd(17, sd_hc ? lba : lba * 512);
    int e = r ? -1 : read_data(buf, 512);
    deselect();
    return e;
}
static int sd_write(uint32_t lba, const uint8_t *buf)
{
    select_();
    uint8_t r = cmd(24, sd_hc ? lba : lba * 512);
    if (r) { deselect(); return -1; }
    spi_xfer(0xFF); spi_xfer(0xFE);
    for (int i = 0; i < 512; i++) spi_xfer(buf[i]);
    spi_xfer(0xFF); spi_xfer(0xFF);
    uint8_t d = spi_xfer(0xFF);
    uint32_t t0 = ms_ticks;
    while (spi_xfer(0xFF) == 0x00) { if (ms_ticks - t0 > 500) { deselect(); return -3; } service(); }   /* busy */
    deselect();
    return (d & 0x1F) == 0x05 ? 0 : -2;
}
static uint32_t part_lba, fat_lba, fat_sz, data_lba, root_clus, fsinfo_lba, n_clus;
static uint8_t spc, n_fats, mounted;
static uint32_t rd32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static uint16_t rd16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
static void wr32(uint8_t *p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }
static void wr16(uint8_t *p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
static uint32_t clus_lba(uint32_t c) { return data_lba + (c - 2) * spc; }
static int bpb_ok(const uint8_t *b) { return rd16(b + 11) == 512 && b[13] && rd16(b + 14) && b[16] && rd32(b + 36) && b[510] == 0x55 && b[511] == 0xAA; }
static int fat_mount(void)
{
    mounted = 0;
    if (!sd_ok && sd_init()) return -1;
    if (sd_read(0, SEC)) { return -1; }
    if (SEC[510] != 0x55 || SEC[511] != 0xAA) { return -1; }
    part_lba = 0;
    if (!bpb_ok(SEC)) {                              /* an MBR: the first FAT32 partition */
        const uint8_t *e = SEC + 0x1BE;
        if (e[4] != 0x0B && e[4] != 0x0C) { return -1; }
        part_lba = rd32(e + 8);
                if (sd_read(part_lba, SEC) || !bpb_ok(SEC)) { return -1; }
    }
    spc = SEC[13]; n_fats = SEC[16]; fat_sz = rd32(SEC + 36); root_clus = rd32(SEC + 44);
    fat_lba = part_lba + rd16(SEC + 14);
    fsinfo_lba = part_lba + rd16(SEC + 48);
    data_lba = fat_lba + n_fats * fat_sz;
    uint32_t tot = rd32(SEC + 32);
    n_clus = (tot - (data_lba - part_lba)) / spc;
    mounted = 1;
    return 0;
}
static uint32_t fat_cached = 0xFFFFFFFF;
static uint32_t fat_get(uint32_t c)
{
    uint32_t s = fat_lba + c / 128;
    if (s != fat_cached) { if (sd_read(s, SEC2)) return 0x0FFFFFFF; fat_cached = s; }
    return rd32(SEC2 + (c % 128) * 4) & 0x0FFFFFFF;
}
static int fat_set(uint32_t c, uint32_t v)           /* in every FAT copy */
{
    for (int k = 0; k < n_fats; k++) {
        uint32_t s = fat_lba + k * fat_sz + c / 128;
        if (sd_read(s, SEC2)) return -1;
        uint8_t *p = SEC2 + (c % 128) * 4;
        wr32(p, (rd32(p) & 0xF0000000u) | (v & 0x0FFFFFFF));
        if (sd_write(s, SEC2)) return -1;
    }
    fat_cached = 0xFFFFFFFF;
    return 0;
}
static void name83(const char *n, char out[11])
{
    int i = 0, k = 0;
    for (; k < 11; k++) out[k] = ' ';
    for (k = 0; n[i] && n[i] != '.' && k < 8; i++) out[k++] = (n[i] >= 'a' && n[i] <= 'z') ? n[i] - 32 : n[i];
    while (n[i] && n[i] != '.') i++;
    if (n[i] == '.') for (i++, k = 8; n[i] && k < 11; i++) out[k++] = (n[i] >= 'a' && n[i] <= 'z') ? n[i] - 32 : n[i];
}
typedef struct { uint32_t lba; uint16_t off; uint32_t clus, size; uint8_t attr; } dirent_t;
/* Finds name in the root (or, with name 0, the first free entry); -1 none. */
static int dir_find(const char *name, dirent_t *d)
{
    char n11[11]; if (name) name83(name, n11);
    for (uint32_t c = root_clus; c >= 2 && c < 0x0FFFFFF8; c = fat_get(c)) {
        for (int s = 0; s < spc; s++) {
            uint32_t lba = clus_lba(c) + s;
            if (sd_read(lba, SEC)) return -2;
            for (int o = 0; o < 512; o += 32) {
                uint8_t *e = SEC + o;
                if (!name) { if (e[0] == 0 || e[0] == 0xE5) { d->lba = lba; d->off = o; return 0; } continue; }
                if (e[0] == 0) return -1;
                if (e[0] == 0xE5 || e[11] == 0x0F || (e[11] & 0x08)) continue;
                int eq = 1; for (int k = 0; k < 11; k++) if (e[k] != (uint8_t)n11[k]) eq = 0;
                if (eq) { d->lba = lba; d->off = o; d->attr = e[11]; d->size = rd32(e + 28); d->clus = (uint32_t)rd16(e + 20) << 16 | rd16(e + 26); return 0; }
            }
        }
    }
    return -1;
}
/* ---------- files: streaming write, delete, streaming read ---------- */
static uint32_t free_hint = 3;
static uint32_t alloc_cluster(void)                  /* the next free cluster from the hint; 0 if none */
{
    for (uint32_t k = 0, c = free_hint; k < n_clus; k++, c++) {
        if (c >= n_clus + 2) c = 2;
        if (c < 2) continue;
        if (!fat_get(c)) { free_hint = c + 1; return c; }
        if ((k & 1023) == 0) service();
    }
    return 0;
}
static void fsinfo_adjust(int32_t delta)             /* clusters freed (+) or taken (-) */
{
    if (sd_read(fsinfo_lba, SEC2) || rd32(SEC2) != 0x41615252 || rd32(SEC2 + 484) != 0x61417272) return;
    uint32_t fc = rd32(SEC2 + 488);
    if (fc != 0xFFFFFFFF) wr32(SEC2 + 488, fc + (uint32_t)delta);
    wr32(SEC2 + 492, free_hint);
    sd_write(fsinfo_lba, SEC2);
    fat_cached = 0xFFFFFFFF;
}
static int free_chain(uint32_t c)
{
    int32_t n = 0;
    while (c >= 2 && c < 0x0FFFFFF8) { uint32_t next = fat_get(c); if (fat_set(c, 0)) return -1; n++; c = next; service(); }
    fsinfo_adjust(n);
    return 0;
}
typedef struct { uint32_t first, clus, size, nclus; int sec, pos, err; } fw_t;   /* sec == spc: the cluster is full, the next is taken when a byte needs it */
static int fw_open(fw_t *f)
{
    f->first = f->clus = alloc_cluster(); f->size = 0; f->sec = 0; f->pos = 0; f->err = 0; f->nclus = 1;
    if (!f->first || fat_set(f->first, 0x0FFFFFFF)) return -1;
    return 0;
}
static void fw_sector(fw_t *f)
{
    if (f->err) return;
    service();                                       /* long files: the watchdog */
    if (sd_write(clus_lba(f->clus) + f->sec, SEC)) { f->err = 1; return; }
    f->pos = 0; f->sec++;
}
static void fw_next(fw_t *f)
{
    uint32_t n = alloc_cluster();
    if (!n || fat_set(n, 0x0FFFFFFF) || fat_set(f->clus, n)) { f->err = 1; return; }
    f->clus = n; f->sec = 0; f->nclus++;
}
static void fw_bytes(fw_t *f, const void *p, uint32_t n)
{
    const uint8_t *b = p;
    while (n-- && !f->err) {
        if (f->sec == spc) { fw_next(f); if (f->err) return; }
        SEC[f->pos++] = *b++; f->size++;
        if (f->pos == 512) fw_sector(f);
    }
}
static void fw_flush(fw_t *f)                      /* the last, partial sector: before SEC is used for anything else */
{
    if (f->pos && !f->err) {
        for (int k = f->pos; k < 512; k++) SEC[k] = 0;
        if (sd_write(clus_lba(f->clus) + f->sec, SEC)) f->err = 1;
        f->pos = 0;
    }
}
static int fw_close(fw_t *f, const char *name)
{
    fw_flush(f);
    if (f->err) {                                    /* give the clusters back, the card keeps its old state */
        free_chain(f->first);
        fsinfo_adjust(-(int32_t)f->nclus);
        return -1;
    }
    fsinfo_adjust(-(int32_t)f->nclus);
    dirent_t d;
    if (dir_find(0, &d)) return -2;
    if (sd_read(d.lba, SEC)) return -1;
    uint8_t *e = SEC + d.off; char n11[11]; name83(name, n11);
    for (int k = 0; k < 32; k++) e[k] = 0;
    for (int k = 0; k < 11; k++) e[k] = (uint8_t)n11[k];
    e[11] = 0x20;
    uint16_t date, time; rtc_fat(&date, &time);   /* a fixed date while the clock is not set */
    wr16(e + 14, time); wr16(e + 16, date); wr16(e + 18, date); wr16(e + 22, time); wr16(e + 24, date);
    wr16(e + 20, (uint16_t)(f->first >> 16)); wr16(e + 26, (uint16_t)f->first);
    wr32(e + 28, f->size);
    return sd_write(d.lba, SEC) ? -1 : 0;
}
static int fat_delete(const char *name)
{
    dirent_t d;
    if (dir_find(name, &d)) return -1;
    uint32_t c = d.clus;
    if (sd_read(d.lba, SEC)) return -2;
    SEC[d.off] = 0xE5;
    if (sd_write(d.lba, SEC)) return -2;
    return c ? free_chain(c) : 0;
}
typedef struct { dirent_t d; uint32_t clus, off; int sec, pos; } fr_t;
static int fr_open(fr_t *r, const char *name)
{
    if (dir_find(name, &r->d)) return -1;
    r->clus = r->d.clus; r->off = 0; r->sec = 0; r->pos = 512;
    return 0;
}
static int fr_bytes(fr_t *r, void *p, uint32_t n)
{
    uint8_t *b = p;
    while (n--) {
        if (r->off >= r->d.size) return -1;
        if (r->pos == 512) {
            if (r->sec == spc) { r->clus = fat_get(r->clus); r->sec = 0; }
            if (r->clus < 2 || r->clus >= 0x0FFFFFF8 || sd_read(clus_lba(r->clus) + r->sec, SEC)) return -1;
            r->sec++; r->pos = 0;
        }
        *b++ = SEC[r->pos++]; r->off++;
    }
    return 0;
}

/* ---------- what DipStick calls ---------- */
static int card_open(void)
{
    sd_ok = 0;                                       /* the card may have been swapped */
    fat_cached = 0xFFFFFFFF; free_hint = 3;          /* adc_buf was used in between */
    if (sd_init()) return -1;                        /* no card */
    if (fat_mount()) return -2;                      /* not FAT32 */
    return 0;
}
int sd_file_write(const char *name, const void *data, uint32_t len)
{
    int e = card_open();
    if (e) return e;
    /* Replace safely: the new copy is written completely first. Only then the old one goes,
     * so a full card or a write error leaves the old file as it was. */
    fw_t f; if (fw_open(&f)) return -3;
    fw_bytes(&f, data, len);
    fw_flush(&f);
    if (f.err) { fw_close(&f, name); return -3; }
    fat_delete(name);
    return fw_close(&f, name) ? -3 : 0;
}
int sd_file_read(const char *name, void *data, uint32_t len)
{
    int e = card_open();
    if (e) return e;
    fr_t r; if (fr_open(&r, name)) return -4;        /* not there */
    if (r.d.size != len || fr_bytes(&r, data, len)) return -3;
    return 0;
}

static fw_t stream;
static char stream_name[13];
static uint8_t stream_open;
/* stem (4 characters) + the first free number + ext, e.g. MESS0001.S2P */
int sd_stream_new(const char *stem, const char *ext, char name[13])
{
    static uint16_t from = 1;
    stream_open = 0;
    int e = card_open();
    if (e) return e;
    uint16_t n = from;
    for (int tries = 0;; tries++, n = (uint16_t)(n % 9999 + 1)) {
        int k = 0;
        for (; k < 4; k++) name[k] = stem[k];
        for (int d = 1000; d; d /= 10) name[k++] = (char)('0' + n / d % 10);
        name[k++] = '.';
        for (int i = 0; i < 3 && ext[i]; i++) name[k++] = ext[i];
        name[k] = 0;
        dirent_t de;
        int r = dir_find(name, &de);
        if (r == -1) break;                          /* free */
        if (r == -2 || tries >= 9999) return -3;
        service();
    }
    from = 1;                                        /* the card may be another one next time */
    for (int k = 0; k < 13; k++) stream_name[k] = name[k];
    if (fw_open(&stream)) return -3;
    stream_open = 1;
    return 0;
}
void sd_stream_put(const void *p, uint32_t n) { if (stream_open) fw_bytes(&stream, p, n); }
int sd_stream_end(void)
{
    if (!stream_open) return -3;
    stream_open = 0;
    return fw_close(&stream, stream_name) ? -3 : 0;
}
int sd_file_dump(const char *name, void (*out)(const uint8_t *, int, uint32_t))
{
    int e = card_open();
    if (e) return e;
    fr_t r; if (fr_open(&r, name)) return -4;
    uint8_t b[32];
    for (uint32_t left = r.d.size; left;) {
        int n = left < sizeof b ? (int)left : (int)sizeof b;
        if (fr_bytes(&r, b, (uint32_t)n)) return -3;
        out(b, n, r.d.size);
        left -= (uint32_t)n;
    }
    return 0;
}

/* ---------- SimpleVNA: reading a file piece by piece, card size, formatting ---------- */
static fr_t rd_file;
/* Opens name for sd_read_next; its size in *size. 0, or an error as sd_file_read */
int sd_read_open(const char *name, uint32_t *size)
{
    int e = card_open();
    if (e) return e;
    if (fr_open(&rd_file, name)) return -4;
    *size = rd_file.d.size;
    return 0;
}
/* The next n bytes (not into adc_buf's first 1 KB, the sector buffers). 0 done, -1 error or past the end */
int sd_read_next(void *p, uint32_t n) { return fr_bytes(&rd_file, p, n); }

/* The root's files with extension ext (3 upper-case letters; 0: every file): short name "NAME.EXT" (to open it),
 * long name as plain ASCII where Windows wrote one (to show it), size. Up to max; the count, or
 * < 0 as sd_file_read. */
int sd_list_files(const char *ext, lv_file_t *out, int max)
{
    int e = card_open();
    if (e) return e;
    int n = 0;
    char lfn[LV_LFN_MAX]; int have_lfn = 0;
    for (int k = 0; k < LV_LFN_MAX; k++) lfn[k] = 0;
    for (uint32_t c = root_clus; c >= 2 && c < 0x0FFFFFF8; c = fat_get(c)) {
        for (int s = 0; s < spc; s++) {
            if (sd_read(clus_lba(c) + s, SEC)) return -3;
            for (int o = 0; o < 512; o += 32) {
                const uint8_t *d = SEC + o;
                if (d[0] == 0) return n;
                if (d[0] == 0xE5) { have_lfn = 0; continue; }
                if (d[11] == 0x0F) {                         /* a piece of the long name: 13 characters */
                    static const uint8_t at[13] = { 1, 3, 5, 7, 9, 14, 16, 18, 20, 22, 24, 28, 30 };
                    int seq = (d[0] & 0x1F) - 1;
                    if (d[0] & 0x40) { for (int k = 0; k < LV_LFN_MAX; k++) lfn[k] = 0; have_lfn = 1; }
                    for (int k = 0; k < 13; k++) {
                        int i = seq * 13 + k;
                        uint16_t ch = (uint16_t)(d[at[k]] | d[at[k] + 1] << 8);
                        if (i < LV_LFN_MAX - 1 && ch && ch != 0xFFFF) lfn[i] = ch < 0x7F && ch >= 0x20 ? (char)ch : '?';
                    }
                    continue;
                }
                if (d[11] & 0x18) { have_lfn = 0; continue; }   /* volume label, folder */
                if (ext && (d[8] != (uint8_t)ext[0] || d[9] != (uint8_t)ext[1] || d[10] != (uint8_t)ext[2])) { have_lfn = 0; continue; }
                if (n < max) {
                    lv_file_t *f = &out[n];
                    char *p = f->name;
                    for (int k = 0; k < 8 && d[k] != ' '; k++) *p++ = (char)d[k];
                    *p++ = '.'; for (int k = 8; k < 11 && d[k] != ' '; k++) *p++ = (char)d[k];
                    *p = 0;
                    for (int k = 0; k < LV_LFN_MAX; k++) f->lfn[k] = have_lfn ? lfn[k] : 0;
                    if (!f->lfn[0]) for (int k = 0; k < 13; k++) f->lfn[k] = f->name[k];
                    f->lfn[LV_LFN_MAX - 1] = 0;
                    f->size = rd32(d + 28);
                    n++;
                }
                have_lfn = 0;
            }
        }
    }
    return n;
}

/* ---------- SimpleVNA: the card from the computer (console sdput, sddel, sdfree) ----------
 * A file comes in line by line. Between two lines the unit's main loop runs, so nothing that lives
 * in adc_buf may be relied on across them: each line fills whole sectors and writes them at once,
 * only the partial last sector waits in SEC (the computer keeps the unit from measuring meanwhile,
 * and reads the file back to compare). The new file replaces an old one of the same name only
 * once it is complete. */
static fw_t put_f;
static char put_name[13];
static uint8_t put_on;
int sd_put_begin(const char *name)
{
    put_on = 0;
    int e = card_open();
    if (e) return e;
    if (fw_open(&put_f)) return -3;
    for (int k = 0; k < 13; k++) put_name[k] = name[k];
    put_name[12] = 0;
    put_on = 1;
    return 0;
}
int sd_put_bytes(const uint8_t *p, uint32_t n)
{
    if (!put_on) return -3;
    fat_cached = 0xFFFFFFFF;                         /* SEC2 may have been used meanwhile */
    fw_bytes(&put_f, p, n);
    return put_f.err ? -3 : 0;
}
int sd_put_end(int keep)
{
    if (!put_on) return -3;
    put_on = 0;
    fat_cached = 0xFFFFFFFF;
    if (!keep) put_f.err = 1;
    fw_flush(&put_f);
    if (put_f.err) { fw_close(&put_f, put_name); return keep ? -3 : 0; }   /* clusters given back */
    fat_delete(put_name);
    return fw_close(&put_f, put_name) ? -3 : 0;
}
int sd_put_active(void) { return put_on; }
int sd_delete(const char *name)
{
    int e = card_open();
    if (e) return e;
    dirent_t d;
    if (dir_find(name, &d) || (d.attr & 0x18)) return -4;
    return fat_delete(name) ? -3 : 0;
}
/* Free and total space in KB, from FSInfo (free 0xFFFFFFFF: not known) */
int sd_space(uint32_t *free_kb, uint32_t *total_kb)
{
    int e = card_open();
    if (e) return e;
    *total_kb = n_clus * spc / 2u;
    *free_kb = 0xFFFFFFFFu;
    if (!sd_read(fsinfo_lba, SEC2) && rd32(SEC2) == 0x41615252 && rd32(SEC2 + 484) == 0x61417272) {
        uint32_t fc = rd32(SEC2 + 488);
        if (fc != 0xFFFFFFFF && fc <= n_clus) *free_kb = fc * spc / 2u;
    }
    fat_cached = 0xFFFFFFFF;
    return 0;
}

/* Sectors of 512 bytes on the card, from its CSD register; 0 if it cannot be read */
static uint32_t card_sectors(void)
{
    uint8_t csd[16];
    select_();
    uint8_t r = cmd(9, 0);
    int e = r ? -1 : read_data(csd, 16);
    deselect();
    if (e) return 0;
    if ((csd[0] >> 6) == 1) {                        /* CSD 2.0 (SDHC/SDXC): (C_SIZE + 1) x 512 KB */
        uint32_t c = ((uint32_t)(csd[7] & 0x3F) << 16) | (uint32_t)csd[8] << 8 | csd[9];
        return (c + 1) * 1024u;
    }
    uint32_t bl = csd[5] & 0x0F, c = ((uint32_t)(csd[6] & 3) << 10) | (uint32_t)csd[7] << 2 | csd[8] >> 6;
    uint32_t m = ((uint32_t)(csd[9] & 3) << 1) | csd[10] >> 7;
    return ((c + 1) << (m + 2)) << bl >> 9;
}
static int busy_wait(void)                           /* card busy after a block: 0 ready, -3 timeout */
{
    uint32_t t0 = ms_ticks;
    while (spi_xfer(0xFF) == 0x00) { if (ms_ticks - t0 > 500) return -3; service(); }
    return 0;
}
/* n empty sectors from lba with one multi-block write (CMD25): much faster than one command per sector,
 * which matters for the FATs of a big card (tens of thousands of sectors). */
static int zero_run(uint32_t lba, uint32_t n)
{
    select_();
    if (cmd(25, sd_hc ? lba : lba * 512)) { deselect(); return -1; }
    spi_xfer(0xFF);
    for (uint32_t i = 0; i < n; i++) {
        spi_xfer(0xFC);                              /* data token of a multi-block write */
        for (int k = 0; k < 512; k++) spi_xfer(0x00);
        spi_xfer(0xFF); spi_xfer(0xFF);
        uint8_t d = spi_xfer(0xFF);
        if ((d & 0x1F) != 0x05 || busy_wait()) { spi_xfer(0xFD); spi_xfer(0xFF); busy_wait(); deselect(); return -2; }
    }
    spi_xfer(0xFD); spi_xfer(0xFF);                  /* stop token */
    int e = busy_wait();
    deselect();
    return e;
}
static int zero_sectors(uint32_t lba, uint32_t n, uint32_t *done, uint32_t all, void (*prog)(int pct))
{
    for (uint32_t i = 0; i < n;) {
        uint32_t k = n - i < 256u ? n - i : 256u;
        if (zero_run(lba + i, k)) return -3;
        i += k; *done += k;
        service();
        if (prog) prog((int)((uint64_t)*done * 100 / all));
    }
    for (int k = 0; k < 512; k++) SEC[k] = 0;        /* callers expect an empty SEC afterwards */
    return 0;
}
/* A new, empty FAT32 file system over the whole card (one partition from 4 MB, label SIMPLEVNA),
 * as the SD Association's formatter lays it out for these sizes. Everything on the card is lost.
 * 0 done, -1 no card, -3 card error, -5 card too small for FAT32. prog(0..100) now and then. */
int sd_format(void (*prog)(int pct))
{
    sd_ok = 0; mounted = 0; fat_cached = 0xFFFFFFFF; free_hint = 3;
    if (sd_init()) return -1;
    uint32_t total = card_sectors();
    if (total < 8192u + 70000u) return -5;
    const uint32_t start = 8192, size = total - start, rsv = 32;
    uint64_t bytes = (uint64_t)total * 512u;
    /* cluster size as the SD Association's formatter uses it: 32 KB on every SDHC/SDXC card (from 2 GB),
     * also keeps the FATs a quarter of the size of 8 KB clusters, so formatting is quick. */
    uint32_t sp = bytes <= 260ull << 20 ? 1 : bytes <= (2ull << 30) ? 8 : 64;
    uint32_t fsz = 0, clus = 0;
    for (;; sp >>= 1) {                              /* FAT size as Microsoft's FAT32 specification computes it */
        uint32_t t2 = (256u * sp + 2u) / 2u;
        fsz = (size - rsv + t2 - 1) / t2;
        clus = (size - rsv - 2 * fsz) / sp;
        if (clus >= 65525u || sp == 1) break;
    }
    if (clus < 65525u) return -5;
    uint32_t done = 0, all = rsv + 2 * fsz + sp;
    if (prog) prog(0);
    /* MBR with one FAT32 (LBA) partition */
    for (int k = 0; k < 512; k++) SEC[k] = 0;
    uint8_t *e = SEC + 0x1BE;
    e[1] = 0xFE; e[2] = 0xFF; e[3] = 0xFF; e[4] = 0x0C; e[5] = 0xFE; e[6] = 0xFF; e[7] = 0xFF;
    wr32(e + 8, start); wr32(e + 12, size);
    SEC[510] = 0x55; SEC[511] = 0xAA;
    if (sd_write(0, SEC)) return -3;
    /* reserved area: boot sector and FSInfo, each with its copy at 6 and 7 */
    if (zero_sectors(start, rsv, &done, all, prog)) return -3;
    for (int copy = 0; copy < 2; copy++) {
        for (int k = 0; k < 512; k++) SEC[k] = 0;
        static const uint8_t head[11] = { 0xEB, 0x58, 0x90, 'M', 'S', 'W', 'I', 'N', '4', '.', '1' };
        for (int k = 0; k < 11; k++) SEC[k] = head[k];
        wr16(SEC + 11, 512); SEC[13] = (uint8_t)sp; wr16(SEC + 14, (uint16_t)rsv); SEC[16] = 2;
        SEC[21] = 0xF8; wr16(SEC + 24, 63); wr16(SEC + 26, 255); wr32(SEC + 28, start); wr32(SEC + 32, size);
        wr32(SEC + 36, fsz); wr32(SEC + 44, 2); wr16(SEC + 48, 1); wr16(SEC + 50, 6);
        SEC[64] = 0x80; SEC[66] = 0x29; wr32(SEC + 67, DWT_CYCCNT ^ ms_ticks);
        static const char lab[19] = "SIMPLEVNA  FAT32   ";
        for (int k = 0; k < 19; k++) SEC[71 + k] = (uint8_t)lab[k];
        SEC[510] = 0x55; SEC[511] = 0xAA;
        if (sd_write(start + 6u * (uint32_t)copy, SEC)) return -3;
        for (int k = 0; k < 512; k++) SEC[k] = 0;
        wr32(SEC, 0x41615252); wr32(SEC + 484, 0x61417272); wr32(SEC + 488, clus - 1); wr32(SEC + 492, 3);
        wr32(SEC + 508, 0xAA550000u);
        if (sd_write(start + 1 + 6u * (uint32_t)copy, SEC)) return -3;
    }
    /* both FATs empty, then cluster 2 (the root directory, end of chain) and the media entries */
    uint32_t fat0 = start + rsv;
    if (zero_sectors(fat0, 2 * fsz, &done, all, prog)) return -3;
    for (int f = 0; f < 2; f++) {
        for (int k = 0; k < 512; k++) SEC[k] = 0;
        wr32(SEC, 0x0FFFFFF8); wr32(SEC + 4, 0x0FFFFFFF); wr32(SEC + 8, 0x0FFFFFFF);
        if (sd_write(fat0 + (uint32_t)f * fsz, SEC)) return -3;
    }
    uint32_t root = fat0 + 2 * fsz;
    if (zero_sectors(root, sp, &done, all, prog)) return -3;
    for (int k = 0; k < 512; k++) SEC[k] = 0;
    for (int k = 0; k < 11; k++) SEC[k] = (uint8_t)"SIMPLEVNA  "[k];
    SEC[11] = 0x08;                                  /* volume label */
    if (sd_write(root, SEC)) return -3;
    if (prog) prog(100);
    sd_ok = 0;                                       /* the next call mounts the new file system */
    return 0;
}

/* LABOR (branch labor/sd-ram): how long does a read from the card take?
 * `sdbench` reads 1, 4 and 16 sectors from the start of the data area, one sector at a time, and
 * reports the time in microseconds for each. Read only. */
extern uint32_t lv_mult;
void sd_bench(void)
{
    int e = card_open();
    if (e) { con_puts("sdbench: no card\r\n"); return; }
    static const int counts[3] = {1, 4, 16};
    uint32_t cyc_per_us = 48u * lv_mult;
    for (int k = 0; k < 3; k++) {
        uint32_t t0 = DWT_CYCCNT;
        int err = 0;
        for (int i = 0; i < counts[k]; i++) err |= sd_read(8192u + (uint32_t)i, SEC2);
        uint32_t us = (DWT_CYCCNT - t0) / cyc_per_us;
        con_udec((uint32_t)counts[k]); con_puts(" sectors "); con_udec(us); con_puts(" us");
        if (err) con_puts(" ERROR");
        con_puts("\r\n");
    }
    /* the same bytes from flash: 8 KB at the start of the application */
    volatile const uint8_t *fl = (const volatile uint8_t *)0x08004000u;
    uint32_t t0 = DWT_CYCCNT, sum = 0;
    for (int i = 0; i < 8192; i++) sum += fl[i];
    con_puts("flash 8192 bytes "); con_udec((DWT_CYCCNT - t0) / cyc_per_us); con_puts(" us (sum "); con_udec(sum); con_puts(")\r\n");
    static uint8_t ram_copy[1];
    (void)ram_copy;
    uint8_t *rm = (uint8_t *)adc_buf + 2048;
    t0 = DWT_CYCCNT; sum = 0;
    for (int i = 0; i < 8192; i++) sum += rm[i];
    con_puts("ram   8192 bytes "); con_udec((DWT_CYCCNT - t0) / cyc_per_us); con_puts(" us (sum "); con_udec(sum); con_puts(")\r\n");
}

/* LABOR: faster reads. A tight loop on the SPI registers (no status polling between the two halves of a byte),
 * CMD18 for several sectors at once, and the divider /2. */
static void spi_div(uint32_t d)
{
    while (!(SPI_STS & 2)) ;
    while (SPI_STS & 0x80) ;
    SPI_CTRL1 &= ~(1u << 6);
    SPI_CTRL1 = (SPI_CTRL1 & ~(7u << 3)) | (d << 3);
    SPI_CTRL1 |= 1u << 6;
}
static void fast_bytes(uint8_t *buf, int n)
{
    while (SPI_STS & 1) (void)SPI_DT;
    SPI_DT = 0xFF;
    for (int i = 0; i < n - 1; i++) {
        while (!(SPI_STS & 1)) ;
        uint8_t v = (uint8_t)SPI_DT;
        SPI_DT = 0xFF;
        buf[i] = v;
    }
    while (!(SPI_STS & 1)) ;
    buf[n - 1] = (uint8_t)SPI_DT;
}
static int read_multi(uint32_t lba, uint8_t *buf, int count, int fast)
{
    select_();
    uint8_t r = cmd(18, sd_hc ? lba : lba * 512);
    if (r) { deselect(); return -1; }
    int e = 0;
    for (int k = 0; k < count && !e; k++) {
        if (wait_token()) { e = -1; break; }
        if (fast) fast_bytes(buf + 512 * k, 512); else for (int i = 0; i < 512; i++) buf[512 * k + i] = spi_xfer(0xFF);
        spi_xfer(0xFF); spi_xfer(0xFF);
    }
    cmd(12, 0);
    for (int t = 0; t < 1000 && spi_xfer(0xFF) != 0xFF; t++) ;
    deselect();
    return e;
}
void sd_bench2(void)
{
    if (card_open()) { con_puts("no card\r\n"); return; }
    static const struct { const char *name; uint32_t div; int multi, fast; } v[] = {
        {"/4 byte loop, 1 by 1  ", 1, 0, 0}, {"/4 tight loop, 1 by 1 ", 1, 0, 1}, {"/4 byte loop, CMD18   ", 1, 1, 0},
        {"/4 tight loop, CMD18  ", 1, 1, 1}, {"/2 tight loop, CMD18  ", 0, 1, 1}, {"/2 tight loop, 1 by 1 ", 0, 0, 1}};
    uint8_t *b = (uint8_t *)adc_buf + 2048;
    uint32_t cyc_per_us = 48u * lv_mult;
    for (unsigned k = 0; k < sizeof v / sizeof v[0]; k++) {
        spi_div(v[k].div);
        uint32_t t0 = DWT_CYCCNT; int err = 0;
        if (v[k].multi) err = read_multi(8192, b, 16, v[k].fast);
        else for (int i = 0; i < 16; i++) {
            select_();
            uint8_t r = cmd(17, sd_hc ? 8192u + i : (8192u + i) * 512);
            if (r || wait_token()) err = 1;
            else { if (v[k].fast) fast_bytes(b + 512 * i, 512); else for (int j = 0; j < 512; j++) b[512 * i + j] = spi_xfer(0xFF); spi_xfer(0xFF); spi_xfer(0xFF); }
            deselect();
        }
        uint32_t us = (DWT_CYCCNT - t0) / cyc_per_us;
        con_puts(v[k].name); con_puts("16 sectors "); con_udec(us); con_puts(" us"); if (err) con_puts(" ERROR"); con_puts("\r\n");
        uint32_t sum = 0; for (int i = 0; i < 8192; i++) sum += b[i];
        con_puts("   sum "); con_udec(sum); con_puts("\r\n");
    }
    spi_speed(2);
}

/* LABOR: writing. Test sectors: the last 64 sectors of the data area, if their clusters are free. */
static void fast_out(const uint8_t *buf, int n)
{
    while (SPI_STS & 1) (void)SPI_DT;
    SPI_DT = buf[0];
    for (int i = 1; i < n; i++) {
        while (!(SPI_STS & 1)) ;
        (void)SPI_DT;
        SPI_DT = buf[i];
    }
    while (!(SPI_STS & 1)) ;
    (void)SPI_DT;
}
static int wait_busy(void)
{
    uint32_t t0 = ms_ticks;
    while (spi_xfer(0xFF) == 0x00) { if (ms_ticks - t0 > 1000) return -3; service(); }
    return 0;
}
/* one sector with CMD24 */
static int write1(uint32_t lba, const uint8_t *b, int fast)
{
    select_();
    if (cmd(24, sd_hc ? lba : lba * 512)) { deselect(); return -1; }
    spi_xfer(0xFF); spi_xfer(0xFE);
    if (fast) fast_out(b, 512); else for (int i = 0; i < 512; i++) spi_xfer(b[i]);
    spi_xfer(0xFF); spi_xfer(0xFF);
    uint8_t d = spi_xfer(0xFF);
    int e = wait_busy();
    deselect();
    return e ? e : (d & 0x1F) == 0x05 ? 0 : -2;
}
/* count sectors with CMD25 (and ACMD23 first if pre) */
static int write_multi(uint32_t lba, const uint8_t *b, int count, int fast, int pre)
{
    select_();
    if (pre) { acmd(23, (uint32_t)count); }
    if (cmd(25, sd_hc ? lba : lba * 512)) { deselect(); return -1; }
    int e = 0;
    for (int k = 0; k < count && !e; k++) {
        spi_xfer(0xFF); spi_xfer(0xFC);
        if (fast) fast_out(b + 512 * k, 512); else for (int i = 0; i < 512; i++) spi_xfer(b[512 * k + i]);
        spi_xfer(0xFF); spi_xfer(0xFF);
        uint8_t d = spi_xfer(0xFF);
        if ((d & 0x1F) != 0x05) { e = -2; break; }
        e = wait_busy();
    }
    spi_xfer(0xFF); spi_xfer(0xFD);                  /* stop tran token */
    spi_xfer(0xFF);
    if (!e) e = wait_busy();
    deselect();
    return e;
}
void sd_bench3(void)
{
    if (card_open()) { con_puts("no card\r\n"); return; }
    uint32_t last = clus_lba(n_clus + 2);            /* one past the last cluster */
    uint32_t area = last - 64;
    for (uint32_t c = n_clus + 2 - 64 / spc - 1; c < n_clus + 2; c++) if (fat_get(c) != 0) { con_puts("end of card in use, no test\r\n"); return; }
    con_puts("test area LBA "); con_udec(area); con_puts(" sectors 16, clusters free\r\n");
    static const struct { const char *name; uint32_t div; int multi, fast, pre; } v[] = {
        {"/4 byte loop, CMD24 x16     ", 1, 0, 0, 0}, {"/4 tight loop, CMD24 x16    ", 1, 0, 1, 0},
        {"/4 byte loop, CMD25         ", 1, 1, 0, 0}, {"/4 tight loop, CMD25        ", 1, 1, 1, 0},
        {"/4 tight loop, CMD25 + ACMD23", 1, 1, 1, 1}, {"/2 tight loop, CMD25 + ACMD23", 0, 1, 1, 1},
        {"/2 tight loop, CMD24 x16    ", 0, 0, 1, 0}};
    uint8_t *w = (uint8_t *)adc_buf + 2048, *rb = w + 8192;
    uint32_t cyc_per_us = 48u * lv_mult;
    for (unsigned k = 0; k < sizeof v / sizeof v[0]; k++) {
        for (int i = 0; i < 8192; i++) w[i] = (uint8_t)(i * 7 + k * 13 + (i >> 8));
        spi_div(v[k].div);
        uint32_t t0 = DWT_CYCCNT; int err = 0;
        if (v[k].multi) err = write_multi(area, w, 16, v[k].fast, v[k].pre);
        else for (int i = 0; i < 16 && !err; i++) err = write1(area + (uint32_t)i, w + 512 * i, v[k].fast);
        uint32_t us = (DWT_CYCCNT - t0) / cyc_per_us;
        spi_speed(2);
        int bad = 0;
        for (int i = 0; i < 16; i++) { if (sd_read(area + (uint32_t)i, rb)) bad = 99; for (int j = 0; j < 512; j++) if (rb[j] != w[512 * i + j]) bad++; }
        con_puts(v[k].name); con_puts(" 16 sectors "); con_udec(us); con_puts(" us, err "); con_udec((uint32_t)(err < 0 ? -err : err)); con_puts(", wrong bytes "); con_udec((uint32_t)bad); con_puts("\r\n");
    }
    spi_speed(2);
}

/* LABOR: `takt` counts CPU cycles over two seconds of the 32 kHz crystal (RTC): the real CPU clock */
void lab_takt(void)
{
    if (rtc_start() != 1) { con_puts("no RTC crystal\r\n"); return; }
    uint32_t t = rtc_get();
    while (rtc_get() == t) service();
    uint32_t c0 = DWT_CYCCNT, t1 = rtc_get();
    while (rtc_get() < t1 + 2) service();
    uint32_t c1 = DWT_CYCCNT;
    uint32_t cyc = c1 - c0;
    con_puts("cpu cycles in 2 s: "); con_udec(cyc); con_puts("  = "); con_udec(cyc / 2000u); con_puts(" kHz, lv_mult "); con_udec(lv_mult); con_puts("\r\n");
}

/* LABOR: time of a whole-file write, read, and a second read, in microseconds (192 MHz: 192 cycles per us) */
void lab_sdtime(const char *name, uint32_t len)
{
    uint8_t *d = (uint8_t *)adc_buf + 3072;
    if (len > 3000) len = 3000;
    for (uint32_t i = 0; i < len; i++) d[i] = (uint8_t)(i * 7 + 1);
    uint32_t c0 = DWT_CYCCNT; int e1 = sd_file_write(name, d, len); uint32_t c1 = DWT_CYCCNT;
    for (uint32_t i = 0; i < len; i++) d[i] = 0;
    int e2 = sd_file_read(name, d, len); uint32_t c2 = DWT_CYCCNT;
    int e3 = sd_file_read(name, d, len); uint32_t c3 = DWT_CYCCNT;
    uint32_t sum = 0; for (uint32_t i = 0; i < len; i++) sum += d[i];
    con_puts("write "); con_udec((c1 - c0) / 192u); con_puts(" us err "); con_udec((uint32_t)-e1);
    con_puts(", read "); con_udec((c2 - c1) / 192u); con_puts(" us err "); con_udec((uint32_t)-e2);
    con_puts(", read again "); con_udec((c3 - c2) / 192u); con_puts(" us err "); con_udec((uint32_t)-e3);
    con_puts(", sum "); con_udec(sum); con_puts("\r\n");
}
