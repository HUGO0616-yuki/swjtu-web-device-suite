-- =====================================================
-- Document Project - 操作日志增强迁移
-- 版本: 007
-- 说明: 为 shared/document 服务补充结构化操作日志能力
-- =====================================================

USE document_shared_db;

ALTER TABLE operation_logs ADD COLUMN project_id BIGINT NULL COMMENT '项目ID';
ALTER TABLE operation_logs ADD COLUMN resource_type VARCHAR(50) NULL COMMENT '资源类型';
ALTER TABLE operation_logs ADD COLUMN resource_id BIGINT NULL COMMENT '资源ID';
ALTER TABLE operation_logs ADD COLUMN resource_name VARCHAR(255) NULL COMMENT '资源名称';
ALTER TABLE operation_logs ADD COLUMN details TEXT NULL COMMENT '补充详情(JSON)';
ALTER TABLE operation_logs ADD COLUMN request_id VARCHAR(64) NULL COMMENT '请求ID';

CREATE INDEX idx_operation_logs_request_id ON operation_logs(request_id);
CREATE INDEX idx_operation_logs_operation_created ON operation_logs(operation, created_at);

USE document_db;

CREATE TABLE IF NOT EXISTS operation_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '日志ID',
    user_id BIGINT NULL COMMENT '用户ID',
    username VARCHAR(50) NULL COMMENT '用户名',
    service VARCHAR(50) NOT NULL COMMENT '服务名称',
    action VARCHAR(100) NOT NULL COMMENT '操作类型',
    project_id BIGINT NULL COMMENT '项目ID',
    resource_type VARCHAR(50) NULL COMMENT '资源类型',
    resource_id BIGINT NULL COMMENT '资源ID',
    resource_name VARCHAR(255) NULL COMMENT '资源名称',
    details TEXT NULL COMMENT '补充详情(JSON)',
    request_id VARCHAR(64) NULL COMMENT '请求ID',
    method VARCHAR(10) NULL COMMENT 'HTTP方法',
    path VARCHAR(500) NULL COMMENT '请求路径',
    ip_address VARCHAR(50) NULL COMMENT 'IP地址',
    user_agent TEXT NULL COMMENT '用户代理',
    status_code INT NULL COMMENT 'HTTP状态码',
    response_time_ms INT NULL COMMENT '响应耗时(毫秒)',
    error_message TEXT NULL COMMENT '错误信息',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_document_operation_logs_action_created (action, created_at),
    INDEX idx_document_operation_logs_project_created (project_id, created_at),
    INDEX idx_document_operation_logs_request_id (request_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档服务操作日志表';

SELECT 'Migration 007 - Operation Logging Enhancements completed successfully!' AS status;
