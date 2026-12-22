#!/bin/sh
# One command: rebuild the schematic and the unrouted board from design/*.json, run KiCad's ERC, compare the
# schematic's netlist with design/netlist.json, run KiCad's DRC with schematic parity, gate every result, and draw
# the pictures and the schematic PDF. Headless; nothing is downloaded or installed.
#   sh kicad/build.sh
# The finished board takes two more steps after this, with the same Python: make_power.py, then make_signals.py.
# Exit status: 0 all good; otherwise the step that failed (its message is printed).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
KICAD_APP="${KICAD_APP:-/Applications/KiCad/KiCad.app}"
PY="$KICAD_APP/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
CLI="$KICAD_APP/Contents/MacOS/kicad-cli"
LOG="$HERE/build/kicad_stderr.log"   # KiCad's Python prints many harmless wx "assert" lines; they go here
cd "$HERE" || exit 2
mkdir -p build
: > "$LOG"

step() {  # run a step; on failure show its non-assert stderr lines and stop
    name="$1"; shift
    "$@" 2>>"$LOG"
    rc=$?
    if [ $rc -ne 0 ]; then
        echo "== $name failed (exit $rc); last messages:"
        grep -v -i -e assert -e Fontconfig "$LOG" | tail -20
        exit $rc
    fi
}

echo "== 1/7 schematic (make_schematic.py)"
step make_schematic "$PY" make_schematic.py

echo "== 2/7 KiCad ERC"
"$CLI" sch erc --format json --severity-all --exit-code-violations -o build/erc.json magicmillipod_b6.kicad_sch 2>>"$LOG"
rc=$?
# exit 5 = violations found; sch_check.py fails on every one of them
if [ $rc -ne 0 ] && [ $rc -ne 5 ]; then echo "== kicad-cli sch erc failed (exit $rc)"; exit $rc; fi

echo "== 3/7 schematic netlist vs design/netlist.json (sch_check.py -> build/sch_summary.md)"
step sch_netlist "$CLI" sch export netlist --format kicadsexpr -o build/schematic.net magicmillipod_b6.kicad_sch
step sch_check "$PY" sch_check.py

echo "== 4/7 footprints + board (make_board.py)"
step make_board "$PY" make_board.py

echo "== 5/7 KiCad DRC with schematic parity (zones refilled first)"
"$CLI" pcb drc --format json --severity-all --refill-zones --schematic-parity --exit-code-violations \
    -o build/drc.json build/unrouted.kicad_pcb 2>>"$LOG"
rc=$?
# kicad-cli exits 5 when it found violations; drc_check.py decides whether each one is known
if [ $rc -ne 0 ] && [ $rc -ne 5 ]; then echo "== kicad-cli pcb drc failed (exit $rc)"; exit $rc; fi

echo "== 6/7 DRC + parity gate (drc_check.py -> build/drc_summary.md)"
step drc_check "$PY" drc_check.py

echo "== 7/7 pictures and the schematic PDF"
step render_top "$CLI" pcb render --side top -w 2400 -h 1650 --quality basic --background opaque -o build/render_top.png build/unrouted.kicad_pcb
step render_bottom "$CLI" pcb render --side bottom -w 2400 -h 1650 --quality basic --background opaque -o build/render_bottom.png build/unrouted.kicad_pcb
step svg_top "$CLI" pcb export svg --layers F.Cu,F.SilkS,F.Fab,Edge.Cuts --mode-single --exclude-drawing-sheet \
    --page-size-mode 2 -o build/top_copper_silk_fab.svg build/unrouted.kicad_pcb
step svg_bottom "$CLI" pcb export svg --layers B.Cu,B.SilkS,Edge.Cuts --mode-single --exclude-drawing-sheet \
    --page-size-mode 2 --mirror -o build/bottom_copper.svg build/unrouted.kicad_pcb
step sch_pdf "$CLI" sch export pdf -o build/schematic.pdf magicmillipod_b6.kicad_sch
echo "== done: magicmillipod_b6.kicad_sch, build/unrouted.kicad_pcb, build/sch_summary.md, build/drc_summary.md,"
echo "         build/schematic.pdf, build/render_top.png, build/render_bottom.png"
