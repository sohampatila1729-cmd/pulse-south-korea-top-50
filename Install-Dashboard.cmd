@echo off
setlocal
cd /d "%~dp0"
set "UV_CACHE_DIR=%CD%\.uv-cache"
set "PY=.venv\Scripts\python.exe"
where uv >nul 2>nul
if errorlevel 1 goto pipsetup
if not exist "%PY%" uv venv --python 3.11 .venv
if not exist "%PY%" goto failed
uv pip install --python "%PY%" -r requirements.txt
if errorlevel 1 goto failed
goto check
:pipsetup
if not exist "%PY%" py -3.11 -m venv .venv
if not exist "%PY%" goto failed
"%PY%" -m ensurepip
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:check
"%PY%" -c "import streamlit,pandas,plotly; print('Streamlit',streamlit.__version__,'pandas',pandas.__version__,'Plotly',plotly.__version__)"
if errorlevel 1 goto failed
echo Dashboard packages verified. You can close this window.
pause
exit /b 0
:failed
echo Installation failed. Check internet connectivity and the error above.
pause
exit /b 1
