#!/bin/sh
# ONE COMMAND: every check on the exported STL files, then the seeded faults.
# Exit code 0 only if every check passes and every mutant is caught.
# The full output is also kept in tests/case/last_run.txt.
#
#     sh tests/case/run.sh                  everything (4 to 8 minutes)
#     sh tests/case/run.sh --no-mutants     checks 1 to 8 and the rebuild rehearsal, no seeded faults (about 45 seconds)
#     sh tests/case/run.sh --only 3,5       some check groups only
HERE="$(cd "$(dirname "$0")" && pwd)"
B="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$B" ]; then
    APP="$(mdfind -name Blender.app 2>/dev/null | head -1)"
    B="$APP/Contents/MacOS/Blender"
fi
if [ ! -x "$B" ]; then
    echo "Blender not found. Set BLENDER=/path/to/Blender" >&2
    exit 3
fi
mkdir -p "$HERE/_work"
RC="$HERE/_work/exit_code"
echo 99 > "$RC"
{ "$B" --background --factory-startup --python-exit-code 1 --python "$HERE/run_checks.py" -- "$@" 2>&1; echo $? > "$RC"; } \
    | grep -v -e "sort_method" -e "^Timer 'STL" | tee "$HERE/last_run.txt"
exit "$(cat "$RC")"
