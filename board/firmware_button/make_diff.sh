#!/bin/bash
# Writes button_version.diff: the button sketch against the original sensor sketch.
#   ./make_diff.sh /path/to/original/MagicMillipod-repository
# Only reads the original. Files that exist on one side only are shown whole.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${1:?give the folder of the original sketch}"
NEW="$HERE/MagicMillipod"
OUT="$HERE/button_version.diff"
: > "$OUT"
{ (cd "$SRC" && ls *.ino *.hpp *.cpp 2>/dev/null); (cd "$NEW" && ls *.ino *.hpp *.cpp 2>/dev/null); } | sort -u |
while read -r f; do
    a="$SRC/$f"; b="$NEW/$f"; la="original/$f"; lb="button/$f"
    [ -f "$a" ] || { a=/dev/null; la=/dev/null; }
    [ -f "$b" ] || { b=/dev/null; lb=/dev/null; }
    diff -u --label "$la" --label "$lb" "$a" "$b" >> "$OUT"
done
echo "wrote $OUT"
