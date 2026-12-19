@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
".venv\Scripts\python.exe" -c "from tools.voice import speak; speak('Здравствуйте! Я Джарвис. Теперь у меня новый голос. Как вам?')"
pause
