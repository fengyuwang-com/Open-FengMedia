@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ========================================
echo  Fengyu AI Harness - local model setup
echo ========================================
echo.
echo This key stays on this computer. It will not be written to this repository.
set /p FENGYU_LLM_API_KEY=Paste the model API key, then press Enter: 

if "%FENGYU_LLM_API_KEY%"=="" (
  echo [ERROR] No key entered. Nothing was saved.
  pause
  exit /b 1
)

setx FENGYU_LLM_API_KEY "%FENGYU_LLM_API_KEY%" >nul
if errorlevel 1 (
  echo [ERROR] Could not save the user environment variable.
  pause
  exit /b 1
)

if not exist "config\harness.local.json" copy /y "config\harness.example.json" "config\harness.local.json" >nul
echo [OK] The local key was saved as a user environment variable.
echo [NEXT] Double-click start-harness.bat to start the worker and console.
pause
