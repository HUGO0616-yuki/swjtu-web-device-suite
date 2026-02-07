"""
初始化告警系统相关表（第五批）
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
    """创建告警系统相关表"""
    conn = pymysql.connect(**config)
    cursor = conn.cursor()

    print("=" * 50)
    print("开始创建告警系统相关表...")
    print("=" * 50)

    # 1. 告警规则表
    print("\n[1/4] 创建 alert_rules 表...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS `alert_rules` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '规则ID',
          `name` VARCHAR(200) NOT NULL COMMENT '规则名称',
          `description` TEXT NULL COMMENT '规则描述',
          `rule_type` ENUM('threshold', 'anomaly', 'composite', 'custom') NOT NULL DEFAULT 'threshold' COMMENT '规则类型',
          `source_type` VARCHAR(50) NOT NULL COMMENT '来源类型(device, process, data)',
          `source_filter` TEXT NULL COMMENT '来源筛选条件JSON',
          `condition_type` VARCHAR(50) NOT NULL COMMENT '条件类型(greater, less, equal, between, regex)',
          `threshold_value` VARCHAR(200) NULL COMMENT '阈值',
          `threshold_range` VARCHAR(500) NULL COMMENT '阈值范围JSON',
          `time_window` INT UNSIGNED NULL COMMENT '时间窗口(秒)',
          `aggregation` VARCHAR(50) NULL COMMENT '聚合方式(avg, max, min, sum, count)',
          `severity` ENUM('info', 'warning', 'critical', 'emergency') NOT NULL DEFAULT 'warning' COMMENT '严重程度',
          `enabled` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否启用',
          `silence_duration` INT UNSIGNED NULL COMMENT '静默时长(秒)',
          `max_notifications_per_hour` INT UNSIGNED NULL COMMENT '每小时最大通知次数',
          `notification_channels` TEXT NULL COMMENT '通知渠道JSON',
          `expression` TEXT NULL COMMENT '自定义表达式',
          `created_by` BIGINT UNSIGNED NULL COMMENT '创建者ID',
          `updated_by` BIGINT UNSIGNED NULL COMMENT '更新者ID',
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
          `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
          `deleted_at` DATETIME NULL COMMENT '删除时间',
          PRIMARY KEY (`id`),
          KEY `idx_alert_rules_enabled` (`enabled`, `deleted_at`),
          KEY `idx_alert_rules_severity` (`severity`, `enabled`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='告警规则表';
    """)
    print("  [OK] alert_rules 表创建成功")

    # 2. 告警记录表
    print("\n[2/4] 创建 alert_records 表...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS `alert_records` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '告警ID',
          `rule_id` BIGINT UNSIGNED NOT NULL COMMENT '规则ID',
          `rule_name` VARCHAR(200) NOT NULL COMMENT '规则名称',
          `alert_id` VARCHAR(100) NOT NULL COMMENT '告警唯一标识',
          `severity` ENUM('info', 'warning', 'critical', 'emergency') NOT NULL COMMENT '严重程度',
          `status` ENUM('pending', 'firing', 'resolved', 'silenced', 'acknowledged') NOT NULL DEFAULT 'pending' COMMENT '告警状态',
          `source_type` VARCHAR(50) NOT NULL COMMENT '来源类型',
          `source_id` VARCHAR(200) NOT NULL COMMENT '来源ID',
          `source_name` VARCHAR(200) NULL COMMENT '来源名称',
          `trigger_value` VARCHAR(500) NULL COMMENT '触发值',
          `threshold_value` VARCHAR(200) NULL COMMENT '阈值',
          `message` TEXT NOT NULL COMMENT '告警消息',
          `details` TEXT NULL COMMENT '详细信息JSON',
          `labels` TEXT NULL COMMENT '标签JSON',
          `annotations` TEXT NULL COMMENT '注解JSON',
          `first_fired_at` DATETIME NOT NULL COMMENT '首次触发时间',
          `last_fired_at` DATETIME NOT NULL COMMENT '最后触发时间',
          `resolved_at` DATETIME NULL COMMENT '解决时间',
          `acknowledged_by` BIGINT UNSIGNED NULL COMMENT '确认人ID',
          `acknowledged_at` DATETIME NULL COMMENT '确认时间',
          `acknowledgement_comment` TEXT NULL COMMENT '确认备注',
          `firing_count` INT UNSIGNED NOT NULL DEFAULT 1 COMMENT '触发次数',
          `notification_sent` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否已发送通知',
          `notification_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '通知发送次数',
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
          `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
          PRIMARY KEY (`id`),
          UNIQUE KEY `uniq_alert_records_alert_id` (`alert_id`),
          KEY `idx_alert_records_rule` (`rule_id`, `status`),
          KEY `idx_alert_records_status` (`status`, `last_fired_at`),
          KEY `idx_alert_records_severity` (`severity`, `status`),
          KEY `idx_alert_records_source` (`source_type`, `source_id`),
          KEY `idx_alert_records_time` (`first_fired_at`, `last_fired_at`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='告警记录表';
    """)
    print("  [OK] alert_records 表创建成功")

    # 3. 告警去重表
    print("\n[3/4] 创建 alert_dedup 表...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS `alert_dedup` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '去重ID',
          `dedup_key` VARCHAR(500) NOT NULL COMMENT '去重键',
          `rule_id` BIGINT UNSIGNED NOT NULL COMMENT '规则ID',
          `alert_id` VARCHAR(100) NOT NULL COMMENT '告警ID',
          `fingerprint` VARCHAR(64) NOT NULL COMMENT '告警指纹(SHA256)',
          `last_seen_at` DATETIME NOT NULL COMMENT '最后出现时间',
          `first_seen_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '首次出现时间',
          `count` BIGINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '出现次数',
          `expires_at` DATETIME NULL COMMENT '过期时间',
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
          `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
          PRIMARY KEY (`id`),
          UNIQUE KEY `uniq_alert_dedup_fingerprint` (`fingerprint`),
          KEY `idx_alert_dedup_key` (`dedup_key`),
          KEY `idx_alert_dedup_rule` (`rule_id`),
          KEY `idx_alert_dedup_expire` (`expires_at`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='告警去重表';
    """)
    print("  [OK] alert_dedup 表创建成功")

    # 4. 通知记录表
    print("\n[4/4] 创建 notification_records 表...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS `notification_records` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '通知ID',
          `alert_id` VARCHAR(100) NOT NULL COMMENT '告警ID',
          `channel` VARCHAR(50) NOT NULL COMMENT '通知渠道(email, sms, webhook, wechat, dingtalk, feishu)',
          `channel_config_id` BIGINT UNSIGNED NULL COMMENT '渠道配置ID',
          `recipient` VARCHAR(500) NOT NULL COMMENT '接收人',
          `status` ENUM('pending', 'sending', 'success', 'failed', 'retrying') NOT NULL DEFAULT 'pending' COMMENT '发送状态',
          `subject` VARCHAR(500) NULL COMMENT '通知主题',
          `content` TEXT NOT NULL COMMENT '通知内容',
          `template_id` VARCHAR(100) NULL COMMENT '模板ID',
          `template_vars` TEXT NULL COMMENT '模板变量JSON',
          `retry_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '重试次数',
          `max_retries` INT UNSIGNED NOT NULL DEFAULT 3 COMMENT '最大重试次数',
          `next_retry_at` DATETIME NULL COMMENT '下次重试时间',
          `error_message` TEXT NULL COMMENT '错误信息',
          `sent_at` DATETIME NULL COMMENT '发送时间',
          `delivered_at` DATETIME NULL COMMENT '送达时间',
          `read_at` DATETIME NULL COMMENT '已读时间',
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
          `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
          PRIMARY KEY (`id`),
          KEY `idx_notification_alert` (`alert_id`),
          KEY `idx_notification_status` (`status`, `created_at`),
          KEY `idx_notification_channel` (`channel`, `status`),
          KEY `idx_notification_retry` (`next_retry_at`, `status`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='通知记录表';
    """)
    print("  [OK] notification_records 表创建成功")

    # 提交事务
    conn.commit()

    # 验证表创建
    print("\n" + "=" * 50)
    print("验证表创建...")
    print("=" * 50)
    cursor.execute("SHOW TABLES LIKE 'alert_%';")
    tables = cursor.fetchall()

    alert_tables = [t[0] for t in tables]
    print(f"\n告警系统相关表 ({len(alert_tables)} 个):")
    for table in alert_tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"  - {table}: {count} 条记录")

    print("\n" + "=" * 50)
    print("告警系统表创建完成！")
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
