#!/bin/sh
# ONE COMMAND: rebuild tray.stl, lid.stl, board_mock.stl, case_manifest.json and
# the pictures in renders/ from design/placement.json.
#
#     sh case/build.sh                      everything
#     sh case/build.sh --no-render          no pictures (3 seconds)
#     sh case/build.sh --set wall=3.0       try another value of a design number
#     sh case/build.sh --placement other.json --out /some/folder
#
# Then check the result:  sh tests/case/run.sh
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
exec "$B" --background --factory-startup --python-exit-code 1 --python "$HERE/case.py" -- "$@"
