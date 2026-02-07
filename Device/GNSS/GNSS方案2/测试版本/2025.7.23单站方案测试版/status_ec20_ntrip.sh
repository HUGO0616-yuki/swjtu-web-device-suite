#!/bin/bash
#
# EC20和Ntrip状态查看脚本
# 作用：显示EC20和Ntrip服务的运行状态
# 用法：bash status_ec20_ntrip.sh
#

# 日志输出函数
log() {
    local level=$1
    local message=$2
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    echo "[$timestamp] [$level] $message"
}

# 设置项目路径
SCRIPT_DIR=$(dirname "$(readlink -f "$0")")
cd "$SCRIPT_DIR"

# 分割线
print_line() {
    printf '%*s\n' "${COLUMNS:-$(tput cols)}" '' | tr ' ' '-'
}

# 显示标题
echo ""
echo "=== EC20和Ntrip服务状态 ==="
echo "检查时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo ""

# 检查Ntrip进程
print_line
echo "Ntrip服务状态:"

# 检查PID文件
if [ -f "ntrip_pid.txt" ]; then
    NTRIP_PID=$(cat ntrip_pid.txt)
    if [ -z "$NTRIP_PID" ]; then
        echo "• Ntrip状态: [未运行] (PID文件存在但为空)"
        rm -f ntrip_pid.txt
    elif ps -p $NTRIP_PID > /dev/null; then
        echo "• Ntrip状态: [运行中] (PID: $NTRIP_PID)"
        
        # 显示运行时间
        if command -v ps > /dev/null; then
            START_TIME=$(ps -p $NTRIP_PID -o lstart= 2>/dev/null)
            if [ ! -z "$START_TIME" ]; then
                echo "• 启动时间: $START_TIME"
            fi
            
            # 显示内存使用
            if ps -p $NTRIP_PID -o %mem= > /dev/null 2>&1; then
                MEM_USAGE=$(ps -p $NTRIP_PID -o %mem= 2>/dev/null | tr -d ' ')
                echo "• 内存使用: ${MEM_USAGE}%"
            fi
        fi
    else
        echo "• Ntrip状态: [未运行] (PID: $NTRIP_PID 不存在)"
    fi
else
    # 尝试通过进程名查找
    NTRIP_PID=$(ps -ef | grep "[p]ython3 Ntrip.py" | awk '{print $2}')
    if [ ! -z "$NTRIP_PID" ]; then
        echo "• Ntrip状态: [运行中] (PID: $NTRIP_PID，但PID文件不存在)"
        echo "  建议执行: echo $NTRIP_PID > ntrip_pid.txt"
    else
        echo "• Ntrip状态: [未运行]"
    fi
fi

# 检查最新日志
print_line
echo "日志信息:"
LOGS_DIR="./logs"

if [ -d "$LOGS_DIR" ]; then
    LATEST_LOG=$(ls -t $LOGS_DIR/ec20_ntrip_*.log 2>/dev/null | head -1)
    if [ ! -z "$LATEST_LOG" ]; then
        echo "• 最新日志: $LATEST_LOG"
        
        # 显示日志大小
        LOG_SIZE=$(du -h "$LATEST_LOG" | cut -f1)
        echo "• 日志大小: $LOG_SIZE"
        
        # 显示最近日志内容
        echo "• 最近日志记录:"
        echo ""
        tail -n 10 "$LATEST_LOG" | sed 's/^/  /'
        echo ""
        echo "  查看完整日志: tail -f $LATEST_LOG"
    else
        echo "• 未找到日志文件"
    fi
else
    echo "• 日志目录不存在"
fi

# 检查EC20状态
print_line
echo "EC20模块状态:"

# 检查是否可以运行EC20监控
if [ -f "ec20_monitor.py" ]; then
    echo "• EC20监控工具已存在，可使用以下命令查看详细状态:"
    echo "  python3 ec20_monitor.py"
    
    # 尝试获取网络接口信息
    if command -v ifconfig > /dev/null 2>&1; then
        echo ""
        echo "• 网络接口状态:"
        ifconfig | grep -E 'ppp|usb|wwan' -A 2 | sed 's/^/  /'
    elif command -v ip > /dev/null 2>&1; then
        echo ""
        echo "• 网络接口状态:"
        ip addr | grep -E 'ppp|usb|wwan' -A 2 | sed 's/^/  /'
    fi
else
    echo "• EC20监控工具不存在"
    
    # 尝试检查USB串口设备
    if [ -d "/dev" ]; then
        echo ""
        echo "• USB串口设备:"
        ls -l /dev/ttyUSB* /dev/ttyACM* 2>/dev/null | sed 's/^/  /'
        if [ $? -ne 0 ]; then
            echo "  未找到USB串口设备"
        fi
    fi
fi

# 添加网络连接测试
print_line
echo "网络连接测试:"

# 测试常用IP以确认网络连通性
echo "• Ping测试:"

# 测试NTRIP服务器连接
if [ -f "Config_Ntrip.py" ]; then
    NTRIP_SERVER=$(grep -o '"ip": "[^"]*' Config_Ntrip.py | head -1 | cut -d'"' -f3)
    if [ ! -z "$NTRIP_SERVER" ]; then
        echo -n "  - NTRIP服务器($NTRIP_SERVER): "
        ping -c 1 -W 2 $NTRIP_SERVER > /dev/null 2>&1
        if [ $? -eq 0 ]; then
            echo "[连通]"
        else
            echo "[不通]"
        fi
    fi
fi

# 测试常用DNS
echo -n "  - 公共DNS(8.8.8.8): "
ping -c 1 -W 2 8.8.8.8 > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "[连通]"
else
    echo "[不通]"
fi

print_line
echo "服务管理命令:"
echo "• 启动服务: sudo bash start_ec20_ntrip.sh"
echo "• 停止服务: sudo bash stop_ec20_ntrip.sh"
echo "• 查看状态: bash status_ec20_ntrip.sh"
echo ""

exit 0 