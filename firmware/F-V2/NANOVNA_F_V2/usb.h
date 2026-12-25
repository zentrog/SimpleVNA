/*
 * SimpleVNA fuer den NanoVNA-F V2: USB-Konsole (virtueller serieller Anschluss, reiner Text).
 * GPL v3 oder neuer, wie DipStick.
 */
#pragma once
#include <stdint.h>

void usb_init(void);                 /* USB-Takt (168 MHz / 3,5 = 48 MHz), Anschluss einschalten */
void usb_poll(void);                 /* oft aufrufen (auch in Warteschleifen); fuehrt nie eine Zeile aus */
int  usb_take_line(void);            /* nur aus der Hauptschleife: fuehrt eine fertige Zeile aus, 1 wenn eine lief */
int  usb_line_pending(void);         /* 1: eine fertige Zeile wartet auf die Hauptschleife */
int  usb_configured(void);
uint32_t usb_last_activity_ms(void); /* Zeitpunkt der letzten Eingabe von der Gegenstelle (now_ms) */
void con_putc(char c);
void con_write(const char *s, int n);
void con_puts(const char *s);
void con_udec(uint32_t v);
void con_dec(int32_t v);
void con_hex(uint32_t v, int digits);
void con_float(float v, int decimals);
void con_flush(void);
/* in console.c */
void console_line(char *line);
