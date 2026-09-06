@echo off
REM ============================================================
REM  FengMedia - 快速生成视频 (HyperFrames 动效版)
REM  用法:
REM    quick-make.bat t010           生成 tid=t010 的 HyperFrames 视频
REM    quick-make.bat t010 --no-img  跳过配图 (仅当 images/ 已有时)
REM  产物: pipeline/output/<tid>/final_hypeframes.mp4
REM  前置: pipeline/output/<tid>/script.md (必备) + voice.mp3 (必备或自动生成)
REM ============================================================
cd /d C~/FengMedia

set TID=%1
if "%TID%"=="" (
  echo [ERR] usage: quick-make.bat ^<tid^>
  exit /b 1
)
set SKIP_IMG=0
if "%2"=="--no-img" set SKIP_IMG=1

set D=pipeline\output\%TID%
if not exist "%D%\script.md" (
  echo [ERR] missing %D%\script.md - run step1_script.py first
  exit /b 1
)

echo ==================================================
echo  quick-make: %TID%
echo ==================================================

REM 1. images (HyperFrames needs images/, mandatory)
if %SKIP_IMG%==0 (
  if not exist "%D%\images" (
    echo [1/4] images (step1b_images.py)...
    python pipeline\step1b_images.py %TID% || echo   [WARN] image gen failed, will fallback to solid bg
  ) else (
    echo [1/4] images/ exists, skip
  )
) else (
  echo [1/4] --no-img, skip
)

REM 2. TTS (only if no voice.mp3)
if not exist "%D%\voice.mp3" (
  echo [2/4] TTS (step2_tts.py)...
  python pipeline\step2_tts.py %TID% || (
    echo [ERR] TTS failed, HyperFrames needs audio, abort
    exit /b 1
  )
) else (
  echo [2/4] voice.mp3 exists, skip
)

REM 3. HyperFrames render (writes tools/vids/index.html then renders)
echo [3/4] HyperFrames render (step3b_hypeframe.py)...
python pipeline\step3b_hypeframe.py %TID% || (
  echo [ERR] render failed
  exit /b 1
)

REM 4. register (optional)
echo [4/4] register queue (step4_queue.py)...
python pipeline\step4_queue.py %TID% 2>nul || echo   [SKIP] register skipped

echo.
echo ==================================================
if exist "%D%\final_hypeframes.mp4" (
  echo  OUTPUT: %D%\final_hypeframes.mp4
) else (
  echo  [ERR] no output produced
)
echo ==================================================
exit /b 0
