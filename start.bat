@echo off
cd /d "%~dp0backend"
echo Starting AI Skill Gap Analyzer... close this window to stop it.
start "" http://127.0.0.1:8000
python -m uvicorn main:app
pause
