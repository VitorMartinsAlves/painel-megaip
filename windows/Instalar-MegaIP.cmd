@echo off
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
if errorlevel 1 (
  echo.
  echo Instalacao interrompida. Confira a mensagem acima.
  pause
  exit /b 1
)
echo.
echo Instalacao concluida.
pause
