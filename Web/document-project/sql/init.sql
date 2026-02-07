-- Document项目数据库初始化

-- 创建document_db（文档管理）
CREATE DATABASE IF NOT EXISTS document_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 创建document_shared_db（用户认证）
CREATE DATABASE IF NOT EXISTS document_shared_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 显示数据库
SHOW DATABASES;

USE document_shared_db;

-- 创建用户表（由SQLAlchemy自动创建）
-- Document Backend启动时会自动创建表
