-- Monitor项目数据库初始化

-- 创建monitor_db（设备监控）
CREATE DATABASE IF NOT EXISTS monitor_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 创建monitor_shared_db（用户认证）
CREATE DATABASE IF NOT EXISTS monitor_shared_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 显示数据库
SHOW DATABASES;

USE monitor_shared_db;

-- 创建用户表（由SQLAlchemy自动创建）
-- Monitor Backend启动时会自动创建表
