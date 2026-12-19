@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
title J.A.R.V.I.S. - komanda.txt
".venv\Scripts\python.exe" main.py --file
pause
