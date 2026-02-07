-- Data Streams Table (stdout)
CREATE TABLE IF NOT EXISTS `data_streams` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `device_id` VARCHAR(64) NOT NULL,
    `device_short_id` VARCHAR(32) NOT NULL,
    `process_name` VARCHAR(128) NOT NULL,
    `stream_type` VARCHAR(16) NOT NULL DEFAULT 'stdout',
    `raw_content` TEXT NOT NULL,
    `data_timestamp` BIGINT UNSIGNED NULL,
    `sequence` BIGINT UNSIGNED NULL,
    `sensor_id` VARCHAR(64) NULL,
    `captured_at` DATETIME(3) NOT NULL,
    `received_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX `idx_device_process` (`device_id`, `process_name`),
    INDEX `idx_captured_at` (`captured_at`),
    INDEX `idx_data_timestamp` (`data_timestamp`),
    INDEX `idx_sensor` (`sensor_id`),
    INDEX `idx_sequence` (`sequence`),
    INDEX `idx_received_at` (`received_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Log Streams Table (stderr)
CREATE TABLE IF NOT EXISTS `log_streams` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `device_id` VARCHAR(64) NOT NULL,
    `device_short_id` VARCHAR(32) NOT NULL,
    `process_name` VARCHAR(128) NOT NULL,
    `stream_type` VARCHAR(16) NOT NULL DEFAULT 'stderr',
    `raw_content` TEXT NOT NULL,
    `log_level` ENUM('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL', 'UNKNOWN') NULL,
    `log_message` VARCHAR(1024) NULL,
    `log_timestamp` BIGINT UNSIGNED NULL,
    `captured_at` DATETIME(3) NOT NULL,
    `received_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX `idx_device_process` (`device_id`, `process_name`),
    INDEX `idx_log_level` (`log_level`),
    INDEX `idx_device_process_level` (`device_id`, `process_name`, `log_level`),
    INDEX `idx_captured_at` (`captured_at`),
    INDEX `idx_received_at` (`received_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- View: Latest Data Streams
CREATE OR REPLACE VIEW v_latest_data_streams AS
SELECT
    device_id,
    device_short_id,
    process_name,
    stream_type,
    raw_content,
    captured_at
FROM data_streams
WHERE id IN (
    SELECT MAX(id)
    FROM data_streams
    GROUP BY device_id, process_name
);


-- View: Latest Log Streams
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
);
