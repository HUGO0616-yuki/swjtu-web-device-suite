-- ==========================================
-- 数据流和日志流表
-- Monitor-webAPI v3.0 - stdout/stderr 捕获功能
-- ==========================================

-- 1. 数据流表（存储 stdout 业务数据）
-- ==========================================
CREATE TABLE IF NOT EXISTS `data_streams` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY COMMENT '自增主键',

    -- 设备信息
    `device_id` VARCHAR(64) NOT NULL COMMENT '设备ID',
    `device_short_id` VARCHAR(32) NOT NULL COMMENT '设备短ID',

    -- 进程信息
    `process_name` VARCHAR(128) NOT NULL COMMENT '进程名称',

    -- 流信息
    `stream_type` VARCHAR(16) NOT NULL DEFAULT 'stdout' COMMENT '流类型: stdout/stderr',

    -- 原始数据
    `raw_content` TEXT NOT NULL COMMENT '原始JSON内容',

    -- 解析后的字段（用于快速查询）
    `data_timestamp` BIGINT UNSIGNED NULL COMMENT '数据中的时间戳（Unix毫秒）',
    `sequence` BIGINT UNSIGNED NULL COMMENT '序列号',
    `sensor_id` VARCHAR(64) NULL COMMENT '传感器ID（解析后）',

    -- 元数据
    `captured_at` DATETIME(3) NOT NULL COMMENT 'Monitor-agent捕获时间（毫秒精度）',
    `received_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '服务器接收时间（毫秒精度）',
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '数据库记录创建时间',

    -- 索引
    INDEX `idx_device_process` (`device_id`, `process_name`),
    INDEX `idx_captured_at` (`captured_at`),
    INDEX `idx_data_timestamp` (`data_timestamp`),
    INDEX `idx_sensor` (`sensor_id`),
    INDEX `idx_sequence` (`sequence`),
    INDEX `idx_received_at` (`received_at`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据流表（存储stdout业务数据）';


-- 2. 日志流表（存储 stderr 日志信息）
-- ==========================================
CREATE TABLE IF NOT EXISTS `log_streams` (
    -- 主键
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY COMMENT '自增主键',

    -- 设备信息
    `device_id` VARCHAR(64) NOT NULL COMMENT '设备ID',
    `device_short_id` VARCHAR(32) NOT NULL COMMENT '设备短ID',

    -- 进程信息
    `process_name` VARCHAR(128) NOT NULL COMMENT '进程名称',

    -- 流信息
    `stream_type` VARCHAR(16) NOT NULL DEFAULT 'stderr' COMMENT '流类型: stdout/stderr',

    -- 原始数据
    `raw_content` TEXT NOT NULL COMMENT '原始JSON内容或文本日志',

    -- 解析后的字段（用于快速查询）
    `log_level` ENUM('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL', 'UNKNOWN') NULL COMMENT '日志级别',
    `log_message` VARCHAR(1024) NULL COMMENT '日志消息（解析后）',
    `log_timestamp` BIGINT UNSIGNED NULL COMMENT '日志中的时间戳（Unix毫秒）',

    -- 元数据
    `captured_at` DATETIME(3) NOT NULL COMMENT 'Monitor-agent捕获时间（毫秒精度）',
    `received_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '服务器接收时间（毫秒精度）',
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '数据库记录创建时间',

    -- 索引
    INDEX `idx_device_process` (`device_id`, `process_name`),
    INDEX `idx_log_level` (`log_level`),
    INDEX `idx_device_process_level` (`device_id`, `process_name`, `log_level`),
    INDEX `idx_captured_at` (`captured_at`),
    INDEX `idx_received_at` (`received_at`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='日志流表（存储stderr日志信息）';


-- 3. 数据保留策略（可选 - 通过事件调度器执行）
-- ==========================================

-- 数据流保留30天
-- DELETE FROM data_streams
-- WHERE created_at < DATE_SUB(NOW(), INTERVAL 30 DAY);

-- 日志流保留90天
-- DELETE FROM log_streams
-- WHERE created_at < DATE_SUB(NOW(), INTERVAL 90 DAY);

-- 或使用分区表（推荐用于生产环境）
-- ALTER TABLE data_streams
-- PARTITION BY RANGE (TO_DAYS(created_at)) (
--     PARTITION p_202601 VALUES LESS THAN (TO_DAYS('2026-02-01')),
--     PARTITION p_202602 VALUES LESS THAN (TO_DAYS('2026-03-01')),
--     ...
-- );



-- 4. 视图（用于快速查询最新数据）
-- ==========================================

-- 最新数据流视图（每个设备的每个进程的最新100条记录）
CREATE OR REPLACE VIEW v_latest_data_streams AS
SELECT
    device_id,
    device_short_id,
    process_name,
    stream_type,
    raw_content,
    captured_at,
    captured_at
FROM data_streams
WHERE id IN (
    SELECT MAX(id)
    FROM data_streams
    GROUP BY device_id, process_name
    ORDER BY device_id, process_name
);


-- 最新日志流视图（每个设备的每个进程的最新100条记录）
CREATE OR REPLACE VIEW v_latest_log_streams AS
SELECT
    device_id,
    device_short_id,
    process_name,
    stream_type,
    raw_content,
    log_level,
    log_message,
    captured_at
FROM log_streams
WHERE id IN (
    SELECT MAX(id)
    FROM log_streams
    GROUP BY device_id, process_name, log_level
    ORDER BY device_id, process_name, log_level
);


-- ==========================================
-- 5. 数据统计视图（可选）
-- ==========================================

CREATE OR REPLACE VIEW v_stream_statistics AS
SELECT
    -- 数据流统计
    'data' AS stream_type,
    COUNT(*) AS total_records,
    COUNT(DISTINCT device_id) AS device_count,
    COUNT(DISTINCT process_name) AS process_count,
    MIN(captured_at) AS earliest_capture,
    MAX(captured_at) AS latest_capture
FROM data_streams
UNION ALL
SELECT
    -- 日志流统计
    'log' AS stream_type,
    COUNT(*) AS total_records,
    COUNT(DISTINCT device_id) AS device_count,
    COUNT(DISTINCT process_name) AS process_count,
    MIN(captured_at) AS earliest_capture,
    MAX(captured_at) AS latest_capture
FROM log_streams;

-- ==========================================
-- 完成创建
-- ==========================================
