# Parts: mechanical and pin-order reference

Researched 2026-12-16. Every figure below was read from the named drawing, datasheet, CAD file or photo.
Where a figure was scaled off a picture or worked out by arithmetic it is marked **(estimate)** or **(derived)**.
Anything that could not be confirmed is marked **NOT CONFIRMED** and repeated in the list at the end.

Conventions used in every section:
- Dimensions are in millimetres; inch originals are shown beside them.
- "Top view" means looking down on the component side of the board.
- Every pin order states the viewing direction.

---

## 1. Raspberry Pi Pico and Pico 2

### Sources
- Pico 2 datasheet (Raspberry Pi, RP-008299-DS), section 3 "Mechanical specification", Figures 2, 3, 4, 5:
  https://pip.raspberrypi.com/documents/RP-008299-DS-pico-2-datasheet.pdf
  (old address https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf redirects to it)
- Pico (original) product brief, page 4 "Physical specifications" drawing:
  https://pip.raspberrypi.com/documents/RP-008308-DS-pico-product-brief.pdf
- Pico (original) pinout sheet "Pico-R3-A4-Pinout":
  https://pip.raspberrypi.com/documents/RP-008309-DS-Pico-R3-A4-Pinout.pdf
- Pico-series documentation page (statements on compatibility, header variants, debug connector):
  https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html
- The full Pico (original) datasheet (RP-008307-DS) could NOT be read: it is larger than the fetch tool's 10 MB limit.

### Is the Pico 2 mechanically identical to the Pico? YES (confirmed two ways)
1. The Pico product brief drawing and the Pico 2 datasheet Figure 3 carry exactly the same set of dimensions:
   21, 17.78, 11.4, 8, 1.3 (typ), 2, 2.54, 1.6, dia 1, dia 2.1, 5.7, 4.8, 1.61, 3.8, 2.4, 1.6, 48.26, 51.
2. The Pico-series documentation page says the "pinout and board layout for Raspberry Pi Pico and Pico H is the same as for" the Pico 2 boards, and lists "Hardware and software compatibility with Raspberry Pi Pico 1" as a Pico 2 feature.
3. The 40-pin assignment on the Pico pinout sheet and on Pico 2 datasheet Figure 2 is the same, pin for pin (table below).

### Dimensions (both boards)

Coordinate frame used below: top view, USB connector at the TOP short edge. Origin = top-left board corner. x to the right, y downward.

| Item | Value (mm) | Inches | How known |
|---|---|---|---|
| Board outline | 21.0 x 51.0 | 0.827 x 2.008 | Drawing "21" and "51"; text "51x21 mm" |
| PCB thickness | 1.0 | 0.039 | Pico 2 datasheet text: "1 mm thick PCB". Pico 1: same drawing set, but the thickness sentence is in the datasheet that could not be fetched (see NOT CONFIRMED) |
| Pin pitch | 2.54 | 0.100 | Drawing "2.54"; text "2.54 mm (0.1\") pitch grid" |
| Spacing between the two pin rows | 17.78 | 0.700 | Drawing "17.78" |
| Pin row centre from long edge | 1.61 | 0.063 | Drawing "1.61"; check (21 - 17.78)/2 = 1.61 |
| First pin to last pin in a row | 48.26 | 1.900 | Drawing "48.26" = 19 x 2.54 |
| Pin 1 centre from top edge | 1.37 | 0.054 | **(derived)** (51 - 48.26)/2; agrees with Figure 5 (0.57 pad edge + 0.8 pad half-height) |
| Pin hole diameter | 1.0 | 0.039 | Drawing "dia 1"; text "1 mm holes" |
| Castellated pad size along the edge | 1.6 | 0.063 | Drawing "1.6" at the pads |
| Mounting holes | 4 x dia 2.1 (+/-0.05) | 0.083 | Drawing "dia 2.1"; text "4 x 2.1 mm (+/- 0.05 mm) drilled mounting holes" |
| Mounting hole spacing across the board | 11.4 | 0.449 | Drawing "11.4" |
| Mounting hole centre from long edge | 4.8 | 0.189 | Drawing "4.8"; check (21 - 11.4)/2 = 4.8 |
| Mounting hole centre from the USB (top) edge | 2.0 | 0.079 | Drawing "2" |
| Mounting hole centre from the bottom edge | 2.0 | 0.079 | **(estimate)** not dimensioned at the bottom; measured 1.98 on the drawing |
| Mounting hole spacing along the board | 47.0 | 1.850 | **(derived)** 51 - 2 - 2 |
| Copper/keep-out ring around mounting hole | 3.8 dia | 0.150 | Drawing "3.8" across the ring |
| USB micro-B connector body width | 8.0 | 0.315 | Drawing "8" |
| USB connector position | centred on the top short edge (x = 10.5) | | Drawn centred between the two top mounting holes |
| USB connector overhang past the board edge | 1.3 (typ) | 0.051 | Drawing "1.3 (typ)"; text "micro-USB port overhanging the top edge" |
| Debug (SWD) pads | 3 pads, 2.54 pitch, middle pad on the centreline (x = 10.5), hole centre 1.6 from the bottom edge, pad reaches 2.4 from the edge | | Drawing "5.7" (hole at x=4.8 to middle pad), "1.6", "2.4" |

Hole coordinates in the frame above (derived from the figures in the table):
- Pin row x: left row 1.61, right row 19.39.
- Pin n on the left row (n = 1..20): y = 1.37 + (n - 1) x 2.54. Pin 1 y = 1.37, pin 20 y = 49.63.
- Pin m on the right row (m = 21..40): y = 1.37 + (40 - m) x 2.54. Pin 40 y = 1.37, pin 21 y = 49.63.
- Mounting holes: (4.8, 2.0), (16.2, 2.0), (4.8, 49.0), (16.2, 49.0).
- Debug holes: (7.96, 49.4), (10.5, 49.4), (13.04, 49.4).

### 40-pin layout
How known: read from the labelled pinout drawings (Pico pinout sheet, and Pico 2 datasheet Figure 2 and Figure 4). Both drawings are top views with the USB connector at the top; pin 1 is top-left, pin 20 bottom-left, pin 21 bottom-right, pin 40 top-right (numbering runs anticlockwise like a DIP chip).

Top view, USB at the top. Left column reads top to bottom, right column reads top to bottom:

| Left pin | Function | | Right pin | Function |
|---|---|---|---|---|
| 1 | GP0 | | 40 | VBUS |
| 2 | GP1 | | 39 | VSYS |
| 3 | GND | | 38 | GND |
| 4 | GP2 | | 37 | 3V3_EN |
| 5 | GP3 | | 36 | 3V3 (OUT) |
| 6 | GP4 | | 35 | ADC_VREF |
| 7 | GP5 | | 34 | GP28 (ADC2) |
| 8 | GND | | 33 | GND (AGND) |
| 9 | GP6 | | 32 | GP27 (ADC1) |
| 10 | GP7 | | 31 | GP26 (ADC0) |
| 11 | GP8 | | 30 | RUN |
| 12 | GP9 | | 29 | GP22 |
| 13 | GND | | 28 | GND |
| 14 | GP10 | | 27 | GP21 |
| 15 | GP11 | | 26 | GP20 |
| 16 | GP12 | | 25 | GP19 |
| 17 | GP13 | | 24 | GP18 |
| 18 | GND | | 23 | GND |
| 19 | GP14 | | 22 | GP17 |
| 20 | GP15 | | 21 | GP16 |

Debug pads on the bottom short edge, top view, USB at the top, left to right: SWCLK, GND, SWDIO.

Pin notes from the Pico 2 datasheet text (page 8-9):
- Pin 40 VBUS = micro-USB 5 V. Pin 39 VSYS = main input, allowed range 1.8 V to 5.5 V.
- Pin 37 3V3_EN is pulled high to VSYS by 100 k; short low to turn the 3.3 V supply off.
- Pin 36 3V3 output: keep external load under 300 mA.
- Pin 30 RUN has an on-chip pull-up of about 50 k to 3.3 V; short low to reset.
- GPIO23, 24, 25, 29 are used on the board (power-save, VBUS sense, LED, VSYS/3) and are not on the header.

### Header variants
- Pico H / Pico WH / "Pico 2 with headers": the documentation page says the only physical difference is "the presence of presoldered header pins", and that these variants carry a "Keyed three-pin connector (JST-style)" at the debug port instead of the three bare debug holes. The page does not name the connector series. **NOT CONFIRMED**: exact debug connector part number and its height.

### Height when plugged into 8.5 mm female headers (derived stack-up, not from a Raspberry Pi drawing)
See section 6-L for the header datasheets used.

| Layer | Height (mm) | Source |
|---|---|---|
| Female socket strip body above the carrier board | 8.5 | section 6-L |
| Plastic body of the Pico's male pin header (sits on top of the socket) | 2.54 | section 6-L |
| Pico PCB | 1.0 | Pico 2 datasheet |
| Carrier board top surface to Pico TOP surface | **12.04 (derived)** | sum |
| Tallest part on the Pico top side (USB connector shell / header pin tips) | about 2.5 to 3 **NOT CONFIRMED** | not on any Raspberry Pi drawing read |
| Carrier board top surface to highest point of the Pico | **about 15 (estimate)** | sum; allow 16 for case clearance |

Under-side clearance between the carrier board and the Pico's bottom face: 8.5 + 2.54 = 11.04 mm **(derived)**.

---

## 2. Adafruit Audio FX Mini Sound Board 16MB (product 2341)

### Sources
- Guide pinout page (text): https://learn.adafruit.com/adafruit-audio-fx-sound-board/pinouts
  CAUTION: the photos on that page are of the full-size board (the first image file is named "2133_top"), which has 14 pins per row. They are NOT the Mini. The Mini has 11 pins per row.
- Guide downloads page, "Mini Version" fab print and schematic:
  https://learn.adafruit.com/adafruit-audio-fx-sound-board/downloads
  fab print image: https://cdn-learn.adafruit.com/assets/assets/000/109/056/original/adafruit_products_AudioFXMini_fab_print.png
  schematic image: https://cdn-learn.adafruit.com/assets/assets/000/109/057/original/adafruit_products_AudioFXMini_sch.png
- EagleCAD board file "Adafruit EZ-SFX Mini.brd": https://github.com/adafruit/Adafruit-Audio-FX-Sound-Board-PCBs
  (coordinates below were extracted from the file's XML by the fetch tool, then cross-checked against the fab print: both give 1.50 x 0.90 in outline and 1.33 x 0.73 in hole spacing)
- Product page and product photos (top view photo with silkscreen): https://www.adafruit.com/product/2341
  photo used: https://cdn-shop.adafruit.com/970x728/2341-07.jpg
- Guide FAQ: https://learn.adafruit.com/adafruit-audio-fx-sound-board/faq

### Dimensions

Coordinate frame: top view, micro-USB connector on the LEFT short edge. Origin = bottom-left board corner, x to the right, y up (this is the EagleCAD frame).

| Item | Value (mm) | Inches | How known |
|---|---|---|---|
| Board outline | 38.1 x 22.86 | 1.50 x 0.90 | Fab print "1.50" and "0.90"; .brd outline 0..38.1, 0..22.86 |
| Corner radius | 1.905 | 0.075 | .brd outline arcs |
| Board thickness | NOT CONFIRMED (product page gives overall 4 mm / 0.2 in height for the assembled board) | | Product page "38mm x 23mm x 4mm" |
| Mounting holes | 4 x dia 2.5, plated, 3.2 pad | 0.098 (print says 0.10) | .brd package MOUNTINGHOLE_2.5_PLATED, drill 2.5; fab print "0.10" |
| Mounting hole centres | (2.159, 2.159), (2.159, 20.701), (35.941, 2.159), (35.941, 20.701) | 0.085 in from the left and from top/bottom edges | .brd element positions |
| Mounting hole spacing | 33.782 x 18.542 | 1.33 x 0.73 | Fab print "1.33" and "0.73"; .brd |
| Mounting hole edge distances | every hole is 2.159 in from its two nearest edges (symmetric: 38.1 - 35.941 = 2.159, 22.86 - 20.701 = 2.159) | 0.085 | .brd, checked by arithmetic |
| Header rows | 2 rows x 11 pins | | Fab print, photo, .brd JP1 and JP2 (package 1X11) |
| Pin pitch | 2.54 | 0.100 | .brd package pads at 2.54 steps |
| Spacing between the two rows | 20.32 | 0.800 | .brd JP2 y = 21.59, JP1 y = 1.27 |
| Row centre from the long board edge | 1.27 | 0.050 | .brd |
| Header hole drill | 1.0 | 0.039 | .brd package pad drill="1" |
| First pin of each row from the USB (left) edge | 7.239 | 0.285 | .brd: 19.939 - 12.7 |
| Last pin of each row from the USB (left) edge | 32.639 (5.461 from the right edge) | 1.285 | .brd: 19.939 + 12.7 |
| USB micro-B connector | on the left short edge, centred on the board's width (y = 11.43) | | .brd X1 at (4.318, 11.43) rot R270; photo |
| USB connector overhang past the edge | **NOT CONFIRMED**; in the top photo the connector front is roughly flush to about 0.5 mm proud of the board edge **(estimate)** | | photo only |
| JST-PH 2-pin battery pads (X2) | on the UNDERSIDE, under the USB connector, not fitted | | .brd X2 mirrored (MR270); schematic "JST_PH_2": pin 2 = VIN, pin 1 = GND |

Header pin x positions (both rows, from the USB edge): 7.239, 9.779, 12.319, 14.859, 17.399, 19.939, 22.479, 25.019, 27.559, 30.099, 32.639.

### Pin order
Viewing direction: top (component side), micro-USB connector at the LEFT. Rows read left to right.

How known, three independent sources that agree:
(a) silkscreen on Adafruit's top-view product photo 2341-07, (b) silkscreen on the Mini fab print, (c) the .brd net list for JP2 (top row) and JP1 (bottom row) with the Mini schematic.

TOP row (y = 21.59, the long edge that is at the top when USB is at the left):

| Position | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Silkscreen | Vin | Gnd | BUS | TX | RX | UG | CS | Gnd | R | L | Gnd |
| Net (.brd JP2 pad) | VIN (1) | GND (2) | VBUS (3) | TX (4) | RX_5V (5) | GPIO0_11 (6) | CS (7) | GND (8) | R_AC (9) | L_AC (10) | GND (11) |

BOTTOM row (y = 1.27):

| Position | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Silkscreen | Rst | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | Act | G |
| Net (.brd JP1 pad) | RST (11) | GPIO0_0 (10) | GPIO0_1 (9) | GPIO0_2 (8) | GPIO0_3 (7) | GPIO0_4 (6) | GPIO0_5 (5) | GPIO0_6 (4) | GPIO0_7 (3) | GPIO0_12 (2) | GND (1) |

Caveats on the net list: the fetch tool read the .brd in pieces. JP1 pad 11 was seen in a signal whose name tag fell in the previous piece (that piece ended inside the RST signal, and the schematic shows RST on JP1 pin 11). JP1 pad 1 = GND is taken from the schematic and the "G" silkscreen. Everything else was read directly.

So directly opposite each other across the board (same x): Vin/Rst, Gnd/0, BUS/1, TX/2, RX/3, UG/4, CS/5, Gnd/6, R/7, L/Act, Gnd/G.

The Mini has 8 triggers (0 to 7). It has NO Vol+/Vol- pins and NO PB pin (the full-size board does).

### Electrical notes
| Item | What the source says |
|---|---|
| Supply | Guide: "Power with 3-5.5 VDC" on Vin, polarity protected. Product page says 3 to 5.5 VDC in one place and 3 to 5 VDC in another. Schematic: VIN and VBUS each go through an MBR120 Schottky diode to the chip supply (VHIGH). |
| BUS pin | 5 V from the micro-USB connector (VBUS), before its diode. |
| Trigger pins 0-7 | Guide: "Each pin has a pullup resistor, use a button/switch to connect to ground". Guide: "Trigger Pins are meant to be connected to switches to ground and not voltage levels." Schematic: 100 k pull-up to VDD (the chip's I/O rail; schematic box says IOVDD 1.8-3.6 V) on each of GPIO0_0..7. The pull-up value and rail come from the schematic, not the guide text. Active low. Debounced on the board. |
| RST | Guide: "when tied to ground it resets the board". Schematic: 100 k pull-up to VDD (R2G$4). Active low. |
| ACT | Guide: "goes low when an audio file is played". Schematic: the pin is GPIO0_12, which also sinks a red LED through 470 ohm from VDD, so idle level is not a clean logic high: **NOT CONFIRMED** what voltage ACT sits at when idle (it is held up only through the LED and 470 ohm). |
| UG | Guide: "Pulled high for default GPIO trigger mode"; tie to ground and reset for UART mode. Schematic: 100 k pull-up. |
| TX / RX | Guide: TX is 3.3 V logic output; RX is level shifted (schematic: through a 1N4148 diode with a 100 k pull-up) so 3 to 5 V logic is accepted. |
| CS | Flash chip select, used in manufacture. Connect nothing. |
| Audio out L, R, Gnd | Top row positions 10 (L), 9 (R), 11 or 8 (Gnd). Guide: "There are output DC blocking capacitors so you can safely connect directly to any kind of amplifier". AC coupled: YES. Schematic: each channel is chip output, 470 ohm series, 4.7 nF to ground, then a 10 uF series capacitor to the pin. Line level / about 30 ohm headphone drive, not for bare speakers. |
| Pop at start | FAQ: "The board does not include any anti-popping circuitry to prevent this initial transient." |
| Driving triggers from logic | FAQ: the board is "set to trigger through switch closures"; the guide gives no logic-level spec for triggers. An open-drain / open-collector pull to ground matches what the guide describes. Minimum low time: **NOT CONFIRMED** (not on the pages read). |

---

## 3. Pololu D24V22F5 (item 2858), 5 V 2.5 A step-down regulator

### Sources
- Product page: https://www.pololu.com/product/2858
- Dimension diagram (PDF, covers items 2855, 2857-2861, PCB code reg19a):
  https://www.pololu.com/file/0J1031/d24v22fx-step-down-voltage-regulator-dimension-diagram.pdf
- Labelled top-view picture (pin names printed beside the holes): https://a.pololu-files.com/picture/0J6802.1200.jpg
- Top-view picture with 0.7 in size arrows: https://a.pololu-files.com/picture/0J6800.1200.jpg
- Bottom-view picture: https://a.pololu-files.com/picture/0J6804.1200.jpg

### Dimensions
| Item | Value (mm) | Inches / mil | How known |
|---|---|---|---|
| Board outline | 17.8 x 17.8 | 0.700 x 0.700 | Dimension diagram |
| PCB thickness | 1.02 | 0.040 | Diagram profile view |
| Tallest part above PCB top | 6.0 | 0.236 | Diagram profile view (the electrolytic capacitors) |
| Inductor height above PCB top | 4.5 | 0.177 | Diagram profile view |
| Parts below PCB bottom | 1.1 | 0.043 | Diagram profile view |
| Overall thickness | 8.12 **(derived)**; page says 8 mm (0.31 in) | | 1.02 + 6.0 + 1.1 |
| Main row | 5 holes in a straight line, pitch 2.54 | 0.100 | Diagram "2.54 [100]"; page text "arranged with a 0.1 in spacing" |
| All connection holes | 6 x dia 1.02 (5 in the row + 1 off-row) | 0.040 | Diagram "6x dia 1.02 [40]" |
| Row centre from the board edge it runs along | 1.27 | 0.050 | Diagram |
| End hole centre from the adjacent side edge | 1.27 | 0.050 | Diagram |
| Mounting holes | 2 x dia 2.18, in opposite corners, each 2.3 from both edges, 13.2 apart in x and in y | 0.086, 0.090, 0.520 | Diagram; page text (#2 or M2 screws) |
| Off-row (second GND) hole | 1.27 from the same side edge as the PG end of the row, 5.84 from the edge opposite the row | 0.050, 0.230 | Diagram bottom-view callouts |
| Off-row hole distance from the row line | 10.67 **(derived)** = 17.78 - 5.84 - 1.27 (420 mil). This is 4.2 pitches: NOT on the 2.54 grid | 0.420 | Diagram |
| Drill position tolerance | +/-0.1 | | Diagram note |
| Board edge tolerance | +/-0.3 | | Diagram note |

### Pin order
Viewing direction: TOP (component side, the side with the two can capacitors and the inductor), with the row of five holes along the BOTTOM edge. Left to right:

**PG, EN, VIN, GND, VOUT**

How known: Pololu's labelled picture 0J6802 prints PG, EN, VIN, GND, VOUT beside the five holes (in that picture the row runs down the left edge, top to bottom, with the capacitors facing the camera; turned so the row is at the bottom it reads left to right). The board silkscreen in the same photo reads PG, EN, IN, (square pad), OUT, and the product page text lists the pins in the same order. The GND hole in the row has a SQUARE pad; the other four are round.

Positions in that same view (origin = bottom-left corner, x right, y up):

| Hole | x | y |
|---|---|---|
| PG | 1.27 | 1.27 |
| EN | 3.81 | 1.27 |
| VIN | 6.35 | 1.27 |
| GND | 8.89 | 1.27 |
| VOUT | 11.43 | 1.27 |
| second GND (off-row, square pad) | 1.27 | 11.94 (= 17.78 - 5.84) |
| mounting hole | 2.3 | 15.5 (top-left) |
| mounting hole | 15.5 | 2.3 (bottom-right, beside VOUT) |

The off-row GND hole is directly "above" PG (same x), next to the top-left mounting hole. This was checked against photo 0J6800/0J6802 (GND label and square pad beside a mounting hole, at the PG end of the board).

WARNING: the dimension diagram's hole callouts are drawn as a BOTTOM view (mirror image). The table above is already converted to the top view.

### Electrical (product page)
- Output 5 V; input 5.3 V to 36 V (minimum set by dropout); typical maximum output current 2.5 A (stated at 24 V in).
- EN: pulled up to VIN on the board; drive below 1 V to shut down; leave unconnected if unused.
- PG: open-drain "power good", goes low when the output falls below about 85 %; needs an external pull-up; leave unconnected if unused.
- Supplied with a 5x1 straight header strip and a 5x1 right-angle header strip (0.64 mm square pins, not fitted).

---

## 4. Murata OKI-78SR-5/1.5-W36-C (vertical) and comparison with the Pololu

### Source
- Murata Power Solutions datasheet "OKI-78SR Series", document MDC_OKI-78SR-W36.C05, 20 pages. Pages used: 2 (ordering table), 7-8 (5 V model specifications), 15 (vertical mechanical), 16 (horizontal mechanical), 17 (recommended footprints), 19-20 (technical notes).
- Official address (returned "HTTP 500" on every attempt on 2026-12-16): https://www.murata.com/products/productdata/8807037992990/oki-78sr.pdf
- Copy actually read (same Murata document, revision C05, dated 2017): https://www.pdp8online.com/mfm/board/datasheets/oki-78sr.pdf
- A newer revision may exist on Murata's site; revision C05 is what these numbers come from.

### Part number meaning (datasheet page 2)
- OKI-78SR-5/1.5-W36-C: no letter after W36 = VERTICAL mount (stands upright, straight pins).
- OKI-78SR-5/1.5-W36H-C: "H" = HORIZONTAL mount (lies flat, pins bent 90 degrees). Different footprint: see below.
- "-C" in both = RoHS-6. It does not mean vertical.

### Pin numbering
| Pin | Function |
|---|---|
| 1 | Positive Input (+Vin) |
| 2 | Common (Ground) |
| 3 | Positive Output (+Vout) |

Viewing direction: looking at the FRONT of the vertical part (the face with the large labelled inductor block and the Murata label), pins pointing down: **pin 1 (+Vin) LEFT, pin 2 (GND) MIDDLE, pin 3 (+Vout) RIGHT.**
How known: datasheet page 15 front view marks "Pin #1" on the left pin and "Pin #3" on the right pin; the isometric view on the same page marks Pin #1 the same way; the "Input/Output Connections" table gives the functions. This is the same order as a 78xx regulator seen from its front (IN, GND, OUT), which is what the datasheet says it replaces.

Recommended footprint, vertical, "viewed from top" (page 17): holes 1, 2, 3 from left to right, with the front (inductor/label side) of the part toward the bottom of the drawing.

### Dimensions (vertical, -W36-C)
| Item | Value (mm) | Inches | How known |
|---|---|---|---|
| Body width (along the pin row) | 10.4 | 0.41 | Page 15 |
| Body height above the seating plane | 16.5 | 0.65 | Page 15 |
| Body thickness (front to back) | 8.6 max (table says 8.64) | 0.34 max | Page 15; page 8 |
| Pin pitch | 2.54 | 0.100 | Page 15 "0.100 (2.5)"; page 17 "[2.54] .100" |
| Pin 1 to pin 3 | 5.08 | 0.200 | Page 15, page 17 |
| Pin 2 position | on the body centreline (5.2 mm from each side) | 0.205 ref | Page 15 |
| Pin diameter (round) | 0.76 +/-0.05 | 0.030 +/-0.002 | Page 15 |
| Pin length below the body | 3.3 | 0.13 | Page 15 |
| Recommended hole | 3 x dia 1.00 +/-0.08 | 0.039 +/-0.003 | Page 17 |
| Recommended keep-out outline | 10.9 wide (centred on pin 2) x 9.3 deep | 0.43 x 0.37 | Page 17 |
| Pin row position inside that outline | 3.7 from the FRONT edge, so 5.6 behind **(derived 9.3 - 3.7)** | 0.15 | Page 17 |
| Module's own PCB | 1.5 thick, its front face 1.3 behind the pin centreline | 0.06 ref, 0.05 | Page 15 side view |
| Front block (inductor) height off the module PCB | 4.6 max, so it reaches 3.3 in front of the pin centreline **(derived 4.6 - 1.3)** | 0.18 max | Page 15 side view |
| Weight | 2 g | 0.07 oz | Page 8 |

Horizontal version (-W36H-C), for comparison only (page 16, 17): same body, pins bent 90 degrees and 0.635 mm (0.025 in) wide; footprint outline 10.9 x 17.0 mm with the pin row 1.5 mm from one end, and the pin numbers read 3, 2, 1 from left to right when viewed from the top. It is NOT interchangeable with the vertical footprint orientation.

### Electrical (5 V model, pages 2, 7, 8, 19, 20)
| Item | Value |
|---|---|
| Input range | 7 V to 36 V (nominal 12 V); absolute maximum 36 V |
| Output | 5 V (4.8 to 5.2 V), 1.5 A maximum, 7.5 W |
| Efficiency at 12 V in, full load | 89.0 % minimum, 90.5 % typical |
| Efficiency at 7 V in | 91.4 % minimum, 92.5 % typical |
| No-load input current | 5 mA typical, 10 mA maximum |
| Maximum capacitive load | 300 uF for low-ESR capacitors (ESR between 0.001 and 0.01 ohm); 3300 uF where ESR is 0.01 ohm (as printed in the table). Note 11: "Do not exceed the maximum output capacitance." |
| Required external capacitors | None required ("no external components"). Recommended: 10 to 22 uF low-ESR at the input, close to the pins, more bulk if the supply leads are long; optional 10 to 47 uF low-ESR at the output. |
| Short-circuit protection | YES. Current limit 2.5 / 3.5 / 5.0 A (min/typ/max), "hiccup" auto-recovery, continuous short allowed, no damage. |
| Thermal protection | The technical notes say the converter is "protected against current, voltage and temperature extremes" and may have an "Over Temperature shut down" if derating is exceeded. No shutdown temperature is given in the specification table. |
| Reverse-polarity protection | NONE ("None, install external fuse"). Recommended fuse: 2 A fast blow in the +Vin line. |
| Minimum load | None |
| Switching frequency | 500 kHz |
| Ripple at 12 V in | 50 mV typical, 75 mV maximum, peak to peak |

### Can one row of holes take either the Pololu D24V22F5 or the Murata? YES, with conditions

Reasoning:
1. Pololu (section 3): top view, row at the bottom edge, left to right: PG, EN, **VIN, GND, VOUT**. So VIN, GND, VOUT are three ADJACENT holes on a 2.54 mm pitch with GND in the middle. Confirmed from Pololu's labelled picture.
2. Murata (this section): three pins on a 2.54 mm pitch: **+Vin, GND, +Vout**, GND in the middle. Confirmed from the datasheet drawing and table.
3. Both runs are VIN - GND - VOUT in the same sequence, and a 3-pin in-line part can be turned end for end, so the Murata can always be placed with pin 1 in the VIN hole and pin 3 in the VOUT hole. Both orders are confirmed, so the answer is confirmed.

Conditions for a shared footprint (five holes in a row: PG, EN, VIN, GND, VOUT):
- Orientation of the Murata: with the carrier board seen from above and the holes reading PG, EN, VIN, GND, VOUT from left to right, the Murata's FRONT (label/inductor side) faces the viewer's side of the row (toward the bottom of the page). Its body then covers 3.7 mm on that side of the row and 5.6 mm on the far side, and 5.45 mm to the left and right of the GND hole (10.9 mm keep-out). It overhangs the EN hole position (5.08 mm from GND), which is fine because EN and PG are unused with the Murata.
- Orientation of the Pololu: if it is soldered on straight header pins, component side up, lying parallel to the carrier, its board covers the area from 1.27 mm left of PG to 16.5 mm right of PG, and from 1.27 mm on the near side of the row to 16.5 mm on the far side. Its second GND hole would sit 10.67 mm from the row, above PG (off the 2.54 grid, optional). If instead it stands upright on the right-angle header, only the row matters. If it is mounted component-side DOWN the order mirrors, so decide the mounting side before drawing.
- Hole size: Murata recommends 1.00 mm holes for its 0.76 mm round pins. The Pololu's header pins are 0.64 mm square (0.9 mm across corners). A 1.0 to 1.1 mm finished hole takes both.
- PG and EN: leave both holes unconnected (or give them their own isolated pads). The Pololu pulls EN up itself; PG is open-drain and can float.
- Not the same electrically: Pololu 5.3-36 V in, 2.5 A; Murata 7-36 V in, 1.5 A, and no more than 300 uF of low-ESR capacitance on its output.

---

## 5. Parts Express 320-699, TPA3116D2 2x50W Class D stereo amplifier board with volume control

### Sources
- Quick reference guide (one page, two drawings, last revised 3/4/2025):
  https://www.parts-express.com/pedocs/more-info/320-699--quick-reference-guide.pdf
- Product page: https://www.parts-express.com/TPA3116D2-2x50W-Class-D-Stereo-Amplifier-Board-with-Volume-Control-320-699

### What the drawing gives (dimensioned)
Viewing direction for everything in this section: TOP view exactly as drawn in the guide: inputs and volume knob on the LEFT short edge, the three screw terminals on the RIGHT short edge.

| Item | Value (mm) | Inches | How known |
|---|---|---|---|
| PCB length (left to right) | 84.07 | 3.31 | Guide drawing "3.31 in" (product page rounds to 84 mm) |
| PCB width (top to bottom) | 50.8 | 2.0 | Guide drawing "2 in" (product page: 51 mm) |
| Mounting holes | 4, one in each corner | | Guide drawing |
| Hole spacing, long direction | 76.2 | 3.0 | Guide drawing "3 in" |
| Hole spacing, short direction | 43.94 | 1.73 | Guide drawing "1.73 in" |
| Hole diameter | 2.79 | 0.11 | Guide drawing "0.11 in". See conflict note below |
| Hole centre from the left and right edges | 3.94 **(derived)** | 0.155 | (3.31 - 3.00)/2, assumes holes are centred; the drawing does not dimension a hole from a corner |
| Hole centre from the top and bottom edges | 3.43 **(derived)** | 0.135 | (2.00 - 1.73)/2, same assumption |
| Overall height | 24 (page) / 24.13 (0.95 in) | 0.95 | Product page "3.31 in D x 2 in W x 0.95 in H (84 x 51 x 24 mm)". NOT on the drawing |
| Volume pot shaft | 14 long x 6 diameter | 0.55 x 0.24 | Product page "0.55 in L x 0.24 in Dia. (14 x 6 mm)". NOT on the drawing |
| Standoffs supplied | four, "0.2 in (4 mm)" as printed | | Product page (0.2 in is really 5.08 mm: the page's own numbers disagree) |

Hole centres from the BOTTOM-LEFT board corner (top view as drawn), derived: (3.94, 3.43), (80.14, 3.43), (3.94, 47.37), (80.14, 47.37).

Conflict to resolve on the real board: the drawing says the mounting hole is 0.11 in = 2.79 mm (too small for an M3 screw, fits M2.5). The product page says the shaft "includes 0.11 in (3 mm) mounting thread", treating 0.11 in as 3 mm. So the hole may be a nominal 3 mm hole. **NOT CONFIRMED** whether M3 passes: measure the board, or design the case posts for M2.5 / self-tapping screws.

### Connector positions (which edge is confirmed by the drawing; distances along the edge are ESTIMATES scaled from the drawing, about +/-1 mm)
| Part | Edge | Centre, measured from the TOP edge (mm, estimate) | Notes |
|---|---|---|---|
| 3.5 mm stereo line-in jack (callout 1) | Left | about 13 | Body about 12 mm tall in the drawing, front face about flush with the board edge |
| JST-XH 2.54 mm 3-pin line-in (callout 2) | Left | about 25.4 (board centre) | Top-entry (vertical) header: pins are drawn as three squares seen end-on, body about 0.7 to 6.7 mm in from the left edge |
| Volume pot with on/off switch (callout 3) | Left | about 39 (about 12 from the bottom edge) | Shaft points out to the left, parallel to the board |
| Right speaker terminal, 2-way (callout 4) | Right | screws at about 12.5 and 17.6 | |
| Power terminal, 2-way (callout 5) | Right | screws at about 22.8 and 28.0 | |
| Left speaker terminal, 2-way (callout 6) | Right | screws at about 33.1 and 38.2 | |

- The three screw terminals sit side by side as one 6-way block down the right edge, wire entry facing right, flush with the right board edge. Screw pitch scales to about 5.1 mm **(estimate; 5.0 or 5.08 mm, NOT CONFIRMED)**.
- Knob as drawn reaches about 19 mm past the left board edge **(estimate, includes the knob)**. The product page gives the shaft as 14 mm long x 6 mm diameter. **NOT CONFIRMED**: how far the bare shaft tip is from the board edge, the shaft's height above the PCB, and the threaded bushing size.
- The drawing has no side view: no heights. **NOT CONFIRMED** which part is tallest (the page only gives 24 mm overall; the two round capacitors and the pot are the candidates).

### Pin orders (top view as drawn: inputs left, terminals right; each list reads from the TOP edge downward)
How known: the callout drawing in the quick reference guide prints the labels beside each terminal.

- JST-XH 3-pin line-in: **L+, G, R+** (L+ nearest the 3.5 mm jack, R+ nearest the volume pot).
- Right speaker terminal (callout 4): **-, +**
- Power terminal (callout 5): **+, -**  (so the supply + is the upper screw and supply - the lower screw of the middle pair)
- Left speaker terminal (callout 6): **-, +**
- All six screws from the top edge down: R-, R+, PWR+, PWR-, L-, L+.
- Which XH pin is "pin 1" is not marked on the drawing; only the L+/G/R+ positions are given.

Speaker outputs of a TPA3116D2 are bridge-tied: neither speaker terminal is ground. Do not join a speaker "-" to supply "-".

### Electrical
| Item | Value | Source |
|---|---|---|
| Supply | 5 to 24 V DC working; 12 to 19 V recommended | Guide callout 5; product page "5-24 VDC (12-19 VDC for best results)" |
| Speakers | 4 to 8 ohm | Guide |
| Output | Guide: "30W to 40W Peak Output 4 to 8 Ohm Speakers"; page: "2 x 50W @ 4 ohms" maximum | Guide, page |
| Inputs | 3.5 mm stereo jack or the 3-pin socket; a 30 cm (12 in) 3-pin female-to-female cable is supplied | Page |
| Reverse-polarity protection | Product page claims "Built-in reverse power supply protection and speaker output short-circuit protection". This is a sales-page statement only; the drawing and guide do not show or mention it. Treat as not proven. | Page |

---

## 6. Generic through-hole parts

Each sub-section names ONE real part and the datasheet its numbers were read from. Unbranded copies (KF128, 15EDG, "6x6 tact", etc.) usually follow the same drawings within a few tenths of a millimetre, but they are not the part measured here: check the seller's drawing before fixing a footprint.
Datasheets below are metric unless inches are shown.

### 6-L. 2.54 mm header strips (used for the Pico stack-up in section 1)

Sources (Wurth Elektronik WR-PHD, 20-pin single row, vertical THT):
- Socket strip 61302011821: https://www.we-online.com/components/products/datasheet/61302011821.pdf
- Pin strip 61302011121: https://www.we-online.com/components/products/datasheet/61302011121.pdf

| Item | Socket strip 61302011821 | Pin strip 61302011121 |
|---|---|---|
| Plastic body height above the board | 8.5 +/-0.15 | 2.54 **(derived: 11.54 overall - 6.0 above - 3.0 below)** |
| Body width | 2.5 +/-0.2 | 2.54 +/-0.15 |
| Body length, 20 pins | 51.3 +/-0.25 | 50.8 +/-0.35 |
| Pitch | 2.54 +/-0.05 | 2.54 +/-0.05 |
| First to last pin | 48.26 | 48.26 |
| Solder tail below the body | 3.1 +/-0.3 | 3.0 +/-0.2 |
| Mating pin above the body | (socket) | 6.0 +/-0.2, 0.64 square |
| Recommended hole | dia 1.02 +/-0.15 | dia 1.10 +/-0.15 |

Note: the 20-pin socket body (51.3) is 0.3 mm longer than the Pico board (51.0). The drawing does not give the socket's insertion depth; the stack-up in section 1 assumes the 6.0 mm pin goes fully home so the pin strip's plastic rests on the socket top (**NOT CONFIRMED**).

### 6a. DC barrel jack, 5.5 x 2.1 mm, right-angle, through-hole

Part read: **Wurth 694106301002** "WR-DC Power Jack Right Angled, THT" (datasheet rev 002.000, 2025-12-19):
https://www.we-online.com/components/products/datasheet/694106301002.pdf
The example part CUI PJ-102AH could NOT be read (HTTP 403 at sameskydevices.com and cuidevices.com, 404 at the distributor copy). Do not assume the two footprints are interchangeable: **NOT CONFIRMED**.

| Item | Value (mm) | How known |
|---|---|---|
| Mating plug | 5.5 +/-0.2 outside, 2.1 inside | "Recommended DC mate plug" drawing and table |
| Centre pin | dia 2.0 (+0 / -0.1) | Table |
| Opening | dia 6.4 +/-0.2 | Front view |
| Body width | 9.0 +/-0.3 | Front view |
| Body depth (front face to rear) | 14.5 +/-0.3 | Top view |
| Body height above the board | 10.7 +/-0.3 | Side view |
| Front flange (full rectangular section) depth | 3.5 +/-0.3 | Top view |
| **Plug axis height above the board** | **6.4 +/-0.3** | Front view (body underside to opening centre) |
| Terminal length below the body | 3.9 +/-0.3 | Side view |
| Centre pin tip set back from the front face | 1.3 +/-0.3 (cavity 9.2 +/-0.3 deep) | Section A-A |
| Rating | 5 A, 30 V DC, 30 milliohm max, 5000 mating cycles | Page 2 table |

Terminals (circuit diagram on the drawing): **1 = centre pin**, **2 = outer sleeve spring contact**, **3 = shunt (switch) contact that rests on 2 when no plug is in**.
Drawing note, quoted: "Do not use shunt terminal for power supply. Purpose of terminals 2 & 3 is only plug in / plug out detection". Read with the circuit diagram this means: power on 1 (pin) and 2 (sleeve); 3 only for plug detection or left unconnected. The note's wording is loose, so the sleeve = terminal 2 assignment rests on the circuit diagram.

Footprint ("Recommended Hole Pattern", three plated SLOTS, not round holes).
Viewing direction: TOP (component side), plug-entry face of the jack toward the BOTTOM of the page. Origin = point on the front face on the plug centreline. x to the right, y back into the board. That it is a top view was checked against the front view (terminal 3 is on the right when looking into the opening) and the first-angle view layout of the sheet.

| Terminal | Slot centre (x, y) | Slot (milled) | Copper pad | Slot long axis |
|---|---|---|---|---|
| 2 (sleeve) | (0, 7.7) | 2.8 x 0.7 | 3.8 x 1.7 | across (x) |
| 3 (shunt) | (+4.8, 10.55) | 0.7 x 2.8 | 1.7 x 3.8 | front-to-back (y) |
| 1 (centre pin) | (0, 13.5) | 3.2 x 0.7 | 4.2 x 1.7 | across (x) |

- Body outline on the board: x from -4.5 to +4.5 (9 wide, centred on the opening per the front view), y from 0 to 14.5. Terminal 3 sits just outside the right side wall (4.8 from the centreline). The outline drawn on the hole-pattern view is 4.2 left / 4.8 right of the centreline; allow 5.5 mm each side.
- Terminal tab widths 2.4 (terminal 2) and 2.8 (terminal 1), +/-0.3 (front view).
- **Overhang past the board edge: NOT on the drawing.** The drawing only references the jack's own front face (y = 0). The usual choice is board edge at y = 0 (flush); **NOT CONFIRMED** how far it may overhang.

### 6a-2. DC barrel jack, 5.5 x 2.5 mm, right-angle, through-hole (J7, UV OUT, revision B.5)

Part read: **Wurth 694108301002** "WR-DC Power Jack Right Angled, THT" (datasheet rev 002.000, 2025-12-19):
https://www.we-online.com/components/products/datasheet/694108301002.pdf
It is the 2.5 mm-pin member of the same family as J1's 694106301002 (6a). The two drawings were compared line by line.

| Item | Value (mm) | How known |
|---|---|---|
| Mating plug | 5.5 +/-0.2 outside, 2.5 inside (recommended plug ID 2.6, -0.1 / -0.0) | "Recommended DC mate plug" drawing and table |
| Centre pin | **dia 2.5 (+0 / -0.1)** (J1's is 2.0) | Table |
| Opening | dia 6.4 +/-0.2 | Front view |
| Body width / depth / height | 9.0 / 14.5 / 10.7, each +/-0.3 | Front, top and side views |
| Front flange depth | 3.5 +/-0.3 | Top view |
| **Plug axis height above the board** | **6.4 +/-0.3** | Front view |
| Terminal length below the body | 3.9 +/-0.3 | Side view |
| Centre pin tip set back from the front face | 1.3 +/-0.3 (cavity 9.2 +/-0.3 deep) | Section A-A |
| Terminal tab widths | 2.4 (terminal 2), 2.8 (terminal 1), 4.8 (terminal 3) +/-0.3 | Front view |
| Rating | 5 A, 30 V DC, 500 V AC for 1 min, 30 milliohm max, 100 megohm min insulation, 5000 mating cycles, -40 to +85 C, PA66 UL94 V-0 | Page 2 table |

**Hole pattern: identical to 6a** (three plated slots; terminal 2 at (0, 7.7) slot 2.8 x 0.7 pad 3.8 x 1.7; terminal 3 at (+4.8, 10.55) slot 0.7 x 2.8 pad 1.7 x 3.8; terminal 1 at (0, 13.5) slot 3.2 x 0.7 pad 4.2 x 1.7; same viewing direction and origin as 6a). Terminals as 6a: 1 = centre pin, 2 = sleeve, 3 = shunt; the same "Do not use shunt terminal for power supply" note is printed. So the board reuses J1's footprint geometry under its own name, `BarrelJack_Wuerth_694108301002`.

The only differences from 6a are the 2.5 mm centre pin and the 2.5 mm plug. That is the point of choosing it for UV OUT: a 5.5 x 2.1 mm plug (the 12 V adapter's) has a 2.1 mm hole and cannot go over a 2.5 mm pin, so the supply cannot be pushed into UV OUT by mistake. (The other way round, a 5.5 x 2.5 plug on J1's 2.0 mm pin, is not blocked: it goes in and contacts loosely.)

Use on this board: terminal 1 (centre) = UV_LIGHT_P, terminal 2 (sleeve) = UV_LIGHT_N, the switched minus from Q2 (NOT ground), terminal 3 not connected. Same NOT CONFIRMED items as 6a: board-edge overhang not on the drawing (placed flush, like J1); sleeve = terminal 2 rests on the circuit diagram.

### 6b. Screw terminal block, 5.08 mm pitch, 2-pin and 4-pin

Parts: **Phoenix Contact MKDS 1,5/ 2-5,08 (order no. 1715721)** and **MKDS 1,5/ 4-5,08 (order no. 1715747)**.
Source read: Phoenix Contact's own datasheet for 1715721 (German, generated 27.10.2025, dimension drawing on page 6), copy hosted by RS: https://docs.rs-online.com/8423/A700000014777249.pdf
(Phoenix's own address returned HTTP 403: https://www.phoenixcontact.com/us/products/1715721/pdf)
The 4-pin order number 1715747 was seen only as a Phoenix product-page title in search results (https://phoenixcontact.com/product/1715747), and its datasheet was not read: its width below is worked out from the 2-pin drawing's formula.

| Item | Value (mm) | How known |
|---|---|---|
| Pitch | 5.08 | Text "Rastermass 5,08 mm" |
| Body depth, front to back [l] | 9.8 | Table and drawing |
| Body width [w], 2-pin | 10.16 | Table |
| Body width, n pins | n x 5.08 (drawing: "a + 5,08", a = first-to-last pin) | Drawing |
| Body width, 4-pin | 20.32 **(derived)** | 4 x 5.08 |
| End pin centre to body end | 2.54 | Drawing "2,5 (2,54)" |
| Height above the board | 13.8 | Table "Bauhoehe", drawing |
| Height including pins [h] | 17.3 | Table (13.8 + 3.5) |
| Pin length below the board face | 3.5 | Table, drawing |
| Pin section | 0.9 x 0.9 | Table |
| Recommended hole | dia 1.3 | Table "Bohrlochdurchmesser" |
| Pin row position | 4.6 from the wire-entry face, so 5.2 from the sloped back **(derived 9.8 - 4.6)** | Drawing section view. The 4.6 is measured from the face with the small step and the wall opening, which is the face shown with the wire windows in the front view; the drawing does not label it in words |
| Wire-entry opening above the board | opening spans about 2.3 to 5.1, centre about 3.7 **(estimate scaled from the section view; NOT CONFIRMED)** | not dimensioned |
| Screws | on top, vertical | Drawing |
| Rating | 17.5 A, 400 V (III/2); wire 0.14 to 2.5 mm2 solid, 0.14 to 1.5 mm2 stranded; strip 7 mm | Table |

Blocks of this family slot together side by side, so a 6-way row can be 2 + 4 at an unbroken 5.08 pitch. Generic KF128 / DG128 5.08 mm blocks were NOT read; a Wurth 5.00 mm block (691137710002, series 1377) was read by mistake and is not the same pitch: over 4 pins the 0.08 difference adds up to 0.24 mm.

### 6c. Pluggable terminal block, 3.81 mm pitch: right-angle (horizontal) header plus plug, 3-pin and 4-pin

Parts read (Wurth WR-TBL; the Phoenix MC 1,5/x-G-3,81 pages returned HTTP 403):
- Header, horizontal, THT, series 322: **691322310003** (3-pin), **691322310004** (4-pin)
  https://www.we-online.com/components/products/datasheet/691322310003.pdf
  https://www.we-online.com/components/products/datasheet/691322310004.pdf
- Plug with screws, series 361 "3.81 mm vertical cable entry plug": **691361300003** (3-pin), 691361300004 (4-pin; the drawing is one sheet for "691 361 300 0xx")
  https://www.we-online.com/components/products/datasheet/691361300003.pdf

Header:

| Item | 3-pin | 4-pin | How known |
|---|---|---|---|
| Pitch | 3.81 +/-0.1 | 3.81 +/-0.1 | Drawing |
| Body length L | 12.62 +/-0.15 | 16.43 +/-0.15 | Each datasheet's table |
| First to last pin | 7.62 | 11.43 | Table |
| End pin centre to body end | 2.5 +/-0.1 | 2.5 +/-0.1 | Drawing; check (12.62 - 7.62)/2 = 2.5 |
| Body height above the board | 7.2 +/-0.3 | same | Side view |
| Body depth, mating face to rear | 9.2 +/-0.3 | same | Drawing |
| Pin row position | 8.0 +/-0.3 behind the mating (open) face, so 1.2 from the rear **(derived)** | same | Side view |
| Pin | 0.8 square, 3.5 +/-0.3 below the body | same | Drawing |
| Recommended hole | dia 1.4 +/-0.1 | same | PCB layout |
| Rating | 10 A (UL) / 10.5 A (VDE), 300 V AC | same | Table |

Header orientation: in the PCB layout (component-side view) the body outline reaches about 1.2 mm to one side of the hole row and 8 mm to the other; the 8 mm side is the open face the plug enters. With that open face toward the bottom of the page, the hole marked "1" is at the LEFT.

Plug:

| Item | Value (mm) | How known |
|---|---|---|
| Pitch | 3.81 | Drawing |
| Width | N x 3.81: 11.43 (3-pin), 15.24 (4-pin) | Drawing "N x 3.81" |
| Height | 11.1 | Drawing |
| Total depth along the plug-in direction | 15.8 | Drawing |
| Nose that enters the header | 6.8 long, 6.2 high, flush with the plug's underside | Drawing |
| Wire entry | on the face opposite the nose (wire leaves in line with the plug-in direction); screws on the top face | Section view |
| Screw / wire | M2, 0.34 Nm; 26 to 16 AWG (0.129 to 1.31 mm2); strip 6 to 7 mm | Drawing text |

Mated size (worked out, not on either drawing):
- Plug sticks out **9.0 mm in front of the header's open face (derived: 15.8 - 6.8)**; header rear to plug rear = 18.2 mm (derived: 9.2 + 9.0). Add room for the wires.
- Top of the plug above the board: about 11.6 **(estimate: 11.1 plus about 0.5 header floor; NOT CONFIRMED)**. Allow 12.5.
- The two datasheets do not name each other as mating parts. The dimensions fit (plug 11.43 x 6.2 nose into a 12.62 x 7.2 header body, same series family and ratings), but the pairing is **NOT CONFIRMED** from the datasheet text.

### 6d. JST XH headers B2B-XH-A and B3B-XH-A (top entry)

Source: JST XH connector catalogue: https://www.jst-mfg.com/product/pdf/eng/eXH.pdf

**The XH pitch is 2.50 mm, not 2.54 mm.**

| Item | B2B-XH-A | B3B-XH-A | How known |
|---|---|---|---|
| Circuits | 2 | 3 | Table |
| Pitch | 2.5 | 2.5 | Drawing |
| First to last pin (A) | 2.5 | 5.0 | Table |
| Body length (B) | 7.4 | 9.9 | Table (B = A + 4.9, so end pin is 2.45 from each end) |
| Body depth | 5.75 | 5.75 | Drawing |
| Body height above the board | 7.0 | 7.0 | Drawing |
| Height with the wire housing plugged in | (9.8) | (9.8) | Assembly layout drawing |
| Post | 0.64 square, (3.4) below the body | same | Drawing |
| Pin row position in the body | (2.35) from one long face, so 3.4 from the other | same | Side view |
| Recommended hole | dia 1.0 +/-0.05 | dia 0.9 +0.1/-0 | PC board layout |
| Hole pitch tolerance | 2.5 +/-0.05, non-accumulating | same | Note 2 |

Pin 1 ("No. 1 circuit"), read from the labelled drawings:
- Looking at the long face that has the two vertical slots and the raised "JST" lettering, pins pointing DOWN: **No. 1 circuit is the RIGHT-hand pin.**
- PC board layout "viewed from the connector mounting surface" (top view): No. 1 circuit is the right-most hole. The optional locating boss (B2B-XH-AM / B3B-XH-AM only) is 1.6 mm further right and 2.0 mm off the row, hole dia 1.1 (+0.2/-0).
- Which side of the row the slotted face is on: the slotted/lettered face is the one 2.35 mm from the pin row, and the boss is on the other side **(derived: the front view, side view and board layout only agree with each other that way; the catalogue does not label it; check on a real part)**.
- The catalogue drawing shows no separate pin-1 mark on the header; pin 1 is identified only by its position relative to the slotted face.

### 6e. TO-220 upright: IRF4905 and IRLZ44N

Sources (Infineon):
- IRF4905PbF, rev 2.2: https://www.infineon.com/dgdl/irf4905pbf.pdf?fileId=5546d462533600a4015355e32165197c
- IRLZ44NPbF, rev 2.1: https://www.infineon.com/dgdl/irlz44npbf.pdf?fileId=5546d462533600a40153567217c32725

Pin order, BOTH parts. Viewing direction: FRONT (the black plastic face with the printing; metal tab at the back), pins pointing DOWN, left to right:

**1 = Gate, 2 = Drain, 3 = Source. The metal tab is connected to Drain (pin 2).**

How known: page 1 of each datasheet has a picture of the package from the printed front with the pins numbered 1, 2, 3 left to right and the tab labelled, beside a symbol labelled "Gate Pin 1", "Drain Pin 2, tab", "Source Pin 3". The package outline drawing numbers the pins the same way.
- IRF4905: P-channel, -55 V, 0.02 ohm, -74 A. IRLZ44N: N-channel, 55 V, 0.022 ohm, 47 A, logic-level gate.
- Because the tab is Drain on both, the tabs of two such parts must not touch each other or a shared heat sink unless both drains are the same net.

Package PG-TO220-3-U05 (same outline table in both datasheets), mm, min to max:

| Symbol | Meaning | Value (mm) |
|---|---|---|
| E | Width | 9.65 to 10.67 |
| A | Thickness, tab back face to plastic front | 3.56 to 4.83 |
| A1 | Tab thickness | 1.14 to 1.40 |
| A2 | Lead centre plane from the tab back face | 2.03 to 2.92 |
| D | Height of body plus tab (plastic underside to tab top) | 14.22 to 16.51 |
| D1 | Plastic body height | 8.38 to 9.20 |
| H | Tab height above the plastic | 5.84 to 6.86 |
| e | Lead pitch | 2.54 |
| b | Lead width (thin part) | 0.38 to 1.01 |
| b1 | Lead width (wide shoulder next to the body) | 1.14 to 1.78 |
| c | Lead thickness | 0.36 to 0.61 |
| L | Lead length below the plastic | 12.70 to 14.73 |
| L1 | Length of the wide shoulder | 3.56 to 4.06 |
| dia P | Tab hole | 3.54 to 4.08 |
| Q | Tab hole position, drawn at the top of the tab (hole centre below the tab's top edge, as I read the drawing) | 2.54 to 3.42 |

- Height above the board when pushed down onto the lead shoulders: D + L1 = **17.8 to 20.6 (derived)**. Allow 21.
- Suggested hole: 1.3 mm **(my suggestion: the lead's 1.01 x 0.61 maximum section has a 1.18 diagonal)**.
- Board area: 10.7 wide x 4.9 deep, with the lead row 2.0 to 2.9 from the tab (back) face.

### 6f. DIP-14 socket, 6 x 6 mm tactile switch, 4-position DIP switch

**DIP-14 socket.** Part read: Assmann WSW **A 14-LC-TT** (dual-leaf, tin), drawing ASS 0810 CO rev 04:
https://www.assmann-wsw.com/fileadmin/datasheets/ASS_0810_CO.pdf

| Item | Value (mm) | Inches |
|---|---|---|
| Body length (A, 14-pin) | 17.78 +/-0.20 | 0.700 |
| First to last pin (B, 14-pin) | 15.24 +/-0.20 | 0.600 |
| Body width | 10.16 +/-0.20 | 0.400 |
| Row spacing | 7.62 +/-0.20 | 0.300 |
| Pitch | 2.54 +/-0.1 | 0.100 |
| Height above the board (to the socket top, including stand-off feet) | 5.10 +/-0.15 (body alone 4.75 +/-0.15) | 0.201 |
| Tail length below | 3.15 +/-0.30 | 0.124 |
| Tail section | 0.58 +/-0.03 x 0.35 +/-0.08 | |
| Recommended hole | dia 1.0 | 0.039 |
| Rating | 1 A per contact | |

The pin-1 end is marked by the half-round notch in one end of the frame (top view on the drawing).
The chip that goes in it (TI PDIP "N" package, from the SN74AHCT125 datasheet): body 18.92 to 19.69 long (0.745 to 0.775 in), 6.10 to 6.60 wide (0.240 to 0.260 in), up to 5.08 (0.200 in) above its seating plane, 10.92 (0.430 in) maximum across the leads. Note the chip body can be up to 1.9 mm LONGER than the socket (0.95 mm overhang at each end). Socket plus chip: up to about 10.2 mm above the board **(derived: 5.10 + 5.08, upper bound)**.

**6 x 6 mm tactile switch.** Part read: Omron **B3F-1000** (flat plunger, 4.3 mm high, 0.98 N), datasheet "B3F":
https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3f.pdf

| Item | Value (mm) |
|---|---|
| Body | 6.0 +/-0.2 x 6.0 +/-0.2 |
| Body height above the board | 3.4 |
| Plunger top above the board | 4.3 +/-0.2 (B3F-1000/1002/1005/1006); 5.0 +/-0.2 for B3F-102x; the table also lists 7.0, 7.3 and 9.5 mm plunger variants |
| Plunger | dia 3.5 |
| Board holes ("PCB Processing Dimensions, Top View", for 1.6 mm board) | four, dia 1.0 +/-0.1, on a **6.5 +/-0.1 x 4.5 +/-0.1** rectangle |
| Terminals | 0.7 wide x 0.3 thick, 3.5 below the body; they leave the body on the two sides that are 6.5 apart |

Terminal arrangement (datasheet diagram "Terminal Arrangement / Internal Connections (Top View)"): terminals 4 (top-left), 3 (top-right), 2 (bottom-left), 1 (bottom-right). **4 and 3 are joined inside; 2 and 1 are joined inside; the switch closes between the 4-3 pair and the 2-1 pair.** In hole terms: the two holes 6.5 mm apart (same row) are always connected; the contact is made between the two rows that are 4.5 mm apart. Wiring to two diagonally opposite holes always works.

**4-position DIP switch.** Part read: Wurth **418117270904** "WS-DITV Compact THT Dip Switch", raised actuator, 2.54 mm, 4 poles:
https://www.we-online.com/components/products/datasheet/418117270904.pdf

| Item | Value (mm) |
|---|---|
| Body length L (4 poles) | 11.16 +/-0.2 |
| Body width | 9.9 +/-0.1 |
| Body height above the board | 5.3 (5.7 including stand-off feet) |
| Actuator above the body | 1.15 +/-0.1 (so about 6.85 above the board **(derived)**) |
| Actuator | 1.3 wide, 1.6 long, travel 2.0 |
| Pins | 2 rows x 4, pitch 2.54, rows 7.62 apart (same footprint as a DIP-8 chip), 0.6 wide x 0.2 thick, 3.7 +/-0.2 below the body |
| Recommended hole | dia 0.8 |
| Rating | switching 25 mA at 24 V DC; carrying 100 mA at 50 V DC |

Each pole connects the two pins directly opposite each other across the 7.62 mm gap (schematic on the datasheet). Top marking: "ON" along one long edge, numbers 1 to 4 along the other; a lever pushed toward the "ON" edge is closed.

### 6g. Radial electrolytic capacitors

Sources:
- Panasonic FR series (EEU-FR): https://industrial.panasonic.com/cdbs/www-data/pdf/RDF0000/ABA0000C1259.pdf
- Nichicon UVR series: https://www.nichicon.co.jp/english/series_items/catalog_pdf/e-uvr.pdf

| Value | Part number | Diameter x height (mm) | Lead spacing (mm) | Lead dia (mm) |
|---|---|---|---|---|
| 470 uF 35 V | Panasonic EEUFR1V471 | 10.0 x 16.0 | 5.0 | 0.6 |
| 470 uF 35 V (slim) | Panasonic EEUFR1V471L | 8.0 x 20.0 | 3.5 | 0.6 |
| 470 uF 35 V | Nichicon UVR1V471MPD (NOT for C1 since 2026-12-17: rated about 650 mA ripple; C1 needs at least 1.5 A rms with the UV dimming at 25 kHz, see order/parts_to_buy.csv) | 10 x 16 | 5.0 | 0.6 |
| 1000 uF 10 V | Panasonic EEUFR1A102 | 10.0 x 16.0 | 5.0 | 0.6 |
| 1000 uF 10 V (slim) | Panasonic EEUFR1A102L | 8.0 x 15.0 | 3.5 | 0.6 |
| 1000 uF 10 V | Nichicon UVR1A102MPD | 10 x 12.5 | 5.0 | 0.6 |

Tolerances: Panasonic diameter +/-0.5, height +/-1.5 (up to 16 long) or +/-2.0 (20 and longer), lead spacing +/-0.5. Nichicon diameter +0.5 maximum. So a "10 x 16" can is up to 10.5 across and 17.5 tall. A 5.0 mm spacing with 0.8 to 0.9 mm holes suits all the 10 mm cans **(hole size is my suggestion)**.

### 6h. Bourns MF-R300 resettable fuse

Source: Bourns MF-R series datasheet: https://www.bourns.com/docs/Product-Datasheets/mfr.pdf

| Item | Value | Inches |
|---|---|---|
| Hold current at 23 C | 3.00 A | |
| Trip current at 23 C | 6.00 A | |
| Maximum voltage | **30 V** | |
| Maximum fault current | 40 A | |
| Minimum resistance | 0.020 ohm | |
| Maximum time to trip | 10.8 s at 15.0 A | |
| Tripped power dissipation | 2.00 W | |
| Body width (A) | 12.0 mm max | 0.472 |
| Body height (B) | 18.3 mm max | 0.720 |
| **Lead spacing (C)** | **5.1 +/-0.7 mm** | 0.201 |
| Lead length (D) | 7.6 mm min | 0.299 |
| Body thickness (E) | 3.0 mm max | 0.118 |
| Lead diameter | 0.81 mm | 0.032 |

Hold / trip current against ambient temperature (table in the datasheet): 0 C 3.45 / 6.90 A; 23 C 3.00 / 6.00; 40 C 2.49 / 4.98; 50 C 2.31 / 4.62; 60 C 2.04 / 4.08; 70 C 1.83 / 3.66; 85 C 1.56 / 3.12.
The rating is exactly 30 V, not below it, so no substitute was looked up. It has no margin above 30 V: fine on 12 V or 24 V, not on anything higher. Inside a warm case (50 C) it only holds 2.3 A.

### 6i. Diodes

Sources (Vishay):
- 1N5817 to 1N5819 (DO-41): https://www.vishay.com/docs/88525/1n5817.pdf
- SB520 to SB560 (DO-201AD): https://www.vishay.com/docs/88721/sb520.pdf
- BZX55 series (DO-35): https://www.vishay.com/docs/85604/bzx55.pdf

| Part | Package | Body length (mm) | Body dia (mm) | Lead dia (mm) | Lead length | Suggested pad spacing, laid flat (my suggestion) | Suggested hole (my suggestion) |
|---|---|---|---|---|---|---|---|
| 1N5819 (1 A, 40 V Schottky) | DO-41 (DO-204AL) | 4.1 to 5.2 (0.160 to 0.205 in) | 2.0 to 2.7 (0.080 to 0.107 in) | 0.71 to 0.86 (0.028 to 0.034 in) | 25.4 min | 10.16 (0.4 in) | 1.0 to 1.1 |
| SB560 (5 A, 60 V Schottky) | DO-201AD | 7.2 to 9.5 (0.285 to 0.375 in) | 4.8 to 5.3 (0.190 to 0.210 in) | 1.22 to 1.32 (0.048 to 0.052 in) | 25.4 min | 15.24 (0.6 in) | 1.5 to 1.6 |
| BZX55C12 (12 V, 500 mW zener) | DO-35 (DO-204AH) | 3.1 to 3.9 | 1.3 to 1.7 | 0.4 to 0.6 | 26 min | 7.62 (0.3 in) | 0.8 |

Cathode marking, all three: the printed band is at the CATHODE end (Vishay: "color band denotes the cathode end" for the Schottkys; "Cathode Identification" band on the BZX55 drawing). For the zener the cathode (banded end) goes to the more positive side when it is used as a clamp.
BZX55C12: Vz 11.4 to 12.7 V (nominal 12 V) at 5 mA test current.
The 1N5242B was NOT read; only the BZX55C12 figures above are confirmed.

### 6j. 74AHCT125 quad buffer, DIP-14

Source: Texas Instruments SN74AHCT125 datasheet, SCLS264R (revised February 2024): https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf
The datasheet lists the N (PDIP, 14-pin) package: orderable SN74AHCT125N.

Viewing direction: TOP view, notch (pin 1 end) at the top. Pins 1 to 7 run down the LEFT side, pins 8 to 14 run UP the right side (pin 14 is opposite pin 1). How known: TI pin-configuration figure and pin-function table.

| Left pin | Name | | Right pin | Name |
|---|---|---|---|---|
| 1 | 1OE (active low) | | 14 | VCC |
| 2 | 1A | | 13 | 4OE (active low) |
| 3 | 1Y | | 12 | 4A |
| 4 | 2OE (active low) | | 11 | 4Y |
| 5 | 2A | | 10 | 3OE (active low) |
| 6 | 2Y | | 9 | 3A |
| 7 | GND | | 8 | 3Y |

| Buffer | /OE pin | A (input) pin | Y (output) pin |
|---|---|---|---|
| 1 | 1 | 2 | 3 |
| 2 | 4 | 5 | 6 |
| 3 | 10 | 9 | 8 |
| 4 | 13 | 12 | 11 |

- /OE low = output follows A; /OE high = output high-impedance. Tie /OE to GND to enable permanently.
- Supply 4.5 to 5.5 V. **VIH minimum 2 V**, VIL maximum 0.8 V over that range, so a 3.3 V logic output drives it directly.
- Rated output current (recommended operating conditions): IOH -8 mA, IOL 8 mA. Absolute maximum: +/-25 mA continuous per output, +/-50 mA through VCC or GND.
- Unused inputs must be tied to VCC or GND (TI recommendation for CMOS inputs).

### 6k. 7-LED WS2812B ring ("Jewel", about 23 mm). This part VARIES BETWEEN MAKERS

**Adafruit NeoPixel Jewel 7, product 2226 (the reference design).**
Sources:
- Product page: https://www.adafruit.com/product/2226 ("Diameter: 23mm / 0.9 in", "Thickness: 2mm / 0.1 in", "round PCB with mounting holes", 5 VDC)
- Top photo with silkscreen: https://cdn-shop.adafruit.com/970x728/2226-07.jpg ; back photo with labels: https://cdn-shop.adafruit.com/970x728/2226-06.jpg
- Fabrication print (inches): https://cdn-learn.adafruit.com/assets/assets/000/034/242/original/leds_fabprint.png (linked from https://learn.adafruit.com/adafruit-neopixel-uberguide/downloads)
- EagleCAD board file "Adafruit NeoJewel 7.brd": https://github.com/adafruit/Adafruit-NeoPixel-Jewel-7

| Item | Value (mm) | Inches | How known |
|---|---|---|---|
| Board | round, dia 23.0 | 0.9 (fab print, rounded) | .brd outline circle radius 11.5004; product page 23 mm |
| Mounting holes | **2**, dia 2.2, on a diameter | 0.087 | .brd holes at (+9.5, 0) and (-9.5, 0), drill 2.2; both photos show two holes |
| Mounting hole spacing | 19.0 | 0.75 (fab print, rounded) | .brd; fab print "0.75" |
| Solder pads | **5** plated holes, drill 1.016, copper dia 1.778 | 0.040 / 0.070 | .brd package 1X01-CLEANBIG |
| LEDs | 1 in the centre, 6 on a circle of about 16.0 diameter | 0.63 | Fab print "0.63"; .brd LED centres 8.0 from the middle |
| Overall thickness | page says 2 mm / 0.1 in (its own two numbers disagree: 0.1 in is 2.54 mm) | | **NOT CONFIRMED** |

Pad positions. Viewing direction: TOP (LED side), the two mounting holes on the horizontal axis (left and right). Origin = board centre, x right, y UP (EagleCAD frame):

| Pad | Silkscreen (LED side / back) | x | y | Where |
|---|---|---|---|---|
| Data out | OUT / "Data Out" | -2.30 | +4.00 | upper-left |
| GND | GND / "GND" | +2.30 | +4.20 | upper-right |
| GND | GND / "GND" | +4.21 | -0.11 | right, on the mounting-hole axis |
| 5 V | PWR / "5V DC Power" | +2.04 | -4.14 | lower-right |
| Data in | IN / "Data Input" | -2.04 | -3.96 | lower-left |

How known: which pad is which was confirmed three ways that agree: the fab print (top view, labels OUT, GND, IN, PWR), the top photo, and the back photo where every pad has its own printed label. The exact coordinates come from the .brd file, whose XML was read through the fetch tool in two pieces; they were cross-checked only against the fab print's 0.9 / 0.75 / 0.63 in figures and the pad quadrants, so treat the decimals as good to about 0.1 mm. The pads are NOT on a 2.54 mm grid.
Signal chain in the .brd: Data-in pad, 470 ohm, centre LED, then the six outer LEDs, then the Data-out pad. Four 1 uF capacitors and the one 470 ohm resistor are on the LED side (the top photo shows a resistor marked "471").
The repository also holds "Adafruit NeoJewel 7 SK6812.brd" (the product may ship with either LED type). That file was NOT read: **NOT CONFIRMED** that its holes and pads are in the same places, although the 2023 product photos used above match the layout in the table.

**Other makers (for comparison).**
- Soldered "Smart LED WS2812B Ring7" (333055): https://docs.soldered.com/ws2812b/hardware/ says "Diameter of 23mm (0.9 inch)". Its pinout drawing (https://docs.soldered.com/assets/images/ring7_pinout-35ed1c51fd6675bf20a0d17bc3556754.jpg) shows **four** pads in a 2 x 2 group on the labelled side: GND and VCC in one row, DOUT and DIN in the other, and **no mounting holes** are drawn. Different from the Adafruit board in both pad count and mounting.
- Generic listing, DIYmall "WS2812B RGB LED Rings (7 Bits)" instruction manual (https://manuals.plus/asin/B0B2D6JDVJ.pdf): states a diameter of 23 mm (0.9 in) and names the connections Data Out, Data Input, 5V DC Power and GND (and "IN, PWR, GND" pads). No dimensioned drawing, no hole positions, no pad coordinates: **NOT CONFIRMED** for any generic ring.
- Other generic listings could not be opened (HTTP 403). Search-result summaries of them, unverified, describe one ring as 22 mm with "four fixation holes and four solder pads" and another as having two mounting holes.

Conclusion for the board and case: only the outside diameter (about 23 mm, one listing 22 mm) is common. Pad count (4 or 5), pad positions and mounting holes (none, 2 or 4) differ by maker. Do not put a fixed through-board footprint for a generic ring on the board; wire it with three leads (5 V, GND, DIN) and hold it in the case by its rim, or measure the actual rings first.

### 6m. BAT85 small-signal Schottky diode (DO-35, axial)

Source: Vishay "BAT85S, Small Signal Schottky Diode", document number 85513, Rev. 2.2, 07-Nov-2024, 3 pages: https://www.vishay.com/docs/85513/bat85s.pdf
Vishay's part name and type marking are "BAT85S" (ordering codes BAT85S-TR and BAT85S-TAP). The Nexperia BAT85 (SOD27) datasheet could NOT be opened (HTTP 403 at https://assets.nexperia.com/documents/data-sheet/BAT85.pdf and at the product page), so every figure below is Vishay's. **NOT CONFIRMED** that a Nexperia BAT85 has the same limits.

Package. Page 2, drawing "PACKAGE DIMENSIONS in millimeters (inches): DO-35 (DO-204AH)" (drawing Rev. 6, 19 December 2011), read from the rendered drawing; page 1 "MECHANICAL DATA" for case, weight and band colour.

| Item | mm | inches | How known |
|---|---|---|---|
| Case | DO-35 (DO-204AH), axial leads, weight approx. 125 mg | | page 1 |
| Body length | 3.1 min, 3.9 max | 0.120, 0.154 | drawing |
| Body diameter | 1.3 and 1.7 (printed as a pair with no min/max words; read as min and max) | 0.050, 0.067 | drawing |
| Lead diameter | 0.4 min, 0.6 max | 0.015, 0.024 | drawing |
| Lead length, each side of the body | 26 min | 1.024 min | drawing |
| Cathode marking | a band round the body at one end, pointed out as "Cathode Identification"; band colour black | | drawing; page 1 |

The datasheet gives no hole size and no bending pitch. For the board, the same footprint as the DO-35 zener in 6i fits (7.62 mm pad spacing, 0.8 mm hole); that footprint is my suggestion, not a datasheet figure.

Limits. Page 1, table "ABSOLUTE MAXIMUM RATINGS (Tamb = 25 C)" and "THERMAL CHARACTERISTICS":

| Parameter | Value | Condition printed |
|---|---|---|
| Reverse voltage VR | **30 V** | |
| Forward continuous current IF | **200 mA** | |
| Average forward current IFAV | 200 mA | PCB mounting, l = 4 mm, VRWM = 25 V, Tamb = 50 C |
| Repetitive peak forward current IFRM | 300 mA | tp < 1 s |
| Peak forward surge current IFSM | 5 A | tp <= 10 ms |
| Junction temperature Tj | 125 C | |
| Storage temperature | -65 to +150 C | |
| Thermal resistance junction to ambient | 350 K/W | l = 4 mm, TL constant |

Forward voltage and leakage. Page 1, table "ELECTRICAL CHARACTERISTICS (Tamb = 25 C)". The table gives MAXIMUM values only (no minimum, no typical column entries):

| Forward current IF | Forward voltage VF, maximum |
|---|---|
| 0.1 mA | **240 mV** |
| 1 mA | **320 mV** |
| 10 mA | **400 mV** |
| 30 mA | **500 mV** |
| 100 mA | 800 mV |

- Reverse current IR: **maximum 2 uA at VR = 25 V, Tamb = 25 C** (the sheet's row label is misprinted "Reserve current"). This is the ONLY maximum leakage figure in the datasheet.
- Diode capacitance: maximum 10 pF at VR = 1 V, 1 MHz. Reverse recovery time: maximum 5 ns.

Leakage at higher temperature. There is no table figure. Page 2, Fig. 2 "Typical Reverse Leakage Current vs. Reverse Voltage" (log scale, one curve each for Tj = 25, 50, 75, 100, 125 C). The values below are CURVE READINGS of TYPICAL leakage, taken by me from pixel positions on a rendered copy of the figure, good to about +/-15 %:

| Tj | Typical IR at VR = 3 V (curve reading) |
|---|---|
| 25 C | about 0.055 uA |
| 50 C | about 0.4 uA |
| 75 C | about 2.3 uA |
| 100 C | about 9.5 uA |
| 125 C | about 37 uA |

- **At 3 V and 60 C: about 0.8 uA typical.** The datasheet has no 60 C curve; this is my interpolation (on the log scale) between the 50 C and 75 C curves.
- The same figure reads about 0.18 uA typical at 25 V, 25 C, where the table guarantees 2 uA maximum, so the guaranteed maximum is about 11 times the typical curve. Applying that ratio at 3 V, 60 C gives roughly 9 uA as a worst-case allowance. That is my extrapolation, **NOT a datasheet figure**: the datasheet gives no maximum leakage above 25 C.
- On the curves the leakage grows by a factor of about 4 to 7 for every 25 C.
- The curves are against junction temperature; at microamp currents the junction is at ambient temperature (my remark).
- Fig. 3 "Typical Reverse Current vs. Junction Temperature" (at VR = VRRM) is on the same page; it was not read off.

---

## 7. Raspberry Pi RP2040 pin limits (the chip on the Pico)

Source: "RP2040 Datasheet", Release 13 (build date printed in the colophon as 19/11/2026), 615 PDF pages:
https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf (redirects to https://pip.raspberrypi.com/documents/RP-008371-DS-rp2040-datasheet.pdf and then to https://pip-assets.raspberrypi.com/categories/814-rp2040/documents/RP-008371-DS-2-rp2040-datasheet.pdf)
Read as extracted text. Page numbers are the ones printed at the foot of the page (PDF page = printed page + 1).

Absolute maximum ratings: section 5.5.3.1, Table 643 "Absolute maximum ratings for digital IO (Standard and Fault Tolerant)", pages 590 to 591.

| Parameter | Symbol | Minimum | Maximum |
|---|---|---|---|
| I/O supply voltage | IOVDD | -0.5 V | 3.63 V |
| **Voltage at IO** | VPIN | -0.5 V | **IOVDD + 0.5 V** |
| Junction temperature | | -40 C | 125 C |
| Storage temperature | | | 150 C |

- One row covers both pin types. With IOVDD at 3.3 V the limit on any IO pin is 3.8 V (my arithmetic). **The RP2040 is not 5 V tolerant**: nothing in the tables allows more than IOVDD + 0.5 V.
- With IOVDD at 0 V (board unpowered) the same row reads 0.5 V. Against that, the pin-types table (Table 635, page 588) describes the "Fault Tolerant" (FT) pins as ones where very little current flows into the pin while it is below 3.63 V and IOVDD is 0 V. The datasheet does not reconcile the two statements: **NOT CONFIRMED** whether an FT pin may be held at 3.3 V while the chip is unpowered without exceeding a rating.
- ESD, Table 644, page 591: human body model 2 kV (4 kV on the Digital (FT) pins), charged device model 500 V. Ambient temperature, Table 645: -40 to 85 C.

IO characteristics: section 5.5.3.4, Table 646 "Digital IO characteristics - Standard and FT unless otherwise stated", pages 591 to 592. Rows for IOVDD = 3.3 V:

| Parameter | Symbol | Minimum | Maximum | Comment printed |
|---|---|---|---|---|
| Pin input leakage current | IIN | | **1 uA** | |
| Input voltage high | VIH | **2 V** | IOVDD + 0.3 V | |
| Input voltage low | VIL | -0.3 V | **0.8 V** | |
| Input hysteresis | VHYS | 0.2 V | | Schmitt trigger enabled |
| Output voltage high | VOH | 2.62 V | IOVDD | IOH = 2, 4, 8 or 12 mA depending on setting |
| Output voltage low | VOL | 0 V | 0.5 V | IOL = 2, 4, 8 or 12 mA depending on setting |
| **Pull-up resistance** | RPU | **50 kohm** | **80 kohm** | |
| **Pull-down resistance** | RPD | **50 kohm** | **80 kohm** | |
| **Maximum total IOVDD current** | IIOVDD_MAX | | **50 mA** | sum of all current sourced by GPIO and QSPI pins |
| **Maximum total VSS current due to IO** | IIOVSS_MAX | | **50 mA** | sum of all current sunk into GPIO and QSPI pins |

- The table has no separate per-pin maximum current row; the per-pin figure is the drive-strength setting (2, 4, 8 or 12 mA; default 4 mA per Table 635).
- Which pins are which (Table 636, GPIO pins, pages 588 to 589): GPIO0 to GPIO25 are "Digital IO (FT)"; GPIO26 to GPIO29 (ADC0 to ADC3) are "Digital IO / Analogue" (standard digital plus ADC input, power domain IOVDD / ADC_AVDD). SWCLK and RUN are "Digital In (FT)" (pin tables on pages 589 and 590).
- ADC pins (section 4.9, ADC and Temperature Sensor): the maximum ADC input voltage is set by IOVDD, and voltages above IOVDD cause leakage through the ESD protection diodes.

---

## 8. Raspberry Pi RP2350 (the chip on the Pico 2): pin limits, 5 V tolerance, erratum RP2350-E9

Sources:
- (a) "RP2350 Datasheet", build-date 2025-07-29, build-version d126e9e-clean, 1380 PDF pages. **Raspberry Pi's own current file could not be read**: https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf redirects to https://pip.raspberrypi.com/documents/RP-008373-DS-rp2350-datasheet.pdf and then to https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-008373-DS-4-rp2350-datasheet.pdf, which is over the fetch tool's 10 MB limit. The copy read is the same Raspberry Pi document as hosted by a distributor: https://www.electrokit.com/upload/rp2350-datasheet.pdf . Its build date is the day the A4 stepping was announced. **NOT CONFIRMED** that the current official revision (file name "DS-4") carries the same figures. Read as extracted text plus a render of the erratum's graphs. Page numbers are the ones printed at the foot of the page (PDF page = printed page + 1).
- (b) Raspberry Pi "PCN 28 - A4 stepping" (RP2350), Release 2, 29 Jul 2025: https://pip-assets.raspberrypi.com/categories/1263-pcn/documents/RP-008771-CC-2-RP235x%20A4%20stepping%20PCN.pdf (listed at https://pip.raspberrypi.com/categories/1263-pcn)
- (c) Raspberry Pi "PCN 32 - Products moving to RP2350 A4 silicon stepping" (Pico 2), Release 1, 21 Jul 2025: https://pip-assets.raspberrypi.com/categories/1262-pcn/documents/RP-008978-PC-1-Pico%202%20Products%20Moving%20to%20RP2350%20A4%20Silicon%20Stepping.pdf (listed at https://pip.raspberrypi.com/categories/1262-pcn)
- (d) Raspberry Pi news post of 29 July 2025: https://www.raspberrypi.com/news/rp2350-a4-rp2354-and-a-new-hacking-challenge/ (read through the fetch tool's summary, which is less direct than the PDFs above).

Absolute maximum ratings: section 14.9.1, Table 1433, pages 1338 to 1339.

| Parameter | Symbol | Condition | Minimum | Maximum | Comment printed |
|---|---|---|---|---|---|
| I/O supply voltage (and QSPI supply) | IOVDD | | -0.5 V | 3.63 V | |
| Voltage at IO (Standard) | VPIN | | -0.5 V | IOVDD + 0.5 V | |
| **Voltage at IO (FT)** | VPIN_FT | IOVDD = 3.3 V | -0.5 V | **5.5 V** | IOVDD must be present |
| | | IOVDD = 2.5 V | -0.5 V | 4.2 V | |
| | | IOVDD = 1.8 V | -0.5 V | 3.63 V | |
| | | **IOVDD = 0 V** | -0.5 V | **3.63 V** | |
| Junction temperature | | | -40 C | 125 C | |
| Storage temperature | | | | 150 C | |

IO characteristics: section 14.9.4, Table 1436 "Digital IO characteristics - Standard and FT unless otherwise stated", pages 1339 to 1340. Rows for IOVDD = 3.3 V:

| Parameter | Symbol | Minimum | Maximum | Comment printed |
|---|---|---|---|---|
| Pin input leakage current | IIN | | **1 uA** | (none printed; my note: on A2 chips see E9 below) |
| Input voltage high, Standard IO | VIH | **2 V** | IOVDD + 0.3 V | |
| Input voltage high, FT | VIH | **2 V** | **5.5 V** | IOVDD must be powered to tolerate input voltages above 3.63 V |
| Input voltage low | VIL | -0.3 V | **0.8 V** | |
| Input hysteresis | VHYS | 0.2 V | | Schmitt trigger enabled |
| Output voltage high | VOH | 2.62 V | IOVDD | IOH = 2, 4, 8 or 12 mA depending on setting |
| Output voltage low | VOL | 0 V | 0.5 V | IOL = 2, 4, 8 or 12 mA depending on setting |
| **Pull-up resistance** | RPU | **32 kohm** | **86 kohm** | (none printed; the table's other rows: IOVDD 1.8 V 32 to 106 kohm, 2.5 V 42 to 123 kohm) |
| **Pull-down resistance** | RPD | **36 kohm** | **113 kohm** | (none printed; the table's other rows: IOVDD 1.8 V 35 to 189 kohm, 2.5 V 49 to 180 kohm) |
| **Maximum total IOVDD current** | IIOVDD_MAX | | **100 mA** | sum of all current sourced by GPIO pins |
| **Maximum total VSS current due to GPIO** | IIOVSS_MAX | | **100 mA** | sum of all current sunk into GPIO pins |
| Maximum total QSPI_IOVDD / QSPI VSS current | | | 20 mA each | QSPI pins, counted separately |

The pull resistors are wider-ranging and can be weaker than the RP2040's (50 to 80 kohm), and the total IO current allowance is twice the RP2040's.

5 V tolerance (what the datasheet says, and the condition):
- Feature list, page 13: the GPIOs are 5 V-tolerant when powered and 3.3 V-failsafe when unpowered.
- Pin types, Table 1426, page 1335: the Fault Tolerant (FT) pins take very little current while below 3.63 V with IOVDD at 0 V, and tolerate up to 5.5 V **provided IOVDD is powered to 3.3 V**.
- So: **yes, 5 V tolerant, but only on FT pins and only while IOVDD (the 3.3 V rail) is up.** With IOVDD at 0 V the limit is 3.63 V, so 5 V on a pin of an unpowered chip is over the absolute maximum. The news post (d) says the same thing in plain words: keep IOVDD powered when 5 V is applied to any GPIO pad, otherwise the pad will be damaged.
- Which pins are FT on the QFN-60 chip (RP2350A, the Pico 2's chip per PCN 32), pin tables on pages 1335 to 1337 (Table 1427 for the GPIOs): **GPIO0 to GPIO25 are "Digital IO (FT)"**; SWCLK and RUN are "Digital In (FT)", SWDIO "Digital IO (FT)".
- **GPIO26 to GPIO29 (ADC0 to ADC3): treat as NOT 5 V tolerant (derived).** Table 1427 types them "Digital IO / Analogue", which Table 1426 defines as standard digital plus ADC input, so by the tables they are not FT and their limit is IOVDD + 0.5 V absolute, IOVDD + 0.3 V as an input level. This is my reading of the two tables; the datasheet has no sentence saying "the ADC pins are not 5 V tolerant", and the E9 text speaks of GPIO 0 to 47 as using the fault-tolerant pad, so the exact status of these four pins is **NOT CONFIRMED**. Keeping 5 V off them is the safe choice. ADC input range, Table 1438, page 1341: 0 to ADC_AVDD.
- The tables do not tie the 5.5 V figure to a chip stepping. The same 5.5 V row with the same "IOVDD must be present" comment is already in the first datasheet build (2024-08-21, copy at https://files.waveshare.com/wiki/common/Rp2350-datasheet.pdf), so it applies to A2 chips too as far as the datasheet goes. The "5 V-tolerant" line in the feature list and the news post's "now officially 5V tolerant" date from July 2025.
- On a Pico 2 the chip's IOVDD is the board's 3.3 V rail, so anything that drives a GPIO to 5 V while that rail is off (board unpowered, or 3V3_EN held low) breaks the condition. That is my inference from the rule above, not a datasheet sentence.

Erratum RP2350-E9. Datasheet appendix of errata, section "GPIO", pages 1366 to 1368 (with Figure 153 and Figure 154 on page 1368):
- Summary line as printed: "Increased leakage current on Bank 0 GPIO when pad input is enabled". **Affects: RP2350 A2.**
- When it happens: GPIO pads 0 to 47, with the pad set as an input (input enable on, output enable off) and the pad voltage in the undefined logic region between VIL and VIH (0.8 V and 2.0 V in Table 1436 at 3.3 V).
- The leakage figure: the leakage then exceeds the IIN specification and the pad SOURCES current, in the datasheet's words "typically around 120 uA" (it depends on the chip and the exact pad voltage). It holds the pad at around 2.2 V. The figures are for IOVDD = 3.3 V; at IOVDD = 1.8 V the peak is around 30 uA and it acts between 0.6 V and 1.8 V.
- The internal pull-down, if enabled, is much weaker than this leakage and cannot pull the pad low. The internal pull-up still works. Floating inputs and inputs relying on the internal pull-down are the affected circuits.
- It only happens while the pad's input enable is set; clearing input enable removes it. It does not occur straight after reset (input enable starts cleared). QSPI and USB pins are not affected; the SWD pins are, but they are pulled up.
- Pad-voltage range, CURVE READING by me from Figure 153 (typical chip, IOVDD = 3.3 V): no current below about 1.2 V; current starts at about 1.2 to 1.3 V, peaks at about 115 uA near 1.3 V with the Schmitt trigger enabled (about 100 uA near 1.5 to 1.6 V with it disabled), and falls back to zero by about 2.4 to 2.5 V. With the input disabled the curve is zero at every voltage.
- **Workaround resistor: an external pull-down of 8.2 kohm or less** (the description says a low-impedance source of 8.2 kohm or less overcomes the leakage, and once low the pad stays low). The other workaround is in software: keep the pad's input enable cleared and set it only for the moment of reading. PIO programs cannot switch pad controls, so they may need the external resistor. (My arithmetic: 120 uA through 8.2 kohm is 0.98 V, which is below the voltage where the leakage starts on Figure 153.)
- **Fixed by: "RP2350 A3, Documentation"** (the erratum's own line). The stepping history, pages 1354 to 1355, says A3 modifies the pad circuit to remove the leakage path through the input buffer, and that A4 (CHIP_ID.REVISION 0x8) "has no hardware changes"; A2 reads 0x2 and A3 reads 0x3.
- **So the silicon fix is in A3, and A4 carries it; it is not A4 that introduces it.** PCN 28 (b) agrees: erratum 9, "Fixed", step A3. PCN 28 describes A2 as early production, A3 as internal development with limited production, and A4 as the mass-production stepping from July 2025 with all other variants end-of-life. Both PCNs say that because erratum 9 is fixed, external circuitry added as a workaround "may need to be reviewed"; the news post (d) says the resistors are no longer required and may safely be retained.

Do Pico 2 boards have the fixed chip? What Raspberry Pi says:
- PCN 32 (c), notification date 1 July 2025: Pico 2, Pico 2 W, Pico 2 H and Pico 2 WH "will transition" to the RP2350A A4 stepping; some Pico 2 products will be made with A3 during the transition; transition date "July 2025"; and there will be a transition period in which both old and new units are available in the distribution channel.
- News post (d): eventually all Pico 2 products will use A4 (no date); about 30,000 A3 chips will be built into Pico 2 and Pico 2 W; production of A2 has ceased.
- How to tell: the part number printed on top of the chip ends in A4 on the new parts (both PCNs); in software, CHIP_ID.REVISION (0x2 = A2, 0x3 = A3, 0x8 = A4, datasheet pages 1354 to 1355). No board-level marking or date code is given.
- **NOT CONFIRMED** for any particular Pico 2: Raspberry Pi gives no cut-over date after which every board on sale has A3 or A4, and says old (A2) units remain in the channel during the transition. Unless the chip marking is checked, design for A2: do not rely on the internal pull-down, and fit 8.2 kohm or less to ground on any input that must rest low. Raspberry Pi says such resistors may stay on A3/A4 boards.

---

## NOT CONFIRMED (complete list)

Section 1, Pico / Pico 2
1. Pico 1 PCB thickness as a written figure (its full datasheet is over the fetch tool's 10 MB limit). The Pico 2 datasheet says 1 mm and the two drawings carry the same dimension set.
2. The two bottom mounting holes' 2.0 mm distance from the bottom edge: measured on the drawing, not dimensioned.
3. Debug connector on the "with headers" boards: part number and height.
4. Height of the tallest part on the Pico's top side, and therefore the total plugged-in height (about 15 mm is an estimate; 12.04 mm to the Pico's top surface is derived from datasheets).
5. Socket insertion depth (the stack-up assumes the pin strip's plastic rests on the socket top).

Section 2, Adafruit 2341
6. PCB thickness.
7. USB connector overhang past the board edge.
8. ACT pin voltage when idle.
9. Trigger minimum low time, and any logic-level drive specification for the triggers.
10. Net names of bottom-row pads 11 (RST) and 1 (GND) in the .brd were read indirectly; they are backed by the schematic and the silkscreen.

Section 4, Murata
11. The datasheet read is revision C05 from a mirror site, because Murata's own address returned HTTP 500. A newer revision was not checked.
12. Thermal shutdown temperature (the datasheet mentions over-temperature shutdown without a figure).

Section 5, Parts Express 320-699
13. Mounting hole diameter: drawing says 0.11 in (2.79 mm), page calls 0.11 in "3 mm". Whether an M3 screw passes.
14. Mounting hole positions from the board corners (derived by assuming the hole pattern is centred).
15. Every connector position along the board edges (scaled from the drawing, about +/-1 mm).
16. Screw terminal pitch (5.0 or 5.08 mm).
17. Volume pot: how far the shaft tip is from the board edge, shaft height above the PCB, bushing and thread size.
18. Which part is tallest and all part heights (only "24 mm overall" from the product page).
19. Which pin of the 3-pin line-in header is "pin 1" (only L+, G, R+ positions are drawn).
20. Reverse-polarity protection (a product-page claim only).
21. Standoff length: page says "0.2 in (4 mm)", which do not agree.

Section 6, generic parts
22. 6-L: none beyond item 5.
23. 6a DC jack: the CUI PJ-102AH was not read; the Wurth 694106301002 footprint is not confirmed to match it. Board-edge overhang is not on the drawing. Sleeve = terminal 2 rests on the circuit diagram (the printed note is loosely worded). The same two points (overhang, sleeve = terminal 2) apply to J7's Wurth 694108301002 (6a-2), whose drawing is otherwise identical apart from the 2.5 mm centre pin.
24. 6b screw terminals: wire-entry height (estimate, centre about 3.7 mm). The 4-pin part's order number came from a search result and its width from the 2-pin drawing's formula. The face the 4.6 mm pin offset is measured from is identified from the drawing's shapes, not from a label. Generic KF128/DG128 parts not read.
25. 6c pluggable terminals: the Wurth header and plug datasheets do not name each other as a mating pair; mated plug height above the board (about 11.6 mm estimate); 9.0 mm protrusion is derived. Phoenix MC 1,5 parts not read (HTTP 403).
26. 6d JST XH: which side of the pin row the slotted face is on (2.35 mm side) is derived from the views, not labelled.
27. 6e TO-220: height above the board depends on how far the leads are pushed in (17.8 to 20.6 mm is derived).
28. 6f: socket-plus-chip height is a derived upper bound.
29. 6i: the 1N5242B was not read (BZX55C12 was). Pad spacings and hole sizes are my suggestions, not datasheet figures.
30. 6k LED ring: Adafruit pad coordinates were read from the .brd through the fetch tool (good to about 0.1 mm, cross-checked against the fab print and photos); the SK6812 revision's .brd was not read; overall thickness; and for any generic ring: pad count, pad positions, mounting holes and exact diameter.
31. 6m BAT85: the Nexperia BAT85 (SOD27) datasheet was not read (HTTP 403); all figures are Vishay's BAT85S. Maximum leakage above 25 C is not given by the datasheet: the 3 V figures are typical-curve readings (about +/-15 %), the 60 C value (about 0.8 uA) is my interpolation, and the roughly 9 uA worst-case allowance is my extrapolation. Body diameter 1.3 / 1.7 mm is printed without min/max words. Hole size and pad spacing are my suggestion.

Section 7, RP2040
32. Whether a Fault Tolerant pin may be held at 3.3 V while IOVDD is 0 V: Table 643 gives IOVDD + 0.5 V for all pins, while the pin-types table says very little current flows below 3.63 V with IOVDD at 0 V; the datasheet does not reconcile them. No per-pin maximum current row exists in Table 646.

Section 8, RP2350
33. Raspberry Pi's own current RP2350 datasheet file (RP-008373-DS-4) is over the fetch tool's 10 MB limit and was not read. All datasheet figures and the E9 wording come from a distributor-hosted copy of the Raspberry Pi datasheet with build date 2025-07-29; a later revision was not checked.
34. E9 pad-voltage range in volts: the datasheet words it as "between VIL and VIH"; the 1.2 to 2.5 V span and the 115 uA / 100 uA peaks are my readings of Figure 153 (a typical chip). No maximum leakage figure is given, only "typically around 120 uA".
35. Whether a given Pico 2 board carries an A2, A3 or A4 chip: Raspberry Pi gives no cut-over date and no board marking, only the chip's printed suffix and CHIP_ID.REVISION. The news post was read through the fetch tool's summary, not as a document.
36. Whether the 5.5 V tolerance was characterised on A2 chips: the datasheet tables do not mention steppings (the 5.5 V row is in the 2024 build too), while the news post's "now officially 5V tolerant" dates from the A4 announcement.
37. Whether GPIO26 to GPIO29 (the ADC pins) are 5 V tolerant: "not tolerant" is derived from their pin type in Tables 1426 and 1427, not from a datasheet sentence.
