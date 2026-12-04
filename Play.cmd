@echo off
cd /d "%~dp0"
if exist "Companion\mickey-abc.Companion.exe" (
  start "" "Companion\mickey-abc.Companion.exe"
) else (
  echo Run Setup.cmd with your original game folder or ZIP first.
  pause
)
