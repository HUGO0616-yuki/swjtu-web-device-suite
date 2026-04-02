-- =====================================================
-- Document Project - 项目管理体系增强 数据库迁移脚本
-- 版本: 002
-- 日期: 2026-03-05
-- 说明: 添加项目、硬盘、成员、模板相关表
-- =====================================================

-- 使用 document_db 数据库
USE document_db;

-- =====================================================
-- 1. 创建 storage_disks 表（硬盘配置）
-- =====================================================
CREATE TABLE IF NOT EXISTS storage_disks (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '硬盘ID',
    name VARCHAR(100) NOT NULL UNIQUE COMMENT '硬盘名称',
    mount_path VARCHAR(500) NOT NULL UNIQUE COMMENT '挂载路径',
    total_space BIGINT NOT NULL DEFAULT 0 COMMENT '总空间（字节）',
    used_space BIGINT NOT NULL DEFAULT 0 COMMENT '已用空间（字节）',
    is_active BOOLEAN NOT NULL DEFAULT TRUE COMMENT '是否启用',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='硬盘配置表';

-- =====================================================
-- 2. 创建 projects 表（项目）
-- =====================================================
CREATE TABLE IF NOT EXISTS projects (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '项目ID',
    name VARCHAR(255) NOT NULL COMMENT '项目名称',
    description TEXT NULL COMMENT '项目描述',
    storage_disk_id BIGINT NOT NULL COMMENT '分配的硬盘ID',
    status ENUM('active', 'archived', 'suspended') NOT NULL DEFAULT 'active' COMMENT '项目状态',
    created_by BIGINT NOT NULL COMMENT '创建人ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_storage_disk (storage_disk_id),
    INDEX idx_status (status),
    INDEX idx_created_by (created_by),
    FOREIGN KEY (storage_disk_id) REFERENCES storage_disks(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目表';

-- =====================================================
-- 3. 创建 project_members 表（项目成员）
-- =====================================================
CREATE TABLE IF NOT EXISTS project_members (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '成员记录ID',
    project_id BIGINT NOT NULL COMMENT '项目ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    role ENUM('member', 'admin') NOT NULL DEFAULT 'member' COMMENT '项目内角色',
    joined_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '加入时间',
    UNIQUE KEY uk_project_user (project_id, user_id),
    INDEX idx_user_id (user_id),
    INDEX idx_role (role),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目成员关联表';

-- =====================================================
-- 4. 创建 member_requests 表（成员申请）
-- =====================================================
CREATE TABLE IF NOT EXISTS member_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '申请ID',
    user_id BIGINT NOT NULL COMMENT '申请人ID',
    project_id BIGINT NOT NULL COMMENT '申请项目ID',
    status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending' COMMENT '申请状态',
    reason TEXT NULL COMMENT '申请理由',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '申请时间',
    reviewed_at DATETIME NULL COMMENT '审批时间',
    reviewed_by BIGINT NULL COMMENT '审批人ID',
    INDEX idx_user_id (user_id),
    INDEX idx_project_id (project_id),
    INDEX idx_status (status),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='成员申请表';

-- =====================================================
-- 5. 创建 document_templates 表（文档模板）
-- =====================================================
CREATE TABLE IF NOT EXISTS document_templates (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '模板ID',
    project_id BIGINT NOT NULL COMMENT '项目ID',
    name VARCHAR(255) NOT NULL COMMENT '模板名称',
    description TEXT NULL COMMENT '模板描述',
    is_required BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否必须提交',
    sort_order BIGINT NOT NULL DEFAULT 0 COMMENT '排序',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_project_id (project_id),
    INDEX idx_is_required (is_required),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档模板表';

-- =====================================================
-- 6. 创建 template_fields 表（模板字段）
-- =====================================================
CREATE TABLE IF NOT EXISTS template_fields (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '字段ID',
    template_id BIGINT NOT NULL COMMENT '模板ID',
    field_name VARCHAR(100) NOT NULL COMMENT '字段名称',
    field_type ENUM('text', 'textarea', 'number', 'date', 'select') NOT NULL DEFAULT 'text' COMMENT '字段类型',
    is_required BOOLEAN NOT NULL DEFAULT FALSE COMMENT '是否必填',
    sort_order BIGINT NOT NULL DEFAULT 0 COMMENT '排序',
    options TEXT NULL COMMENT '选项（JSON格式，用于select类型）',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_template_id (template_id),
    FOREIGN KEY (template_id) REFERENCES document_templates(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='模板字段表';

-- =====================================================
-- 7. 创建 document_field_values 表（文档字段值）
-- =====================================================
CREATE TABLE IF NOT EXISTS document_field_values (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '记录ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    field_id BIGINT NOT NULL COMMENT '字段ID',
    value TEXT NULL COMMENT '字段值',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    UNIQUE KEY uk_document_field (document_id, field_id),
    INDEX idx_field_id (field_id),
    FOREIGN KEY (field_id) REFERENCES template_fields(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档字段值表';

-- =====================================================
-- 8. 修改 documents 表，添加项目关联字段
-- =====================================================
-- 添加 project_id 字段
ALTER TABLE documents
ADD COLUMN project_id BIGINT NULL COMMENT '项目ID' AFTER title,
ADD COLUMN template_id BIGINT NULL COMMENT '模板ID' AFTER project_id,
ADD INDEX idx_project_id (project_id),
ADD INDEX idx_template_id (template_id);

-- 修改 category_id 为可空（保留兼容）
ALTER TABLE documents
MODIFY COLUMN category_id BIGINT NULL COMMENT '分类ID（保留兼容）';

-- =====================================================
-- 使用 document_shared_db 数据库
-- =====================================================
USE document_shared_db;

-- =====================================================
-- 9. 添加新角色（在 roles 表）
-- =====================================================
INSERT INTO roles (name, code, description, level, is_system, created_at)
VALUES
    ('超级管理员', 'super_admin', '系统超级管理员，拥有所有权限', 100, 1, NOW()),
    ('项目成员', 'project_member', '项目成员，可上传和访问所属项目的文档', 10, 1, NOW()),
    ('普通用户', 'user', '注册用户，需要申请加入项目', 1, 1, NOW())
ON DUPLICATE KEY UPDATE updated_at = NOW();

-- =====================================================
-- 完成
-- =====================================================
SELECT 'Migration 002 completed successfully!' AS status;
