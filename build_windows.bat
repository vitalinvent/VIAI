@echo off
setlocal
cd /d "%~dp0"
if exist "build\VIAI" rmdir /s /q "build\VIAI"
if exist "dist\VIAI.exe" del /q "dist\VIAI.exe"
python -m pip install -r requirements-build.txt -r requirements-upload.txt
if errorlevel 1 exit /b 1
if exist "assets\logo.ico" (
  if exist "version_info.txt" (
    python -m PyInstaller --onefile --noconsole --clean --name="VIAI" --icon="assets\logo.ico" --version-file="version_info.txt" --collect-submodules nacl main.py
  ) else (
    python -m PyInstaller --onefile --noconsole --clean --name="VIAI" --icon="assets\logo.ico" --collect-submodules nacl main.py
  )
) else (
  python -m PyInstaller --onefile --noconsole --clean --name="VIAI" --collect-submodules nacl main.py
)

if errorlevel 1 exit /b 1
if not exist "dist\VIAI.exe" (
  echo ERROR: dist\VIAI.exe was not created.
  exit /b 1
)
echo Built GUI executable: dist\VIAI.exe
