#ifndef INPUT_H
#define INPUT_H
void eingabe_init(void);
int taste_lesen(void);                    /* Bit0 Wippe unten, Bit1 Druck, Bit2 Wippe oben */
int touch_lesen(int *x, int *y);          /* 1 = beruehrt, Rohwerte 0..4095 */
#endif
