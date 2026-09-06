@echo off
chcp 65001 >nul
cd /d C~/social-auto-upload
call .venv\Scripts\activate.bat
"c~/.social-auto-upload/tools/biliup/windows-x86_64/biliup.exe" -u "C~/.social-auto-upload/accounts/bilibili/fengyuwang.json" login
echo.
pause