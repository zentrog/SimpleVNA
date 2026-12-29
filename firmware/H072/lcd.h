#ifndef LCD_KOPF
#define LCD_KOPF
#include <stdint.h>
#define LCD_BREITE 320
#define LCD_HOEHE 240
void lcd_init(void);
uint32_t lcd_id(void);          /* die vier Bytes aus RDDID, wie gelesen */
const char *lcd_typ(void);
void lcd_fill(int x, int y, int w, int h, uint16_t farbe);
void lcd_text(int x, int y, const char *s, int mass, uint16_t fg, uint16_t bg);
void lcd_spalte(int x, int y, int h, const uint16_t *pix);   /* eine senkrechte Pixelreihe */
#define RGB(r, g, b) ((uint16_t)((((r) & 0xF8) << 8) | (((g) & 0xFC) << 3) | ((b) >> 3)))
#endif
