@echo off
rem One-time setup: makes a private Python environment (.venv) and installs the add-ons. Run it again any time to update them.
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version || (echo Python isn't installed. Get Python 3.12 from python.org, tick "Add to PATH", then run this again. & pause & exit /b 1)
if not exist .venv %PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.
python main.py --check
echo.
where ollama >nul 2>nul || if not exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (echo. & echo One more thing: install Ollama from https://ollama.com/download for the local brain. & start https://ollama.com/download)
echo Setup done. Start the assistant with run.bat
pause
