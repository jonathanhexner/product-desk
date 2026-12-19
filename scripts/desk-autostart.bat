@echo off
rem Start the desk (with phone access when prefs.json has it) and the voice door, minimized. Used by the
rem "product-desk" sign-in task. Usage: scripts\desk-autostart.bat [project folder]
start "product-desk" /min "%~dp0..\.venv\Scripts\python.exe" -m product_desk %1 --no-browser
start "product-desk voice" /min "%~dp0..\.venv\Scripts\python.exe" -m product_desk.voice
