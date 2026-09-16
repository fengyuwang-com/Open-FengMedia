@echo off
rem Start DailyHotApi local service (port 6688) for FengMedia step0 hot-topic pipeline.
rem Usage: double-click or run from anywhere. Requires Node 20+.
setlocal
set DAILYHOT_DIR=~/SoHigh-Repos/DailyHotApi
if not exist "%DAILYHOT_DIR%\node_modules" (
    echo [INFO] Installing dependencies via pnpm with npmmirror registry...
    pushd "%DAILYHOT_DIR%"
    call pnpm install --registry=https://registry.npmmirror.com
    popd
)
pushd "%DAILYHOT_DIR%"
set NODE_ENV=development
call npx cross-env NODE_ENV=development node --import tsx src/index.ts
popd
endlocal
