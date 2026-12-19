#!/bin/bash
# Proves the tests can fail: runs the whole test set against each deliberately
# broken copy of the sketch in mutants/ and lists which tests catch it.
#
# A mutant is "caught" by a test only if that test PASSES on the good sketch
# and FAILS on the mutant. Tests that fail on the good sketch too are listed
# but never counted.
#
# Each run builds the four variants (run_tests.sh), so a mutant is tested in the
# default build and in the fridgeB, volB and pins builds; test names from the
# other builds carry their prefix (fridgeB.41, volB.34, pins.31).
#
#   ./run_mutants.sh                  all mutants
#   ./run_mutants.sh v1_no_volume_cap y1_float_seconds_since_power_on   only these (writes mutants/RESULTS_partial.md)
#
# Exit code 0 only if every mutant builds and is caught by at least one test.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
python3 "$HERE/make_mutants.py" || exit 2

# the good sketch first
BASE="$HERE/build"
mkdir -p "$BASE"
QUIET=1 "$HERE/run_tests.sh" > "$BASE/baseline_output.txt" 2>&1
if [ $? -eq 2 ] || [ ! -s "$BASE/summary.txt" ]; then
    echo "the good sketch did not build or ran no tests: cannot judge the mutants"
    exit 2
fi
cp "$BASE/summary.txt" "$BASE/baseline_summary.txt"
base_pass="$(grep -c "^PASS" "$BASE/baseline_summary.txt")"
base_fail="$(grep "^FAIL" "$BASE/baseline_summary.txt" | sed 's/^FAIL //; s/_.*//' | tr '\n' ' ' | sed 's/ $//; s/ /, /g')"
echo "good sketch: $base_pass tests pass${base_fail:+; these fail and are not counted: $base_fail}"

# A run of named mutants writes RESULTS_partial.md, so RESULTS.md always holds a full run.
if [ $# -gt 0 ]; then OUT="$HERE/mutants/RESULTS_partial.md"; else OUT="$HERE/mutants/RESULTS.md"; fi
{
    echo "# Mutant results"
    echo
    echo "Each mutant is the B.6 (Mega) sketch with one deliberate breakage (see mutation.diff in its folder)."
    echo "The same tests were run against it. A test \"catches\" a mutant when it passes on the good"
    echo "sketch and fails on the mutant."
    echo
    echo "Good sketch: $base_pass tests pass."
    if [ -n "$base_fail" ]; then
        echo "These tests fail on the good sketch too, so they are never counted below: $base_fail."
    fi
    echo
    echo "Test ids are the part of the test name before the first underscore (07c-25ms = test 07c with 25 ms loop passes;"
    echo "fridgeB.41 = test 41 in the fridge-schedule-(b) build; volB. = VOLUME_WHILE_PLAYING (b); pins. = SOUND_MODE pins)."
    echo
    echo "| Mutant | What was broken | Tests that caught it |"
    echo "|---|---|---|"
} > "$OUT"

survivors=0
total=0
if [ $# -gt 0 ]; then dirs=(); for m in "$@"; do dirs+=("$HERE/mutants/$m/"); done; else dirs=("$HERE"/mutants/*/); fi
for dir in "${dirs[@]}"; do
    name="$(basename "$dir")"
    [ -d "$dir/MagicMillipod" ] || continue
    total=$((total + 1))
    SKETCH_DIR="$dir/MagicMillipod" BUILD_DIR="$dir/build" QUIET=1 "$HERE/run_tests.sh" > "$dir/test_output.txt" 2>&1
    rc=$?
    what="$(cat "$dir/WHAT.txt")"
    if [ $rc -eq 2 ]; then
        echo "$name: DID NOT BUILD"
        echo "| $name | $what | DID NOT BUILD (not a valid mutant) |" >> "$OUT"
        survivors=$((survivors + 1))
        continue
    fi
    # failed on the mutant AND passed on the good sketch
    caught_names="$(grep "^FAIL" "$dir/build/summary.txt" | sed 's/^FAIL //' | while read -r t; do
        grep -q -x "PASS $t" "$BASE/baseline_summary.txt" && echo "$t"
    done)"
    n="$(printf "%s" "$caught_names" | grep -c .)"
    caught="$(printf "%s\n" "$caught_names" | sed 's/_.*//' | tr '\n' ' ' | sed 's/ *$//; s/ /, /g')"
    if [ "$n" -eq 0 ]; then
        echo "$name: NOT CAUGHT by any test"
        echo "| $name | $what | NONE: NOT CAUGHT |" >> "$OUT"
        survivors=$((survivors + 1))
    elif [ "$n" -eq "$base_pass" ]; then
        echo "$name: caught by all $n tests that pass on the good sketch"
        echo "| $name | $what | all $n |" >> "$OUT"
    else
        echo "$name: caught by $n test(s): $caught"
        echo "| $name | $what | $caught |" >> "$OUT"
    fi
done

echo >> "$OUT"
echo "Score: $((total - survivors)) of $total mutants caught." | tee -a "$OUT"
if [ $survivors -ne 0 ]; then
    echo "$survivors mutant(s) were NOT caught or did not build." | tee -a "$OUT"
    exit 1
fi
echo "Every mutant was caught by at least one test." | tee -a "$OUT"
exit 0
