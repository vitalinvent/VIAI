#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
rm -rf build/VIAI-CLI build/VIAI dist/VIAI-CLI dist/VIAI

PYTHON_BIN="${PYTHON_BIN:-python3}"
"$PYTHON_BIN" -m pip install --upgrade pip
"$PYTHON_BIN" -m pip install -r requirements-build.txt -r requirements-upload.txt

# Build a terminal-capable one-file binary: -i must have a real TTY.
"$PYTHON_BIN" -m PyInstaller --onefile --console --clean \
  --name VIAI-CLI --collect-submodules nacl main_cli.py

# Also build the regular desktop GUI.
"$PYTHON_BIN" -m PyInstaller --onefile --noconsole --clean \
  --name VIAI main.py

mkdir -p dist/VIAI-portable-linux
cp dist/VIAI-CLI dist/VIAI-portable-linux/
cp dist/VIAI dist/VIAI-portable-linux/
cp .env.example dist/VIAI-portable-linux/
cat > dist/VIAI-portable-linux/README-FIRST-RU.txt <<'EOF'
VIAI Portable Linux

GUI: ./VIAI
CLI: ./VIAI-CLI

Для отправки результатов создайте .env рядом с исполняемыми файлами
на основе .env.example и заполните только VIAI_UPLOAD_PUBLIC_KEY.
URL сервера уже указан. Не добавляйте в .env закрытые ключи, HMAC-секреты или токены.
Для работы CLI используйте терминал.
EOF
chmod +x dist/VIAI-portable-linux/VIAI dist/VIAI-portable-linux/VIAI-CLI
chmod 600 dist/VIAI-portable-linux/.env 2>/dev/null || true
echo "Built: $(realpath dist/VIAI-portable-linux)"
