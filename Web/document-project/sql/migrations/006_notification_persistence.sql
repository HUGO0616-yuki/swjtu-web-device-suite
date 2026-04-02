-- =====================================================
-- Document Project - 通知持久化迁移
-- 版本: 006
-- 说明: 新增持久化通知表，替代临时缓存通知
-- =====================================================

USE document_db;

CREATE TABLE IF NOT EXISTS notifications (
    id VARCHAR(32) PRIMARY KEY COMMENT '通知ID',
    user_id BIGINT NOT NULL COMMENT '接收用户ID',
    type ENUM('approval', 'approval_pending', 'system') NOT NULL DEFAULT 'system' COMMENT '通知类型',
    title VARCHAR(255) NOT NULL COMMENT '通知标题',
    content TEXT NOT NULL COMMENT '通知内容',
    document_id BIGINT NULL COMMENT '关联文档ID',
    action VARCHAR(50) NULL COMMENT '动作标识',
    reason TEXT NULL COMMENT '补充原因',
    is_read BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否已读',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_notifications_user_created (user_id, created_at),
    INDEX idx_notifications_user_read (user_id, is_read),
    INDEX idx_notifications_document (document_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='通知表';

SELECT 'Migration 006 - Notification Persistence completed successfully!' AS status;
