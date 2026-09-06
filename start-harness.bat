@echo off
setlocal
cd /d "%~dp0"
echo [Fenglin Harness] Starting local scheduling worker...
start "Fenglin Harness Worker" cmd /k "cd /d %CD% && python pipeline\fenglin_worker.py --loop"
echo [Fenglin Harness] Starting control console at http://127.0.0.1:23457
call webui\start-web.bat
