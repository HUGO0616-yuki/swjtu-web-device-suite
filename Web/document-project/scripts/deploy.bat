@echo off
REM 部署脚本 - 部署到指定环境
REM 用法: scripts\deploy.bat [staging|production]

setlocal EnableDelayedExpansion

set ENVIRONMENT=%1
if "%ENVIRONMENT%"=="" set ENVIRONMENT=staging

set PROJECT_ROOT=%~dp0..

echo ==============================================
echo Deploying to %ENVIRONMENT% environment
echo ==============================================

REM 检查Docker
where docker >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker is not installed
    exit /b 1
)

REM 检查Docker Compose
where docker-compose >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker Compose is not installed
    exit /b 1
)

REM 切换到项目根目录
cd /d "%PROJECT_ROOT%"

REM 设置环境配置
if "%ENVIRONMENT%"=="staging" (
    set COMPOSE_FILE=docker-compose.yml
    set COMPOSE_PROJECT_NAME=document-staging
) else if "%ENVIRONMENT%"=="production" (
    set COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
    set COMPOSE_PROJECT_NAME=document-production
) else (
    echo [ERROR] Unknown environment: %ENVIRONMENT%
    exit /b 1
)

echo [INFO] Building Docker images...
docker-compose build --no-cache
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to build images
    exit /b 1
)

echo [INFO] Running database migrations...
python scripts\migrate.py up
if %ERRORLEVEL% neq 0 (
    echo [WARN] Migrations may have failed, continuing...
)

echo [INFO] Deploying services...
docker-compose down --remove-orphans
docker-compose up -d
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to deploy services
    exit /b 1
)

echo [INFO] Waiting for services to start...
timeout /t 10 /nobreak >nul

echo [INFO] Checking service health...
docker-compose ps

echo ==============================================
echo [INFO] Deployment to %ENVIRONMENT% completed!
echo ==============================================

REM 清理
docker image prune -f >nul 2>&1

exit /b 0
