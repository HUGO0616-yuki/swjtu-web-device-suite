#!/bin/bash
# GNSS系统监控脚本

# 配置参数
LOG_FILE="/var/log/gnss_monitor.log"
CHECK_INTERVAL=60  # 检查间隔（秒）
LOCK_FILE="/tmp/gnss_monitor.lock"
RESTART_LOG="/tmp/gnss_restart.log"  # 重启记录日志
PROJECT_DIR="/home/rock"  # 项目目录
ENV_PATH="/root/env_rover"  # Python环境路径
MAX_RESTART_COUNT=5  # 最大重启次数
RESTART_COUNT_RESET=3600  # 重启计数器重置时间（秒）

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
log "监控脚本启动"
log "配置: 检查间隔=$CHECK_INTERVAL秒, 最大重启次数=$MAX_RESTART_COUNT"

# 初始化重启计数器和时间
restart_count=0
last_restart_reset=$(date +%s)

# 清理资源并重启系统的函数
cleanup_and_restart() {
    log "开始清理资源..."
    
    # 记录重启事件
    echo "$(date '+%Y-%m-%d %H:%M:%S') - 监控触发GNSS重启 - 原因: $1" >> "$RESTART_LOG"
    
    # 1. 查找并终止所有GNSS相关进程
    log "查找GNSS相关进程..."
    gnss_pids=$(pgrep -f "python.*gnss_system/main\.py")
    
    if [ -n "$gnss_pids" ]; then
        log "发现GNSS进程: $gnss_pids，正在终止..."
        for pid in $gnss_pids; do
            kill -15 "$pid" 2>/dev/null
            log "已发送SIGTERM到进程 $pid"
        done
        
        # 等待5秒，如果进程仍然存在则强制终止
        sleep 5
        for pid in $gnss_pids; do
            if ps -p "$pid" > /dev/null; then
                log "进程 $pid 仍在运行，强制终止"
                kill -9 "$pid" 2>/dev/null
            fi
        done
    else
        log "未发现运行中的GNSS进程"
    fi
    
    # 2. 等待所有资源释放
    log "等待资源释放..."
    sleep 3
    
    # 3. 重启GNSS系统
    log "启动GNSS系统..."
    cd "$PROJECT_DIR"
    source "$ENV_PATH/bin/activate"
    python3 "$PROJECT_DIR/gnss_system/main.py" --log-level INFO > /dev/null 2>&1 &
    new_pid=$!
    
    # 记录新的PID
    echo "$new_pid" > /tmp/gnss.pid
    log "GNSS系统已重启，新PID: $new_pid"
    
    # 更新重启计数
    restart_count=$((restart_count + 1))
    log "当前重启次数: $restart_count/$MAX_RESTART_COUNT"
    
    # 检查是否达到最大重启次数
    if [ $restart_count -ge $MAX_RESTART_COUNT ]; then
        log "已达到最大重启次数，监控脚本将退出"
        rm -f "$LOCK_FILE"
        exit 1
    fi
}

# 主循环 - 持续监控进程
log "开始监控GNSS系统..."

while true; do
    current_time=$(date +%s)
    
    # 检查是否需要重置重启计数
    time_since_reset=$((current_time - last_restart_reset))
    if [ $time_since_reset -ge $RESTART_COUNT_RESET ]; then
        if [ $restart_count -gt 0 ]; then
            log "重置重启计数器: $restart_count -> 0"
            restart_count=0
        fi
        last_restart_reset=$current_time
    fi
    
    # 检查GNSS进程是否存在
    if ! pgrep -f "python.*gnss_system/main\.py" > /dev/null; then
        log "警告: 未检测到GNSS系统进程运行!"
        log "检查是否为临时现象..."
        
        # 再等待10秒确认是否真的停止了
        sleep 10
        
        if ! pgrep -f "python.*gnss_system/main\.py" > /dev/null; then
            log "错误: GNSS系统进程确认不存在，执行恢复流程"
            cleanup_and_restart "进程不存在"
        else
            log "GNSS系统进程已恢复运行，继续监控"
        fi
    fi
    
    # 检查进程资源使用情况
    gnss_pid=$(cat /tmp/gnss.pid 2>/dev/null)
    if [ -n "$gnss_pid" ] && ps -p "$gnss_pid" > /dev/null; then
        # 获取内存使用情况 (RSS，单位KB)
        mem_usage=$(ps -o rss= -p "$gnss_pid")
        # 转换为MB
        mem_usage_mb=$((mem_usage / 1024))
        
        # 获取CPU使用率
        cpu_usage=$(ps -o %cpu= -p "$gnss_pid")
        
        # 每分钟记录一次资源使用情况
        if [ $((current_time % 60)) -eq 0 ]; then
            log "GNSS进程(PID:$gnss_pid)资源使用: 内存=${mem_usage_mb}MB, CPU=${cpu_usage}%"
        fi
        
        # 检查是否内存使用过高（超过500MB）
        if [ $mem_usage_mb -gt 500 ]; then
            log "警告: GNSS进程内存使用过高(${mem_usage_mb}MB)，考虑重启"
            cleanup_and_restart "内存使用过高"
        fi
    fi
    
    # 每隔一段时间检查一次
    sleep "$CHECK_INTERVAL"
done
