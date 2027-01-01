#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARCH="$(uname -m)"
case "$ARCH" in
  aarch64|arm64|armv7l|armv8l|arm) ;;
  *) echo "Unsupported Termux CPU architecture: $ARCH" >&2; exit 2 ;;
esac

if [[ -z "${PREFIX:-}" || "$PREFIX" != *"/com.termux/files/usr" ]]; then
  echo "Run this installer inside the Termux app, not in a regular Linux shell." >&2
  exit 2
fi

pkg update -y
pkg upgrade -y
pkg install -y python clang make pkg-config libsodium

cd "$ROOT"
python -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel

# Build PyNaCl against Termux's libsodium if an Android wheel is unavailable.
if ! SODIUM_INSTALL=system PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig" python -m pip install -r requirements-upload.txt; then
  echo "System-libsodium build failed; retrying PyNaCl's bundled-libsodium source build..." >&2
  python -m pip install --no-binary=PyNaCl -r requirements-upload.txt
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
fi
chmod 600 .env
mkdir -p "$HOME/.local/share/VIAI/data" "$HOME/.local/share/VIAI/exports"

cat <<EOF

VIAI Termux setup is complete.
CPU architecture: $ARCH
Launch the interactive terminal app with:
  ./termux/run.sh

For encrypted upload, edit $ROOT/.env and set VIAI_UPLOAD_PUBLIC_KEY.
The endpoint URL is already configured in .env.example.

GUI and PyInstaller Android binaries are not built here. Termux uses Android's
Bionic userspace; run VIAI from Python source in the Termux terminal.
EOF
