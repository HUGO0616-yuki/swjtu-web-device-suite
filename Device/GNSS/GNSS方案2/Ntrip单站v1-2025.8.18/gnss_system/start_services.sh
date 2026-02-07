#!/bin/bash
# 启动GNSS系统服务

# 设置环境变量
export PROJECT_DIR="/home/rock"
export ENV_PATH="/root/env_rover"
export PYTHONPATH="$PROJECT_DIR:$PYTHONPATH"
LOG_FILE="/tmp/gnss_services.log"

# 清空之前的日志
> $LOG_FILE
echo "===== GNSS服务启动 $(date '+%Y-%m-%d %H:%M:%S') =====" >> $LOG_FILE

# 激活虚拟环境
source $ENV_PATH/bin/activate

# 记录Python版本
echo "Python版本: $(python3 --version)" >> $LOG_FILE
echo "paho-mqtt版本: $(pip show paho-mqtt | grep Version)" >> $LOG_FILE

# 确保目录存在
mkdir -p $PROJECT_DIR/logs
mkdir -p $PROJECT_DIR/data

# 切换到项目目录
cd $PROJECT_DIR

# 启动监控脚本
echo "启动监控脚本..." >> $LOG_FILE
/bin/bash $PROJECT_DIR/gnss_system/monitor_services.sh > /dev/null 2>&1 &
MONITOR_PID=$!
echo "监控脚本已启动，PID: $MONITOR_PID" >> $LOG_FILE

# 短暂等待
sleep 1

# 启动GNSS系统
echo "启动GNSS系统..." >> $LOG_FILE
python3 $PROJECT_DIR/gnss_system/main.py --log-level INFO > /dev/null 2>&1 &
GNSS_PID=$!
echo "GNSS系统已启动，PID: $GNSS_PID" >> $LOG_FILE

# 将PID写入文件
echo $GNSS_PID > /tmp/gnss.pid
echo $MONITOR_PID > /tmp/monitor.pid

echo "所有服务启动完成 - $(date '+%Y-%m-%d %H:%M:%S')" >> $LOG_FILE
echo "=========================================" >> $LOG_FILE
