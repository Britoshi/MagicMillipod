#!/bin/bash
# Builds the host test program from the REAL sketch sources (unchanged) plus
# the fake Arduino layer in fake/, then runs every test, one process per test.
#
#   ./run_tests.sh            build and run everything, full output
#   QUIET=1 ./run_tests.sh    only the PASS / FAIL lines
#   SKETCH_DIR=... BUILD_DIR=... ./run_tests.sh    test another copy of the sketch (used for the mutants)
#   MM_TRACE=1 build/mm_tests 03_full_timeline     one test, with the sketch's Serial output and fake timestamps
#
# Exit code 0 only if the build worked and every test passed.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
SKETCH_DIR="${SKETCH_DIR:-$HERE/../MagicMillipod}"
BUILD_DIR="${BUILD_DIR:-$HERE/build}"
CXX="${CXX:-g++}"
QUIET="${QUIET:-0}"

mkdir -p "$BUILD_DIR/logs"
echo "Sketch under test: $SKETCH_DIR"

if ! "$CXX" -std=c++17 -O2 -Wall -Wextra \
        -I "$HERE/fake" -I "$HERE" -I "$SKETCH_DIR" \
        "$HERE/fake/fake_arduino.cpp" "$HERE/harness.cpp" "$HERE/tests.cpp" "$HERE/sketch_wrapper.cpp" \
        "$SKETCH_DIR"/*.cpp \
        -o "$BUILD_DIR/mm_tests" > "$BUILD_DIR/logs/build.log" 2>&1; then
    echo "BUILD FAILED"
    cat "$BUILD_DIR/logs/build.log"
    exit 2
fi
if [ -s "$BUILD_DIR/logs/build.log" ]; then
    echo "Compiler messages (build succeeded):"
    cat "$BUILD_DIR/logs/build.log"
fi

passed=0
failed=0
: > "$BUILD_DIR/summary.txt"
for t in $("$BUILD_DIR/mm_tests" --list); do
    "$BUILD_DIR/mm_tests" "$t" > "$BUILD_DIR/logs/$t.log" 2>&1
    rc=$?
    if [ "$QUIET" = "1" ]; then
        grep -E "^(PASS|FAIL) " "$BUILD_DIR/logs/$t.log"
    else
        cat "$BUILD_DIR/logs/$t.log"
    fi
    if [ $rc -eq 0 ]; then
        passed=$((passed + 1))
        echo "PASS $t" >> "$BUILD_DIR/summary.txt"
    else
        failed=$((failed + 1))
        echo "FAIL $t" >> "$BUILD_DIR/summary.txt"
        if ! grep -q -E "^FAIL " "$BUILD_DIR/logs/$t.log"; then
            echo "FAIL $t  (the test program stopped early, exit code $rc)"
        fi
    fi
done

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
