@echo off
REM 设置 Windows 任务计划: 每天 8:30 自动运行 FengMedia A线
REM 需要管理员权限运行一次

echo === FengMedia 定时任务设置 ===
echo 将创建计划任务: FengMedia-Daily
echo 每天 08:30 执行 daily-run.bat
echo.

schtasks /create /tn "FengMedia-Daily" /tr "C~/FengMedia/daily-run.bat" /sc daily /st 08:30 /f
if %errorlevel% equ 0 (
    echo.
    echo ✅ 计划任务已创建!
    echo    任务名: FengMedia-Daily
    echo    执行时间: 每天 08:30
    echo    脚本: daily-run.bat
    echo.
    echo 管理命令:
    echo   查看: schtasks /query /tn "FengMedia-Daily"
    echo   手动运行: schtasks /run /tn "FengMedia-Daily"
    echo   删除: schtasks /delete /tn "FengMedia-Daily" /f
) else (
    echo.
    echo ❌ 创建失败! 请右键以管理员身份运行此脚本。
)

pause
