-- =====================================================
-- Migration Tracking Table
-- 版本: 000
-- 说明: 创建迁移跟踪表，用于管理数据库版本
-- =====================================================

-- 在 document_db 中创建迁移表
USE document_db;

CREATE TABLE IF NOT EXISTS schema_migrations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '迁移ID',
    version VARCHAR(50) NOT NULL UNIQUE COMMENT '版本号',
    name VARCHAR(255) NOT NULL COMMENT '迁移名称',
    executed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '执行时间',
    execution_time_ms INT NULL COMMENT '执行耗时（毫秒）',
    status ENUM('success', 'failed', 'rolled_back') NOT NULL DEFAULT 'success' COMMENT '状态',
    checksum VARCHAR(64) NULL COMMENT '文件校验和（SHA256）',
    notes TEXT NULL COMMENT '备注'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据库迁移记录表';

-- 在 document_shared_db 中创建相同的表
USE document_shared_db;

CREATE TABLE IF NOT EXISTS schema_migrations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '迁移ID',
    version VARCHAR(50) NOT NULL UNIQUE COMMENT '版本号',
    name VARCHAR(255) NOT NULL COMMENT '迁移名称',
    executed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '执行时间',
    execution_time_ms INT NULL COMMENT '执行耗时（毫秒）',
    status ENUM('success', 'failed', 'rolled_back') NOT NULL DEFAULT 'success' COMMENT '状态',
    checksum VARCHAR(64) NULL COMMENT '文件校验和（SHA256）',
    notes TEXT NULL COMMENT '备注'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据库迁移记录表';
