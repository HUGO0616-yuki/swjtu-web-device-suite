-- =====================================================
-- Document Project - 当前模型对齐迁移
-- 版本: 005
-- 说明: 将历史迁移链补齐到当前代码模型所需结构
-- =====================================================

USE document_db;

ALTER TABLE storage_disks
ADD COLUMN is_default BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否默认备份盘';

ALTER TABLE storage_disks
ADD COLUMN is_backup BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否备份盘';

ALTER TABLE projects
MODIFY COLUMN status ENUM('active', 'inactive', 'archived', 'suspended')
NOT NULL DEFAULT 'active' COMMENT '项目状态';

CREATE TABLE IF NOT EXISTS backup_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '备份ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    backup_disk_id BIGINT NOT NULL COMMENT '备份磁盘ID',
    backup_path VARCHAR(500) NOT NULL COMMENT '备份文件路径',
    file_size BIGINT NOT NULL DEFAULT 0 COMMENT '备份文件大小',
    checksum VARCHAR(64) NOT NULL COMMENT '校验和',
    status ENUM('pending', 'completed', 'verified', 'failed', 'corrupted') NOT NULL DEFAULT 'completed' COMMENT '备份状态',
    error_message TEXT NULL COMMENT '错误信息',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    verified_at DATETIME NULL COMMENT '校验时间',
    INDEX idx_backup_records_document (document_id),
    INDEX idx_backup_records_disk (backup_disk_id),
    INDEX idx_backup_records_status (status),
    CONSTRAINT fk_backup_records_document
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    CONSTRAINT fk_backup_records_disk
        FOREIGN KEY (backup_disk_id) REFERENCES storage_disks(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='备份记录表';

SET @backup_disks_exists = (
    SELECT COUNT(*)
    FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'backup_disks'
);

SET @insert_backup_disks_sql = IF(
    @backup_disks_exists > 0,
    'INSERT INTO storage_disks (name, mount_path, total_space, used_space, is_default, is_backup, is_active, created_at, updated_at) SELECT bd.name, bd.mount_path, bd.total_space, bd.used_space, bd.is_default, TRUE, bd.is_active, bd.created_at, COALESCE(bd.updated_at, NOW()) FROM backup_disks bd WHERE NOT EXISTS (SELECT 1 FROM storage_disks sd WHERE sd.mount_path = bd.mount_path OR sd.name = bd.name)',
    'SELECT "skip backup_disks import"'
);
PREPARE stmt FROM @insert_backup_disks_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @update_backup_disks_sql = IF(
    @backup_disks_exists > 0,
    'UPDATE storage_disks sd JOIN backup_disks bd ON bd.mount_path = sd.mount_path SET sd.is_backup = TRUE, sd.is_default = bd.is_default, sd.is_active = bd.is_active, sd.total_space = GREATEST(sd.total_space, bd.total_space), sd.used_space = GREATEST(sd.used_space, bd.used_space)',
    'SELECT "skip backup_disks update"'
);
PREPARE stmt FROM @update_backup_disks_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SELECT 'Migration 005 - Current Schema Alignment completed successfully!' AS status;
