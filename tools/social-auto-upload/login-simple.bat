@echo off
chcp 65001 >nul
cd /d ~/social-auto-upload
call .venv\Scripts\activate.bat
"~/.social-auto-upload/tools/biliup/windows-x86_64/biliup.exe" -u "~/.social-auto-upload/accounts/bilibili/fengyuwang.json" login
echo.
pause