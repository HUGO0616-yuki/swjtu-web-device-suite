#!/bin/bash
# 文档管理系统 - Ubuntu 服务器一键部署脚本
# 适用于 Ubuntu 20.04/22.04 LTS

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log() {
    echo -e "${GREEN}[$(date '+%H:%M:%S')]${NC} $1"
}

log_error() {
    echo -e "${RED}[$(date '+%H:%M:%S')]${NC} ❌ $1"
}

log_warning() {
    echo -e "${YELLOW}[$(date '+%H:%M:%S')]${NC} ⚠️  $1"
}

log_info() {
    echo -e "${BLUE}[$(date '+%H:%M:%S')]${NC} ℹ️  $1"
}

# 显示标题
print_header() {
    echo
    echo "========================================"
    echo "  文档管理系统 - Ubuntu 部署脚本"
    echo "========================================"
    echo
}

# 检查是否为 root 用户
check_root() {
    if [ "$EUID" -ne 0 ]; then
        log_error "此脚本需要 root 权限运行"
        log_info "请使用: sudo $0"
        exit 1
    fi
}

# 检测系统信息
detect_system() {
    log "检测系统信息..."

    # Ubuntu 版本
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        log "操作系统: $PRETTY_NAME"

        if [[ "$ID" != "ubuntu" ]]; then
            log_warning "此脚本专为 Ubuntu 设计，在其他系统上可能无法正常工作"
            read -p "是否继续？(yes/no): " continue_choice
            if [ "$continue_choice" != "yes" ]; then
                exit 0
            fi
        fi
    fi

    # CPU 核心数
    CORES=$(nproc)
    log "CPU 核心数: $CORES"

    # 内存
    MEMORY_GB=$(free -m | awk '/Mem:/ {print $2}')
    MEMORY_GB=$((MEMORY_GB / 1024))
    log "可用内存: ${MEMORY_GB}GB"

    # 磁盘空间
    DISK_GB=$(df -BG / | awk 'NR==2 {print $4}')
    DISK_GB=$((DISK_GB / 1024 / 1024))
    log "可用磁盘空间: ${DISK_GB}GB"

    echo

    # 系统要求检查
    if [ $MEMORY_GB -lt 2 ]; then
        log_warning "内存不足 2GB，建议至少 4GB"
    fi

    if [ $DISK_GB -lt 20 ]; then
        log_warning "磁盘空间不足 20GB，建议至少 50GB"
    fi
}

# 安装 Docker
install_docker() {
    log_info "检查 Docker 安装状态..."

    if command -v docker &> /dev/null; then
        log "Docker 已安装: $(docker --version)"
    else
        log "开始安装 Docker..."

        # 更新包索引
        apt-get update

        # 安装依赖
        apt-get install -y \
            apt-transport-https \
            ca-certificates \
            curl \
            gnupg \
            lsb-release

        # 添加 Docker 官方 GPG 密钥
        install -m 0755 -d /etc/apt/keyrings
        curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg

        # 设置 Docker 仓库
        echo \
          "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
          $(lsb_release -cs) stable" | \
          tee /etc/apt/sources.list.d/docker.list > /dev/null

        # 安装 Docker
        apt-get update
        apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

        # 启动 Docker
        systemctl start docker
        systemctl enable docker

        log "✅ Docker 安装完成: $(docker --version)"
    fi

    # 检查 Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        if ! docker compose version &> /dev/null; then
            log "安装 Docker Compose..."
            apt-get install -y docker-compose
        fi
    fi

    log "Docker Compose: $(docker compose version --short 2>/dev/null || docker-compose --version)"
    echo
}

# 安装 Nginx
install_nginx() {
    log_info "检查 Nginx 安装状态..."

    if command -v nginx &> /dev/null; then
        log "Nginx 已安装: $(nginx -v 2>&1 | cut -d/ -f1)"
    else
        log "开始安装 Nginx..."
        apt-get update
        apt-get install -y nginx

        # 启动 Nginx
        systemctl start nginx
        systemctl enable nginx

        log "✅ Nginx 安装完成"
    fi
    echo
}

# 配置防火墙
configure_firewall() {
    log_info "配置防火墙..."

    if command -v ufw &> /dev/null; then
        # 允许 SSH
        ufw allow 22/tcp

        # 允许 HTTP
        ufw allow 80/tcp

        # 允许 HTTPS
        ufw allow 443/tcp

        # 启用防火墙
        ufw --force enable

        log "✅ 防火墙配置完成"
        log "已开放端口: 22 (SSH), 80 (HTTP), 443 (HTTPS)"
    else
        log_warning "ufw 未安装，跳过防火墙配置"
        log_info "建议安装: apt-get install ufw"
    fi
    echo
}

# 创建备份目录
create_backup_dirs() {
    log "创建备份和日志目录..."

    mkdir -p /var/backups/document-system
    mkdir -p /var/log/nginx
    mkdir -p /var/www

    log "✅ 目录创建完成"
    echo
}

# 安装 SSL 证书 (使用 Let's Encrypt)
install_ssl_cert() {
    log_info "SSL 证书配置"

    # 询问域名
    read -p "请输入您的域名 (例如: example.com): " DOMAIN_NAME

    if [ -z "$DOMAIN_NAME" ]; then
        log_warning "未配置域名，将跳过 SSL 证书安装"
        return
    fi

    log "域名: $DOMAIN_NAME"

    # 检查是否已安装 certbot
    if ! command -v certbot &> /dev/null; then
        log "安装 Certbot..."
        apt-get install -y certbot python3-certbot-nginx
    fi

    log_info "准备申请 SSL 证书..."
    log "请确保："
    log "  1. 域名已正确解析到服务器 IP"
    log "  2. 80 和 443 端口已开放"
    log "  3. Nginx 未运行或已正确配置"
    echo
    read -p "是否现在申请 SSL 证书？(yes/no): " install_cert

    if [ "$install_cert" = "yes" ]; then
        certbot --nginx -d "$DOMAIN_NAME" --non-interactive --agree-tos --email admin@$DOMAIN_NAME --redirect
        log "✅ SSL 证书安装完成"

        # 设置自动续期
        (crontab -l 2>/dev/null | grep certbot; echo "5 0 * * * certbot renew --quiet") | crontab -

        log "✅ 自动续期已配置"
    else
        log "跳过 SSL 证书安装"
        log "稍后可运行: certbot --nginx -d $DOMAIN_NAME"
    fi
    echo
}

# 设置定时任务
setup_cron_jobs() {
    log "配置定时任务..."

    # 数据库备份 - 每天凌晨 2 点
    (crontab -l 2>/dev/null; echo "0 2 * * * $PWD/scripts/backup.sh >> /var/log/document-backup.log 2>&1") | crontab -

    # 系统更新检查 - 每周日凌晨 3 点
    (crontab -l 2>/dev/null; echo "0 3 * * 0 apt-get update && apt-get upgrade -y >> /var/log/system-update.log 2>&1") | crontab -

    # Docker 镜像清理 - 每周日凌晨 4 点
    (crontab -l 2>/dev/null; echo "0 4 * * 0 docker image prune -a -f >> /var/log/docker-prune.log 2>&1") | crontab -

    log "✅ 定时任务配置完成"
    log "已添加："
    log "  - 数据库备份: 每天 02:00"
    log "  - 系统更新: 每周日 03:00"
    log "  - Docker 清理: 每周日 04:00"
    echo
}

# 创建监控脚本
create_monitoring() {
    log_info "创建监控脚本..."

    cat > /usr/local/bin/check-services.sh << 'EOF'
#!/bin/bash
# 服务健康检查脚本

SERVICES=("document-service" "shared-service" "document-ui" "mysql" "redis")
ALERT_EMAIL=${1:-admin@example.com}

for service in "${SERVICES[@]}"; do
    if ! docker ps | grep -q "$service"; then
        echo "[$(date)] 警告: $service 未运行" | tee -a /var/log/service-check.log
        # 可以在这里添加发送邮件或通知的逻辑
    fi
done
EOF

    chmod +x /usr/local/bin/check-services.sh

    # 每 5 分钟检查一次
    (crontab -l 2>/dev/null; echo "*/5 * * * * /usr/local/bin/check-services.sh >> /var/log/service-check.log 2>&1") | crontab -

    log "✅ 监控脚本已创建"
    echo
}

# 主部署流程
main() {
    print_header

    log "开始部署流程..."
    echo

    # 交互式配置
    read -p "是否需要安装 Docker？(yes/no，默认: no): " install_docker_choice
    if [ "$install_docker_choice" = "yes" ]; then
        install_docker
    fi

    read -p "是否需要安装 Nginx？(yes/no，默认: no): " install_nginx_choice
    if [ "$install_nginx_choice" = "yes" ]; then
        install_nginx
    fi

    read -p "是否配置防火墙？(yes/no，默认: no): " config_fw_choice
    if [ "$config_fw_choice" = "yes" ]; then
        configure_firewall
    fi

    read -p "是否安装 SSL 证书？(yes/no，默认: no): " install_ssl_choice
    if [ "$install_ssl_choice" = "yes" ]; then
        install_ssl_cert
    fi

    # 创建必要目录
    create_backup_dirs

    # 设置定时任务
    setup_cron_jobs

    # 创建监控
    create_monitoring

    print_header
    log "🎉 基础环境配置完成！"
    echo
    log "后续步骤："
    log "  1. 上传项目文件到服务器"
    log "  2. 运行: python scripts/generate-secrets.py"
    log "  3. 运行: bash scripts/check-env.sh"
    log "  4. 构建前端: cd frontend/document-ui && npm install && npm run build"
    log "  5. 启动服务: docker compose up -d"
    log "  6. 配置 Nginx: cp scripts/nginx.conf /etc/nginx/sites-available/document.conf"
    log "  7. 启用站点: ln -s /etc/nginx/sites-available/document.conf /etc/nginx/sites-enabled/"
    log "  8. 测试配置: nginx -t && systemctl reload nginx"
    echo
    log "📚 更多信息请参考: docs/DEPLOYMENT.md"
}

# 运行主函数
main "$@"
