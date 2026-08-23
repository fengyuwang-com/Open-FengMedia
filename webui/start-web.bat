@echo off
cd /d "%~dp0"
echo Building...
call npm install >nul 2>&1
call npx tsc
if %errorlevel% neq 0 (
  echo [ERROR] Build failed.
  pause
  exit /b 1
)
echo Starting FengMedia Web UI on http://localhost:23457
node dist/index.js
