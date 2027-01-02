#!/data/data/com.termux/files/usr/bin/sh
# POSIX sh launcher for Termux.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
VIAI_HOME="$HOME/.viai"
VENV_PYTHON="$VIAI_HOME/venv/bin/python"
mkdir -p "$VIAI_HOME/temp" "$VIAI_HOME/cache"
TMPDIR="$VIAI_HOME/temp"
XDG_CACHE_HOME="$VIAI_HOME/cache"
export TMPDIR XDG_CACHE_HOME
cd "$ROOT"
if [ -x "$VENV_PYTHON" ]; then
  exec "$VENV_PYTHON" "$ROOT/main_cli.py" "$@"
fi
exec python "$ROOT/main_cli.py" "$@"
