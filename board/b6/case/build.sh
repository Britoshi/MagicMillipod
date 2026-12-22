#!/bin/sh
# Build the B.6 case (tray.stl, lid.stl, case_manifest.json, renders/).  Arguments are passed on to case.py.
here=$(cd "$(dirname "$0")" && pwd)
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
PYTHONDONTWRITEBYTECODE=1 exec "$BLENDER" --background --factory-startup --python-exit-code 1 --python "$here/case.py" -- "$@"
