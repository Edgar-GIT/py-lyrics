#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

python3 - <<'PY'
import importlib
import sys

try:
    importlib.import_module("gi")
except Exception:
    sys.stderr.write("Missing dependency: PyGObject (gi)\n")
    sys.stderr.write("Install it with: sudo apt install python3-gi gir1.2-glib-2.0\n")
    sys.exit(1)
PY

if ! python3 - <<'PY'
import importlib.util
import sys

sys.exit(0 if importlib.util.find_spec("PyInstaller") else 1)
PY
then
    python3 -m pip install --user --break-system-packages --upgrade pyinstaller
fi

rm -rf build dist __pycache__
rm -f lyrics_ascii.spec

python3 -m PyInstaller \
    --onefile \
    --clean \
    --name lyrics_ascii \
    --hidden-import gi.repository.GLib \
    --hidden-import gi.repository.Gio \
    --collect-submodules gi \
    --collect-data gi \
    lyrics_ascii.py

mv -f dist/lyrics_ascii ./lyrics_ascii
chmod +x ./lyrics_ascii

rm -rf build dist __pycache__
rm -f lyrics_ascii.spec

printf 'Build complete: %s\n' "$ROOT_DIR/lyrics_ascii"
