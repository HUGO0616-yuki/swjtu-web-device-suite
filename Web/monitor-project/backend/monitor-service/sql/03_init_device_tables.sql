-- ============================================
-- 第二批：设备管理相关表
-- 创建时间: 2026-01-13
-- 说明: 设备、配置、位置、状态表
-- ============================================

USE monitor_db;

-- 1. 设备表
CREATE TABLE `devices` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '设备ID',
  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID（唯一标识）',
  `short_id` VARCHAR(10) NOT NULL COMMENT '设备短标识（如 DEV-A7B4）',
  `name` VARCHAR(100) NOT NULL COMMENT '设备名称',
  `description` VARCHAR(255) DEFAULT NULL COMMENT '设备描述',
  `type` VARCHAR(50) DEFAULT NULL COMMENT '设备类型',
  `model` VARCHAR(50) DEFAULT NULL COMMENT '设备型号',
  `manufacturer` VARCHAR(100) DEFAULT NULL COMMENT '制造商',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=离线，1=在线，2=维护中',
  `last_heartbeat_at` DATETIME DEFAULT NULL COMMENT '最后心跳时间',
  `last_online_at` DATETIME DEFAULT NULL COMMENT '最后在线时间',
  `version` VARCHAR(20) DEFAULT NULL COMMENT 'Monitor 版本',
  `ip_address` VARCHAR(45) DEFAULT NULL COMMENT '设备IP地址',
  `mac_address` VARCHAR(20) DEFAULT NULL COMMENT '设备MAC地址',
  `os_info` VARCHAR(100) DEFAULT NULL COMMENT '操作系统信息',
  `cpu_count` TINYINT UNSIGNED DEFAULT NULL COMMENT 'CPU核心数',
  `memory_gb` DECIMAL(5,2) DEFAULT NULL COMMENT '内存大小（GB）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '删除时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uniq_devices_device_id` (`device_id`),
  UNIQUE KEY `uniq_devices_short_id` (`short_id`),
  KEY `idx_devices_status` (`status`),
  KEY `idx_devices_last_heartbeat` (`last_heartbeat_at`),
  KEY `idx_devices_type` (`type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备表';

-- 2. 设备配置表
CREATE TABLE `device_configs` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '配置ID',
  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
  `config_name` VARCHAR(100) NOT NULL COMMENT '配置名称',
  `config_value` TEXT NOT NULL COMMENT '配置值（JSON格式）',
  `config_type` VARCHAR(50) DEFAULT NULL COMMENT '配置类型',
  `is_active` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否激活：1=是，0=否',
  `applied_at` DATETIME DEFAULT NULL COMMENT '应用时间',
  `created_by` BIGINT UNSIGNED DEFAULT NULL COMMENT '创建人ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_device_configs_device_id` (`device_id`),
  KEY `idx_device_configs_config_name` (`config_name`),
  KEY `idx_device_configs_is_active` (`is_active`),
  CONSTRAINT `fk_device_configs_device` FOREIGN KEY (`device_id`) REFERENCES `devices` (`device_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备配置表';

-- 3. 设备位置表
CREATE TABLE `device_locations` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '位置ID',
  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
  `location_name` VARCHAR(100) NOT NULL COMMENT '位置名称',
  `address` VARCHAR(255) DEFAULT NULL COMMENT '详细地址',
  `latitude` DECIMAL(10, 7) NOT NULL COMMENT '纬度',
  `longitude` DECIMAL(11, 7) NOT NULL COMMENT '经度',
  `altitude` DECIMAL(8, 2) DEFAULT NULL COMMENT '海拔（米）',
  `timezone` VARCHAR(50) DEFAULT NULL COMMENT '时区',
  `is_default` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否默认位置：1=是，0=否',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_device_locations_device_id` (`device_id`),
  CONSTRAINT `fk_device_locations_device` FOREIGN KEY (`device_id`) REFERENCES `devices` (`device_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备位置表';

-- 4. 设备状态表（分区表，不支持外键）
CREATE TABLE `device_states` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '状态ID',
  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
  `cpu_percent` DECIMAL(5,2) DEFAULT NULL COMMENT 'CPU使用率（%）',
  `memory_used_gb` DECIMAL(10,2) DEFAULT NULL COMMENT '已用内存（GB）',
  `memory_percent` DECIMAL(5,2) DEFAULT NULL COMMENT '内存使用率（%）',
  `disk_used_gb` DECIMAL(10,2) DEFAULT NULL COMMENT '已用磁盘（GB）',
  `disk_percent` DECIMAL(5,2) DEFAULT NULL COMMENT '磁盘使用率（%）',
  `network_status` TINYINT UNSIGNED DEFAULT NULL COMMENT '网络状态：1=连通，0=断开',
  `uptime_seconds` BIGINT UNSIGNED DEFAULT NULL COMMENT '运行时长（秒）',
  `load_average_1min` DECIMAL(5,2) DEFAULT NULL COMMENT '1分钟平均负载',
  `load_average_5min` DECIMAL(5,2) DEFAULT NULL COMMENT '5分钟平均负载',
  `load_average_15min` DECIMAL(5,2) DEFAULT NULL COMMENT '15分钟平均负载',
  `collected_at` DATETIME NOT NULL COMMENT '采集时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_device_states_device_id` (`device_id`),
  KEY `idx_device_states_collected_at` (`collected_at`),
  KEY `idx_device_states_device_collected` (`device_id`, `collected_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备状态表'
PARTITION BY RANGE (TO_DAYS(collected_at)) (
  PARTITION p202601 VALUES LESS THAN (TO_DAYS('2026-02-01')),
  PARTITION p202602 VALUES LESS THAN (TO_DAYS('2026-03-01')),
  PARTITION p202603 VALUES LESS THAN (TO_DAYS('2026-04-01'))
);
