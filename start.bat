@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND=%ROOT%backend"
set "FRONTEND=%ROOT%frontend"
set "VENV=%BACKEND%\.venv\Scripts"

echo ============================================
echo  GrabCAD Scraper - Starting App
echo ============================================

:: ---- Check Node / npm ----
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js not found. Please install from https://nodejs.org
    pause
    exit /b 1
)

:: ---- Install frontend deps if missing ----
if not exist "%FRONTEND%\node_modules" (
    echo [Setup] Installing frontend dependencies, please wait...
    pushd "%FRONTEND%"
    npm install
    popd
    echo [Setup] Done.
)

:: ---- Install backend deps if venv missing ----
if not exist "%VENV%\uvicorn.exe" (
    echo [Setup] Creating Python virtual environment...
    python -m venv "%BACKEND%\.venv"
    echo [Setup] Installing Python dependencies...
    "%VENV%\pip.exe" install -r "%BACKEND%\requirements.txt"
    echo [Setup] Done.
)

:: ---- Start backend ----
echo [1/2] Starting backend on http://localhost:8000 ...
start "GrabCAD Backend" cmd /k "cd /d "%BACKEND%" && "%VENV%\uvicorn.exe" main:app --host 0.0.0.0 --port 8000 --reload"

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
