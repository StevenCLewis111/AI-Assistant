@echo off
rem Starts the assistant window with no console. Terminal version: run.bat cli   Debugging: run.bat debug   Without her picture: run.bat safe
cd /d "%~dp0"
if not exist .venv (echo Run setup.bat first. & pause & exit /b 1)
if /i "%1"=="cli" (.venv\Scripts\python.exe main.py --cli & exit /b)
if /i "%1"=="safe" (set SCARLETT_SAFE=1)
if /i "%1"=="debug" (.venv\Scripts\python.exe main.py --debug & pause & exit /b)
start "" .venv\Scripts\pythonw.exe main.py
