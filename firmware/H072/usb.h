#ifndef USB_H
#define USB_H
#include <stdint.h>
void usb_init(void);
void usb_poll(void);                 /* oft aufrufen: bedient Aufzaehlung und Datenpakete */
int usb_getc(void);                  /* naechstes empfangenes Zeichen oder -1 */
void usb_write(const char *s, int n);
int usb_bereit(void);                /* 1 wenn vom PC konfiguriert */
#endif
