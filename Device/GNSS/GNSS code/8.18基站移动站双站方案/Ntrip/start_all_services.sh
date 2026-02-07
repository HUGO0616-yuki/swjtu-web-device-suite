#!/bin/bash
# 文件名: start_all_services.sh

# 设置日志文件
LOG_FILE="/tmp/gnss_services.log"

# 清空之前的日志
> $LOG_FILE

# 记录启动时间
echo "===== GNSS服务启动 $(date '+%Y-%m-%d %H:%M:%S') =====" >> $LOG_FILE

# 设置环境变量
export PROJECT_DIR="/home/rock"
export ENV_PATH="/root/env_rover"
export PYTHONPATH="$PROJECT_DIR:$ENV_PATH/lib/python3.11/site-packages:$PYTHONPATH"

# 切换到项目目录
cd $PROJECT_DIR

# 激活虚拟环境
source $ENV_PATH/bin/activate

# 记录Python和paho-mqtt版本
echo "Python版本: $(python3 --version)" >> $LOG_FILE
echo "paho-mqtt版本: $(pip show paho-mqtt | grep Version)" >> $LOG_FILE

# 启动监控脚本
echo "启动监控脚本..." >> $LOG_FILE
/bin/bash $PROJECT_DIR/monitor_ntrip.sh > /dev/null 2>&1 &
MONITOR_PID=$!
echo "监控脚本已启动，PID: $MONITOR_PID" >> $LOG_FILE

# 短暂等待
sleep 1

# 启动Ntrip程序
echo "启动Ntrip程序..." >> $LOG_FILE
python3 $PROJECT_DIR/Ntrip.py > /dev/null 2>&1 &
NTRIP_PID=$!
echo "Ntrip程序已启动，PID: $NTRIP_PID" >> $LOG_FILE

# 启动温度监控程序
echo "启动温度监控程序..." >> $LOG_FILE
python3 $PROJECT_DIR/Temperature_MQTT.py > /dev/null 2>&1 &
TEMP_PID=$!
echo "温度监控程序已启动，PID: $TEMP_PID" >> $LOG_FILE

# 将PID写入文件，方便后续管理
echo $NTRIP_PID > /tmp/ntrip.pid
echo $TEMP_PID > /tmp/temperature.pid
echo $MONITOR_PID > /tmp/monitor.pid

echo "所有服务启动完成 - $(date '+%Y-%m-%d %H:%M:%S')" >> $LOG_FILE
echo "=========================================" >> $LOG_FILE 