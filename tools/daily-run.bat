@echo off
chcp 65001 >nul 2>&1
title FengMedia A线全自动流水线（每日任务外壳）
echo ============================================
echo   FengMedia A线全自动流水线
echo   %date% %time%
echo ============================================
echo.
echo [INFO] 本脚本只是 pipeline/run_all.py --full 的定时任务外壳。
echo [INFO] 真正的阶段链在 run_all.py 里维护（step0爬取→step1文案→step1b配图
echo [INFO]  →step2语音→step3c成片→step8镜像→step4登记→step5发布→step6回流→step7嵌入），
echo [INFO] 改链只改 run_all.py，本文件不动——两边永远对齐，禁另起第二链路。
echo.
echo [WARN] B站 cookie 会过期，过期=停摆。跑之前先登记当前 cookie 有效期（见 todo 无人值守条）。
echo.

cd /d "%~dp0.."

python pipeline/run_all.py --full
if errorlevel 1 (
    echo.
    echo [ABORT] run_all --full 失败，查上方日志定位阶段
    pause
    exit /b 1
)

echo.
echo ============================================
echo   全部完成（含回流+网站嵌入）
echo   下一步: AUTO_PUBLISH=1 python tools/social-auto-upload/batch_upload_v4_cover_api.py
echo ============================================
pause
