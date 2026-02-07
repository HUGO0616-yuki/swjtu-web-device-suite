-- ============================================
-- 第一批初始数据
-- 创建时间: 2026-01-13
-- 说明: 角色和管理员用户初始数据
-- ============================================

USE monitor_db;

-- 初始化角色
INSERT INTO `roles` (`name`, `code`, `description`, `level`, `is_system`) VALUES
('超级管理员', 'super_admin', '拥有所有权限，包括用户管理和角色分配', 1, 1),
('管理员', 'admin', '拥有设备管理和配置权限', 2, 1),
('查看者', 'viewer', '仅查看权限，无操作权限', 3, 1);

-- 初始化超级管理员用户
-- 用户名: admin
-- 密码: admin123 (bcrypt hash)
INSERT INTO `users` (`username`, `password_hash`, `nickname`, `status`) VALUES
('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYzW5qHlqC', '系统管理员', 1);

-- 为管理员分配超级管理员角色
INSERT INTO `user_roles` (`user_id`, `role_id`)
SELECT u.id, r.id
FROM `users` u, `roles` r
WHERE u.username = 'admin' AND r.code = 'super_admin';
