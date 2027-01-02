# VIAI Termux AArch64 — Android Edition

VIAI 0.5.3 Termux Edition — отдельный source bundle для Android ARM64. Это консольный вариант общего VIAI: используются те же тесты, формула VIAISCORE, локальная SQLite-модель результатов, JSON export и серверный протокол загрузки.

## Целевая платформа

- Android 13 / API 33 или новее.
- Termux из актуального поддерживаемого источника.
- ABI: AArch64 / `aarch64` / `arm64-v8a`.
- Python из репозитория Termux, версия 3.10+.
- Без root, Docker, proot и Linux/glibc-бинарников.

Эта сборка рассчитана именно на AArch64. Она не содержит ARMv7/AArch32 wheels. Python-исходники архитектурно переносимы, но нативные расширения должны собираться или устанавливаться внутри Termux для Android/Bionic и конкретного ABI.

## Сборка source bundle на Ubuntu x86_64

Из корня исходного проекта выполните:

```sh
sh termux/package_source.sh
```

На выходе создаётся `dist/VIAI-Termux-AArch64.zip`. Это source-only архив: он не включает Linux `.so`, Windows DLL, `.env`, локальные базы, виртуальные окружения или байткод Python. Предварительные Android wheels намеренно не включены: они не являются переносимыми с Ubuntu/glibc.

## Установка в Termux

Распакуйте архив в домашний каталог Termux, например `~/VIAI-Termux-AArch64`, затем выполните:

```sh
cd ~/VIAI-Termux-AArch64
sh install.sh
```

Или напрямую:

```sh
sh termux/install.sh
```

Установщик проверяет Termux `PREFIX`, Android API, AArch64 ABI, свободное место и Python. Он устанавливает Python, clang, make, pkg-config, libsodium, libffi и OpenSSL через `pkg`; NumPy и psutil устанавливаются как необязательные пакеты. PyNaCl пытается собраться против Termux libsodium. Если это не получилось, CPU/RAM/Storage тесты остаются доступны, но encrypted upload будет выключен до установки PyNaCl.

Запуск:

```sh
sh run.sh
# либо после установки, если создан симлинк в $PREFIX/bin:
viai
```

## Что доступно

1. Quick Benchmark — CPU single/multi, RAM throughput и Storage sequential.
2. Full Benchmark — дополнительные AI CPU матричные тесты, random RAM/Storage и GPU probe.
3. CPU Tests.
4. RAM Tests.
5. Storage Tests.
6. AI / LLM Tests — только при доступном совместимом Ollama endpoint.
7. View Last Results.
8. Upload Results.
9. System Information.
10. Settings.

Quick и Full используют общие benchmark-функции VIAI. Недоступные тесты получают `SKIP`, а не фиктивный `PASS`. GPU/PyTorch, CUDA/ROCm, TensorRT, специализированные NPU и desktop GUI не устанавливаются. На обычном Android GPU-тест VIAI будет `SKIP`, пока не появится поддерживаемый runtime.

## Настройки и данные

Все пользовательские данные хранятся отдельно от каталога исходников:

```text
~/.viai/
├── config.json
├── viai.sqlite3
├── hardware_profile.json
├── results/
├── logs/
│   ├── install.log
│   └── viai.log
├── cache/
├── temp/
└── venv/
```

`config.json` создаётся при первой установке и не перезаписывается. Основные параметры:

```json
{
  "ollama": {
    "url": "http://127.0.0.1:11434",
    "model": "",
    "embedding_model": "qwen3-embedding:0.6b"
  },
  "upload": {
    "url": "https://vitalinvent.com/viai/api/upload.php",
    "public_key": ""
  }
}
```

Для LLM укажите URL совместимого Ollama на телефоне или в локальной сети. Termux Edition не запускает Linux installer Ollama на Android и не скачивает модель без отдельного подтверждения в меню.

Для загрузки результатов укажите только публичный ключ сервера в `upload.public_key`. Закрытый ключ, пароль БД, API token и другие серверные секреты на телефоне не нужны. Локальные результаты сохраняются независимо от успешности отправки.

## Нагрузка и ограничения Android

- Начинайте с Quick Benchmark.
- Для снижения нагрева многопоточный CPU тест по умолчанию ограничен четырьмя процессами.
- Android может ограничивать фоновые процессы; держите Termux открытым во время теста.
- Battery Saver и thermal throttling влияют на результат. Повторяйте тесты в одинаковых условиях.
- Не запускайте stress-профиль на мобильной платформе длительное время.
- Временные файлы создаются в `~/.viai/temp/`.

## Диагностика

```sh
uname -m
python --version
sh termux/verify.sh
python -c 'import sqlite3; print(sqlite3.sqlite_version)'
python -c 'import nacl; print("PyNaCl OK")'  # optional upload dependency
```

Логи установки: `~/.viai/logs/install.log`.
Логи приложения: `~/.viai/logs/viai.log`.
