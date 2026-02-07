#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动化管理配置文件
包含TCP服务、平滑处理、重连机制和监控等配置
"""

# TCP服务配置
TCP_SERVER_CONFIG = {
    "enabled": True,           # 是否启用TCP服务
    "host": "0.0.0.0",         # 监听所有网络接口
    "port": 9999,              # 服务端口
    "max_clients": 5,          # 最大客户端连接数
    "buffer_size": 100,        # 发送缓冲区大小(消息数)
    "batch_size": 5,           # 批量发送大小
    "batch_interval_ms": 50,   # 批量发送间隔(毫秒)
    "heartbeat_interval": 5    # 心跳间隔(秒)
}

# 平滑处理配置
SMOOTHING_CONFIG = {
    "enabled": True,           # 是否启用平滑处理
    "window_size": 60,         # 滑动窗口大小(3秒@20Hz)
    "plane_threshold_mm": 3.0, # 平面精度阈值(毫米)
    "height_threshold_mm": 5.0,# 高程精度阈值(毫米)
    "k_neighbors": 30,         # 邻域搜索的邻居数量
    "h_factor": 2.5,           # 带宽因子，控制权重衰减速度
    "polynomial_order": 2      # 多项式拟合阶数，2表示二次曲面拟合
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
