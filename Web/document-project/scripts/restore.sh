#!/bin/bash
# 数据库恢复脚本
# 用于从备份文件恢复数据库

set -e

if [ -z "$1" ]; then
    echo "用法: $0 <备份文件路径>"
    echo "示例: $0 /var/backups/document-system/mysql_backup_20240101_120000.sql.gz"
    exit 1
fi

BACKUP_FILE="$1"
LOG_FILE="/var/log/document-restore.log"

# 验证备份文件
if [ ! -f "$BACKUP_FILE" ]; then
    echo "❌ 备份文件不存在: $BACKUP_FILE"
    exit 1
fi

# 日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "========================================"
log "开始数据库恢复"
log "========================================"
log "备份文件: $BACKUP_FILE"

# 从环境变量读取数据库配置
if [ -f .env ]; then
    source .env
fi

MYSQL_HOST=${MYSQL_HOST:-mysql}
MYSQL_ROOT_USER=${MYSQL_ROOT_USER:-root}
MYSQL_ROOT_PASSWORD=${MYSQL_ROOT_PASSWORD}

# 确认操作
echo ""
echo "⚠️  警告：此操作将覆盖现有数据库！"
echo "请输入 'YES' 确认恢复: "
read -r confirmation

if [ "$confirmation" != "YES" ]; then
    log "恢复操作已取消"
    exit 0
fi

# 解压并恢复
log "正在解压并恢复数据库..."
gunzip -c "$BACKUP_FILE" | docker compose exec -T mysql mysql \
    -u"$MYSQL_ROOT_USER" \
    -p"$MYSQL_ROOT_PASSWORD" \
    2>&1 | tee -a "$LOG_FILE"

log "✅ 数据库恢复完成"

# 重启服务
log "重启应用服务..."
docker compose restart shared-service document-service

log "========================================"
log "恢复完成"
log "========================================"
