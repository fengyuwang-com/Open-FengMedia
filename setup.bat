@echo off
REM ╔══════════════════════════════════════════════════════╗
REM ║  FengMedia Marketing Hub — 一键设置                 ║
REM ╚══════════════════════════════════════════════════════╝
cd /d "%~dp0"

echo.
echo ══════════════════════════════════════════════════════
echo  FengMedia Marketing Hub 设置
echo ══════════════════════════════════════════════════════
echo.

REM 1. 启动 Docker 服务 (via WSL2)
echo [1/5] 启动 Docker 服务 (WSL2) ...
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/FengProj/FengOffice/newsletter && docker compose up -d" 2>nul && echo   ✅ Listmonk → http://localhost:9000 || echo   ⚠️  Listmonk 启动失败
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/FengProj/FengOffice && docker compose up -d" 2>nul && echo   ✅ Twenty CRM → http://localhost:3002 || echo   ⚠️  CRM 启动失败
echo.

REM 2. 设置 Windows 定时任务
echo [2/5] 设置定时任务 ...
MSYS_NO_PATHCONV=1 cmd.exe /c "schtasks /query /tn FengMedia-Daily" >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✅ FengMedia-Daily 已存在（每天 08:30）
) else (
    MSYS_NO_PATHCONV=1 cmd.exe /c "schtasks /create /tn FengMedia-Daily /tr "%~dp0daily-run.bat" /sc daily /st 08:30 /f" >nul 2>&1
    echo   ✅ FengMedia-Daily 已创建（每天 08:30）
)
echo.

REM 3. 检查 B站登录
echo [3/5] 检查 B站登录 ...
if exist "%USERPROFILE%\.social-auto-upload\accounts\bilibili\fengyuwang.json" (
    echo   ✅ B站已登录
) else (
    echo   ⚠️  请运行: cd tools\social-auto-upload ^&^& python login_bilibili.py
)
echo.

REM 4. 验证服务
echo [4/5] 验证服务 ...
curl -s http://localhost:9000/ >nul 2>&1 && echo   ✅ Listmonk 在线 || echo   ⚠️  Listmonk 离线
curl -s http://localhost:3002/healthz >nul 2>&1 && echo   ✅ Twenty CRM 在线 || echo   ⚠️  CRM 离线
echo.

REM 5. 验证流水线
echo [5/5] 验证流水线 ...
set OK=0
for %%f in (step0_crawl step1_script step1b_images step2_tts step3_render step4_queue step5_publish step6_feedback step7_embed) do (
    if exist "pipeline\%%f.py" (set /a OK+=1)
)
echo   ✅ %OK%/9 个流水线脚本就位
echo.

echo ══════════════════════════════════════════════════════
echo  设置完成！
echo  全自动: daily-run.bat | 手动: python pipeline/run_all.py --full
echo  WebUI: http://localhost:23457
echo  Listmonk: http://localhost:9000 (admin/<你的口令>)
echo  CRM: http://localhost:3002
echo ══════════════════════════════════════════════════════
pause
