#!/bin/bash
#
# EC20和Ntrip停止脚本
# 作用：停止Ntrip客户端进程
# 用法：sudo bash stop_ec20_ntrip.sh
#

# 日志输出函数
log() {
    local level=$1
    local message=$2
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    echo "[$timestamp] [$level] $message"
}

# 检查运行权限
if [ "$EUID" -ne 0 ]; then
    log "ERROR" "请使用root权限运行此脚本 (sudo bash stop_ec20_ntrip.sh)"
    exit 1
fi

# 设置项目路径
SCRIPT_DIR=$(dirname "$(readlink -f "$0")")
cd "$SCRIPT_DIR"
log "INFO" "工作目录: $SCRIPT_DIR"

# 检查是否存在PID文件
if [ ! -f "ntrip_pid.txt" ]; then
    log "WARNING" "找不到Ntrip进程ID文件，尝试查找进程..."
    # 尝试通过进程名找到PID
    NTRIP_PID=$(ps -ef | grep "[p]ython3 Ntrip.py" | awk '{print $2}')
    if [ -z "$NTRIP_PID" ]; then
        log "ERROR" "未找到正在运行的Ntrip进程"
        exit 1
    fi
else
    # 从文件读取PID
    NTRIP_PID=$(cat ntrip_pid.txt)
    if [ -z "$NTRIP_PID" ]; then
        log "ERROR" "PID文件为空"
        rm -f ntrip_pid.txt
        exit 1
    fi
fi

# 确认进程是否存在
if ! ps -p $NTRIP_PID > /dev/null; then
    log "WARNING" "指定的Ntrip进程 (PID: $NTRIP_PID) 不存在"
    rm -f ntrip_pid.txt
    exit 1
fi

# 停止Ntrip进程
log "INFO" "正在停止Ntrip进程 (PID: $NTRIP_PID)..."
kill $NTRIP_PID

# 等待进程停止
MAX_WAIT=10
count=0
while ps -p $NTRIP_PID > /dev/null && [ $count -lt $MAX_WAIT ]; do
    log "INFO" "等待进程停止..."
    sleep 1
    ((count++))
done

# 检查进程是否已停止
if ps -p $NTRIP_PID > /dev/null; then
    log "WARNING" "进程未正常停止，使用强制终止..."
    kill -9 $NTRIP_PID
    sleep 1
fi

# 确认进程已停止
if ps -p $NTRIP_PID > /dev/null; then
    log "ERROR" "无法停止进程 (PID: $NTRIP_PID)"
    exit 1
else
    log "INFO" "Ntrip进程已成功停止"
    # 删除PID文件
    rm -f ntrip_pid.txt
fi

# 清理临时文件
if [ -f "ec20_setup_temp.py" ]; then
    log "INFO" "清理临时文件..."
    rm -f ec20_setup_temp.py
fi

log "INFO" "所有服务已停止"
exit 0 