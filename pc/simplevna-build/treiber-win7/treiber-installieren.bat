@echo off
rem USB-Treiber fuer NanoVNA-H4, LiteVNA 64 und AetherVNA unter Windows 7 (braucht Administratorrechte)
net session >nul 2>&1
if errorlevel 1 (
  echo Bitte mit Rechtsklick "Als Administrator ausfuehren" starten.
  if /i not "%1"=="/still" pause
  exit /b 1
)
cd /d "%~dp0"
certutil -addstore -f Root SimpleVNA-Treiber.cer
certutil -addstore -f TrustedPublisher SimpleVNA-Treiber.cer
pnputil -i -a simplevna-cdc.inf
pnputil -i -a simplevna-dfu.inf
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0treiber-binden.ps1"
if /i not "%1"=="/still" pause
