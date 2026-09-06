@echo off
chcp 65001 >nul
cd /d "C~/social-auto-upload"

:: ========== 激活虚拟环境 ==========
call .venv\Scripts\activate.bat

:: ========== 1. 先登录 ==========
echo ========================================
echo  先登录要发的平台（首次只需一次）
echo ========================================
echo.
echo 按以下命令登录各平台，扫码即可：
echo.
echo   sau bilibili login --account fengyuwang
echo   sau douyin login --account fengyuwang
echo   sau xiaohongshu login --account fengyuwang
echo.
pause

:menu
cls
echo ========================================
echo  选择要发布的平台
echo ========================================
echo.
echo  1. B站（最适配横屏视频）
echo  2. 抖音
echo  3. B站 + 抖音
echo  4. 全部平台（B站+抖音+小红书+快手）
echo  5. 退出
echo.
set /p choice="请选择 (1-5): "

if "%choice%"=="1" set PLATFORM=bilibili
if "%choice%"=="2" set PLATFORM=douyin
if "%choice%"=="3" set PLATFORM=bilibili|douyin
if "%choice%"=="4" set PLATFORM=all
if "%choice%"=="5" exit /b

cls
echo ========================================
echo  选择要发布的视频
echo ========================================
echo.
echo  1. 雷军那么好为什么总被骂（5分18秒）
echo  2. 穿啥都被骂雷军没衣服穿了（8分26秒）
echo  3. 武汉热干面怎么就翻车了（4分08秒）
echo  4. 手机能蒙汽车蒙不过去（6分06秒）
echo  5. 神像与囚笼他退不了（8分53秒）
echo  6. 全部发布
echo.
set /p vchoice="请选择 (1-6): "

if "%vchoice%"=="1" call :publish_video 1
if "%vchoice%"=="2" call :publish_video 2
if "%vchoice%"=="3" call :publish_video 3
if "%vchoice%"=="4" call :publish_video 4
if "%vchoice%"=="5" call :publish_video 5
if "%vchoice%"=="6" call :publish_video all

echo.
echo 发布完成！
pause
goto menu

:publish_video
setlocal enabledelayedexpansion

set "V1_FILE=videos\01-雷军那么好为什么总被骂.mp4"
set "V1_TITLE=雷军那么好为什么总被骂？"
set "V1_DESC=雷军一手把小米从0做到世界500强，为什么互联网上全是骂他的？\n爱恨同源——爱的越深骂的越狠。这期聊聊雷军的「原罪」到底是什么。\n\n#雷军 #小米 #商业观察"

set "V2_FILE=videos\02-穿啥都被骂雷军没衣服穿了.mp4"
set "V2_TITLE=穿啥都被骂，雷军没衣服穿了"
set "V2_DESC=从雷布斯到雷斯克到雷仁勋，雷军穿什么衣服都被骂。\n你以为他在乎？他根本不在乎。\n\n#雷军 #小米su7 #商业"

set "V3_FILE=videos\03-武汉热干面怎么就翻车了.mp4"
set "V3_TITLE=武汉热干面怎么就翻车了？"
set "V3_DESC=雷军回武汉吃热干面，本来想秀亲民，结果被一个小女孩一句话戳破了。\n流水线真诚——这个东西观众一眼就能看出来。\n\n#雷军 #营销翻车"

set "V4_FILE=videos\04-手机能蒙汽车蒙不过去.mp4"
set "V4_TITLE=手机能蒙，汽车蒙不过去"
set "V4_DESC=小米手机可以忽悠人买，但汽车不行。\n4.2万的碳盖、庭审不算数、小字的代价——\n汽车行业跟手机不一样，一出事就是人命。\n\n#雷军 #小米汽车 #su7"

set "V5_FILE=videos\05-神像与囚笼他退不了.mp4"
set "V5_TITLE=神像与囚笼——他退不了"
set "V5_DESC=雷军押上全部声誉做汽车，但他退不了了。\n被黑怕了、神像与囚笼、没有人能接班。\n他已经被架在那儿了，下不来。\n\n#雷军 #小米 #商业内幕"

if "%1"=="all" (
    for %%i in (1 2 3 4 5) do call :publish_one %%i
    exit /b
)

call :publish_one %1
exit /b

:publish_one
set N=%1

if "%PLATFORM%"=="bilibili" (
    python -m sau_cli bilibili upload-video ^
        --account fengyuwang ^
        --file !V%N%_FILE! ^
        --title "!V%N%_TITLE!" ^
        --desc "!V%N%_DESC!" ^
        --tid 249
)

if "%PLATFORM%"=="douyin" (
    python -m sau_cli douyin upload-video ^
        --account fengyuwang ^
        --file !V%N%_FILE! ^
        --title "!V%N%_TITLE!" ^
        --desc "!V%N%_DESC!"
)

exit /b
