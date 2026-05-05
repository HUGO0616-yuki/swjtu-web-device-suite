#!/bin/bash
# ============================================
# 云服务器配置脚本 - frp 服务端
# 服务器: 123.56.231.35
# 用法: sudo bash setup-cloud-server.sh
# ============================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ==================== 1. 系统检查 ====================
log_info "检查系统信息..."
echo "  操作系统: $(cat /etc/os-release | grep PRETTY_NAME)"
echo "  CPU 核心: $(nproc)"
echo "  内存大小: $(free -h | awk '/^Mem:/ {print $2}')"

# ==================== 2. 安装依赖 ====================
log_info "安装系统依赖..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y wget curl ufw fail2ban

# ==================== 3. 下载并安装 frp ====================
log_info "安装 frp 服务端..."

FRP_VERSION="0.53.2"
FRP_ARCH="amd64"

# 下载 frp
cd /tmp
wget -q "https://github.com/fatedier/frp/releases/download/v${FRP_VERSION}/frp_${FRP_VERSION}_linux_${FRP_ARCH}.tar.gz"

# 解压
tar -xzf "frp_${FRP_VERSION}_linux_${FRP_ARCH}.tar.gz"
mkdir -p /opt/frp
cp "frp_${FRP_VERSION}_linux_${FRP_ARCH}/frps" /opt/frp/
chmod +x /opt/frp/frps

# ==================== 4. 生成安全配置 ====================
log_info "生成安全配置..."

# 生成随机令牌
FRP_TOKEN=$(openssl rand -base64 48 | tr -d '=+/')
DASHBOARD_PASSWORD=$(openssl rand -baseaddr 16 | tr -d '=+/')

log_warn "请保存以下信息（重要！）:"
echo "========================================"
echo "  FRP_TOKEN: $FRP_TOKEN"
echo "  Dashboard 密码: $DASHBOARD_PASSWORD"
echo "  Dashboard 地址: http://123.56.231.35:7500"
echo "========================================"

# 创建配置目录
mkdir -p /var/log/frp

# 生成 frps.ini
cat > /opt/frp/frps.ini << EOF
[common]
bind_port = 7000
dashboard_port = 7500
dashboard_user = admin
dashboard_pwd = ${DASHBOARD_PASSWORD}
authentication_method = token
token = ${FRP_TOKEN}
vhost_http_port = 8080
vhost_https_port = 8443
log_file = /var/log/frp/frps.log
log_level = info
log_max_days = 3
max_pool_count = 50
heartbeat_timeout = 90
allow_ports = 3000-3010,8000-8020,2222
EOF

# 保存令牌到文件（供客户端使用）
echo "FRP_TOKEN=${FRP_TOKEN}" > /opt/frp/.token
echo "DASHBOARD_PASSWORD=${DASHBOARD_PASSWORD}" >> /opt/frp/.token
chmod 600 /opt/frp/.token

# ==================== 5. 配置防火墙 ====================
log_info "配置防火墙..."

# 重置 UFW
ufw --force reset

# 默认策略
ufw default deny incoming
ufw default allow outgoing

# 允许 SSH
ufw allow 22/tcp comment 'SSH'

# 允许 frp 端口
ufw allow 7000/tcp comment 'FRP Server'
ufw allow 7500/tcp comment 'FRP Dashboard'

# 允许应用端口（通过frp转发）
ufw allow 3002/tcp comment 'Frontend'
ufw allow 8003/tcp comment 'Document API'
ufw allow 8011/tcp comment 'Shared API'
ufw allow 2222/tcp comment 'Internal SSH'

# 启用 UFW
ufw --force enable

log_info "防火墙配置完成"
ufw status

# ==================== 6. 创建 systemd 服务 ====================
log_info "创建 systemd 服务..."

cat > /etc/systemd/system/frps.service << 'EOF'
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
EOF

# 重载 systemd
systemctl daemon-reload

# ==================== 7. 启动 frps ====================
log_info "启动 frps 服务..."
systemctl enable frps
systemctl start frps
systemctl status frps --no-pager

# ==================== 8. 配置 Fail2Ban ====================
log_info "配置 Fail2Ban..."

cat > /etc/fail2ban/jail.local << 'EOF'
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5

[sshd]
enabled = true
port = 22
maxretry = 3

[frp-dashboard]
enabled = true
port = 7500
filter = apache-auth
logpath = /var/log/frp/frps.log
maxretry = 5
EOF

systemctl enable fail2ban
systemctl restart fail2ban

# ==================== 完成 ====================
log_info "=========================================="
log_info "云服务器配置完成！"
log_info "=========================================="
echo ""
echo "Dashboard: http://123.56.231.35:7500"
echo "  用户: admin"
echo "  密码: ${DASHBOARD_PASSWORD}"
echo ""
echo "FRP Token (配置内网服务器时需要):"
echo "  ${FRP_TOKEN}"
echo ""
echo "外网访问地址:"
echo "  前端: http://123.56.231.35:3002"
echo "  API:  http://123.56.231.35:8003"
echo "  认证: http://123.56.231.35:8011"
echo ""
echo "=========================================="
log_info "下一步: 配置内网服务器 (frpc)"
echo "=========================================="
echo ""
echo "查看日志: tail -f /var/log/frp/frps.log"
echo "查看状态: systemctl status frps"
echo "重启服务: systemctl restart frps"
