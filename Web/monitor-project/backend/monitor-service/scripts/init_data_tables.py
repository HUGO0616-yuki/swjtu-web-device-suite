"""
初始化数据采集相关表（第四批）
"""
import pymysql
from datetime import datetime

# 数据库连接配置
config = {
    'host': 'localhost',
    'port': 3307,
    'user': 'root',
    'password': 'root1234.',
    'database': 'monitor_db',
    'charset': 'utf8mb4'
}

def create_tables():
    """创建数据采集相关表"""
    conn = pymysql.connect(**config)
    cursor = conn.cursor()

    print("=" * 50)
    print("开始创建数据采集相关表...")
    print("=" * 50)

    # 1. 设备数据表
    print("\n[1/2] 创建 device_data 表...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS `device_data` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '数据ID',
          `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
          `data_type` VARCHAR(50) NOT NULL COMMENT '数据类型(cpu, memory, disk, network, custom)',
          `metric_name` VARCHAR(100) NOT NULL COMMENT '指标名称',
          `metric_value` VARCHAR(500) NOT NULL COMMENT '指标值(JSON或文本)',
          `unit` VARCHAR(50) NULL COMMENT '单位(%, MB, GB, etc.)',
          `timestamp` DATETIME(3) NOT NULL COMMENT '数据时间戳(毫秒精度)',
          `collected_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '采集时间',
          `is_compressed` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否压缩',
          `tags` TEXT NULL COMMENT '标签JSON',
          `metadata` TEXT NULL COMMENT '元数据JSON',
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
          PRIMARY KEY (`id`),
          KEY `idx_device_data_device_type` (`device_id`, `data_type`, `timestamp`),
          KEY `idx_device_data_metric` (`metric_name`, `timestamp`),
          KEY `idx_device_data_timestamp` (`timestamp`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备数据表';
    """)
    print("  [OK] device_data 表创建成功")

    # 2. 设备数据统计表
    print("\n[2/2] 创建 device_data_stats 表...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS `device_data_stats` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '统计ID',
          `device_id` CHAR(36) NOT NULL COMMENT '设备UUID',
          `data_type` VARCHAR(50) NOT NULL COMMENT '数据类型',
          `metric_name` VARCHAR(100) NOT NULL COMMENT '指标名称',
          `time_period` ENUM('minute', 'hour', 'day', 'week', 'month') NOT NULL COMMENT '时间周期',
          `period_start` DATETIME NOT NULL COMMENT '周期开始时间',
          `period_end` DATETIME NOT NULL COMMENT '周期结束时间',
          `avg_value` DECIMAL(20, 6) NULL COMMENT '平均值',
          `max_value` DECIMAL(20, 6) NULL COMMENT '最大值',
          `min_value` DECIMAL(20, 6) NULL COMMENT '最小值',
          `sum_value` DECIMAL(20, 6) NULL COMMENT '总和',
          `count` BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '数据点数量',
          `stddev` DECIMAL(20, 6) NULL COMMENT '标准差',
          `percentile_50` DECIMAL(20, 6) NULL COMMENT '50%分位数(中位数)',
          `percentile_90` DECIMAL(20, 6) NULL COMMENT '90%分位数',
          `percentile_95` DECIMAL(20, 6) NULL COMMENT '95%分位数',
          `percentile_99` DECIMAL(20, 6) NULL COMMENT '99%分位数',
          `first_value` VARCHAR(500) NULL COMMENT '第一个值',
          `last_value` VARCHAR(500) NULL COMMENT '最后一个值',
          `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
          PRIMARY KEY (`id`),
          UNIQUE KEY `uniq_device_stats_period` (`device_id`, `data_type`, `metric_name`, `time_period`, `period_start`),
          KEY `idx_device_stats_device` (`device_id`, `time_period`, `period_start`),
          KEY `idx_device_stats_type` (`data_type`, `metric_name`, `period_start`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='设备数据统计表';
    """)
    print("  [OK] device_data_stats 表创建成功")

    # 提交事务
    conn.commit()

    # 验证表创建
    print("\n" + "=" * 50)
    print("验证表创建...")
    print("=" * 50)
    cursor.execute("SHOW TABLES LIKE 'device_%';")
    tables = cursor.fetchall()

    data_tables = [t[0] for t in tables if t[0] in ['device_data', 'device_data_stats']]
    print(f"\n数据采集相关表 ({len(data_tables)} 个):")
    for table in data_tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"  - {table}: {count} 条记录")

    print("\n" + "=" * 50)
    print("数据采集表创建完成！")
    print("=" * 50)

    cursor.close()
    conn.close()

if __name__ == "__main__":
    try:
        create_tables()
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
