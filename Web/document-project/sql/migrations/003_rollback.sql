-- =====================================================
-- Document Project - 数据库回滚脚本
-- 版本: 003_rollback
-- 日期: 2026-03-17
-- 说明: 回滚 003_document_system_upgrade 迁移
-- 警告: 此操作会删除数据，请谨慎使用！
-- =====================================================

-- 开始事务
START TRANSACTION;

-- =====================================================
-- Part 1: document_db 数据库回滚
-- =====================================================
USE document_db;

-- =====================================================
-- 1. 删除 backup_logs 表
-- =====================================================
DROP TABLE IF EXISTS backup_logs;

-- =====================================================
-- 2. 删除 system_settings 表
-- =====================================================
DROP TABLE IF EXISTS system_settings;

-- =====================================================
-- 3. 删除 backup_disks 表
-- =====================================================
DROP TABLE IF EXISTS backup_disks;

-- =====================================================
-- 4. 回滚 member_requests 表修改
-- =====================================================
ALTER TABLE member_requests
DROP COLUMN IF EXISTS requested_role;

-- =====================================================
-- 5. 回滚 documents 表修改
-- =====================================================
-- 删除备份相关字段
ALTER TABLE documents
DROP COLUMN IF EXISTS backup_disk_id,
DROP COLUMN IF EXISTS backed_up_at,
DROP COLUMN IF EXISTS is_backed_up;

-- 恢复 status 枚举值 (approved -> published)
UPDATE documents SET status = 'published' WHERE status = 'approved';

-- 恢复旧状态枚举
ALTER TABLE documents
MODIFY COLUMN status ENUM('draft', 'pending_approval', 'published', 'rejected')
NOT NULL DEFAULT 'pending_approval' COMMENT '文档状态';

-- 删除 folder_id 外键
ALTER TABLE documents
DROP FOREIGN KEY IF EXISTS fk_documents_folder;

-- 删除 folder_id 列
ALTER TABLE documents
DROP COLUMN IF EXISTS folder_id;

-- =====================================================
-- 6. 删除 approval_records 表
-- =====================================================
DROP TABLE IF EXISTS approval_records;

-- =====================================================
-- 7. 删除 folders 表
-- =====================================================
DROP TABLE IF EXISTS folders;

-- =====================================================
-- Part 2: document_shared_db 数据库回滚
-- =====================================================
USE document_shared_db;

-- =====================================================
-- 8. 回滚 root_super_admin 角色
-- =====================================================
-- 删除 root_super_admin 角色的用户关联
DELETE FROM user_roles
WHERE role_id = (SELECT id FROM roles WHERE code = 'root_super_admin');

-- 删除 root_super_admin 角色
DELETE FROM roles WHERE code = 'root_super_admin';

-- =====================================================
-- 9. 回滚 projects_admin 角色
-- =====================================================
-- 注意：可能需要保留 projects_admin 角色，根据实际情况决定
-- DELETE FROM user_roles WHERE role_id = (SELECT id FROM roles WHERE code = 'projects_admin');
-- DELETE FROM roles WHERE code = 'projects_admin';

-- =====================================================
-- 10. 回滚 users 表修改
-- =====================================================
ALTER TABLE users
DROP COLUMN IF EXISTS locked_until,
DROP COLUMN IF EXISTS failed_login_attempts,
DROP COLUMN IF EXISTS is_root;

-- =====================================================
-- 11. 删除 recovery_attempts 表
-- =====================================================
DROP TABLE IF EXISTS recovery_attempts;

-- =====================================================
-- 12. 删除 password_reset_tokens 表
-- =====================================================
DROP TABLE IF EXISTS password_reset_tokens;

-- =====================================================
-- 提交事务
COMMIT;

-- =====================================================
-- 完成
-- =====================================================
SELECT 'Rollback 003 - Document System Upgrade completed!' AS status;
