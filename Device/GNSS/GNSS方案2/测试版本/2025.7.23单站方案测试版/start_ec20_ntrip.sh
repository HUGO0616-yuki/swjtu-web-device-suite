#!/bin/bash
#
# EC20和Ntrip自动启动脚本
# 作用：自动配置EC20模块并启动Ntrip客户端
# 用法：sudo bash start_ec20_ntrip.sh
#

# 定义日志文件
LOG_DIR="./logs"
LOG_FILE="$LOG_DIR/ec20_ntrip_$(date +%Y%m%d_%H%M%S).log"

# 确保日志目录存在
mkdir -p "$LOG_DIR"

# 日志输出函数
log() {
    local level=$1
    local message=$2
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    echo "[$timestamp] [$level] $message" | tee -a "$LOG_FILE"
}

# 检查运行权限
if [ "$EUID" -ne 0 ]; then
    log "ERROR" "请使用root权限运行此脚本 (sudo bash start_ec20_ntrip.sh)"
    exit 1
fi

# 设置项目路径
SCRIPT_DIR=$(dirname "$(readlink -f "$0")")
cd "$SCRIPT_DIR"
log "INFO" "工作目录: $SCRIPT_DIR"

# 检查必要文件是否存在
if [ ! -f "ec20_setup.py" ] || [ ! -f "Ntrip.py" ]; then
    log "ERROR" "找不到必要的Python文件 (ec20_setup.py 或 Ntrip.py)"
    log "ERROR" "请确保脚本放在项目根目录中"
    exit 1
fi

# 检查python3是否安装
if ! command -v python3 &> /dev/null; then
    log "ERROR" "未找到python3，请先安装"
    exit 1
fi

# 检查所需Python模块
log "INFO" "检查Python依赖模块..."
python3 -c "
import sys
missing = []
for module in ['serial', 'pynmea2']:
    try:
        __import__(module)
    except ImportError:
        missing.append(module)
if missing:
    print('缺少以下Python模块: ' + ', '.join(missing))
    sys.exit(1)
sys.exit(0)
" || {
    log "ERROR" "缺少必要的Python模块，请使用以下命令安装:"
    log "ERROR" "pip3 install pyserial pynmea2"
    exit 1
}

# 设置物联网卡APN（可根据运营商修改）
# 移动: CMIOT
# 联通: UNIM2M.NJM2MAPN
# 电信: CTLTE
APN="CMIOT"

# 创建临时的EC20设置脚本
cat > ec20_setup_temp.py << EOF
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import time
from ec20_setup import EC20Setup

def setup_ec20():
    print("[INFO] 正在初始化EC20模块...")
    ec20 = EC20Setup()
    
    # 连接EC20
    print("[INFO] 正在连接EC20模块...")
    if not ec20.connect():
        print("[ERROR] 连接EC20失败")
        return False
    
    # 配置网络
    print(f"[INFO] 正在配置网络连接 (APN: $APN)...")
    if not ec20.setup_network(apn="$APN"):
        print("[ERROR] 网络设置失败")
        ec20.close()
        return False
    
    # 获取IP地址
    ip = ec20.get_ip_address()
    if not ip:
        print("[ERROR] 获取IP地址失败")
        ec20.close()
        return False
        
    print(f"[INFO] EC20网络连接成功，IP地址: {ip}")
    
    # 关闭EC20连接（不关闭网络连接）
    print("[INFO] EC20配置完成")
    return True

if __name__ == "__main__":
    if not setup_ec20():
        sys.exit(1)
    sys.exit(0)
EOF

# 启动EC20
log "INFO" "正在启动EC20模块..."
if ! python3 ec20_setup_temp.py >> "$LOG_FILE" 2>&1; then
    log "ERROR" "EC20配置失败，请检查日志文件: $LOG_FILE"
    # 清理临时文件
    rm -f ec20_setup_temp.py
    exit 1
fi

log "INFO" "EC20配置成功"
# 清理临时文件
rm -f ec20_setup_temp.py

# 启动Ntrip客户端
log "INFO" "正在启动Ntrip客户端..."
# 后台启动Ntrip并保存进程ID
python3 Ntrip.py >> "$LOG_FILE" 2>&1 &
NTRIP_PID=$!

# 检查进程是否启动
if ps -p $NTRIP_PID > /dev/null; then
    log "INFO" "Ntrip客户端已成功启动，进程ID: $NTRIP_PID"
    # 将进程ID保存到文件，便于后续管理
    echo $NTRIP_PID > ntrip_pid.txt
else
    log "ERROR" "Ntrip客户端启动失败，请检查日志文件: $LOG_FILE"
    exit 1
fi

log "INFO" "启动完成，日志文件: $LOG_FILE"
log "INFO" "使用 'tail -f $LOG_FILE' 命令可查看运行日志"
log "INFO" "使用 'kill \$(cat ntrip_pid.txt)' 命令可停止Ntrip服务"

# 显示EC20状态
if [ -f "ec20_monitor.py" ]; then
    log "INFO" "您可以使用以下命令监控EC20状态:"
    log "INFO" "python3 ec20_monitor.py"
fi

exit 0 