@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 echo Python launcher (py) not found. Install Python 3.11+ first.
 pause
 exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -m venv .venv
if errorlevel 1 (
 echo Could not create Python virtual environment.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
 echo Python dependency installation failed. Check internet access.
 pause
 exit /b 1
)
if not exist ".env" copy ".env.example" ".env" >nul
if not exist ".env" (
 echo Could not create .env file.
 pause
 exit /b 1
)
echo.
echo Setup complete. Now edit .env and configure MySQL.
echo Next: .venv\Scripts\python.exe check_db.py
echo Next: .venv\Scripts\python.exe create_admin.py
echo Finally: run_windows.bat
pause
