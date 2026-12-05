@echo off
setlocal
if /i "%~1"=="--no-launcher" goto direct
if /i "%~1"=="--help" goto help
if not exist "%~dp0Companion\mickey-abc.Companion.exe" goto setup
if "%~1"=="" goto companion
"%~dp0Companion\mickey-abc.Companion.exe" %*
exit /b %errorlevel%
:companion
start "" "%~dp0Companion\mickey-abc.Companion.exe"
exit /b
:direct
if not exist "%~dp0Game\MickeyABC.exe" goto setup
pushd "%~dp0"
"Game\MickeyABC.exe" %*
set "gameResult=%errorlevel%"
popd
exit /b %gameResult%
:help
echo Play.cmd opens Companion.
echo Play.cmd --no-launcher --widescreen --fullscreen starts the native game directly.
echo First run Setup.cmd "C:\Games\Original Mickey ABC" or use Companion's Setup.
exit /b
:setup
echo Run Setup.cmd with your original .7z download, ZIP or game folder first.
exit /b 1
