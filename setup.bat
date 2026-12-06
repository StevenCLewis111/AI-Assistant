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
rem a "Scarlett" shortcut on the desktop, with her face as the icon
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Scarlett.lnk'); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='\"%~dp0main.py\"'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0ui\assets\scarlett.ico'; $s.Description='Scarlett, your assistant'; $s.Save()" && echo Made a Scarlett shortcut on your desktop.
echo Setup done. Start the assistant with the Scarlett shortcut on your desktop (or run.bat)
pause
