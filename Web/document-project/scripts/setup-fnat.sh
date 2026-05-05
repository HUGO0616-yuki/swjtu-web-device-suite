#!/bin/bash
# ============================================
# Fnat 内网穿透配置脚本
# 适合大流量批量上传场景
# ============================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

clear
echo "=============================================="
echo "   Fnat 内网穿透配置"
echo "   无限流量 · 大带宽 · 适合批量上传"
echo "=============================================="
echo ""

# ============================================
# 步骤 1: 注册账号获取 Token
# ============================================
echo ""
log_warn "请先注册 Fnat 账号并获取 Token"
echo ""
echo "1. 访问: https://www.fnat.cc"
echo "2. 注册账号"
echo "3. 进入控制台"
echo "4. 创建隧道获取 Token"
echo ""
read -p "按回车继续..."

echo ""
read -p "请输入您的 Fnat Token: " FRP_TOKEN

if [ -z "$FRP_TOKEN" ]; then
    log_error "Token 不能为空"
    exit 1
fi

# ============================================
# 步骤 2: 下载 frp 客户端
# ============================================
echo ""
log_info "下载 frp 客户端..."

cd /tmp
if [ ! -f frp_0.53.2_linux_amd64.tar.gz ]; then
    wget -q https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
    log_info "下载完成"
else
    log_info "使用已下载的文件"
fi

# 解压
if [ ! -d /opt/frp ]; then
    mkdir -p /opt/frp /var/log/frp
    tar -xzf frp_0.53.2_linux_amd64.tar.gz
    cp frp_0.53.2_linux_amd64/frpc /opt/frp/
    chmod +x /opt/frp/frpc
    log_info "安装完成"
fi

# ============================================
# 步骤 3: 创建配置文件
# ============================================
echo ""
log_info "创建 Fnat 配置..."

cat > /opt/frp/frpc.ini << EOF
[common]
server_addr = free.frp.run
server_port = 7000
token = ${FRP_TOKEN}
log_file = /var/log/frp/frpc.log
log_level = info
log_max_days = 3
heartbeat_interval = 30
heartbeat_timeout = 90
tcp_mux = true
user = document_system

# 前端 (HTTP)
[web_front]
type = http
local_ip = 127.0.0.1
local_port = 3002
subdomain = document-$(date +%s)
use_compression = true
use_encryption = true

# Document API (TCP - 大文件上传)
[api_document]
type = tcp
local_ip = 127.0.0.1
local_port = 8003
remote_port = 0
use_compression = true
use_encryption = true

# Shared API (TCP)
[api_shared]
type = tcp
local_ip = 127.0.0.1
local_port = 8011
remote_port = 0
use_compression = true
use_encryption = true
EOF

log_info "配置文件创建完成"

# ============================================
# 步骤 4: 创建系统服务
# ============================================
echo ""
log_info "创建系统服务..."

cat > /etc/systemd/system/frpc.service << 'EOFSVC'
[Unit]
Description=frp client
After=network.target

[Service]
Type=simple
User=root
Restart=on-failure
RestartSec=5s
ExecStart=/opt/frp/frpc -c /opt/frp/frpc.ini
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
EOFSVC

systemctl daemon-reload
systemctl enable frpc

# ============================================
# 步骤 5: 启动服务
# ============================================
echo ""
log_info "启动 frp 服务..."

systemctl restart frpc
sleep 3

# 检查状态
if systemctl is-active --quiet frpc; then
    log_info "✓ frpc 运行正常"
else
    log_error "✗ frpc 启动失败"
    echo ""
    echo "查看日志:"
    journalctl -u frpc -n 30 --no-pager
    exit 1
fi

# ============================================
# 步骤 6: 显示公网地址
# ============================================
echo ""
log_info "====================================="
log_info "配置完成!"
log_info "====================================="
echo ""
echo "Fnat 控制台查看公网地址:"
echo "  https://www.fnat.cc/console"
echo ""
echo "本地验证:"
echo "  curl http://localhost:3002"
echo "  curl http://localhost:8003"
echo "  curl http://localhost:8011"
echo ""
echo "====================================="
echo "常用命令:"
echo "  查看状态: systemctl status frpc"
echo "  查看日志: journalctl -u frpc -f"
echo "  重启服务: systemctl restart frpc"
echo "====================================="
echo ""

# 显示日志以便获取公网地址
read -p "按回车查看实时日志..."
journalctl -u frpc -f
