@echo off
setlocal
cd /d "%~dp0"
echo [Fengyu Harness] Starting local scheduling worker...
start "Fengyu Harness Worker" cmd /k "cd /d %CD% && python pipeline\fengyu_worker.py --loop"
echo [Fengyu Harness] Starting control console at http://127.0.0.1:23457
call webui\start-web.bat
