-- 初始化操作日志表

-- 创建操作日志表
CREATE TABLE IF NOT EXISTS `operation_logs` (
    `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '日志ID',
    `user_id` BIGINT NULL COMMENT '用户ID',
    `username` VARCHAR(50) NOT NULL COMMENT '用户名',
    `operation` VARCHAR(50) NOT NULL COMMENT '操作类型',
    `module` VARCHAR(50) NOT NULL COMMENT '模块名称',
    `description` VARCHAR(255) NULL COMMENT '操作描述',
    `method` VARCHAR(10) NOT NULL COMMENT '请求方法',
    `url` VARCHAR(500) NOT NULL COMMENT '请求URL',
    `ip_address` VARCHAR(45) NULL COMMENT 'IP地址',
    `user_agent` VARCHAR(500) NULL COMMENT '用户代理',
    `request_params` TEXT NULL COMMENT '请求参数',
    `response_status` INT NULL COMMENT '响应状态码',
    `error_message` TEXT NULL COMMENT '错误信息',
    `execution_time` INT NULL COMMENT '执行时长(毫秒)',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_username` (`username`),
    INDEX `idx_operation` (`operation`),
    INDEX `idx_module` (`module`),
    INDEX `idx_created_at` (`created_at`),
    INDEX `idx_response_status` (`response_status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志表';
