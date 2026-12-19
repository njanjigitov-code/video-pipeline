@echo off
chcp 65001 >nul
setlocal
rem Установка Джарвиса с голосом: копия старых файлов, распаковка, замена, установка голоса.
set "J=E:\JARVIS"

set "ZIP=%~dp0jarvis_voice.zip"
if not exist "%ZIP%" set "ZIP=%USERPROFILE%\Downloads\jarvis_voice.zip"
if not exist "%ZIP%" (
    echo [!] Не нашёл jarvis_voice.zip ни рядом с этим файлом, ни в папке Загрузки.
    echo     Положите USTANOVKA.bat и jarvis_voice.zip в одну папку и запустите снова.
    pause
    exit /b 1
)
if not exist "%J%\main.py" (
    echo [!] Не нашёл Джарвиса в %J%
    pause
    exit /b 1
)

echo [1/4] Делаю копию старых файлов...
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
set "B=%J%\backup\%TS%"
mkdir "%B%\tools"
copy /y "%J%\main.py" "%B%\" >nul
copy /y "%J%\autopilot.py" "%B%\" >nul
copy /y "%J%\tools\voice.py" "%B%\tools\" >nul
copy /y "%J%\tools\ears.py" "%B%\tools\" >nul
if exist "%J%\tools\voiceover.py" copy /y "%J%\tools\voiceover.py" "%B%\tools\" >nul
echo       Копия лежит в %B%

echo [2/4] Распаковываю архив...
set "X=%TEMP%\jarvis_voice_new"
if exist "%X%" rmdir /s /q "%X%"
powershell -NoProfile -Command "Expand-Archive -LiteralPath $env:ZIP -DestinationPath $env:X -Force"
if not exist "%X%\main.py" (
    echo [!] Не получилось распаковать архив. Старые файлы не тронуты.
    pause
    exit /b 1
)

echo [3/4] Кладу новые файлы в %J%...
copy /y "%X%\main.py" "%J%\" >nul
copy /y "%X%\autopilot.py" "%J%\" >nul
copy /y "%X%\ustanovit_golos.bat" "%J%\" >nul
copy /y "%X%\proverka_golosa.bat" "%J%\" >nul
copy /y "%X%\README*.txt" "%J%\" >nul
copy /y "%X%\tools\*.py" "%J%\tools\" >nul
rmdir /s /q "%X%"

echo [4/4] Устанавливаю красивый голос (нужен интернет)...
"%J%\.venv\Scripts\python.exe" -m pip install -q edge-tts gTTS SpeechRecognition

echo.
echo ГОТОВО! Сейчас Джарвис поздоровается новым голосом...
cd /d "%J%"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -c "from tools.voice import speak; speak('Здравствуйте! Я Джарвис. Теперь у меня новый голос. Как вам?')"
echo.
echo Если что-то сломалось: верните файлы из %B%
pause
