#!/bin/bash

# Ntrip监控脚本 - 检测Ntrip.py是否运行，如果异常则清理资源并重启系统
# 作者: Pyc
# 版本: 1.0
# 日期: 2025-08-14

# 配置参数
LOG_FILE="/var/log/ntrip_monitor.log"
CHECK_INTERVAL=60  # 检查间隔（秒）
LOCK_FILE="/tmp/ntrip_monitor.lock"
NTRIP_SERIAL_PORT="/dev/ttyS4"  # Ntrip使用的串口
TEMPER_SERIAL_PORT="/dev/ttyACM1"  # Temperature使用的串口，不会被清理
RESTART_LOG="/tmp/monitor_restart.log"  # 重启记录日志

# 创建日志函数
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$LOG_FILE"
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1"
}

# 检查是否已经有监控脚本在运行
if [ -f "$LOCK_FILE" ]; then
    pid=$(cat "$LOCK_FILE")
    if ps -p "$pid" > /dev/null; then
        log "监控脚本已经在运行 (PID: $pid)，退出"
        exit 1
    else
        log "发现过期的锁文件，继续执行"
    fi
fi

# 创建锁文件
echo $$ > "$LOCK_FILE"

# 确保日志文件存在
touch "$LOG_FILE"
log "Ntrip监控脚本启动"
log "配置: 检查间隔=$CHECK_INTERVAL秒, Ntrip串口=$NTRIP_SERIAL_PORT"

# 清理资源并重启系统的函数
cleanup_and_reboot() {
    log "开始清理资源..."
    
    # 记录重启事件到/tmp目录
    echo "$(date '+%Y-%m-%d %H:%M:%S') - 监控触发系统重启 - 原因: Ntrip.py进程不存在" >> "$RESTART_LOG"
    
    # 1. 查找并终止所有Ntrip相关进程
    log "查找Ntrip相关进程..."
    ntrip_pids=$(pgrep -f "python.*Ntrip\.py")
    
    if [ -n "$ntrip_pids" ]; then
        log "发现Ntrip进程: $ntrip_pids，正在终止..."
        for pid in $ntrip_pids; do
            kill -15 "$pid" 2>/dev/null
            log "已发送SIGTERM到进程 $pid"
        done
        
        # 等待5秒，如果进程仍然存在则强制终止
        sleep 5
        for pid in $ntrip_pids; do
            if ps -p "$pid" > /dev/null; then
                log "进程 $pid 仍在运行，强制终止"
                kill -9 "$pid" 2>/dev/null
            fi
        done
    else
        log "未发现运行中的Ntrip进程"
    fi
    
    # 2. 查找并终止占用Ntrip串口的进程
    log "检查是否有进程占用串口 $NTRIP_SERIAL_PORT..."
    serial_pids=$(lsof "$NTRIP_SERIAL_PORT" 2>/dev/null | awk 'NR>1 {print $2}')
    
    if [ -n "$serial_pids" ]; then
        log "发现占用串口的进程: $serial_pids，正在终止..."
        for pid in $serial_pids; do
            kill -15 "$pid" 2>/dev/null
            log "已发送SIGTERM到进程 $pid"
        done
        
        # 等待3秒，如果进程仍然存在则强制终止
        sleep 3
        for pid in $serial_pids; do
            if ps -p "$pid" > /dev/null; then
                log "进程 $pid 仍在运行，强制终止"
                kill -9 "$pid" 2>/dev/null
            fi
        done
    else
        log "未发现占用串口的进程"
    fi
    
    # 3. 查找并终止可能的MQTT客户端连接（与Ntrip相关的）
    log "查找MQTT客户端连接..."
    mqtt_pids=$(pgrep -f "mosquitto_sub|mosquitto_pub")
    
    if [ -n "$mqtt_pids" ]; then
        log "发现MQTT客户端进程: $mqtt_pids，正在终止..."
        for pid in $mqtt_pids; do
            kill -15 "$pid" 2>/dev/null
        done
    fi
    
    # 4. 等待所有资源释放
    log "等待资源释放..."
    sleep 5
    
    # 5. 记录最终状态
    log "资源清理完成，准备重启系统"
    log "===== 系统将在5秒后重启 ====="
    
    # 6. 删除锁文件
    rm -f "$LOCK_FILE"
    
    # 7. 重启系统
    sleep 5
    log "执行系统重启"
    /sbin/reboot
}

# 主循环 - 持续监控Ntrip.py进程
log "开始监控Ntrip.py进程..."

while true; do
    # 检查Ntrip.py进程是否存在
    if ! pgrep -f "python.*Ntrip\.py" > /dev/null; then
        log "警告: 未检测到Ntrip.py进程运行!"
        log "检查是否为临时现象..."
        
        # 再等待10秒确认是否真的停止了
        sleep 10
        
        if ! pgrep -f "python.*Ntrip\.py" > /dev/null; then
            log "错误: Ntrip.py进程确认不存在，执行恢复流程"
            cleanup_and_reboot
            # 理论上不会执行到这里，因为系统会重启
            exit 1
        else
            log "Ntrip.py进程已恢复运行，继续监控"
        fi
    fi
    
    # 每隔一段时间检查一次
    sleep "$CHECK_INTERVAL"
done 