@echo off
REM 数据库迁移脚本 - Windows
REM 用法:
REM   migrate.bat status       - 查看迁移状态
REM   migrate.bat up           - 执行所有待处理迁移
REM   migrate.bat up 003       - 执行到指定版本

SETLOCAL EnableDelayedExpansion

REM 设置项目根目录
set SCRIPT_DIR=%~dp0
set PROJECT_ROOT=%SCRIPT_DIR%..

REM 切换到项目根目录
cd /d "%PROJECT_ROOT%"

REM 检查Python
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo 错误: 未找到 Python，请确保已安装 Python 3.10+
    exit /b 1
)

REM 检查 pymysql
python -c "import pymysql" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo 安装 pymysql...
    pip install pymysql
)

REM 执行迁移
python scripts\migrate.py %*

exit /b %ERRORLEVEL%
