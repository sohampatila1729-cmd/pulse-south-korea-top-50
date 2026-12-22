@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto setup
"%PY%" -c "import streamlit,pandas,plotly" >nul 2>&1
if errorlevel 1 goto setup
echo Starting PULSE at http://127.0.0.1:8501
echo Keep this window open. Press Ctrl+C to stop the dashboard.
"%PY%" -X utf8 -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.serverAddress 127.0.0.1 --server.headless false --server.showEmailPrompt false
if errorlevel 1 pause
exit /b
:setup
echo Please run Install-Dashboard.cmd in this folder first.
pause
exit /b 1
