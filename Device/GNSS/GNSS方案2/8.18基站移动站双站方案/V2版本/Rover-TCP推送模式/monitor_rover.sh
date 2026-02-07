#!/bin/bash
# 文件名: monitor_rover.sh
# 简化版：监控Rover进程，如果不存在则重启

# 配置参数
LOG_FILE="/var/log/rover_monitor.log"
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

# 重启进程的函数
restart_process() {
    process_name=$1
    script_name=$2
    pid_file=$3
    
    log "开始重启$process_name程序..."
    
    # 终止所有相关进程
    pids=$(ps -ef | grep "python.*$script_name" | grep -v grep | awk '{print $2}')
    
    if [ -n "$pids" ]; then
        log "终止现有进程: $pids"
        for pid in $pids; do
            kill -9 "$pid" 2>/dev/null
        done
    fi
    
    # 等待资源释放
    sleep 2
    
    # 进入项目目录
    cd "$PROJECT_DIR"
    
    # 初始化conda
    source /root/.bashrc
    # 或者使用以下命令（取决于conda的安装位置）
    # source /home/cat/miniconda3/etc/profile.d/conda.sh
    # source /opt/conda/etc/profile.d/conda.sh
    
    # 激活conda环境
    log "激活conda环境: env_rover"
    conda activate env_rover
    
    # 检查conda环境是否成功激活
    if [ $? -ne 0 ]; then
        log "错误: 无法激活conda环境 env_rover"
        return 1
    fi
    
    # 启动程序
    log "使用Python: $(which python)"
    python "$script_name" > "$PROJECT_DIR/log/${script_name%.py}_restart.log" 2>&1 &
    new_pid=$!
    echo $new_pid > "$pid_file"
    log "$process_name程序已启动，PID: $new_pid"
    
    # 等待5秒检查是否成功启动
    sleep 5
    if ! ps -p "$new_pid" > /dev/null; then
        log "警告: $process_name程序启动后立即退出，检查日志: $PROJECT_DIR/log/${script_name%.py}_restart.log"
        return 1
    else
        log "$process_name程序启动成功，继续监控"
        return 0
    fi
}

# 主循环 - 持续监控进程
log "开始监控进程..."

while true; do
    # 检查Rover.py进程是否存在
    if ! ps -ef | grep "python.*Rover\.py" | grep -v grep > /dev/null; then
        log "未检测到Rover程序运行，等待10秒确认..."
        sleep 10
        
        if ! ps -ef | grep "python.*Rover\.py" | grep -v grep > /dev/null; then
            log "确认Rover程序不存在，执行重启"
            restart_process "Rover" "Rover.py" "/tmp/rover.pid"
        fi
    fi
    
    # 检查TCP服务进程是否存在
    if ! ps -ef | grep "python.*TCP-service\.py" | grep -v grep > /dev/null; then
        log "未检测到TCP服务运行，等待5秒确认..."
        sleep 5
        
        if ! ps -ef | grep "python.*TCP-service\.py" | grep -v grep > /dev/null; then
            log "确认TCP服务不存在，执行重启"
            restart_process "TCP服务" "TCP-service.py" "/tmp/tcp-service.pid"
        fi
    fi
    
    # 检查webShow.py进程是否存在
    if ! ps -ef | grep "python.*webShow\.py" | grep -v grep > /dev/null; then
        log "未检测到Web仪表盘运行，等待5秒确认..."
        sleep 5
        
        if ! ps -ef | grep "python.*webShow\.py" | grep -v grep > /dev/null; then
            log "确认Web仪表盘不存在，执行重启"
            restart_process "Web仪表盘" "webShow.py" "/tmp/webshow.pid"
        fi
    fi
    
    # 每隔一段时间检查一次
    sleep "$CHECK_INTERVAL"
done