@echo off
setlocal
rem Jarvis voice installer: backup old files, unpack, replace, install libraries.
set "J=E:\JARVIS"

set "ZIP=%~dp0jarvis_voice.zip"
if not exist "%ZIP%" set "ZIP=%USERPROFILE%\Downloads\jarvis_voice.zip"
if not exist "%ZIP%" (
    echo [!] jarvis_voice.zip not found next to this file or in Downloads.
    echo     Put USTANOVKA.bat and jarvis_voice.zip in one folder and run again.
    pause
    exit /b 1
)
if not exist "%J%\main.py" (
    echo [!] Jarvis not found in %J%
    pause
    exit /b 1
)

echo [1/4] Backing up old files...
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
set "B=%J%\backup\%TS%"
mkdir "%B%\tools"
copy /y "%J%\main.py" "%B%\" >nul
copy /y "%J%\autopilot.py" "%B%\" >nul
copy /y "%J%\tools\voice.py" "%B%\tools\" >nul
copy /y "%J%\tools\ears.py" "%B%\tools\" >nul
if exist "%J%\tools\voiceover.py" copy /y "%J%\tools\voiceover.py" "%B%\tools\" >nul
echo       Backup: %B%

echo [2/4] Unpacking...
set "X=%TEMP%\jarvis_voice_new"
if exist "%X%" rmdir /s /q "%X%"
powershell -NoProfile -Command "Expand-Archive -LiteralPath $env:ZIP -DestinationPath $env:X -Force"
if not exist "%X%\main.py" (
    echo [!] Could not unpack the archive. Old files are untouched.
    pause
    exit /b 1
)

echo [3/4] Copying new files to %J%...
copy /y "%X%\main.py" "%J%\" >nul
copy /y "%X%\autopilot.py" "%J%\" >nul
copy /y "%X%\ustanovit_golos.bat" "%J%\" >nul
copy /y "%X%\proverka_golosa.bat" "%J%\" >nul
copy /y "%X%\README*.txt" "%J%\" >nul
copy /y "%X%\tools\*.py" "%J%\tools\" >nul
rmdir /s /q "%X%"

echo [4/4] Installing libraries (internet needed)...
"%J%\.venv\Scripts\python.exe" -m pip install -q edge-tts gTTS SpeechRecognition

echo.
echo DONE! Jarvis will now say hello with the new voice...
cd /d "%J%"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -m tools.voice
echo.
echo If something broke, restore files from %B%
pause
