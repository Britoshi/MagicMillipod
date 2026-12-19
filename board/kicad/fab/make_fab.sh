#!/bin/sh
# make_fab.sh BOARD.kicad_pcb
#
# Factory files for the MagicMillipod carrier, from a COPY of BOARD (BOARD itself is only read):
#   1. copy BOARD and its .kicad_pro / .kicad_dru (same name, same folder) to out/work/magicmillipod.*
#   2. fill every zone on the copy with pcbnew, save it, dump board_facts.json and the parts list (fab_facts.py)
#   3. Gerbers: F.Cu B.Cu F.Mask B.Mask F.Silkscreen B.Silkscreen Edge.Cuts (no paste: nothing to paste)
#      Protel extensions + Gerber X2 attributes + netlist attributes, 4.6 mm format, absolute origin,
#      soldermask subtracted from silkscreen
#   4. Excellon drill files: mm, decimal, PTH and NPTH in separate files, ovals as routed slots (G00/M15/G01/M16),
#      absolute origin (the Gerbers' origin), drill map (PDF) and drill report
#   5. one zip with the 7 Gerbers + 2 drill files (what the factory gets)
#   6. check_fab.py reads the zip back with its own parser and checks it; it also draws out/pictures/*.svg
# Exit status: 0 only if everything above worked, every check passed and DRC finds no unconnected item;
#              1 on an export error or a failed check; 3 if the files check out but the board still has
#              unconnected items (an unfinished board must never read "OK, upload").
#
# Outputs go to kicad/fab/out/. Nothing outside kicad/fab/ is written.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/out"
WORK="$OUT/work"
STEM=magicmillipod
KPY="${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
KCLI="${KICAD_CLI:-kicad-cli}"
OVAL="${OVAL_FORMAT:-route}"   # route = routed slots (asked for); alternate = G85 slots (JLCPCB's KiCad guide)
PLACEMENT="${PLACEMENT:-$HERE/../../design/placement.json}"

die() { echo "make_fab: ERROR: $*" >&2; exit 1; }

[ $# -eq 1 ] || die "usage: make_fab.sh BOARD.kicad_pcb"
BOARD_IN="$1"
[ -f "$BOARD_IN" ] || die "no board at $BOARD_IN"
BOARD="$(cd "$(dirname "$BOARD_IN")" && pwd)/$(basename "$BOARD_IN")"
case "$BOARD" in *.kicad_pcb) ;; *) die "not a .kicad_pcb: $BOARD" ;; esac
BASE="${BOARD%.kicad_pcb}"
[ -f "$BASE.kicad_pro" ] || die "no $BASE.kicad_pro beside the board: without it the zone fill would use default rules"
[ -x "$KPY" ] || die "KiCad Python not found at $KPY"
command -v "$KCLI" >/dev/null 2>&1 || die "kicad-cli not on the PATH"

mkdir -p "$OUT" "$WORK" "$OUT/pictures"
# Clear this script's own earlier outputs, by name only (never a whole folder).
for f in "$OUT/$STEM"-*.gtl "$OUT/$STEM"-*.gbl "$OUT/$STEM"-*.gts "$OUT/$STEM"-*.gbs "$OUT/$STEM"-*.gto \
         "$OUT/$STEM"-*.gbo "$OUT/$STEM"-*.gm1 "$OUT/$STEM"-*.gbrjob "$OUT/$STEM"-*.drl "$OUT/$STEM"-*drl_map.pdf \
         "$OUT/$STEM"-drill-report.txt "$OUT/$STEM"-parts.csv "$OUT/$STEM"-fab.zip "$OUT/board_facts.json" \
         "$OUT/check_report.txt" "$OUT/check_report.json" "$OUT/pictures/"*.svg \
         "$WORK/$STEM".kicad_pcb "$WORK/$STEM".kicad_pro "$WORK/$STEM".kicad_dru "$WORK/$STEM".kicad_prl \
         "$WORK/drc.json"; do
  [ -f "$f" ] && rm -f "$f"
done

echo "== 1. copy $BOARD -> $WORK/$STEM.kicad_pcb"
cp "$BOARD" "$WORK/$STEM.kicad_pcb" || die "copy failed"
cp "$BASE.kicad_pro" "$WORK/$STEM.kicad_pro" || die "copy failed"
if [ -f "$BASE.kicad_dru" ]; then cp "$BASE.kicad_dru" "$WORK/$STEM.kicad_dru"; else echo "note: no .kicad_dru beside the board"; fi

echo "== 2. fill zones (pcbnew), board facts, parts list"
"$KPY" "$HERE/fab_facts.py" "$WORK/$STEM.kicad_pcb" "$BOARD" "$OUT" 2>"$WORK/kicad_stderr.log" \
  || die "fab_facts.py failed (see $WORK/kicad_stderr.log)"

echo "== 3. Gerbers"
"$KCLI" pcb export gerbers -o "$OUT/" \
  -l F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts \
  --subtract-soldermask --precision 6 \
  "$WORK/$STEM.kicad_pcb" || die "Gerber export failed"

echo "== 4. drill files"
"$KCLI" pcb export drill -o "$OUT/" --format excellon --drill-origin absolute \
  --excellon-units mm --excellon-zeros-format decimal --excellon-oval-format "$OVAL" --excellon-separate-th \
  --generate-map --map-format pdf --generate-report --report-path "$OUT/$STEM-drill-report.txt" \
  "$WORK/$STEM.kicad_pcb" || die "drill export failed"

echo "== 5. zip"
ZIP="$OUT/$STEM-fab.zip"
FILES="$STEM-F_Cu.gtl $STEM-B_Cu.gbl $STEM-F_Mask.gts $STEM-B_Mask.gbs $STEM-F_Silkscreen.gto $STEM-B_Silkscreen.gbo $STEM-Edge_Cuts.gm1 $STEM-PTH.drl $STEM-NPTH.drl"
for f in $FILES; do [ -f "$OUT/$f" ] || die "expected output missing: $f"; done
(cd "$OUT" && zip -X -q "$ZIP" $FILES) || die "zip failed"
echo "wrote $ZIP"

echo "== 5b. DRC on the filled copy (the routing helpers own DRC; here only unconnected items stop an order)"
UNCONNECTED=unknown
"$KCLI" pcb drc --severity-all --format json -o "$WORK/drc.json" "$WORK/$STEM.kicad_pcb" >/dev/null 2>&1
if [ -f "$WORK/drc.json" ]; then
  UNCONNECTED=$(/usr/bin/env python3 - "$WORK/drc.json" <<'PYEOF'
import json, sys, collections
d = json.load(open(sys.argv[1]))
# The copy in out/work/ is away from the project's footprint library, so KiCad flags every footprint as
# "not found in library" (lib_footprint_issues): that is about where the copy sits, not about the board.
v = [x for x in d.get("violations", []) if x.get("type") not in ("lib_footprint_issues", "lib_footprint_mismatch")]
c = collections.Counter((x.get("severity"), x.get("type")) for x in v)
print("DRC: %d violations (library-location warnings left out), %d unconnected items"
      % (len(v), len(d.get("unconnected_items", []))), file=sys.stderr)
for (sev, typ), n in sorted(c.items()):
    print("  %-8s %-28s %d" % (sev, typ, n), file=sys.stderr)
print(len(d.get("unconnected_items", [])))
PYEOF
)
fi
echo "DRC unconnected items: $UNCONNECTED"

echo "== 6. check the zip (check_fab.py)"
/usr/bin/env python3 "$HERE/check_fab.py" "$ZIP" --facts "$OUT/board_facts.json" --placement "$PLACEMENT" \
  --svg "$OUT/pictures" --report "$OUT/check_report.txt" --json "$OUT/check_report.json"
RC=$?
if [ $RC -ne 0 ]; then echo "make_fab: CHECK FAILED (exit $RC): do not upload"; exit $RC; fi
if [ "$UNCONNECTED" != "0" ]; then
  echo "make_fab: the files check out, but the board is NOT READY TO ORDER: $UNCONNECTED unconnected items in DRC (exit 3)"
  exit 3
fi
echo "make_fab: OK, upload $ZIP"
exit 0
