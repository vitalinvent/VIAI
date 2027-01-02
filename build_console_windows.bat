@echo off
setlocal
cd /d "%~dp0"
if exist "build\VIAI-CLI" rmdir /s /q "build\VIAI-CLI"
if exist "dist\VIAI-CLI.exe" del /q "dist\VIAI-CLI.exe"
python -m pip install -r requirements-build.txt -r requirements-upload.txt
if errorlevel 1 exit /b 1
if exist "assets\logo.ico" (
  if exist "version_info.txt" (
    python -m PyInstaller --onefile --console --clean --name="VIAI-CLI" --icon="assets\logo.ico" --version-file="version_info.txt" --collect-submodules nacl main_cli.py
  ) else (
    python -m PyInstaller --onefile --console --clean --name="VIAI-CLI" --icon="assets\logo.ico" --collect-submodules nacl main_cli.py
  )
) else (
  python -m PyInstaller --onefile --console --clean --name="VIAI-CLI" --collect-submodules nacl main_cli.py
)

if errorlevel 1 exit /b 1
if not exist "dist\VIAI-CLI.exe" (
  echo ERROR: dist\VIAI-CLI.exe was not created.
  exit /b 1
)
echo Built console-only executable: dist\VIAI-CLI.exe
echo Launch this executable from cmd.exe or PowerShell to use the interactive CLI.
