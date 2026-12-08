@echo off
rem Publish this version of Scarlett to your GitHub repo (github.com/StevenCLewis111/AI-Assistant, in its Scarlett folder).
rem Uses Git and the GitHub sign-in on this PC: the first time, a GitHub sign-in window pops up.
rem Works without running setup.bat first.
cd /d "%~dp0"
where git >nul 2>nul || (echo Git isn't installed. Get it from https://git-scm.com/download/win and run this again. & pause & exit /b 1)
if exist .venv\Scripts\python.exe (set PY=.venv\Scripts\python.exe) else (where py >nul 2>nul && (set PY=py -3) || (set PY=python))
%PY% main.py --publish
echo.
pause
