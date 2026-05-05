#!/bin/bash
# ============================================
# 内网服务器配置脚本
# 通过不稳定 cpolar 隧道连接执行
# ============================================

# 配置
INTERNAL_SSH_HOST="37.tcp.cpolar.top"
INTERNAL_SSH_PORT="11489"
INTERNAL_USER="root"  # 根据实际情况修改
IDENTITY_FILE="id_sra"  # SSH密钥文件路径

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

echo "=============================================="
echo "内网服务器 frp 客户端配置"
echo "=============================================="
echo ""
echo "连接信息:"
echo "  地址: ${INTERNAL_SSH_HOST}:${INTERNAL_SSH_PORT}"
echo "  用户: ${INTERNAL_USER}"
echo "  密钥: ${IDENTITY_FILE}"
echo ""

# 检查密钥文件
if [ ! -f "$IDENTITY_FILE" ]; then
    log_error "找不到SSH密钥文件: $IDENTITY_FILE"
    echo "请检查密钥文件路径"
    exit 1
fi

# 设置密钥权限
chmod 600 "$IDENTITY_FILE" 2>/dev/null || true

# ============================================
# 步骤 1: 获取 FRP_TOKEN
# ============================================

log_info "请输入从云服务器获取的 FRP_TOKEN:"
read -p "FRP_TOKEN: " FRP_TOKEN

if [ -z "$FRP_TOKEN" ]; then
    log_error "FRP_TOKEN 不能为空"
    exit 1
fi

# ============================================
# 步骤 2: 连接并配置内网服务器
# ============================================

log_info "正在连接内网服务器..."

ssh -i "$IDENTITY_FILE" -p "$INTERNAL_SSH_PORT" -o StrictHostKeyChecking=no "${INTERNAL_USER}@${INTERNAL_SSH_HOST}" "bash -s" << 'ENDSSH'
set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }

log_info "系统信息: $(hostname) | $(nproc)核 | $(free -h | awk '/^Mem:/ {print $2}')内存"

# 检查应用端口
log_info "检查应用端口..."
APP_READY=true
for port in 3002 8003 8011; do
    if netstat -tuln 2>/dev/null | grep -q ":$port " || ss -tuln 2>/dev/null | grep -q ":$port "; then
        echo "  ✓ 端口 $port 已启动"
    else
        log_warn "  ✗ 端口 $port 未检测到"
        APP_READY=false
    fi
done

if [ "$APP_READY" = false ]; then
    log_warn "部分应用端口未启动，请确保应用已运行"
    read -p "是否继续? (y/N): " confirm
    if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
        exit 1
    fi
fi

# 更新系统
log_info "更新系统..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq || apt-get update -y

# 安装依赖
log_info "安装依赖..."
apt-get install -y wget curl

# 下载 frp
log_info "下载 frp v0.53.2..."
cd /tmp
[ -f frp_0.53.2_linux_amd64.tar.gz ] || wget -q https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
tar -xzf frp_0.53.2_linux_amd64.tar.gz
mkdir -p /opt/frp /var/log/frp
cp frp_0.53.2_linux_amd64/frpc /opt/frp/
chmod +x /opt/frp/frpc

# 创建配置文件
log_info "生成 frpc 配置..."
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

# 创建 systemd 服务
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
systemctl restart frpc

sleep 3

# 检查状态
log_info "检查 frpc 状态..."
if systemctl is-active --quiet frpc; then
    log_info "✓ frpc 运行正常"
else
    log_warn "✗ frpc 状态异常，查看日志:"
    journalctl -u frpc -n 20 --no-pager
fi

# 显示结果
echo ''
log_info "====================================="
log_info "内网服务器配置完成！"
log_info "====================================="
echo ''
echo "连接到云服务器: 123.56.231.35:7000"
echo ''
echo "外网访问地址:"
echo "  前端: http://123.56.231.35:3002"
echo "  API:  http://123.56.231.35:8003"
echo "  认证: http://123.56.231.35:8011"
echo "  SSH:  ssh -p 2222 root@123.56.231.35"
echo ''
echo "====================================="
echo "常用命令:"
echo "  查看日志: journalctl -u frpc -f"
echo "  查看状态: systemctl status frpc"
echo "  重启服务: systemctl restart frpc"
echo "====================================="

ENDSSH

if [ $? -eq 0 ]; then
    echo ""
    log_info "=========================================="
    log_info "全部配置完成！"
    log_info "=========================================="
    echo ""
    echo "现在可以通过外网访问您的应用了:"
    echo "  前端: http://123.56.231.35:3002"
    echo "  API:  http://123.56.231.35:8003"
    echo ""
    echo "查看 frp Dashboard:"
    echo "  http://123.56.231.35:7500"
    echo ""
    echo "=========================================="
else
    log_error "配置过程中出现错误，请检查上方日志"
fi
