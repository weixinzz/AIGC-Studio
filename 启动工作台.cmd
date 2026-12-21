@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -X utf8 backend\manage.py start_replay
if errorlevel 1 pause
