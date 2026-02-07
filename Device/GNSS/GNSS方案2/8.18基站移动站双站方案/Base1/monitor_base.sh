#!/bin/bash
# 文件名: monitor_base.sh
# 简化版：监控runner进程，如果不存在则重启

# 配置参数
LOG_FILE="/var/log/base_monitor.log"
CHECK_INTERVAL=60  # 检查间隔（秒）
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"  # 项目目录

# 创建日志函数
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$LOG_FILE"
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1"
}

# 确保日志文件存在
touch "$LOG_FILE"
log "监控脚本启动"

# 重启Base程序的函数
restart_base() {
    log "开始重启Base程序..."
    
    # 终止所有runner.py相关进程
    base_pids=$(ps -ef | grep "python.*runner\.py" | grep -v grep | awk '{print $2}')
    
    if [ -n "$base_pids" ]; then
        log "终止现有进程: $base_pids"
        for pid in $base_pids; do
            kill -9 "$pid" 2>/dev/null
        done
    fi
    
    # 等待资源释放
    sleep 2
    
    # 进入项目目录
    cd "$PROJECT_DIR"
    
    # 激活虚拟环境
    source "/root/env_rover/bin/activate"
    
    # 启动程序
    python runner.py > /dev/null 2>&1 &
    new_pid=$!
    echo $new_pid > /tmp/base.pid
    log "Base程序已启动，PID: $new_pid"
}

# 主循环 - 持续监控进程
log "开始监控Base程序..."

while true; do
    # 只检查runner.py进程是否存在
    if ! ps -ef | grep "python.*runner\.py" | grep -v grep > /dev/null; then
        log "未检测到Base程序运行，等待10秒确认..."
        sleep 10
        
        if ! ps -ef | grep "python.*runner\.py" | grep -v grep > /dev/null; then
            log "确认Base程序不存在，执行重启"
            restart_base
        fi
    fi
    
    # 每隔一段时间检查一次
    sleep "$CHECK_INTERVAL"
done
