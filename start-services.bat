@echo off
REM 启动 FengOffice 全套服务（Docker）
REM 双击运行，或由 daily-run.bat 调用
cd /d C~/FengOffice

echo [%time%] 启动 Docker 服务 ...

REM 确保 Docker daemon 运行
podman machine start 2>nul

REM 启动 CRM (Twenty)
echo 启动 Twenty CRM ...
docker compose up -d
if %errorlevel% equ 0 (
    echo ✅ Twenty CRM 已启动 → http://localhost:3002
) else (
    echo ❌ Twenty CRM 启动失败 (Docker daemon 未运行?)
)

REM 启动 Newsletter (Listmonk)
echo 启动 Listmonk ...
cd newsletter
docker compose up -d
if %errorlevel% equ 0 (
    echo ✅ Listmonk 已启动 → http://localhost:9000
) else (
    echo ❌ Listmonk 启动失败
)

cd ..
echo.
echo 所有服务启动完成。
echo   CRM:      http://localhost:3002
echo   Newsletter: http://localhost:9000
pause
