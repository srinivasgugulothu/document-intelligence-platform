@echo off
rem Sets up and starts the app on Windows, then opens it in the browser.
cd /d "%~dp0"
set "PY=python"
python -c "import sys" >nul 2>&1 || set "PY=%USERPROFILE%\anaconda3\python.exe"

if not exist "backend\.venv\Scripts\python.exe" "%PY%" -m venv backend\.venv || goto :fail
backend\.venv\Scripts\python.exe -m pip install -q -r backend\requirements.txt || goto :fail

if not exist "frontend\dist\index.html" (
  pushd frontend
  call npm install || goto :fail
  call npm run build || goto :fail
  popd
)

echo Starting on http://localhost:8000 (press Ctrl+C to stop)
start "" /b cmd /c "timeout /t 6 >nul & start http://localhost:8000"
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
pause
exit /b

:fail
echo Setup failed. Read the message above.
pause
exit /b 1
