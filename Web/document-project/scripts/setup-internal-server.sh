#!/bin/bash
# ============================================
# 内网服务器配置脚本 - frp 客户端
# 通过不稳定 SSH 隧道执行
# 用法: sudo bash setup-internal-server.sh <FRP_TOKEN>
# ============================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 获取 FRP_TOKEN 参数
FRP_TOKEN="${1:-}"
if [ -z "$FRP_TOKEN" ]; then
    log_error "请提供 FRP_TOKEN"
    echo "用法: sudo bash $0 <FRP_TOKEN>"
    exit 1
fi

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ==================== 1. 系统检查 ====================
log_info "检查系统信息..."
echo "  操作系统: $(cat /etc/os-release | grep PRETTY_NAME)"
echo "  CPU 核心: $(nproc)"
echo "  内存大小: $(free -h | awk '/^Mem:/ {print $2}')"

# ==================== 2. 检查应用状态 ====================
log_info "检查应用端口..."
for port in 3002 8003 8011; do
    if netstat -tuln 2>/dev/null | grep -q ":$port "; then
        echo "  ✓ 端口 $port 已启动"
    else
        log_warn "  ✗ 端口 $port 未检测到"
    fi
done

# ==================== 3. 安装依赖 ====================
log_info "安装系统依赖..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y wget curl

# ==================== 4. 下载并安装 frp ====================
log_info "安装 frp 客户端..."

FRP_VERSION="0.53.2"
FRP_ARCH="amd64"

# 下载 frp
cd /tmp
wget -q "https://github.com/fatedier/frp/releases/download/v${FRP_VERSION}/frp_${FRP_VERSION}_linux_${FRP_ARCH}.tar.gz"

# 解压
tar -xzf "frp_${FRP_VERSION}_linux_${FRP_ARCH}.tar.gz"
mkdir -p /opt/frp
cp "frp_${FRP_VERSION}_linux_${FRP_ARCH}/frpc" /opt/frp/
chmod +x /opt/frp/frpc

# ==================== 5. 生成配置 ====================
log_info "生成 frpc 配置..."

mkdir -p /var/log/frp

cat > /opt/frp/frpc.ini << EOF
[common]
server_addr = 123.56.231.35
server_port = 7000
authentication_method = token
token = ${FRP_TOKEN}
log_file = /var/log/frp/frpc.log
log_level = info
log_max_days = 3
heartbeat_interval = 30
heartbeat_timeout = 90
pool_count = 1
tcp_mux = true

# 前端
[web_front]
type = tcp
local_ip = 127.0.0.1
local_port = 3002
remote_port = 3002

# Document API
[api_document]
type = tcp
local_ip = 127.0.0.1
local_port = 8003
remote_port = 8003

# Shared API
[api_shared]
type = tcp
local_ip = 127.0.0.1
local_port = 8011
remote_port = 8011

# Internal SSH (可选)
[ssh_internal]
type = tcp
local_ip = 127.0.0.1
local_port = 22
remote_port = 2222
EOF

# ==================== 6. 创建 systemd 服务 ====================
log_info "创建 systemd 服务..."

cat > /etc/systemd/system/frpc.service << 'EOF'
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
EOF

systemctl daemon-reload

# ==================== 7. 启动 frpc ====================
log_info "启动 frpc 服务..."
systemctl enable frpc
systemctl start frpc
sleep 3
systemctl status frpc --no-pager

# ==================== 8. 测试连接 ====================
log_info "测试连接..."
sleep 2

if systemctl is-active --quiet frpc; then
    log_info "✓ frpc 运行正常"
else
    log_error "✗ frpc 启动失败，请检查日志"
    journalctl -u frpc -n 20 --no-pager
    exit 1
fi

# ==================== 完成 ====================
log_info "=========================================="
log_info "内网服务器配置完成！"
log_info "=========================================="
echo ""
echo "连接到云服务器: 123.56.231.35:7000"
echo ""
echo "外网访问地址:"
echo "  前端: http://123.56.231.35:3002"
echo "  API:  http://123.56.231.35:8003"
echo "  认证: http://123.56.231.35:8011"
echo ""
echo "=========================================="
echo "常用命令:"
echo "  查看日志: journalctl -u frpc -f"
echo "  查看状态: systemctl status frpc"
echo "  重启服务: systemctl restart frpc"
echo "=========================================="
