#!/bin/bash
# Builds the host test program from the REAL sketch sources (unchanged) plus
# the fake Mega layer in fake/, in four builds, then runs every test, one
# process per test, several at a time.
#
#   The four builds (the sketch's compile-time choices, Config.hpp):
#     mm_tests          the defaults
#     mm_tests_fridgeB  -DFRIDGE_SCHEDULE=2       fridge LED in the first 30 s of the Presentation
#     mm_tests_volB     -DVOLUME_WHILE_PLAYING=2  volume steps while playing: pause, step, resume
#     mm_tests_pins     -DSOUND_MODE=2            sound board driven by its pins, not by serial
#   Test names in the other builds carry the build's prefix: fridgeB.03_full_timeline.
#
#   ./run_tests.sh            build and run everything, full output
#   QUIET=1 ./run_tests.sh    only the PASS / FAIL lines
#   JOBS=4 ./run_tests.sh     at most 4 tests at a time (default: number of cores)
#   SKETCH_DIR=... BUILD_DIR=... ./run_tests.sh    test another copy of the sketch (used for the mutants)
#   MM_TRACE=1 build/mm_tests 03_full_timeline     one test, with the sketch's Serial output and fake timestamps
#
# Exit code 0 only if every build worked and every test passed.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
SKETCH_DIR="${SKETCH_DIR:-$HERE/../MagicMillipod}"
BUILD_DIR="${BUILD_DIR:-$HERE/build}"
CXX="${CXX:-g++}"
QUIET="${QUIET:-0}"
JOBS="${JOBS:-$( (sysctl -n hw.ncpu || nproc) 2>/dev/null || echo 4)}"

mkdir -p "$BUILD_DIR/logs"
echo "Sketch under test: $SKETCH_DIR"

VARIANTS="mm_tests: mm_tests_fridgeB:-DFRIDGE_SCHEDULE=2 mm_tests_volB:-DVOLUME_WHILE_PLAYING=2 mm_tests_pins:-DSOUND_MODE=2"

build_one() {   # $1 = program name, $2 = extra flag (may be empty)
    "$CXX" -std=c++17 -O2 -Wall -Wextra $2 \
        -I "$HERE/fake" -I "$HERE" -I "$SKETCH_DIR" \
        "$HERE/fake/fake_arduino.cpp" "$HERE/fake/fake_soundboard.cpp" "$HERE/harness.cpp" "$HERE/tests.cpp" \
        "$HERE/sketch_wrapper.cpp" "$SKETCH_DIR"/*.cpp \
        -o "$BUILD_DIR/$1" > "$BUILD_DIR/logs/build_$1.log" 2>&1
}

pids=()
for v in $VARIANTS; do
    build_one "${v%%:*}" "${v#*:}" &
    pids+=($!)
done
build_failed=0
i=0
for v in $VARIANTS; do
    name="${v%%:*}"
    if ! wait "${pids[$i]}"; then
        echo "BUILD FAILED: $name (${v#*:})"
        cat "$BUILD_DIR/logs/build_$name.log"
        build_failed=1
    elif [ -s "$BUILD_DIR/logs/build_$name.log" ]; then
        echo "Compiler messages for $name (build succeeded):"
        cat "$BUILD_DIR/logs/build_$name.log"
    fi
    i=$((i + 1))
done
[ $build_failed -eq 0 ] || exit 2

# the list: "program test" per line
: > "$BUILD_DIR/list.txt"
for v in $VARIANTS; do
    name="${v%%:*}"
    for t in $("$BUILD_DIR/$name" --list); do echo "$name $t" >> "$BUILD_DIR/list.txt"; done
done

run_one() {     # $1 = program, $2 = test; writes logs/<test>.log and logs/<test>.rc
    "$BUILD_DIR/$1" "$2" > "$BUILD_DIR/logs/$2.log" 2>&1
    echo $? > "$BUILD_DIR/logs/$2.rc"
}
export -f run_one
export BUILD_DIR
xargs -P "$JOBS" -L 1 bash -c 'run_one "$0" "$1"' < "$BUILD_DIR/list.txt"

passed=0
failed=0
: > "$BUILD_DIR/summary.txt"
while read -r prog t; do
    rc=$(cat "$BUILD_DIR/logs/$t.rc" 2>/dev/null || echo 99)
    if [ "$QUIET" = "1" ]; then
        grep -E "^(PASS|FAIL) " "$BUILD_DIR/logs/$t.log"
    else
        cat "$BUILD_DIR/logs/$t.log"
    fi
    if [ "$rc" -eq 0 ]; then
        passed=$((passed + 1))
        echo "PASS $t" >> "$BUILD_DIR/summary.txt"
    else
        failed=$((failed + 1))
        echo "FAIL $t" >> "$BUILD_DIR/summary.txt"
        if ! grep -q -E "^FAIL " "$BUILD_DIR/logs/$t.log"; then
            echo "FAIL $t  (the test program stopped early, exit code $rc)"
        fi
    fi
done < "$BUILD_DIR/list.txt"

echo
echo "=============================================="
echo "$passed passed, $failed failed"
if [ $((passed + failed)) -eq 0 ]; then
    echo "NO TESTS WERE RUN"
    exit 2
fi
if [ $failed -ne 0 ]; then
    grep "^FAIL" "$BUILD_DIR/summary.txt"
    exit 1
fi
exit 0
