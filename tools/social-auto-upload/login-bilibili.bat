@echo off
chcp 65001 >nul
echo.
echo  ============================================
echo     B站登录 — 扫码一次，以后不用再登
echo  ============================================
echo.
cd /d "C~/social-auto-upload"
call .venv\Scripts\activate.bat
echo  1. 二维码会在这个窗口中显示
echo  2. 如果显示不全，打开 qrcode.png 扫码
echo  3. 打开手机 B站 APP 扫一扫
echo.
echo  按任意键开始登录...
pause >nul
echo.
sau bilibili login --account fengyuwang
echo.
if exist qrcode.png (
    echo 二维码文件已生成：qrcode.png
    echo 如果终端里二维码看不清，打开这个图片扫码
)
echo.
echo 登录完成！按任意键关闭...
pause >nul
