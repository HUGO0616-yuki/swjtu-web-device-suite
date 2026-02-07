"""
创建进程监控相关表
"""
import pymysql
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings


def init_process_tables():
    """初始化进程监控相关表"""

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
            print("[INFO] 开始创建进程监控相关表...")

            # 1. 创建进程配置表
            print("  [STEP] 创建进程配置表 (process_configs)...")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS `process_configs` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '配置ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
                  `process_name` VARCHAR(100) NOT NULL COMMENT '进程名称',
                  `exe_path` VARCHAR(500) NOT NULL COMMENT '可执行文件路径',
                  `arguments` TEXT DEFAULT NULL COMMENT '命令行参数（JSON数组）',
                  `working_directory` VARCHAR(500) DEFAULT NULL COMMENT '工作目录',
                  `auto_restart` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否自动重启',
                  `collect_data` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否采集数据',
                  `collect_logs` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否采集日志',
                  `restart_delay_seconds` INT UNSIGNED DEFAULT 0 COMMENT '重启延迟（秒）',
                  `max_restart_count` INT UNSIGNED DEFAULT 5 COMMENT '最大重启次数',
                  `priority` TINYINT UNSIGNED DEFAULT 5 COMMENT '优先级（1-10）',
                  `description` VARCHAR(255) DEFAULT NULL COMMENT '进程描述',
                  `is_active` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否激活',
                  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
                  PRIMARY KEY (`id`),
                  UNIQUE KEY `uniq_process_configs_device_name` (`device_id`, `process_name`),
                  KEY `idx_process_configs_device_id` (`device_id`),
                  KEY `idx_process_configs_is_active` (`is_active`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='进程配置表'
            """)

            # 2. 创建进程状态表
            print("  [STEP] 创建进程状态表 (process_states)...")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS `process_states` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '状态ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
                  `process_name` VARCHAR(100) NOT NULL COMMENT '进程名称',
                  `pid` INT DEFAULT NULL COMMENT '进程ID',
                  `is_running` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否运行',
                  `exit_code` INT DEFAULT NULL COMMENT '退出码',
                  `uptime_seconds` BIGINT UNSIGNED DEFAULT NULL COMMENT '运行时长（秒）',
                  `restart_count` INT UNSIGNED DEFAULT 0 COMMENT '重启次数',
                  `memory_kb` BIGINT UNSIGNED DEFAULT NULL COMMENT '内存使用（KB）',
                  `cpu_percent` DECIMAL(5,2) DEFAULT NULL COMMENT 'CPU使用率（%）',
                  `port_listeners` TEXT DEFAULT NULL COMMENT '监听端口（JSON数组）',
                  `last_start_at` DATETIME DEFAULT NULL COMMENT '最后启动时间',
                  `last_exit_at` DATETIME DEFAULT NULL COMMENT '最后退出时间',
                  `collected_at` DATETIME NOT NULL COMMENT '采集时间',
                  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                  PRIMARY KEY (`id`),
                  KEY `idx_process_states_device_process` (`device_id`, `process_name`),
                  KEY `idx_process_states_collected_at` (`collected_at`),
                  KEY `idx_process_states_is_running` (`is_running`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='进程状态表'
            """)

            # 3. 创建进程事件表
            print("  [STEP] 创建进程事件表 (process_events)...")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS `process_events` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '事件ID',
                  `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
                  `process_name` VARCHAR(100) NOT NULL COMMENT '进程名称',
                  `event_type` VARCHAR(50) NOT NULL COMMENT '事件类型',
                  `event_data` TEXT DEFAULT NULL COMMENT '事件详情（JSON格式）',
                  `exit_code` INT DEFAULT NULL COMMENT '退出码',
                  `pid` INT DEFAULT NULL COMMENT '进程ID',
                  `event_at` DATETIME NOT NULL COMMENT '事件发生时间',
                  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                  PRIMARY KEY (`id`),
                  KEY `idx_process_events_device_process` (`device_id`, `process_name`),
                  KEY `idx_process_events_event_type` (`event_type`),
                  KEY `idx_process_events_event_at` (`event_at`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='进程事件表'
            """)

            conn.commit()

            # 验证表创建
            cursor.execute("SHOW TABLES LIKE 'process%'")
            tables = cursor.fetchall()

            print(f"\n[SUCCESS] 进程监控表创建完成！")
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
    init_process_tables()
