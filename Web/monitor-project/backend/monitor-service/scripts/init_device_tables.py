"""
创建设备管理相关表
"""
import pymysql
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings


def init_device_tables():
    """初始化设备相关表"""

    conn = pymysql.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset='utf8mb4'
    )

    try:
        with conn.cursor() as cursor:
            print("[INFO] 开始创建设备管理相关表...")

            # 删除已存在的表
            print("  [STEP] 删除已存在的表...")
            cursor.execute("DROP TABLE IF EXISTS device_configs, device_locations, devices")

            # 1. 创建设备表
            print("  [STEP] 创建设备表 (devices)...")
            cursor.execute("""
                CREATE TABLE `devices` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '设备ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID（唯一标识）',
                  `short_id` VARCHAR(10) NOT NULL COMMENT '设备短标识',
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
                  KEY `idx_devices_last_heartbeat` (`last_heartbeat_at`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备表'
            """)

            # 2. 创建设备配置表
            print("  [STEP] 创建设备配置表 (device_configs)...")
            cursor.execute("""
                CREATE TABLE `device_configs` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '配置ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
                  `config_name` VARCHAR(100) NOT NULL COMMENT '配置名称',
                  `config_value` TEXT NOT NULL COMMENT '配置值（JSON格式）',
                  `config_type` VARCHAR(50) DEFAULT NULL COMMENT '配置类型',
                  `is_active` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否激活',
                  `applied_at` DATETIME DEFAULT NULL COMMENT '应用时间',
                  `created_by` BIGINT UNSIGNED DEFAULT NULL COMMENT '创建人ID',
                  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
                  PRIMARY KEY (`id`),
                  KEY `idx_device_configs_device_id` (`device_id`),
                  KEY `idx_device_configs_is_active` (`is_active`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备配置表'
            """)

            # 3. 创建设备位置表
            print("  [STEP] 创建设备位置表 (device_locations)...")
            cursor.execute("""
                CREATE TABLE `device_locations` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '位置ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
                  `location_name` VARCHAR(100) NOT NULL COMMENT '位置名称',
                  `address` VARCHAR(255) DEFAULT NULL COMMENT '详细地址',
                  `latitude` DECIMAL(10, 7) NOT NULL COMMENT '纬度',
                  `longitude` DECIMAL(11, 7) NOT NULL COMMENT '经度',
                  `altitude` DECIMAL(8, 2) DEFAULT NULL COMMENT '海拔（米）',
                  `timezone` VARCHAR(50) DEFAULT NULL COMMENT '时区',
                  `is_default` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否默认位置',
                  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
                  PRIMARY KEY (`id`),
                  KEY `idx_device_locations_device_id` (`device_id`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备位置表'
            """)

            # 4. 创建设备状态表（分区表）
            print("  [STEP] 创建设备状态表 (device_states)...")
            cursor.execute("""
                CREATE TABLE `device_states` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '状态ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
                  `cpu_percent` DECIMAL(5,2) DEFAULT NULL COMMENT 'CPU使用率（%）',
                  `memory_used_gb` DECIMAL(10,2) DEFAULT NULL COMMENT '已用内存（GB）',
                  `memory_percent` DECIMAL(5,2) DEFAULT NULL COMMENT '内存使用率（%）',
                  `disk_used_gb` DECIMAL(10,2) DEFAULT NULL COMMENT '已用磁盘（GB）',
                  `disk_percent` DECIMAL(5,2) DEFAULT NULL COMMENT '磁盘使用率（%）',
                  `network_status` TINYINT UNSIGNED DEFAULT NULL COMMENT '网络状态',
                  `uptime_seconds` BIGINT UNSIGNED DEFAULT NULL COMMENT '运行时长（秒）',
                  `load_average_1min` DECIMAL(5,2) DEFAULT NULL COMMENT '1分钟平均负载',
                  `load_average_5min` DECIMAL(5,2) DEFAULT NULL COMMENT '5分钟平均负载',
                  `load_average_15min` DECIMAL(5,2) DEFAULT NULL COMMENT '15分钟平均负载',
                  `collected_at` DATETIME NOT NULL COMMENT '采集时间',
                  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                  PRIMARY KEY (`id`, `collected_at`),
                  KEY `idx_device_states_device_id` (`device_id`),
                  KEY `idx_device_states_device_collected` (`device_id`, `collected_at`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备状态表'
                PARTITION BY RANGE (TO_DAYS(collected_at)) (
                  PARTITION p202601 VALUES LESS THAN (TO_DAYS('2026-02-01')),
                  PARTITION p202602 VALUES LESS THAN (TO_DAYS('2026-03-01')),
                  PARTITION p202603 VALUES LESS THAN (TO_DAYS('2026-04-01'))
                )
            """)

            conn.commit()

            # 验证表创建
            cursor.execute("SHOW TABLES LIKE 'device%'")
            tables = cursor.fetchall()

            print(f"\n[SUCCESS] 设备表创建完成！")
            print(f"[INFO] 创建的表:")
            for table in tables:
                print(f"  - {table[0]}")

    except Exception as e:
        conn.rollback()
        print(f"[ERROR] 创建失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()


if __name__ == "__main__":
    init_device_tables()
