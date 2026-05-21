@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND=%ROOT%backend"
set "FRONTEND=%ROOT%frontend"
set "VENV=%BACKEND%\.venv\Scripts"

echo ============================================
echo  GrabCAD Scraper - Starting App
echo ============================================

:: ---- Start backend using venv uvicorn ----
echo [1/2] Starting backend on http://localhost:8000 ...
start "GrabCAD Backend" cmd /k "cd /d "%BACKEND%" && "%VENV%\uvicorn.exe" main:app --host 0.0.0.0 --port 8000 --reload"

:: ---- Give backend a moment to boot ----
timeout /t 2 /nobreak >nul

:: ---- Start frontend ----
echo [2/2] Starting frontend on http://localhost:5173 ...
start "GrabCAD Frontend" cmd /k "cd /d "%FRONTEND%" && npm run dev"

:: ---- Open browser ----
timeout /t 4 /nobreak >nul
start http://localhost:5173

echo.
echo ============================================
echo  App is running!
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:5173
echo  Close the two terminal windows to stop.
echo ============================================
pause
