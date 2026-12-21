@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -X utf8 backend\manage.py setup_studio
pause
