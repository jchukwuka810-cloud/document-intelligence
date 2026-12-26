@echo off
cd /d "%~dp0"

netstat -ano | findstr /c:":8000 " | findstr LISTENING >nul
if errorlevel 1 start "Document app - keep open" cmd /k .venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

netstat -ano | findstr /c:":5678 " | findstr LISTENING >nul
if errorlevel 1 start "n8n - keep open" cmd /k n8n.cmd start

echo Starting. This can take a minute or two...
:wait
timeout /t 3 /nobreak >nul
netstat -ano | findstr /c:":8000 " | findstr LISTENING >nul
if errorlevel 1 goto wait

start "" http://127.0.0.1:8000/review
start "" http://localhost:5678
