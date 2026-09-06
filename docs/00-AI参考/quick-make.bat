@echo off
REM ============================================================
REM  FengMedia - 快速生成视频 (HyperFrames 动效版, 给 AI/脚本用)
REM  用法:
REM    quick-make.bat t010           生成 tid=t010 的 HyperFrames 视频
REM    quick-make.bat t010 --no-img  跳过配图 (仅当 images/ 已有时)
REM  产物: pipeline/output/<tid>/final_hypeframes.mp4
REM  前置: pipeline/output/<tid>/script.md (必备) + voice.mp3 (必备或自动生成)
REM ============================================================
cd /d C~/FengMedia

set TID=%1
if "%TID%"=="" (
  echo [ERR] 用法: quick-make.bat ^<tid^>
  exit /b 1
)
set SKIP_IMG=0
if "%2"=="--no-img" set SKIP_IMG=1

set D=pipeline\output\%TID%
if not exist "%D%\script.md" (
  echo [ERR] 找不到 %D%\script.md - 先跑 step1_script.py 生成脚本
  exit /b 1
)

echo ==================================================
echo  快速生成视频: %TID%
echo ==================================================

REM 1. 配图 (HyperFrames 版强依赖 images/, 必须跑)
if %SKIP_IMG%==0 (
  if not exist "%D%\images" (
    echo [1/4] 生成配图 (step1b_images.py)...
    python pipeline\step1b_images.py %TID% || echo   [WARN] 配图失败, 将退化纯色背景
  ) else (
    echo [1/4] 已有 images/, 跳过配图
  )
) else (
  echo [1/4] --no-img, 跳过配图
)

REM 2. TTS (无 voice.mp3 才生成)
if not exist "%D%\voice.mp3" (
  echo [2/4] 生成语音 (step2_tts.py)...
  python pipeline\step2_tts.py %TID% || (
    echo [ERR] TTS 失败, HyperFrames 需 audio 合并, 终止
    exit /b 1
  )
) else (
  echo [2/4] 已有 voice.mp3, 跳过 TTS
)

REM 3. HyperFrames 渲染 (生成 tools/vids/index.html 并渲染)
echo [3/4] HyperFrames 渲染 (step3b_hypeframe.py)...
python pipeline\step3b_hypeframe.py %TID% || (
  echo [ERR] 渲染失败
  exit /b 1
)

REM 4. 登记 (可选)
echo [4/4] 登记到发布队列 (step4_queue.py)...
python pipeline\step4_queue.py %TID% 2>nul || echo   [SKIP] 登记跳过 (可能需人工审核)

echo.
echo ==================================================
if exist "%D%\final_hypeframes.mp4" (
  echo  成片: %D%\final_hypeframes.mp4
) else (
  echo  [ERR] 未生成成片
)
echo ==================================================
exit /b 0
