#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动化管理配置文件
包含TCP服务、平滑处理、重连机制和监控等配置
"""

# TCP服务配置
TCP_SERVER_CONFIG = {
    "enabled": True,             # 是否启用TCP服务
    "host": "0.0.0.0",           # 监听所有网络接口
    "port": 9999,                # 服务端口
    "fallback_port": 9998,       # 备用服务端口（如果主端口被占用）
    "max_clients": 5,            # 最大客户端连接数
    "buffer_size": 500,          # 发送缓冲区大小(消息数)
    "batch_size": 5,             # 批量发送大小
    "batch_interval_ms": 50,     # 批量发送间隔(毫秒)，对应20Hz的数据频率
    "heartbeat_interval": 2,     # 心跳间隔(秒)，从5秒减少到2秒，提高连接检测频率
    "heartbeat_timeout": 10,     # 心跳超时时间(秒)，超过此时间未活动的客户端将被断开
    "connection_check_interval": 5, # 连接状态检查间隔(秒)
    "retry_count": 3,            # 启动重试次数
    "retry_delay": 1,            # 重试延迟(秒)
    "connection_retry_limit": 3, # 连接失败后的重试次数
    "log_level": "INFO",         # 日志级别，默认INFO，可设为DEBUG获取更多日志
    "queue_log_level": "DEBUG",  # 队列操作的日志级别，默认DEBUG
    
    # 通信模式配置
    "push_mode_enabled": True,   # 启用服务器推送模式
    "pull_mode_enabled": True,   # 同时支持客户端拉取模式
    "default_mode": "push",      # 默认通信模式: "push" 或 "pull"
    "push_interval_ms": 50,      # 推送间隔(毫秒)，对应20Hz频率
    "push_batch_size": 5,        # 每次推送的数据点数量
    "max_push_queue_size": 200   # 推送队列最大大小，防止内存溢出
}

# 平滑处理配置
SMOOTHING_CONFIG = {
    "enabled": True,           # 是否启用平滑处理
    "window_size": 60,         # 滑动窗口大小(3秒@20Hz)
    "plane_threshold_mm": 3.0, # 平面精度阈值(毫米)
    "height_threshold_mm": 5.0,# 高程精度阈值(毫米)
    "k_neighbors": 30,         # 邻域搜索的邻居数量
    "h_factor": 2.5,           # 带宽因子，控制权重衰减速度
    "polynomial_order": 2,     # 多项式拟合阶数，2表示二次曲面拟合
    "process_interval": 5      # 每隔多少个数据点执行一次平滑处理(降低CPU负载)
}

# 网络监控配置
MONITOR_CONFIG = {
    "check_interval": 30,      # 状态检查间隔(秒)
    "connection_timeout": 60,  # 连接超时时间(秒)
    "internet_check_url": "https://www.baidu.com",  # 互联网连接检查URL
    "log_interval": 300        # 状态日志记录间隔(秒)
}

# 重连配置
RECONNECT_CONFIG = {
    "mqtt": {
        "max_attempts": 10,    # 最大重试次数
        "base_delay": 2,       # 基础延迟时间(秒)
        "max_delay": 300,      # 最大延迟时间(秒)
        "jitter": 0.5          # 抖动因子(0-1)
    },
    "serial": {
        "max_attempts": 5,     # 最大重试次数
        "base_delay": 1,       # 基础延迟时间(秒)
        "max_delay": 30,       # 最大延迟时间(秒)
        "jitter": 0.2          # 抖动因子(0-1)
    }
}

# 自动重置配置
RESET_CONFIG = {
    "rtk_reset_interval": 28800,  # RTK设备重置间隔(秒)，默认8小时
    "rtk_reset_commands": [b"$PMTK101*32\r\n", b"$PMTK104*37\r\n"]  # 重置命令
}

# 文件管理配置
FILE_MANAGER_CONFIG = {
    "data_retention_days": 30,   # 数据保留天数
    "csv_split_interval": 3600,  # CSV文件分割间隔(秒)
    "auto_compress": True,       # 是否自动压缩旧文件
    "compress_age_hours": 24,    # 多少小时后压缩文件
    "cleanup_interval": 86400    # 清理间隔(秒)
}
