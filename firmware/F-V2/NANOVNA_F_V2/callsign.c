/*
 * DipStick for NanoVNA-F V2: the text of callsign.txt on the update drive, for the main menu.
 * Only reads, and only what it needs: the drive's root folder and the file's first sector.
 * #included after dt_ui.c, by dipstick.c and by the simulator (tools/sim/dt_sim.c). GPL v3 or later, like DipStick.
 */
#define CS_SECTORS 32768u            /* the drive: 16 MB in 512-byte sectors */

typedef void (*cs_read_t)(uint32_t sector, uint8_t *buf);

static uint32_t cs_u16(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8; }
static uint32_t cs_u32(const uint8_t *p) { return cs_u16(p) | cs_u16(p + 2) << 16; }

/* Does this sector start a FAT12 or FAT16 volume? (FAT32 has no fixed root folder: 0 entries) */
static int cs_is_fat(const uint8_t *s) {
  return s[510] == 0x55 && s[511] == 0xAA && (s[0] == 0xEB || s[0] == 0xE9) && cs_u16(s + 11) == 512 &&
         s[13] && cs_u16(s + 14) && s[16] >= 1 && s[16] <= 2 && cs_u16(s + 17) && cs_u16(s + 22);
}

// Printable ASCII on one line: line breaks and tabs become spaces, runs of spaces one, the rest is dropped
static void dt_owner_set(const uint8_t *in, uint32_t len) {
  uint32_t n = 0;
  if (len > DT_OWNER_MAX) len = 0;
  for (uint32_t i = 0; i < len; i++) {
    uint8_t c = in[i];
    if (c == '\r' || c == '\n' || c == '\t') c = ' ';
    if (c < 0x20 || c > 0x7E) continue;
    if (c == ' ' && (!n || dt_owner[n - 1] == ' ')) continue;
    dt_owner[n++] = (char)c;
  }
  if (n && dt_owner[n - 1] == ' ') n--;
  dt_owner[n] = 0;
}

/* Leaves the text in dt_owner, "" when there is nothing to show. s: one sector's worth of scratch. */
static void callsign_read(cs_read_t rd, uint8_t *s) {
  dt_owner[0] = 0;
  uint32_t vol = 0;
  rd(0, s);
  if (!cs_is_fat(s)) {                                 /* a partition table? then the first partition */
    if (s[510] != 0x55 || s[511] != 0xAA) return;
    vol = cs_u32(s + 0x1BE + 8);
    if (!vol || vol >= CS_SECTORS) return;
    rd(vol, s);
    if (!cs_is_fat(s)) return;
  }
  uint32_t per_cluster = s[13], entries = cs_u16(s + 17);
  uint32_t root = vol + cs_u16(s + 14) + s[16] * cs_u16(s + 22);
  uint32_t data = root + (entries + 15) / 16;
  if (entries > 512) entries = 512;
  for (uint32_t i = 0; i < entries; i++) {
    if (i % 16 == 0) {
      if (root + i / 16 >= CS_SECTORS) return;
      rd(root + i / 16, s);
    }
    const uint8_t *e = s + (i % 16) * 32;
    if (e[0] == 0) return;                             /* end of the folder */
    if (e[11] & 0x18) continue;                        /* volume label, long name or folder */
    if (memcmp(e, "CALLSIGNTXT", 11)) continue;
    uint32_t cluster = cs_u16(e + 26), len = cs_u32(e + 28);
    if (!len || len > DT_OWNER_MAX || cluster < 2) return;
    uint32_t sector = data + (cluster - 2) * per_cluster;
    if (sector >= CS_SECTORS) return;
    rd(sector, s);
    dt_owner_set(s, len);
    return;
  }
}
