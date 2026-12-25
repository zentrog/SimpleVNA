// Charging detection for the status bar (SimpleVNA, all boards).
// None of the boards lets the processor read the charger chip, so charging is seen in the battery voltage:
// plugging a charger lifts the terminal voltage by tens of millivolts at once, unplugging drops it again.
// The host calls dt_charge_update() with every battery reading (any rate, ms = its own millisecond clock).
#ifndef DT_CHARGE_H
#define DT_CHARGE_H
#include <stdint.h>
#ifndef DT_CHARGE_STEP_MV
#define DT_CHARGE_STEP_MV 60           // a jump of this size (after smoothing) counts as plugged / unplugged
#endif
// hint: 1 when the host knows a charger is there (the F V2: the USB data link is up); it always wins
#define DT_CHARGE_SLOT_MS 5000         // one remembered reading per 5 s, six of them: a 30 s window
static inline int dt_charge_update(int mv, uint32_t ms, int hint) {
  static int8_t state = -1, n;
  static int hist[6], peak, sm;
  static uint32_t last;
  if (mv <= 0) return hint != 0 || state > 0;
  sm = sm ? sm + (mv - sm) / 4 : mv;                    // the readings jump by 100 mV while the unit sweeps
  mv = sm;
  if (state < 0) { state = hint != 0; peak = mv; n = 0; last = ms; }
  if (state && mv > peak) peak = mv;
  if (n == 0 || (int32_t)(ms - last) >= DT_CHARGE_SLOT_MS) {
    last = ms;
    if (n == 6) { for (int i = 1; i < 6; i++) hist[i - 1] = hist[i]; n = 5; }
    hist[n++] = mv;
  }
  if (state) { if (mv < peak - DT_CHARGE_STEP_MV) { state = 0; n = 1; hist[0] = mv; } }
  else {
    int lo = hist[0];
    for (int i = 1; i < n; i++) if (hist[i] < lo) lo = hist[i];
    if (mv > lo + DT_CHARGE_STEP_MV) { state = 1; peak = mv; }
  }
  return hint != 0 || state > 0;
}
#endif
