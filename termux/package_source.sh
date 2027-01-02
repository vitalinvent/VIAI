#!/bin/sh
# Build a source-only Android AArch64 bundle on Ubuntu/Linux x86_64.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
OUT=${1:-"$ROOT/dist/VIAI-Termux-AArch64.zip"}
OUT_DIR=$(dirname -- "$OUT")
mkdir -p "$OUT_DIR"
STAGE=$(mktemp -d "${TMPDIR:-/tmp}/viai-termux.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT HUP INT TERM
PKG="$STAGE/VIAI-Termux-AArch64"
mkdir -p "$PKG"

cp "$ROOT/main_cli.py" "$PKG/"
cp "$ROOT/viai" "$PKG/"
cp "$ROOT/install.sh" "$PKG/"
cp "$ROOT/run.sh" "$PKG/"
cp "$ROOT/.env.example" "$PKG/"
cp "$ROOT/requirements-upload.txt" "$PKG/"
cp "$ROOT/LICENSE" "$PKG/"
cp "$ROOT/README.md" "$PKG/README-PROJECT.md"
cp -R "$ROOT/configs" "$PKG/"
cp -R "$ROOT/vitalbench" "$PKG/"
cp -R "$ROOT/termux" "$PKG/"
mkdir -p "$PKG/docs"
cp "$ROOT/docs/SCORING.md" "$PKG/docs/"

# Source-only package: never ship host Python bytecode, venvs, .so or secrets.
find "$PKG" -type d \( -name __pycache__ -o -name .pytest_cache -o -name .venv \) -prune -exec rm -rf {} +
find "$PKG" -type f \( -name '*.pyc' -o -name '*.pyo' -o -name '*.so' -o -name '*.dll' -o -name '*.dylib' -o -name '.env' -o -name '*.sqlite*' \) -delete
if find "$PKG" -type f \( -name '*.so' -o -name '.env' -o -name '*.sqlite*' \) | grep . >/dev/null 2>&1; then
  echo "Refusing to package native host binaries, private env or local databases." >&2
  exit 3
fi
(cd "$STAGE" && zip -qr "$OUT" VIAI-Termux-AArch64)
echo "Created source-only package: $OUT"
