-- =====================================================
-- Document Project - 基础 Schema 初始化
-- 版本: 001
-- 说明: 创建项目增强迁移前所需的核心基础表
-- =====================================================

-- =====================================================
-- Part 1: document_db 基础表
-- =====================================================
USE document_db;

CREATE TABLE IF NOT EXISTS document_categories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '分类ID',
    name VARCHAR(100) NOT NULL COMMENT '分类名称',
    code VARCHAR(50) NOT NULL UNIQUE COMMENT '分类代码',
    parent_id BIGINT NULL COMMENT '父分类ID',
    category_type ENUM('system', 'department', 'personal') NOT NULL DEFAULT 'department' COMMENT '分类类型',
    level INT NOT NULL DEFAULT 1 COMMENT '分类级别',
    description TEXT NULL COMMENT '分类描述',
    icon VARCHAR(50) NULL COMMENT '图标',
    color VARCHAR(20) NULL COMMENT '颜色',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '排序',
    created_by BIGINT NULL COMMENT '创建人ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_document_categories_parent (parent_id),
    INDEX idx_document_categories_type (category_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档分类表';

CREATE TABLE IF NOT EXISTS category_permissions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '权限ID',
    category_id BIGINT NOT NULL COMMENT '分类ID',
    permission_type ENUM('role', 'user') NOT NULL COMMENT '权限类型',
    target_id BIGINT NOT NULL COMMENT '目标ID（角色ID或用户ID）',
    can_view TINYINT(1) NOT NULL DEFAULT 0 COMMENT '可查看',
    can_upload TINYINT(1) NOT NULL DEFAULT 0 COMMENT '可上传',
    can_download TINYINT(1) NOT NULL DEFAULT 0 COMMENT '可下载',
    created_by BIGINT NULL COMMENT '创建人ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_category_permissions_category (category_id),
    INDEX idx_category_permissions_target (permission_type, target_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='分类权限表';

CREATE TABLE IF NOT EXISTS category_applications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '申请ID',
    category_name VARCHAR(100) NOT NULL COMMENT '分类名称',
    category_code VARCHAR(50) NOT NULL COMMENT '分类代码',
    parent_id BIGINT NULL COMMENT '上级分类ID',
    category_type ENUM('department', 'personal') NOT NULL COMMENT '分类类型',
    description TEXT NULL COMMENT '分类描述',
    reason TEXT NOT NULL COMMENT '申请理由',
    applicant_id BIGINT NOT NULL COMMENT '申请人ID',
    status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending' COMMENT '状态',
    approver_id BIGINT NULL COMMENT '审核人ID',
    approval_comment TEXT NULL COMMENT '审核意见',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_category_applications_status (status),
    INDEX idx_category_applications_applicant (applicant_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='分类申请表';

CREATE TABLE IF NOT EXISTS documents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '文档ID',
    title VARCHAR(255) NOT NULL COMMENT '文档标题',
    category_id BIGINT NULL COMMENT '分类ID',
    description TEXT NULL COMMENT '文档描述',
    file_name VARCHAR(255) NOT NULL COMMENT '文件名',
    file_path VARCHAR(500) NOT NULL COMMENT '文件路径',
    file_size BIGINT NOT NULL COMMENT '文件大小',
    file_type VARCHAR(50) NOT NULL COMMENT '文件类型',
    version VARCHAR(20) NOT NULL DEFAULT '1.0' COMMENT '当前版本',
    status ENUM('draft', 'pending_approval', 'published', 'rejected') NOT NULL DEFAULT 'pending_approval' COMMENT '状态',
    visibility ENUM('private', 'public') NOT NULL DEFAULT 'private' COMMENT '可见性',
    created_by BIGINT NOT NULL COMMENT '创建人ID',
    approved_by BIGINT NULL COMMENT '最后审批人ID',
    approved_at DATETIME NULL COMMENT '最后审批时间',
    download_count INT NOT NULL DEFAULT 0 COMMENT '下载次数',
    view_count INT NOT NULL DEFAULT 0 COMMENT '查看次数',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_documents_category (category_id),
    INDEX idx_documents_status (status),
    INDEX idx_documents_created_by (created_by),
    INDEX idx_documents_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档表';

CREATE TABLE IF NOT EXISTS document_versions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '版本ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    version VARCHAR(20) NOT NULL COMMENT '版本号',
    file_path VARCHAR(500) NOT NULL COMMENT '文件路径',
    file_size BIGINT NOT NULL COMMENT '文件大小',
    change_log TEXT NULL COMMENT '变更日志',
    created_by BIGINT NOT NULL COMMENT '创建人ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_document_versions_document (document_id),
    CONSTRAINT fk_document_versions_document
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档版本表';

CREATE TABLE IF NOT EXISTS document_downloads (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '日志ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    ip_address VARCHAR(50) NULL COMMENT 'IP地址',
    user_agent VARCHAR(500) NULL COMMENT '用户代理',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '下载时间',
    INDEX idx_document_downloads_document (document_id),
    INDEX idx_document_downloads_user (user_id),
    CONSTRAINT fk_document_downloads_document
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档下载日志表';

CREATE TABLE IF NOT EXISTS document_views (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '日志ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    ip_address VARCHAR(50) NULL COMMENT 'IP地址',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '查看时间',
    INDEX idx_document_views_document (document_id),
    INDEX idx_document_views_user (user_id),
    CONSTRAINT fk_document_views_document
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档查看日志表';

CREATE TABLE IF NOT EXISTS document_favorites (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '收藏ID',
    document_id BIGINT NOT NULL COMMENT '文档ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '收藏时间',
    UNIQUE KEY uk_document_favorites_document_user (document_id, user_id),
    INDEX idx_document_favorites_user (user_id),
    CONSTRAINT fk_document_favorites_document
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档收藏表';

-- =====================================================
-- Part 2: document_shared_db 基础表
-- =====================================================
USE document_shared_db;

CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '用户ID',
    username VARCHAR(50) NOT NULL UNIQUE COMMENT '用户名',
    password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希',
    email VARCHAR(100) NULL UNIQUE COMMENT '邮箱',
    phone VARCHAR(20) NULL UNIQUE COMMENT '手机号',
    nickname VARCHAR(50) NULL COMMENT '昵称',
    avatar VARCHAR(255) NULL COMMENT '头像URL',
    status INT NOT NULL DEFAULT 1 COMMENT '状态：1=正常，0=禁用',
    last_login_at DATETIME NULL COMMENT '最后登录时间',
    last_login_ip VARCHAR(45) NULL COMMENT '最后登录IP',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

CREATE TABLE IF NOT EXISTS roles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '角色ID',
    name VARCHAR(50) NOT NULL COMMENT '角色名称',
    code VARCHAR(50) NOT NULL UNIQUE COMMENT '角色代码',
    description VARCHAR(255) NULL COMMENT '角色描述',
    level INT NOT NULL DEFAULT 0 COMMENT '角色级别',
    is_system INT NOT NULL DEFAULT 0 COMMENT '是否系统角色',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色表';

CREATE TABLE IF NOT EXISTS user_roles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    role_id BIGINT NOT NULL COMMENT '角色ID',
    assigned_by BIGINT NULL COMMENT '分配人ID',
    assigned_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '分配时间',
    UNIQUE KEY uk_user_roles_user_role (user_id, role_id),
    INDEX idx_user_roles_role (role_id),
    CONSTRAINT fk_user_roles_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_user_roles_role
        FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户角色关联表';

CREATE TABLE IF NOT EXISTS operation_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '日志ID',
    user_id BIGINT NULL COMMENT '用户ID',
    username VARCHAR(50) NULL COMMENT '用户名',
    service VARCHAR(50) NOT NULL COMMENT '服务名称',
    operation VARCHAR(100) NOT NULL COMMENT '操作类型',
    resource VARCHAR(255) NULL COMMENT '操作资源',
    method VARCHAR(10) NULL COMMENT 'HTTP方法',
    path VARCHAR(500) NULL COMMENT '请求路径',
    ip_address VARCHAR(50) NULL COMMENT 'IP地址',
    user_agent TEXT NULL COMMENT '用户代理',
    status_code INT NULL COMMENT 'HTTP状态码',
    response_time_ms INT NULL COMMENT '响应时间(毫秒)',
    error_message TEXT NULL COMMENT '错误信息',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_operation_logs_user (user_id),
    INDEX idx_operation_logs_service (service),
    INDEX idx_operation_logs_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志表';

SELECT 'Migration 001 - Base Schema completed successfully!' AS status;
