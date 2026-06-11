#!/bin/bash
# 数据库自动备份脚本 - Document项目
# 部署路径: /home/h3c/document-project/scripts/backup.sh
# Cron: 0 3 * * * /home/h3c/document-project/scripts/backup.sh >> /home/h3c/logs/backup.log 2>&1

set -e

BACKUP_DIR="/home/h3c/backups/database"
RETENTION_DAYS=30
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")

mkdir -p "$BACKUP_DIR"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

log "========== 开始数据库备份 =========="

# 读取 .env
if [ -f /home/h3c/document-project/.env ]; then
    set -a
    source /home/h3c/document-project/.env
    set +a
fi

MYSQL_ROOT_PASSWORD=${MYSQL_ROOT_PASSWORD:-""}
if [ -z "$MYSQL_ROOT_PASSWORD" ]; then
    log "ERROR: MYSQL_ROOT_PASSWORD 未配置"
    exit 1
fi

BACKUP_FILE="$BACKUP_DIR/mysql_backup_${TIMESTAMP}.sql.gz"

# 通过 docker exec 执行 mysqldump
log "正在备份 document_shared_db + document_db ..."
docker exec document-mysql mysqldump \
    -uroot \
    -p"$MYSQL_ROOT_PASSWORD" \
    --single-transaction \
    --quick \
    --lock-tables=false \
    --databases \
    document_shared_db \
    document_db \
    2>/dev/null | gzip > "$BACKUP_FILE"

BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
log "备份完成: $BACKUP_FILE ($BACKUP_SIZE)"

# 验证备份文件
if gzip -t "$BACKUP_FILE" 2>/dev/null; then
    log "备份文件验证通过"
else
    log "ERROR: 备份文件损坏!"
    rm -f "$BACKUP_FILE"
    exit 1
fi

# 清理旧备份
DELETED=$(find "$BACKUP_DIR" -name "mysql_backup_*.sql.gz" -mtime +$RETENTION_DAYS -delete -print | wc -l)
log "清理了 $DELETED 个超过 ${RETENTION_DAYS} 天的旧备份"

# 统计
TOTAL=$(ls -1 "$BACKUP_DIR"/mysql_backup_*.sql.gz 2>/dev/null | wc -l)
DISK_USAGE=$(du -sh "$BACKUP_DIR" | cut -f1)
log "当前共 $TOTAL 个备份, 占用 $DISK_USAGE"
log "========== 备份完成 =========="
