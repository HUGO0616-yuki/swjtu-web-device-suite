#!/bin/bash
# ============================================
# ChmlFrp 内网穿透配置脚本
# 不限流量 · 免费高速
# ============================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }

clear
echo "=============================================="
echo "   ChmlFrp 内网穿透配置"
echo "   不限流量 · 免费高速稳定"
echo "=============================================="
echo ""

# 注册账号
echo ""
log_warn "请先注册 ChmlFrp 账号"
echo "1. 访问: https://www.chmlfrp.net"
echo "2. 注册并获取隧道信息"
echo ""
read -p "请输入您的 ChmlFrp Token: " FRP_TOKEN

if [ -z "$FRP_TOKEN" ]; then
    echo "Token 不能为空"
    exit 1
fi

# 下载安装
echo ""
log_info "安装 frp 客户端..."
cd /tmp
wget -q https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
mkdir -p /opt/frp /var/log/frp
tar -xzf frp_0.53.2_linux_amd64.tar.gz
cp frp_0.53.2_linux_amd64/frpc /opt/frp/
chmod +x /opt/frp/frpc

# 创建配置
log_info "创建配置..."
cat > /opt/frp/frpc.ini << EOF
[common]
server_addr = frp.chmlfrp.net
server_port = 7000
token = ${FRP_TOKEN}
log_file = /var/log/frp/frpc.log
tcp_mux = true

[web_front]
type = http
local_ip = 127.0.0.1
local_port = 3002
subdomain = doc-$(date +%s)

[api_document]
type = tcp
local_ip = 127.0.0.1
local_port = 8003
remote_port = 0

[api_shared]
type = tcp
local_ip = 127.0.0.1
local_port = 8011
remote_port = 0
EOF

# 创建服务
cat > /etc/systemd/system/frpc.service << 'EOFSVC'
[Unit]
Description=frp client
After=network.target

[Service]
Type=simple
User=root
Restart=on-failure
ExecStart=/opt/frp/frpc -c /opt/frp/frpc.ini

[Install]
WantedBy=multi-user.target
EOFSVC

systemctl daemon-reload
systemctl enable frpc
systemctl restart frpc

sleep 2

if systemctl is-active --quiet frpc; then
    log_info "配置完成! 访问 https://www.chmlfrp.net 查看公网地址"
else
    echo "启动失败，查看日志: journalctl -u frpc -n 30"
fi
