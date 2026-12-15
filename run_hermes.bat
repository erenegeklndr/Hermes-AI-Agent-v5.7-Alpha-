@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python app.py
if %ERRORLEVEL% neq 0 (
    echo.
    echo Hermes stopped with an error (Exit Code: %ERRORLEVEL%).
    pause
)
