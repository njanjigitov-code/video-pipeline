@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Устанавливаю красивый голос (edge-tts и Google TTS)...
".venv\Scripts\python.exe" -m pip install edge-tts gTTS SpeechRecognition
echo.
echo Готово. Проверить голос: proverka_golosa.bat
pause
