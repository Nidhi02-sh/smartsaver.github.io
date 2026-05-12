@echo off
cd /d "%~dp0"
echo Installing SmartSaver requirements...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Failed to install requirements. Make sure Python is installed and added to PATH.
  pause
  exit /b 1
)
echo.
echo Starting SmartSaver...
python -m flask --app app run --debug
pause
