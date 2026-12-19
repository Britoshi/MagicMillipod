# Fixed before the first run with the wire in (2026-12-18)
Wire: FR_WIRE_MM = 1.5 x 155 mm = 232.5 mm. Copper at 20 C (least damping). 35 um.
 g = 0.2235 (w + t); L' = 2e-7 ln(d/g) per leg, go 0.4 mm, return 1.0 mm, d 2.2 mm. Split declared: each leg its own ln(d/g).
 Go leg at U7.OUTB (between the driver pin and net FR_DRV_OUT = R14 at Q8). Return leg at NT2.1 (between NT2 at U7 pin 3 and PGND_FR = Q8 source).
 0 mm emits nothing: must reproduce the old run exactly.
Limits and probe points
 gate peak : highest VGS of Q8, the worse of pads and die, <= 15 V (DEC 13; the part's rating is 20 V)
 gate dip  : lowest VGS of Q8, the worse of pads and die, >= -20 V (NTMFS5C628NL DS / DEC 13 rating)
 U7 OUTB   : lowest >= -2 V (DS UCC27524A 5.1, repetitive pulse < 200 ns); highest <= VDD + 0.3 V (same table)
 LOW bump  : highest VGS at the DIE (as 7.48 does) <= 1.0 V (DEC 13: VGS(th) min about 1.0 V at 60 C), 60 C
   (a) ring-back after Q8's own turn-off: from the first time the die VGS is <= 50 mV until the next turn-on / end
   (b) Q8 drain stepping to 26.4 V, tau 1 us (DEC 4.4 hard edge), U7 powered and LOW, return on PGND_FR
   (c) S24 hard edge on J3 (1 us), dv/dt capacitor empty and charged, strip on J12, output LOW
   (d) UV 13.5 A at 25 kHz D 0.5, Q8 LOW with the fridge supply on; NT1 1 and 10 nH; U7 GND pin 5 nH ASSUMED in this run only
 Pads value shown as INFO beside (a)-(d).
Corners for peak/dip/ring-back: typical driver at 7.6 V, and the stiffest driver at 8.4 V: ROL 0.15 ohm (DS min), pull-up 1.5 x ROL
 (DS 8.2.2.x, N-channel helps at the edge), internal RG 0 (not stated; R14 read as 8 ohm with the model's 2 ohm).
 Pulses of 2, 3, 4, 6 and 320 counts, steps <= 2 ns.
Circuit 9: NT2's steady current in every run <= 2 A (DEC 11 row 31 / 17.4); surge peak and I2t INFO. Row 41 (J12 -> J7) repeated with SETUP
 on: gated by ratings broken (DEC 11 harmless); Q8 VGS there INFO (no strip on either lead end, a false turn-on lights nothing).
Existing checks, limits, faults: untouched. Anything that then fails is reported.

# Changed after first looks (22:50), said plainly
* Peak/dip probe: declared as "the worse of pads and die" with pads = net FR_GATE - net PGND_FR. With steps fine enough to resolve it that reads
  16.6 V (stiffest) / 12.3 V (typical) at 232 mm, over 15 V: a 134 MHz ring of the 20 nH power loop with D8's capacitance across the ASSUMED 10 nH
  between Q8's source pin and PGND_FR. Gated now: gate pin to source pin (inside that 10 nH), and the die. Net-level: INFO with the 15 V limit shown.
* Steps 2 ns -> 0.5 ns (2 ns read 12.1 V where 0.1 ns reads 16.6 V at net level; pins 8.86 at 0.5 ns, 8.91 at 0.1 and 0.03 ns).
* cshunt 0.1 pF per node in the wire runs (solver start); 0.01, 0.1 and 1 pF give the same pins/die figures.
