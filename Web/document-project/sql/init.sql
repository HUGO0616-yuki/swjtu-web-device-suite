-- Document项目数据库初始化

-- 创建document_db（文档管理）
CREATE DATABASE IF NOT EXISTS document_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 创建document_shared_db（用户认证）
CREATE DATABASE IF NOT EXISTS document_shared_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 为document_db创建专用用户
CREATE USER IF NOT EXISTS 'document_user'@'%' IDENTIFIED BY 'document_password';
GRANT ALL PRIVILEGES ON document_db.* TO 'document_user'@'%';
FLUSH PRIVILEGES;

-- 显示数据库
SHOW DATABASES;

USE document_shared_db;

-- 业务表结构由迁移脚本和显式初始化命令负责创建
-- 生产环境不要依赖应用启动时自动建表
