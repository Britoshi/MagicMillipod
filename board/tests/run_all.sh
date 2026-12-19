#!/bin/bash
# Re-runs every check for the MagicMillipod carrier board, its case and the button code.
# It only READS the design files; it writes logs under tests/_logs/ and nothing else,
# except that the firmware and case suites rebuild their own scratch folders.
#
#   bash tests/run_all.sh            everything (about 5 minutes; the case needs Blender)
#   bash tests/run_all.sh --no-case  skip the case suite
#   bash tests/run_all.sh --boards   also compile the button code for the three Pico boards
#   bash tests/run_all.sh --rebuild  first regenerate the KiCad board, its tracks and the factory files
#                                    (sh kicad/build.sh, route_power.py, route_signals.py, make_fab.sh)
#
# Exit code 0 only if every suite that ran passed.

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOGS="$ROOT/tests/_logs"
mkdir -p "$LOGS"
cd "$ROOT" || exit 2

NO_CASE=0; BOARDS=0; REBUILD=0
for a in "$@"; do
  case "$a" in
    --no-case) NO_CASE=1 ;;
    --boards)  BOARDS=1 ;;
    --rebuild) REBUILD=1 ;;
  esac
done

fail=0
summary=""
run() {  # run <name> <log file> <command...>
  local name="$1" log="$LOGS/$2"; shift 2
  "$@" > "$log" 2>&1
  local rc=$?
  local line
  line="$(grep -E '^Ran [0-9]+ tests|^SUMMARY|faults: |faults seeded|faults caught|CHECKS PASSED|^RESULT|passed, [0-9]+ failed|Every mutant|^checks run|^mutants:|^RESULT' "$log" | tail -3 | cut -c1-200 | tr '\n' ' ')"
  if [ $rc -eq 0 ]; then summary="$summary\nPASS  $name  |  $line"; else summary="$summary\nFAIL  $name  (exit $rc, see tests/_logs/$(basename "$log"))  |  $line"; fail=1; fi
}

run "wiring list: independent checks"        wiring_checks.txt     python3 -I tests/wiring/test_wiring.py
run "wiring list: planted faults"            wiring_mutants.txt    python3 -I tests/wiring/mutants.py
run "voltages and currents (hand sums)"      numbers.txt           python3 -I tests/numbers/test_numbers.py
run "circuit simulation (ngspice in KiCad)" sim.txt           python3 -I tests/sim/run_sim.py
run "circuit simulation: planted faults"    sim_mutants.txt   python3 -I tests/sim/mutants.py
run "part placement: checks"                 placement_checks.txt  python3 -I tests/placement/test_placement.py
run "part placement: planted faults"         placement_mutants.txt python3 -I tests/placement/mutants.py
run "button code: tests on a fake board"     firmware_tests.txt    bash firmware_button/tests/run_tests.sh
run "button code: planted faults"            firmware_mutants.txt  bash firmware_button/tests/run_mutants.sh
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
if [ -x "$KPY" ]; then
  if [ $REBUILD -eq 1 ]; then
    run "KiCad: rebuild board, diagram, ERC, parity, DRC" kicad_build.txt  sh kicad/build.sh
    run "KiCad: route power tracks"                       route_power.txt  python3 kicad/route/route_power.py
    run "KiCad: route signal tracks"                      route_signals.txt python3 kicad/route/route_signals.py
    run "KiCad: make and check factory files"             fab_make.txt     sh kicad/fab/make_fab.sh kicad/magicmillipod.kicad_pcb
  fi
  if [ -f kicad/magicmillipod.kicad_pcb ]; then
    run "KiCad board (routed): independent check" kicad_board.txt "$KPY" tests/kicad/check_board.py kicad/magicmillipod.kicad_pcb --routed
  else
    run "KiCad board (unrouted): independent check" kicad_board.txt "$KPY" tests/kicad/check_board.py kicad/build/unrouted.kicad_pcb
  fi
  run "KiCad board: planted faults"            kicad_mutants.txt  "$KPY" tests/kicad/mutants.py
  run "KiCad board: power copper necks"        necks.txt          python3 kicad/route/route_power.py --check-necks kicad/magicmillipod.kicad_pcb
  run "factory files: made from the current board" fab_fresh.txt python3 -I -c "import json,hashlib,sys; f=json.load(open('kicad/fab/out/board_facts.json')); h=hashlib.sha256(open('kicad/magicmillipod.kicad_pcb','rb').read()).hexdigest(); ok=(h==f['source_sha256']); print('RESULT:', 'PASS, the factory zip was made from this board' if ok else 'FAIL, the board changed after the factory zip was made: run bash tests/run_all.sh --rebuild'); sys.exit(0 if ok else 1)"
  run "factory files: read-back check"         fab_check.txt      python3 kicad/fab/check_fab.py kicad/fab/out/magicmillipod-fab.zip --facts kicad/fab/out/board_facts.json --placement design/placement.json
  run "factory files: planted faults"          fab_mutants.txt    python3 kicad/fab/fab_mutants.py
else
  summary="$summary\nFAIL  KiCad board checks: KiCad is not installed at /Applications/KiCad"; fail=1
fi
if [ $NO_CASE -eq 0 ]; then
  run "case: fit, print and mesh checks"     case_checks.txt       sh tests/case/run.sh
fi
if [ $BOARDS -eq 1 ]; then
  for spec in "rpipico:flash=2097152_1048576" "rpipico2:flash=4194304_1048576" "rpipico2w:flash=4194304_1048576"; do
    b="${spec%%:*}"
    run "button code: build for $b"           "build_$b.txt"        arduino-cli compile --warnings all --fqbn "rp2040:rp2040:$spec" --build-path "$LOGS/build_$b" firmware_button/MagicMillipod
  done
fi

echo "=============================================================="
echo "MagicMillipod: every check, $(date '+%Y-%m-%d %H:%M')"
echo "=============================================================="
printf "%b\n" "$summary"
echo
if [ $fail -eq 0 ]; then echo "ALL SUITES PASSED"; else echo "AT LEAST ONE SUITE FAILED"; fi
exit $fail
