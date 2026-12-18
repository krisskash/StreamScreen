@echo off
REM ==========================================================================
REM  Build TwitchStreamScreen.exe
REM  Run this from the folder with twitch_stream_screen.py and res\fonts\roboto-mono.
REM ==========================================================================
cd /d "%~dp0"

if not exist "twitch_stream_screen.py" (
    echo ERROR: twitch_stream_screen.py not found in this folder.
    pause & exit /b 1
)
if not exist "res\fonts\roboto-mono" (
    echo ERROR: "res\fonts\roboto-mono" not found.
    pause & exit /b 1
)

echo Installing build dependencies...
py -3.12 -m pip install --upgrade -r requirements.txt
if errorlevel 1 ( echo pip failed & pause & exit /b 1 )

set ICON_ARGS=
set ICON_DATA=
if exist "res\icons\monitor-icon-17865\icon.ico" (
    set ICON_ARGS=--icon "res\icons\monitor-icon-17865\icon.ico"
    set ICON_DATA=--add-data "res\icons\monitor-icon-17865;res\icons\monitor-icon-17865"
)

echo Building exe (this takes a few minutes)...
py -3.12 -m PyInstaller --noconfirm --clean --onefile ^
  --name TwitchStreamScreen ^
  %ICON_ARGS% ^
  --paths "." ^
  --add-data "res\fonts\roboto-mono\RobotoMono-Bold.ttf;res\fonts\roboto-mono" ^
  --add-data "res\fonts\roboto-mono\RobotoMono-Regular.ttf;res\fonts\roboto-mono" ^
  %ICON_DATA% ^
  --collect-submodules obsws_python ^
  --exclude-module numpy ^
  --exclude-module library ^
  --exclude-module twitchAPI ^
  --exclude-module aiohttp ^
  --exclude-module tkinter ^
  --noupx ^
  twitch_stream_screen.py

if errorlevel 1 ( echo BUILD FAILED & pause & exit /b 1 )

echo.
echo Done:  dist\TwitchStreamScreen.exe
echo If it closes instantly, run it from a Command Prompt to see the error,
echo and check twitch-screen-error.log next to the exe.
pause
