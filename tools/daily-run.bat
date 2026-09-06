@echo off
chcp 65001 >nul 2>&1
title FengMedia A线全自动流水线
echo ============================================
echo   FengMedia A线全自动流水线
echo   %date% %time%
echo ============================================
echo.

cd /d "%~dp0.."

echo [1/4] 爬热点选题...
python pipeline/step0_crawl.py "雷军,小米,财经热点,商业"
if errorlevel 1 (
    echo [WARN] 爬虫失败，使用已有 topics.json
)

echo.
echo [2/4] 生成脚本...
python pipeline/step1_script.py
if errorlevel 1 (
    echo [ABORT] 脚本生成失败
    pause
    exit /b 1
)

echo.
echo [3/4] TTS语音合成...
REM 从 output 目录找最新 tid
for /f "delims=" %%i in ('dir /b /od pipeline\output\t* 2^>nul') do set LATEST_TID=%%i
echo 最新选题: %LATEST_TID%
python pipeline/step2_tts.py %LATEST_TID%
if errorlevel 1 (
    echo [ABORT] TTS失败
    pause
    exit /b 1
)

echo.
echo [4/4] 合成视频...
python pipeline/step3_render.py %LATEST_TID%
if errorlevel 1 (
    echo [ABORT] 渲染失败
    pause
    exit /b 1
)

echo.
echo [登记] 进发布队列...
python pipeline/step4_queue.py %LATEST_TID%

echo.
echo ============================================
echo   全部完成！视频: pipeline/output/%LATEST_TID%/final.mp4
echo   下一步: AUTO_PUBLISH=1 python tools/social-auto-upload/batch_upload_v4_cover_api.py
echo ============================================
pause
