@echo off
REM ============================================================
REM  FengMedia one-click start (portable: script follows folder)
REM  Single entry: only FengMedia WebUI (23457). AI chat runs on
REM  an on-demand bridge spawned by WebUI; no separate port.
REM ============================================================
cd /d "%~dp0"

REM 1) FengMedia WebUI (chat bridge is spawned on demand by WebUI)
echo [1/1] Starting FengMedia WebUI :23457 ...
start "FengMedia WebUI" /min cmd /c "cd /d "%~dp0webui" && node dist\index.js"

timeout /t 4 >nul
start "" http://127.0.0.1:23457/
echo.
echo [OK] Started at http://127.0.0.1:23457  (chat: sidebar "Yu Feng Chat")
echo    To stop: close the minimized window (FengMedia WebUI) on the taskbar.
pause
