@echo off
rem Start the product desk and open the browser. Usage: scripts\desk.bat [project folder]
"%~dp0..\.venv\Scripts\python.exe" -m product_desk %*
