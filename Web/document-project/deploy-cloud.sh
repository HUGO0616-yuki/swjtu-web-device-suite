#!/bin/bash
# ============================================
# 云服务器一键部署脚本
# 适用于 Ubuntu 20.04+ / Debian 11+
# 用法: sudo bash deploy-cloud.sh
# ============================================

set -e  # 遇到错误立即退出

# ==================== 颜色输出 ====================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# ==================== 检查是否为 root ====================
if [ "$EUID" -ne 0 ]; then
    log_error "请使用 root 权限运行此脚本: sudo bash deploy-cloud.sh"
    exit 1
fi

# ==================== 系统信息 ====================
log_info "系统信息:"
echo "  - 操作系统: $(lsb_release -d | cut -f2)"
echo "  - 内核版本: $(uname -r)"
echo "  - CPU 核心: $(nproc)"
echo "  - 内存大小: $(free -h | awk '/^Mem:/ {print $2}')"
echo "  - 磁盘空间: $(df -h / | tail -1 | awk '{print $4}') 可用"

# ==================== 1. 安装系统依赖 ====================
log_info "正在安装系统依赖..."

export DEBIAN_FRONTEND=noninteractive

# 更新包列表
apt-get update -qq

# 安装必要软件
apt-get install -y --no-install-recommends \
    curl \
    wget \
    git \
    ca-certificates \
    gnupg \
    lsb-release \
    ufw \
    fail2ban

log_info "系统依赖安装完成"

# ==================== 2. 安装 Docker ====================
if ! command -v docker &> /dev/null; then
    log_info "正在安装 Docker..."

    # 添加 Docker 官方 GPG 密钥
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg

    # 设置 Docker 仓库
    echo \
      "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
      $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null

    # 安装 Docker
    apt-get update -qq
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

    # 启动 Docker
    systemctl enable docker
    systemctl start docker

    log_info "Docker 安装完成: $(docker --version)"
else
    log_info "Docker 已安装: $(docker --version)"
fi

# ==================== 3. 配置防火墙 ====================
log_info "正在配置防火墙..."

# 重置 UFW 规则
ufw --force reset

# 默认策略
ufw default deny incoming
ufw default allow outgoing

# 允许 SSH（防止锁定）
ufw allow 22/tcp comment 'SSH'

# 允许 HTTP/HTTPS
ufw allow 80/tcp comment 'HTTP'
ufw allow 443/tcp comment 'HTTPS'

# 启用 UFW
ufw --force enable

log_info "防火墙配置完成"
ufw status

# ==================== 4. 配置 Fail2Ban ====================
log_info "正在配置 Fail2Ban..."

cat > /etc/fail2ban/jail.local << 'EOF'
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5
destemail = root@localhost
sendername = fail2ban
action = %(action_mwl)s

[sshd]
enabled = true
port = 22
filter = sshd
logpath = /var/log/auth.log
maxretry = 3

[nginx-http-auth]
enabled = true
filter = nginx-http-auth
port = http,https
logpath = /var/log/nginx/*error.log
maxretry = 5
EOF

systemctl enable fail2ban
systemctl restart fail2ban

log_info "Fail2Ban 配置完成"

# ==================== 5. 创建项目目录 ====================
log_info "正在创建项目目录..."

PROJECT_DIR="/opt/document-system"
mkdir -p "$PROJECT_DIR"
mkdir -p "$PROJECT_DIR/config"
mkdir -p "$PROJECT_DIR/config/ssl"

# ==================== 6. 生成安全密钥 ====================
log_info "正在生成安全密钥..."

if [ ! -f "$PROJECT_DIR/.env" ]; then
    SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))" 2>/dev/null || echo "$(openssl rand -base64 48)")
    INTERNAL_API_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))" 2>/dev/null || echo "$(openssl rand -base64 32)")
    MYSQL_ROOT_PASSWORD=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-32)
    MYSQL_PASSWORD=$(openssl rand -base64 24 | tr -d "=+/" | cut -c1-24)
    REDIS_PASSWORD=$(openssl rand -base64 24 | tr -d "=+/" | cut -c1-24)

    log_warn "请复制并保存以下密码（重要！）:"
    echo "============================================"
    echo "  SECRET_KEY=$SECRET_KEY"
    echo "  INTERNAL_API_KEY=$INTERNAL_API_KEY"
    echo "  MYSQL_ROOT_PASSWORD=$MYSQL_ROOT_PASSWORD"
    echo "  MYSQL_PASSWORD=$MYSQL_PASSWORD"
    echo "  REDIS_PASSWORD=$REDIS_PASSWORD"
    echo "============================================"
fi

# ==================== 7. 获取服务器 IP ====================
SERVER_IP=$(curl -s ifconfig.me || curl -s icanhazip.com || echo "your-ip")

log_info "服务器公网 IP: $SERVER_IP"
log_warn "如果没有域名，请使用 http://$SERVER_IP 访问系统"

# ==================== 8. 提示用户操作 ====================
log_info "=========================================="
log_info "部署准备完成！请执行以下步骤："
log_info "=========================================="
echo ""
echo "1. 上传项目文件到服务器:"
echo "   scp -r ./ user@$SERVER_IP:/tmp/"
echo ""
echo "2. 在服务器上移动文件到项目目录:"
echo "   sudo mv /tmp/* $PROJECT_DIR/"
echo ""
echo "3. 创建 .env 文件:"
echo "   cd $PROJECT_DIR"
echo "   cp .env.cloud.example .env"
echo "   # 编辑 .env，填入上面生成的密钥"
echo ""
echo "4. 构建前端:"
echo "   cd frontend/document-ui"
echo "   npm install && npm run build"
echo ""
echo "5. 启动服务:"
echo "   cd $PROJECT_DIR"
echo "   docker compose -f docker-compose-cloud.yml up -d"
echo ""
echo "6. 初始化数据:"
echo "   docker exec document-mysql mysql -uroot -p document_shared_db < sql/init.sql"
echo ""
echo "7. 查看日志:"
echo "   docker compose -f docker-compose-cloud.yml logs -f"
echo ""
echo "8. 访问系统: http://$SERVER_IP"
echo "   默认管理员: admin / (见 .env 中的 BOOTSTRAP_ADMIN_PASSWORD)"
echo ""
echo "=========================================="
log_info "常用管理命令:"
echo "  - 查看服务状态: docker compose -f docker-compose-cloud.yml ps"
echo "  - 查看日志: docker compose -f docker-compose-cloud.yml logs -f [服务名]"
echo "  - 重启服务: docker compose -f docker-compose-cloud.yml restart [服务名]"
echo "  - 停止服务: docker compose -f docker-compose-cloud.yml down"
echo "  - 更新服务: docker compose -f docker-compose-cloud.yml up -d --build"
echo "=========================================="
