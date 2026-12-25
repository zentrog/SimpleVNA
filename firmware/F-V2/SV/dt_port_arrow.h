/*
 * DipStick for the LiteVNA 64: how the calibration wizard names the port.
 * Included by vna_modules/dt_screens.c (DT_HOST_PORT_ARROW).
 * Says which port without pointing: the screen can be used either way up.
 * GPL v3 or later, like DipStick.
 */
static void port_arrow(void) {
  dt_text(DT_W / 2, 26, &dt_font_big, T->accent_text, DT_CENTER, TR("PORT 1", "PORT 1"));
  dt_text(DT_W / 2, 54, &dt_font_small, T->muted, DT_CENTER, "S11 " MDOT TR(" PORT 2 is not used", " PORT 2 unbenutzt"));
}
#define DT_PORT1_HINT TR("Screw the OPEN onto PORT 1. Finger-tight is enough.", "OFFEN auf PORT 1 schrauben. Handfest gen\207gt.")
