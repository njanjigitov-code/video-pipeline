@echo off
cd /d "%~dp0"
echo Installing voice and hearing libraries (edge-tts, gTTS, SpeechRecognition)...
".venv\Scripts\python.exe" -m pip install edge-tts gTTS SpeechRecognition
echo.
echo DONE. To test the voice run proverka_golosa.bat
pause
