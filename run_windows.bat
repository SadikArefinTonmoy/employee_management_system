@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run setup_windows.bat first.
 pause
 exit /b 1
)
if not exist ".env" (
 echo Create .env with correct MySQL settings first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" check_db.py
if errorlevel 1 (
 echo Check the MySQL server, .env settings and database setup.
 pause
 exit /b 1
)
echo Open http://127.0.0.1:5000 after the server starts.
".venv\Scripts\python.exe" app.py
pause
