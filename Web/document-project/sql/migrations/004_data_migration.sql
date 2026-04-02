-- =====================================================
-- Document Project - 数据迁移脚本
-- 版本: 004
-- 日期: 2026-03-17
-- 说明: 迁移现有数据到新架构
-- =====================================================

-- =====================================================
-- Part 1: document_db 数据迁移
-- =====================================================
USE document_db;

-- =====================================================
-- 1. 迁移文档状态 (published -> approved)
-- =====================================================
-- 更新所有 published 状态为 approved
UPDATE documents
SET status = 'approved'
WHERE status = 'published';

-- 记录迁移数量
SELECT CONCAT('已将 ', ROW_COUNT(), ' 个文档状态从 published 更新为 approved') AS migration_result;

-- =====================================================
-- 2. 为没有文件夹的项目创建默认文件夹
-- =====================================================
-- 为每个项目创建一个"默认文件夹"
INSERT INTO folders (project_id, parent_id, name, path_key, target_count, cap_count, current_total_count, current_approved_count, status, sort_order, created_by, created_at)
SELECT
    p.id AS project_id,
    NULL AS parent_id,
    '默认文件夹' AS name,
    'default' AS path_key,
    0 AS target_count,
    1000 AS cap_count,
    0 AS current_total_count,
    0 AS current_approved_count,
    'active' AS status,
    0 AS sort_order,
    p.created_by AS created_by,
    NOW() AS created_at
FROM projects p
WHERE NOT EXISTS (
    SELECT 1 FROM folders f WHERE f.project_id = p.id
);

SELECT CONCAT('已为 ', ROW_COUNT(), ' 个项目创建默认文件夹') AS migration_result;

-- =====================================================
-- 3. 将没有 folder_id 的文档移入默认文件夹
-- =====================================================
UPDATE documents d
JOIN folders f ON f.project_id = d.project_id AND f.name = '默认文件夹'
SET d.folder_id = f.id
WHERE d.folder_id IS NULL;

SELECT CONCAT('已将 ', ROW_COUNT(), ' 个文档移入默认文件夹') AS migration_result;

-- =====================================================
-- 4. 更新文件夹文档计数
-- =====================================================
-- 更新 current_total_count
UPDATE folders f
SET current_total_count = (
    SELECT COUNT(*) FROM documents d WHERE d.folder_id = f.id
);

-- 更新 current_approved_count
UPDATE folders f
SET current_approved_count = (
    SELECT COUNT(*) FROM documents d
    WHERE d.folder_id = f.id AND d.status = 'approved'
);

SELECT '文件夹计数已更新' AS migration_result;

-- =====================================================
-- 5. 迁移项目成员角色（设置 admin）
-- =====================================================
-- 将项目的创建者设置为项目管理员
INSERT INTO project_members (project_id, user_id, role, joined_at)
SELECT
    p.id AS project_id,
    p.created_by AS user_id,
    'admin' AS role,
    p.created_at AS joined_at
FROM projects p
WHERE NOT EXISTS (
    SELECT 1 FROM project_members pm
    WHERE pm.project_id = p.id AND pm.user_id = p.created_by
)
ON DUPLICATE KEY UPDATE role = 'admin';

SELECT CONCAT('已为 ', ROW_COUNT(), ' 个项目创建者设置项目管理员角色') AS migration_result;

-- =====================================================
-- 6. 创建默认备份磁盘（如果不存在）
-- =====================================================
INSERT INTO backup_disks (name, mount_path, is_default, is_active, created_at)
VALUES ('默认备份盘', '/data/backups', TRUE, TRUE, NOW())
ON DUPLICATE KEY UPDATE is_default = TRUE;

SELECT '默认备份磁盘已创建/更新' AS migration_result;

-- =====================================================
-- 7. 设置现有项目的存储磁盘
-- =====================================================
-- 如果有 storage_disk 表，为没有磁盘的项目分配默认磁盘
-- 注意：这需要根据实际存储架构调整
UPDATE projects p
SET p.storage_disk_id = (SELECT id FROM storage_disks ORDER BY id LIMIT 1)
WHERE p.storage_disk_id IS NULL
AND EXISTS (SELECT 1 FROM storage_disks);

-- =====================================================
-- Part 2: document_shared_db 数据迁移
-- =====================================================
USE document_shared_db;

-- =====================================================
-- 8. 确保所有超级管理员都有正确的角色关联
-- =====================================================
-- 为所有 is_root = TRUE 的用户添加 root_super_admin 角色
INSERT INTO user_roles (user_id, role_id, assigned_by, assigned_at)
SELECT
    u.id AS user_id,
    (SELECT id FROM roles WHERE code = 'root_super_admin') AS role_id,
    u.id AS assigned_by,
    NOW() AS assigned_at
FROM users u
WHERE u.is_root = TRUE
AND NOT EXISTS (
    SELECT 1 FROM user_roles ur
    JOIN roles r ON ur.role_id = r.id
    WHERE ur.user_id = u.id AND r.code = 'root_super_admin'
);

-- =====================================================
-- 9. 清理过期的登录尝试记录
-- =====================================================
-- 重置已过期的锁定
UPDATE users
SET locked_until = NULL, failed_login_attempts = 0
WHERE locked_until IS NOT NULL AND locked_until < NOW();

SELECT CONCAT('已清理 ', ROW_COUNT(), ' 个过期的账户锁定') AS migration_result;

-- =====================================================
-- 10. 数据一致性检查（在 document_db 中执行）
-- =====================================================
USE document_db;

-- 检查孤立文档（项目不存在）
SELECT
    COUNT(*) AS orphan_documents,
    '检查是否存在项目不存在的文档' AS check_name
FROM documents d
WHERE NOT EXISTS (SELECT 1 FROM projects p WHERE p.id = d.project_id);

-- 检查孤立文件夹（项目不存在）
SELECT
    COUNT(*) AS orphan_folders,
    '检查是否存在项目不存在的文件夹' AS check_name
FROM folders f
WHERE NOT EXISTS (SELECT 1 FROM projects p WHERE p.id = f.project_id);

-- 检查孤立成员（项目不存在）
SELECT
    COUNT(*) AS orphan_members,
    '检查是否存在项目不存在的成员' AS check_name
FROM project_members pm
WHERE NOT EXISTS (SELECT 1 FROM projects p WHERE p.id = pm.project_id);

-- =====================================================
-- 完成
-- =====================================================
SELECT 'Migration 004 - Data Migration completed successfully!' AS status;
