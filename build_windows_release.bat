@echo off
setlocal
cd /d "%~dp0"
call build_windows.bat
if errorlevel 1 exit /b 1
call build_console_windows.bat
if errorlevel 1 exit /b 1
if not exist "dist\VIAI.exe" exit /b 1
if not exist "dist\VIAI-CLI.exe" exit /b 1
if not exist "dist\VIAI-portable-windows" mkdir "dist\VIAI-portable-windows"
copy /Y "dist\VIAI.exe" "dist\VIAI-portable-windows\VIAI.exe" >nul
copy /Y "dist\VIAI-CLI.exe" "dist\VIAI-portable-windows\VIAI-CLI.exe" >nul
copy /Y ".env.example" "dist\VIAI-portable-windows\.env.example" >nul
(
  echo VIAI Portable Windows 0.5.1
  echo.
  echo GUI: VIAI.exe
  echo Interactive terminal: VIAI-CLI.exe
  echo Run VIAI-CLI.exe from cmd.exe or PowerShell. It does not start the GUI.
  echo.
  echo For encrypted upload, copy .env.example to .env beside the EXE files
  echo and set VIAI_UPLOAD_PUBLIC_KEY. Never put the server private key here.
) > "dist\VIAI-portable-windows\README-FIRST-RU.txt"
echo Portable package created: dist\VIAI-portable-windows
