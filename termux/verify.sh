#!/data/data/com.termux/files/usr/bin/sh
set -eu
ARCH=$(uname -m)
case "$ARCH" in aarch64|arm64) ;; *) echo "Unsupported architecture: $ARCH" >&2; exit 2 ;; esac
PYTHON=${PYTHON:-python}
"$PYTHON" - <<'PY'
import importlib.util, platform, sqlite3, sys
print("VIAI Termux runtime check")
print("Python:", sys.version.split()[0])
print("Architecture:", platform.machine())
print("SQLite:", sqlite3.sqlite_version)
for module in ("numpy", "psutil", "nacl", "torch", "onnxruntime"):
    print(f"{module}:", "available" if importlib.util.find_spec(module) else "not installed (optional)")
PY
