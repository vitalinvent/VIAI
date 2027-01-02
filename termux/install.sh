#!/data/data/com.termux/files/usr/bin/sh
# VIAI Termux AArch64 Source Bundle installer. POSIX sh only.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
PREFIX_VALUE=${PREFIX:-}
ARCH=$(uname -m 2>/dev/null || echo unknown)

case "$PREFIX_VALUE" in
  */com.termux/files/usr) ;;
  *)
    echo "ERROR: run this installer from the Termux Android app (PREFIX is not Termux)." >&2
    exit 2
    ;;
esac

case "$ARCH" in
  aarch64|arm64) ;;
  *)
    echo "ERROR: this package supports Android AArch64 only; detected: $ARCH" >&2
    echo "Use the matching ARM64 Termux build and do not run Linux/glibc binaries on Android." >&2
    exit 2
    ;;
esac

ANDROID_SDK=$(getprop ro.build.version.sdk 2>/dev/null || true)
ANDROID_RELEASE=$(getprop ro.build.version.release 2>/dev/null || true)
if [ -n "$ANDROID_SDK" ]; then
  case "$ANDROID_SDK" in *[!0-9]*) echo "WARNING: cannot parse Android SDK level: $ANDROID_SDK" ;; *)
    if [ "$ANDROID_SDK" -lt 33 ]; then
      echo "ERROR: Android 13 / API 33 or later is required (detected API $ANDROID_SDK)." >&2
      exit 2
    fi
    ;;
  esac
else
  echo "WARNING: Android API level could not be read; continuing because this is Termux." >&2
fi

FREE_KB=$(df -Pk "$HOME" 2>/dev/null | awk 'NR==2 {print $4}')
case "${FREE_KB:-}" in
  ''|*[!0-9]*) echo "WARNING: free storage could not be checked." ;;
  *)
    if [ "$FREE_KB" -lt 524288 ]; then
      echo "ERROR: at least 512 MiB free storage is recommended; available: $((FREE_KB / 1024)) MiB." >&2
      exit 2
    fi
    ;;
esac

if ! command -v pkg >/dev/null 2>&1; then
  echo "ERROR: Termux pkg command not found." >&2
  exit 2
fi

printf '\nVIAI Termux AArch64 installer\n'
printf 'Android: %s (API %s)\n' "${ANDROID_RELEASE:-unknown}" "${ANDROID_SDK:-unknown}"
printf 'Architecture: %s\n' "$ARCH"
printf 'Project: %s\n\n' "$ROOT"

VIAI_HOME="$HOME/.viai"
VENV="$VIAI_HOME/venv"
mkdir -p "$VIAI_HOME/results" "$VIAI_HOME/logs" "$VIAI_HOME/cache" "$VIAI_HOME/temp"
LOG_FILE="$VIAI_HOME/logs/install.log"
: > "$LOG_FILE"
echo "Install started: $(date) / $ARCH / Android ${ANDROID_RELEASE:-unknown}" >> "$LOG_FILE"

printf 'Updating Termux packages (details: %s)\n' "$LOG_FILE"
if ! pkg update -y >> "$LOG_FILE" 2>&1; then
  echo "ERROR: pkg update failed. Last log lines:" >&2
  tail -n 40 "$LOG_FILE" >&2 || true
  exit 3
fi
if ! pkg install -y python clang make pkg-config libsodium libffi openssl zip >> "$LOG_FILE" 2>&1; then
  echo "ERROR: required Termux packages could not be installed. Last log lines:" >&2
  tail -n 40 "$LOG_FILE" >&2 || true
  exit 3
fi

# These improve optional tests, but their absence does not block the core app.
if ! pkg install -y python-numpy >> "$LOG_FILE" 2>&1; then
  echo "WARNING: python-numpy unavailable; AI CPU matrix/INT8 tests will be SKIP." >&2
fi
if ! pkg install -y python-psutil >> "$LOG_FILE" 2>&1; then
  echo "WARNING: python-psutil unavailable; VIAI will use /proc-based system probes." >&2
fi

python -m venv --system-site-packages "$VENV" >> "$LOG_FILE" 2>&1
PYTHON="$VENV/bin/python"
PYTHON_VERSION=$($PYTHON -c 'import sys; print("%d.%d" % sys.version_info[:2])')
PYTHON_OK=$($PYTHON -c 'import sys; print(1 if sys.version_info >= (3, 10) else 0)')
if [ "$PYTHON_OK" -ne 1 ]; then
  echo "ERROR: Python 3.10 or newer is required; detected $PYTHON_VERSION." >&2
  exit 2
fi
if ! "$PYTHON" -m pip install --upgrade pip setuptools wheel >> "$LOG_FILE" 2>&1; then
  echo "ERROR: pip bootstrap failed. Last installer log lines:" >&2
  tail -n 40 "$LOG_FILE" >&2 || true
  exit 3
fi

# Build the upload crypto binding against Android/Termux libsodium.
if ! SODIUM_INSTALL=system PKG_CONFIG_PATH="$PREFIX_VALUE/lib/pkgconfig" "$PYTHON" -m pip install --no-binary=PyNaCl -r "$ROOT/requirements-upload.txt" >> "$LOG_FILE" 2>&1; then
  echo "WARNING: PyNaCl could not be built. CPU/RAM/Storage benchmarks remain usable; encrypted upload is disabled until PyNaCl is installed." >&2
fi

if [ ! -f "$VIAI_HOME/config.json" ]; then
  cp "$ROOT/termux/config.json.example" "$VIAI_HOME/config.json"
  chmod 600 "$VIAI_HOME/config.json" 2>/dev/null || true
fi

# A convenience command inside the Termux PATH.
if [ -f "$ROOT/viai" ]; then
  chmod 755 "$ROOT/viai" "$ROOT/install.sh" "$ROOT/run.sh" "$ROOT/termux/run.sh" "$ROOT/termux/install.sh"
  ln -sf "$ROOT/viai" "$PREFIX_VALUE/bin/viai" 2>/dev/null || \
    echo "WARNING: could not create $PREFIX_VALUE/bin/viai; use sh $ROOT/run.sh instead." >&2
fi

# Verify the Python runtime and SQLite module before completing installation.
"$PYTHON" -c 'import platform, sqlite3, sys; print("Python:", sys.version.split()[0]); print("SQLite:", sqlite3.sqlite_version); print("Machine:", platform.machine())'

cat <<EOF2

VIAI Termux AArch64 installation completed.

Start:
  sh "$ROOT/run.sh"
  viai

User data:
  $VIAI_HOME/config.json
  $VIAI_HOME/viai.sqlite3
  $VIAI_HOME/results/
  $VIAI_HOME/logs/
  $VIAI_HOME/cache/
  $VIAI_HOME/temp/

Edit config.json to set an optional Ollama endpoint and the VIAI public
upload key. No private server keys or database credentials belong on Android.
GPU/PyTorch, CUDA/ROCm and desktop GUI tests are not installed by this bundle.
Install log: $LOG_FILE
EOF2
