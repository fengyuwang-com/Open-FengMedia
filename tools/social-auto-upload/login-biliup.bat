@echo off
chcp 65001 >nul
title B站登录 - 扫码登录
cd /d "C~/social-auto-upload"

echo.
echo  ============================================
echo     B站登录 - biliup
echo  ============================================
echo.
echo  终端里会显示二维码，用手机B站APP扫码
echo  如果二维码显示不全，打开目录下的 qrcode.png 扫码
echo.

call .venv\Scripts\activate.bat

echo  正在启动biliup登录...
python -c "from uploader.bilibili_uploader.runtime import ensure_biliup_binary; print(f'biliup路径: {ensure_biliup_binary()}')"

sau bilibili login --account fengyuwang
echo.
echo  ============================================
echo  登录流程已完成！
echo  按任意键关闭此窗口...
pause >nul
