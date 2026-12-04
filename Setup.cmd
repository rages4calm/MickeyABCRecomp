@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.git" goto source
if exist "%~dp0Companion\mickey-abc.Companion.exe" goto packaged
:source
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup.ps1" -Game "%~1"
exit /b %errorlevel%
:packaged
if "%~1"=="" goto reused
"%~dp0Companion\mickey-abc.Companion.exe" --prepare --source "%~1"
exit /b %errorlevel%
:reused
"%~dp0Companion\mickey-abc.Companion.exe" --prepare
exit /b %errorlevel%
