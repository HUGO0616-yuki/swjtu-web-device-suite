@echo off
REM ============================================
REM 云服务器自动配置脚本 (Windows)
REM 从本地PC通过SSH连接云服务器执行配置
REM ============================================

setlocal enabledelayedexpansion

echo ============================================
echo 云服务器 frp 配置脚本
echo ============================================
echo.

REM 服务器配置
set SERVER_IP=123.56.231.35
set SERVER_PORT=22
set SERVER_USER=root

echo 正在连接云服务器: %SERVER_IP%
echo.

REM ============================================
REM 步骤 1: 创建远程脚本
REM ============================================

echo [1/4] 创建远程配置脚本...

ssh -p %SERVER_PORT% %SERVER_USER%@%SERVER_IP% "cat > /tmp/setup-frp.sh << 'EOFSCRIPT'
#!/bin/bash
set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e \"\${GREEN}[INFO]\${NC} \$1\"; }
log_warn() { echo -e \"\${YELLOW}[WARN]\${NC} \$1\"; }

log_info \"系统信息: \$(hostname) | \$(nproc)核 | \$(free -h | awk '/^Mem:/ {print \$2}')内存\"

# 更新系统
log_info \"更新系统...\"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq

# 安装依赖
log_info \"安装依赖...\"
apt-get install -y wget curl ufw fail2ban

# 下载 frp
log_info \"下载 frp v0.53.2...\"
cd /tmp
wget -q https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
tar -xzf frp_0.53.2_linux_amd64.tar.gz
mkdir -p /opt/frp /var/log/frp
cp frp_0.53.2_linux_amd64/frps /opt/frp/
chmod +x /opt/frp/frps

# 生成安全令牌
log_info \"生成安全配置...\"
FRP_TOKEN=\$(openssl rand -base64 48 | tr -d '=+/')
DASHBOARD_PASSWORD=\$(openssl rand -hex 16)

echo \"FRP_TOKEN=\${FRP_TOKEN}\" > /opt/frp/.token
echo \"DASHBOARD_PASSWORD=\${DASHBOARD_PASSWORD}\" >> /opt/frp/.token
chmod 600 /opt/frp/.token

# 创建配置文件
cat > /opt/frp/frps.ini << EOF
[common]
bind_port = 7000
dashboard_port = 7500
dashboard_user = admin
dashboard_pwd = \${DASHBOARD_PASSWORD}
authentication_method = token
token = \${FRP_TOKEN}
vhost_http_port = 8080
vhost_https_port = 8443
log_file = /var/log/frp/frps.log
log_level = info
log_max_days = 3
max_pool_count = 50
heartbeat_timeout = 90
allow_ports = 3000-3010,8000-8020,2222
EOF

# 配置防火墙
log_info \"配置防火墙...\"
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 7000/tcp
ufw allow 7500/tcp
ufw allow 3002/tcp
ufw allow 8003/tcp
ufw allow 8011/tcp
ufw allow 2222/tcp
ufw --force enable

# 配置 Fail2Ban
log_info \"配置 Fail2Ban...\"
cat > /etc/fail2ban/jail.local << 'EOF_F2B'
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5

[sshd]
enabled = true
port = 22
maxretry = 3
EOF_F2B

systemctl enable fail2ban 2>/dev/null || true
systemctl restart fail2ban 2>/dev/null || true

# 创建 systemd 服务
log_info \"创建系统服务...\"
cat > /etc/systemd/system/frps.service << 'EOFSVC'
[Unit]
Description=frp server
After=network.target

[Service]
Type=simple
User=root
Restart=on-failure
RestartSec=5s
ExecStart=/opt/frp/frps -c /opt/frp/frps.ini
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
EOFSVC

systemctl daemon-reload
systemctl enable frps
systemctl restart frps

sleep 2

# 显示结果
echo ''
log_info \"=====================================\"
log_info \"云服务器配置完成！\"
log_info \"=====================================\"
echo ''
echo \"Dashboard: http://%SERVER_IP%:7500\"
echo \"  用户: admin\"
echo \"  密码: \${DASHBOARD_PASSWORD}\"
echo ''
echo \"FRP Token (配置内网服务器时使用):\"
echo \"  \${FRP_TOKEN}\"
echo ''
echo \"外网访问:\"
echo \"  前端: http://%SERVER_IP%:3002\"
echo \"  API:  http://%SERVER_IP%:8003\"
echo \"  认证: http://%SERVER_IP%:8011\"
echo ''
echo \"=====================================\"

# 保存到文件方便查看
cat > /tmp/frp-info.txt << EOFINFO
=====================================
云服务器 frp 配置信息
=====================================
Dashboard: http://%SERVER_IP%:7500
用户: admin
密码: \${DASHBOARD_PASSWORD}

FRP Token (配置内网服务器时使用):
\${FRP_TOKEN}

外网访问地址:
  前端: http://%SERVER_IP%:3002
  API:  http://%SERVER_IP%:8003
  认证: http://%SERVER_IP%:8011
=====================================
EOFINFO

EOFSCRIPT
bash /tmp/setup-frp.sh
" 2>&1

if errorlevel 1 (
    echo [错误] 无法连接到云服务器
    echo 请检查:
    echo   1. 服务器IP是否正确: %SERVER_IP%
    echo   2. SSH服务是否运行
    echo   3. 网络连接是否正常
    pause
    exit /b 1
)

echo.
echo [2/4] 云服务器配置完成，获取配置信息...

REM ============================================
REM 步骤 2: 获取配置信息
REM ============================================

ssh -p %SERVER_PORT% %SERVER_USER%@%SERVER_IP% "cat /tmp/frp-info.txt"

echo.
echo [3/4] 请保存上面的 FRP_TOKEN，配置内网服务器时需要使用！
echo.
pause

REM ============================================
REM 步骤 3: 验证服务状态
REM ============================================

echo [4/4] 验证服务状态...
ssh -p %SERVER_PORT% %SERVER_USER%@%SERVER_IP% "systemctl status frps --no-pager -l"

echo.
echo ============================================
echo 云服务器配置完成！
echo ============================================
echo.
echo 下一步: 配置内网服务器
echo   1. 保存上方的 FRP_TOKEN
echo   2. 通过不稳定SSH连接到内网服务器
echo   3. 运行: sudo bash setup-internal-server.sh <FRP_TOKEN>
echo.
pause
