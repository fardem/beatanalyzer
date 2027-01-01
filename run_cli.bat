@echo off
cd /d "%~dp0"
title BeatAnalyzer - Drag and Drop CLI Analyzer (Windows)
color 0A

:: The file name is always in quotes and never used inside an if block: "Song (Remix).mp3" would end the block.
set "AUDIO_FILE=%~1"
if defined AUDIO_FILE goto :check
echo ======================================================================
echo  BeatAnalyzer CLI Analyzer (Drag ^& Drop)
echo ======================================================================
echo  Drop an audio file - MP3, WAV, AAC/M4A, FLAC ... - on this
echo  .bat file in Windows Explorer to analyse it right away.
echo.
echo  Or enter the path by hand:
set /p "AUDIO_FILE=Audio file path: "
if not defined AUDIO_FILE exit /b 1
:: "Copy as path" in Explorer adds quotes
set "AUDIO_FILE=%AUDIO_FILE:"=%"

:check
if not exist "%AUDIO_FILE%" goto :not_found
:: Called directly: activate.bat holds the old path when the folder was moved
set "PY=python"
if exist "venv\Scripts\python.exe" set "PY=venv\Scripts\python.exe"

%PY% backend\analyze_cli.py "%AUDIO_FILE%"
if %errorlevel% neq 0 goto :failed

echo.
echo Done. The JSON results were saved next to the audio file.
pause
exit /b 0

:not_found
echo [ERROR] File not found: "%AUDIO_FILE%"
pause
exit /b 1

:failed
echo.
echo [ERROR] The analysis failed, see the message above.
pause
exit /b 1
