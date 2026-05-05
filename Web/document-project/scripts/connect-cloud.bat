@echo off
REM ============================================
REM 快速连接云服务器 (RDP)
REM ============================================

set SERVER_IP=123.56.231.35
set SERVER_USER=Administrator

echo ============================================
echo 连接到云服务器
echo ============================================
echo.
echo 服务器: %SERVER_IP%
echo 用户: %SERVER_USER%
echo.

REM 尝试使用 mstsc (Windows 自带 RDP 客户端)
echo 正在打开远程桌面连接...
mstsc /v:%SERVER_IP% /u:%SERVER_USER%

echo.
echo 如果 RDP 无法连接，请检查:
echo   1. 云服务器安全组是否开放 3389 端口
echo   2. 服务器是否允许远程连接
echo.

pause
