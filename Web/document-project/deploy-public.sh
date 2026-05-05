#!/bin/bash
# 公网稳定部署脚本
# 适用于云服务器长期稳定运行

set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[INFO]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }

# ============================================
# 配置区域（根据实际情况修改）
# ============================================

# 域名配置（如果有域名）
DOMAIN="your-domain.com"  # 修改为你的域名，如：docs.example.com

# SSL证书配置
ENABLE_SSL=true           # 是否启用HTTPS
EMAIL="admin@your-domain.com"  # SSL证书邮箱

# ============================================
# 1. 系统优化
# ============================================

log "优化系统配置..."

# 增加文件描述符限制
cat >> /etc/security/limits.conf << 'EOF'
* soft nofile 65536
* hard nofile 65536
EOF

# 优化内核参数
cat >> /etc/sysctl.conf << 'EOF'
# TCP优化
net.ipv4.tcp_fin_timeout = 30
net.ipv4.tcp_keepalive_time = 300
net.ipv4.tcp_tw_reuse = 1
net.ipv4.tcp_max_syn_backlog = 8192

# 文件系统优化
fs.file-max = 2097152
fs.inotify.max_user_watches = 524288
EOF

sysctl -p

# ============================================
# 2. 安装基础工具
# ============================================

log "安装基础工具..."

apt update
apt install -y \
    nginx \
    certbot \
    python3-certbot-nginx \
    fail2ban \
    htop \
    ufw

# ============================================
# 3. 配置防火墙
# ============================================

log "配置防火墙..."

ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw --force enable

# ============================================
# 4. 配置自动安全更新
# ============================================

log "配置自动安全更新..."

apt install -y unattended-upgrades
cat > /etc/apt/apt.conf.d/50unattended-upgrades << 'EOF'
Unattended-Upgrade::Allowed-Origins {
    "${distro_id}:${distro_codename}";
    "${distro_id}:${distro_codename}-security";
};
Unattended-Upgrade::AutoFixInterruptedDpkg "true";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
Unattended-Upgrade::Automatic-Reboot "false";
EOF

cat > /etc/apt/apt.conf.d/20auto-upgrades << 'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Download-Upgradeable-Packages "1";
APT::Periodic::AutocleanInterval "7";
APT::Periodic::Unattended-Upgrade "1";
EOF

systemctl restart unattended-upgrades

# ============================================
# 5. 配置 Fail2ban（防暴力破解）
# ============================================

log "配置 Fail2ban..."

cat > /etc/fail2ban/jail.local << 'EOF'
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5

[sshd]
enabled = true
port = ssh
logpath = /var/log/auth.log
maxretry = 3

[nginx-http-auth]
enabled = true
filter = nginx-http-auth
port = http,https
logpath = /var/log/nginx/error.log
EOF

systemctl enable fail2ban
systemctl start fail2ban

# ============================================
# 6. 配置 Nginx 反向代理
# ============================================

log "配置 Nginx..."

cat > /etc/nginx/sites-available/document-system << 'EOF'
# HTTP 服务器配置
server {
    listen 80;
    server_name _;  # 修改为你的域名

    # 日志
    access_log /var/log/nginx/document-access.log;
    error_log /var/log/nginx/document-error.log;

    # 客户端最大上传大小
    client_max_body_size 100M;

    # 前端
    location / {
        proxy_pass http://127.0.0.1:3002;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # Shared API
    location /api/v1/auth/ {
        proxy_pass http://127.0.0.1:8011/api/v1/auth/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/v1/users/ {
        proxy_pass http://127.0.0.1:8011/api/v1/users/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Document API
    location /api/v1/ {
        proxy_pass http://127.0.0.1:8003/api/v1/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # 上传超时设置
        proxy_connect_timeout 600;
        proxy_send_timeout 600;
        proxy_read_timeout 600;
        client_body_timeout 600;
    }
}
EOF

ln -sf /etc/nginx/sites-available/document-system /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

nginx -t && systemctl reload nginx

# ============================================
# 7. 配置 SSL 证书
# ============================================

if [ "$ENABLE_SSL" = true ] && [ -n "$DOMAIN" ]; then
    log "申请 SSL 证书..."
    certbot --nginx -d "$DOMAIN" --email "$EMAIL" --agree-tos --non-interactive --redirect

    # 自动续期
    (crontab -l 2>/dev/null; echo "5 0 * * * certbot renew --quiet --post-hook 'systemctl reload nginx'") | crontab -
    log "SSL 证书已配置，自动续期已启用"
else
    warn "跳过 SSL 配置"
fi

# ============================================
# 8. 创建监控脚本
# ============================================

log "创建监控脚本..."

cat > /usr/local/bin/monitor-services.sh << 'EOF'
#!/bin/bash
# 服务监控和自动重启脚本

LOG_FILE="/var/log/service-monitor.log"
ALERT_EMAIL="${1:-admin@example.com}"

# 检查Docker服务
check_docker_services() {
    local services=("document-service" "shared-service" "document-ui" "document-mysql" "document-redis")
    local all_running=true

    for service in "${services[@]}"; do
        if ! docker ps --format '{{.Names}}' | grep -q "^${service}$"; then
            echo "[$(date)] 服务 $service 未运行" | tee -a "$LOG_FILE"
            all_running=false
        fi
    done

    if [ "$all_running" = false ]; then
        # 尝试重启服务
        cd /root/document-project  # 修改为你的项目路径
        docker compose up -d
        echo "[$(date)] 已尝试重启所有服务" | tee -a "$LOG_FILE"
    fi
}

# 检查Nginx
check_nginx() {
    if ! systemctl is-active --quiet nginx; then
        echo "[$(date)] Nginx 未运行，正在启动..." | tee -a "$LOG_FILE"
        systemctl start nginx
    fi
}

# 检查磁盘空间
check_disk_space() {
    local usage=$(df -h / | awk 'NR==2 {print $5}' | sed 's/%//')
    if [ $usage -gt 80 ]; then
        echo "[$(date)] 警告：磁盘使用率超过 ${usage}%" | tee -a "$LOG_FILE"
    fi
}

# 执行检查
check_docker_services
check_nginx
check_disk_space
EOF

chmod +x /usr/local/bin/monitor-services.sh

# 每5分钟检查一次
(crontab -l 2>/dev/null; echo "*/5 * * * * /usr/local/bin/monitor-services.sh") | crontab -

# ============================================
# 9. 配置自动备份
# ============================================

log "配置自动备份..."

mkdir -p /var/backups/document-system

cat > /usr/local/bin/backup-document-system.sh << 'EOF'
#!/bin/bash
# 数据库备份脚本

BACKUP_DIR="/var/backups/document-system"
DATE=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=30

# 备份MySQL
docker exec document-mysql mysqldump -u root -p"${MYSQL_ROOT_PASSWORD}" \
    --all-databases > "$BACKUP_DIR/mysql_$DATE.sql"

# 压缩备份
gzip "$BACKUP_DIR/mysql_$DATE.sql"

# 删除旧备份
find "$BACKUP_DIR" -name "mysql_*.sql.gz" -mtime +$RETENTION_DAYS -delete

echo "[$(date)] 备份完成: mysql_$DATE.sql.gz"
EOF

chmod +x /usr/local/bin/backup-document-system.sh

# 每天凌晨2点备份
(crontab -l 2>/dev/null; echo "0 2 * * * /usr/local/bin/backup-document-system.sh") | crontab -

# ============================================
# 10. 完成提示
# ============================================

echo ""
log "=========================================="
log "  部署环境配置完成！"
log "=========================================="
echo ""
log "后续步骤："
log "  1. 上传项目到服务器: /root/document-project"
log "  2. 修改 docker-compose.yml 环境变量"
log "  3. 启动服务: docker compose up -d"
log "  4. 查看日志: docker compose logs -f"
echo ""
warn "重要提醒："
warn "  - 修改 Nginx 配置中的域名"
warn "  - 设置强密码和密钥"
warn "  - 定期检查备份文件"
warn "  - 监控服务器资源使用"
echo ""
log "服务地址："
log "  - HTTP:  http://$(hostname -I | awk '{print $1}')"
log "  - HTTPS: https://${DOMAIN}"
echo ""
