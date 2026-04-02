#!/bin/bash
# 数据库备份脚本
# 用于定期备份 MySQL 数据库

set -e

# 配置
BACKUP_DIR="/var/backups/document-system"
RETENTION_DAYS=30
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
LOG_FILE="/var/log/document-backup.log"

# 确保备份目录存在
mkdir -p "$BACKUP_DIR"

# 日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# 错误处理
trap 'log "❌ 备份失败，退出码: $?"' ERR

log "========================================"
log "开始数据库备份"
log "========================================"

# 从环境变量或 docker-compose 读取数据库配置
if [ -f .env ]; then
    source .env
fi

# 使用 docker exec 获取数据库凭据
MYSQL_HOST=${MYSQL_HOST:-mysql}
MYSQL_PORT=${MYSQL_PORT:-3306}
MYSQL_ROOT_USER=${MYSQL_ROOT_USER:-root}
MYSQL_ROOT_PASSWORD=${MYSQL_ROOT_PASSWORD}

log "数据库主机: $MYSQL_HOST:$MYSQL_PORT"

# 备份文件名
BACKUP_FILE="$BACKUP_DIR/mysql_backup_${TIMESTAMP}.sql.gz"

log "备份文件: $BACKUP_FILE"

# 执行备份
log "正在执行 mysqldump..."

docker compose exec -T mysql mysqldump \
    -u"$MYSQL_ROOT_USER" \
    -p"$MYSQL_ROOT_PASSWORD" \
    --single-transaction \
    --quick \
    --lock-tables=false \
    --databases \
    document_shared_db \
    document_db \
    2>&1 | tee -a "$LOG_FILE" | gzip > "$BACKUP_FILE"

BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
log "✅ 备份完成: $BACKUP_FILE ($BACKUP_SIZE)"

# 清理旧备份
log "清理 $RETENTION_DAYS 天前的旧备份..."
find "$BACKUP_DIR" -name "mysql_backup_*.sql.gz" -mtime +$RETENTION_DAYS -delete
CLEANED=$(find "$BACKUP_DIR" -name "mysql_backup_*.sql.gz" -mtime +$RETENTION_DAYS | wc -l)
log "删除了 $CLEANED 个旧备份文件"

# 备份验证
log "验证备份文件完整性..."
if gzip -t "$BACKUP_FILE" 2>/dev/null; then
    log "✅ 备份文件验证通过"
else
    log "❌ 备份文件损坏！"
    exit 1
fi

log "========================================"
log "备份完成"
log "========================================"
