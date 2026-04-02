-- =====================================================
-- Document Project - 文档系统升级 数据库迁移脚本
-- 版本: 003
-- 日期: 2026-03-16
-- 说明: 实现四级角色权限、文件夹系统、审批流转增强
-- =====================================================

-- =====================================================
-- Part 1: document_db 数据库更新
-- =====================================================
USE document_db;

-- =====================================================
-- 1. 创建 folders 表（分层文件夹）
-- =====================================================
CREATE TABLE IF NOT EXISTS folders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '文件夹ID',
    project_id BIGINT NOT NULL COMMENT '项目ID',
    parent_id BIGINT NULL COMMENT '父文件夹ID',
    name VARCHAR(255) NOT NULL COMMENT '文件夹名称',
    path_key VARCHAR(500) NOT NULL COMMENT '物理路径片段',
    target_count INT NOT NULL DEFAULT 0 COMMENT '目标文件数',
    cap_count INT NOT NULL DEFAULT 100 COMMENT '最大文件容量',
    current_total_count INT NOT NULL DEFAULT 0 COMMENT '当前文件总数',
    current_approved_count INT NOT NULL DEFAULT 0 COMMENT '当前已审批文件数',
    status ENUM('active', 'archived') NOT NULL DEFAULT 'active' COMMENT '文件夹状态',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '排序',
    created_by BIGINT NOT NULL COMMENT '创建人ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_project_id (project_id),
    INDEX idx_parent_id (parent_id),
    INDEX idx_status (status),
    UNIQUE KEY uk_project_parent_name (project_id, parent_id, name),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (parent_id) REFERENCES folders(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文件夹表';

-- =====================================================
-- 2. 创建 approval_records 表（审批记录）
-- =====================================================
CREATE TABLE IF NOT EXISTS approval_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '审批记录ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    approver_id BIGINT NOT NULL COMMENT '审批人ID',
    action ENUM('submit', 'approve', 'reject', 'resubmit') NOT NULL COMMENT '审批动作',
    reason TEXT NULL COMMENT '审批理由/驳回原因',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_document_id (document_id),
    INDEX idx_approver_id (approver_id),
    INDEX idx_action (action),
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='审批记录表';

-- =====================================================
-- 3. 修改 documents 表
-- =====================================================
-- 添加 folder_id 字段
ALTER TABLE documents
ADD COLUMN folder_id BIGINT NULL COMMENT '文件夹ID' AFTER project_id;

ALTER TABLE documents
ADD INDEX idx_folder_id (folder_id);

-- 添加外键约束（如果不存在）
ALTER TABLE documents
ADD CONSTRAINT fk_documents_folder
FOREIGN KEY (folder_id) REFERENCES folders(id) ON DELETE SET NULL;

-- 修改 status 枚举值（将 published 改为 approved）
-- 注意：MySQL 不支持直接修改枚举，需要重建列
-- 先更新现有数据
UPDATE documents SET status = 'approved' WHERE status = 'published';

-- 收敛为最终状态枚举
ALTER TABLE documents
MODIFY COLUMN status ENUM('draft', 'pending_approval', 'approved', 'rejected')
NOT NULL DEFAULT 'pending_approval' COMMENT '文档状态';

-- 添加备份相关字段
ALTER TABLE documents
ADD COLUMN is_backed_up BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否已备份' AFTER approved_at;

ALTER TABLE documents
ADD COLUMN backed_up_at DATETIME NULL COMMENT '备份时间' AFTER is_backed_up;

ALTER TABLE documents
ADD COLUMN backup_disk_id BIGINT NULL COMMENT '备份磁盘ID' AFTER backed_up_at;

-- =====================================================
-- 4. 修改 member_requests 表
-- =====================================================
-- 添加 requested_role 字段
ALTER TABLE member_requests
ADD COLUMN requested_role ENUM('member', 'project_admin') NOT NULL DEFAULT 'member' COMMENT '申请职位' AFTER project_id;

ALTER TABLE member_requests
ADD INDEX idx_requested_role (requested_role);

-- =====================================================
-- 5. 创建 backup_disks 表（备份磁盘配置）
-- =====================================================
CREATE TABLE IF NOT EXISTS backup_disks (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '备份磁盘ID',
    name VARCHAR(100) NOT NULL UNIQUE COMMENT '磁盘名称',
    mount_path VARCHAR(500) NOT NULL UNIQUE COMMENT '挂载路径',
    total_space BIGINT NOT NULL DEFAULT 0 COMMENT '总空间（字节）',
    used_space BIGINT NOT NULL DEFAULT 0 COMMENT '已用空间（字节）',
    is_default BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否默认备份盘',
    is_active BOOLEAN NOT NULL DEFAULT TRUE COMMENT '是否启用',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_is_default (is_default),
    INDEX idx_is_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='备份磁盘表';

-- =====================================================
-- 6. 创建 system_settings 表（系统配置）
-- =====================================================
CREATE TABLE IF NOT EXISTS system_settings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '配置ID',
    setting_key VARCHAR(100) NOT NULL UNIQUE COMMENT '配置键',
    setting_value TEXT NOT NULL COMMENT '配置值',
    description VARCHAR(255) NULL COMMENT '配置描述',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_setting_key (setting_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统配置表';

-- 插入默认配置
INSERT INTO system_settings (setting_key, setting_value, description) VALUES
    ('max_upload_size_mb', '500', '最大上传文件大小（MB）'),
    ('default_backup_disk_id', '0', '默认备份磁盘ID'),
    ('allowed_file_types', 'pdf,doc,docx,xls,xlsx,ppt,pptx,jpg,jpeg,png,gif,bmp,webp,txt,mp4,mov,avi,mkv,webm,zip,rar,7z,tar,gz,dwg,dxf,dgn,rvt', '允许上传的文件类型'),
    ('verification_code_expiry_user', '900', '普通用户验证码有效期（秒）'),
    ('verification_code_expiry_admin', '300', '管理员验证码有效期（秒）'),
    ('max_login_attempts', '5', '最大登录尝试次数'),
    ('lockout_duration', '1800', '账户锁定时长（秒）')
ON DUPLICATE KEY UPDATE updated_at = NOW();

-- =====================================================
-- 7. 创建 backup_logs 表（备份日志）
-- =====================================================
CREATE TABLE IF NOT EXISTS backup_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '日志ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    backup_disk_id BIGINT NOT NULL COMMENT '备份磁盘ID',
    operation ENUM('auto', 'manual') NOT NULL COMMENT '备份类型',
    status ENUM('success', 'failed') NOT NULL COMMENT '备份状态',
    file_size BIGINT NULL COMMENT '文件大小',
    error_message TEXT NULL COMMENT '错误信息',
    operated_by BIGINT NULL COMMENT '操作人ID（手动备份时）',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_document_id (document_id),
    INDEX idx_backup_disk_id (backup_disk_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='备份日志表';

-- =====================================================
-- Part 2: document_shared_db 数据库更新
-- =====================================================
USE document_shared_db;

-- =====================================================
-- 8. 添加 root_super_admin 角色
-- =====================================================
INSERT INTO roles (name, code, description, level, is_system, created_at)
VALUES ('Root超级管理员', 'root_super_admin', '系统最高权限管理员，唯一删除权', 200, 1, NOW())
ON DUPLICATE KEY UPDATE updated_at = NOW();

-- =====================================================
-- 9. 添加 projects_admin 角色
-- =====================================================
INSERT INTO roles (name, code, description, level, is_system, created_at)
VALUES ('项目管理员', 'projects_admin', '项目管理员，可管理自己项目的文档和成员', 50, 1, NOW())
ON DUPLICATE KEY UPDATE updated_at = NOW();

-- =====================================================
-- 10. 修改 users 表
-- =====================================================
-- 添加 is_root 字段
ALTER TABLE users
ADD COLUMN is_root BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否Root管理员' AFTER status;

-- 添加 failed_login_attempts 字段
ALTER TABLE users
ADD COLUMN failed_login_attempts INT NOT NULL DEFAULT 0 COMMENT '登录失败次数' AFTER is_root;

-- 添加 locked_until 字段
ALTER TABLE users
ADD COLUMN locked_until DATETIME NULL COMMENT '锁定至' AFTER failed_login_attempts;

-- =====================================================
-- 11. 创建 password_reset_tokens 表（密码重置令牌）
-- =====================================================
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '令牌ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    token VARCHAR(255) NOT NULL UNIQUE COMMENT '重置令牌',
    token_type ENUM('email', 'sms', 'link') NOT NULL DEFAULT 'email' COMMENT '令牌类型',
    code VARCHAR(10) NULL COMMENT '验证码（用于短信/邮件）',
    is_used BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否已使用',
    expires_at DATETIME NOT NULL COMMENT '过期时间',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_user_id (user_id),
    INDEX idx_token (token),
    INDEX idx_expires_at (expires_at),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='密码重置令牌表';

-- =====================================================
-- 12. 创建 recovery_attempts 表（找回尝试日志）
-- =====================================================
CREATE TABLE IF NOT EXISTS recovery_attempts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '尝试ID',
    user_id BIGINT NULL COMMENT '用户ID（可能不存在）',
    email VARCHAR(100) NULL COMMENT '邮箱',
    phone VARCHAR(20) NULL COMMENT '手机号',
    ip_address VARCHAR(45) NULL COMMENT 'IP地址',
    user_agent VARCHAR(500) NULL COMMENT '用户代理',
    attempt_type ENUM('email', 'sms', 'link') NOT NULL COMMENT '尝试类型',
    status ENUM('success', 'failed') NOT NULL COMMENT '状态',
    failure_reason VARCHAR(255) NULL COMMENT '失败原因',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_user_id (user_id),
    INDEX idx_email (email),
    INDEX idx_phone (phone),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='找回尝试日志表';

-- =====================================================
-- 13. 将现有第一个 super_admin 升级为 root_super_admin
-- =====================================================
-- 查找第一个超级管理员
SET @first_super_admin_id = (
    SELECT ur.user_id
    FROM user_roles ur
    JOIN roles r ON ur.role_id = r.id
    WHERE r.code = 'super_admin'
    ORDER BY ur.assigned_at ASC
    LIMIT 1
);

-- 如果存在超级管理员，则升级为 root_super_admin
-- 获取 root_super_admin 角色ID
SET @root_role_id = (SELECT id FROM roles WHERE code = 'root_super_admin');

-- 为第一个超级管理员添加 root_super_admin 角色
INSERT IGNORE INTO user_roles (user_id, role_id, assigned_by, assigned_at)
VALUES (@first_super_admin_id, @root_role_id, @first_super_admin_id, NOW());

-- 设置 is_root 标志
UPDATE users SET is_root = TRUE WHERE id = @first_super_admin_id;

-- =====================================================
-- 完成
-- =====================================================
SELECT 'Migration 003 - Document System Upgrade completed successfully!' AS status;
