#!/bin/bash

# 设置工作目录
WORK_DIR="/home/radxa/临时代码存放地"
LOG_DIR="$WORK_DIR/log"
DATE=$(date +"%Y%m%d")

# 确保日志目录存在
mkdir -p "$LOG_DIR"

# 等待网络连接
max_retries=30
counter=0
while ! ping -c 1 8.137.34.245 > /dev/null 2>&1; do
    counter=$((counter + 1))
    if [ $counter -ge $max_retries ]; then
        echo "$(date '+%Y-%m-%d %H:%M:%S') - 网络连接超时，退出程序" >> "$LOG_DIR/startup_$DATE.log"
        exit 1
    fi
    sleep 2
done

# 切换到工作目录
cd "$WORK_DIR"

# 启动温度传感器程序
echo "$(date '+%Y-%m-%d %H:%M:%S') - 正在启动温度传感器程序..." >> "$LOG_DIR/startup_$DATE.log"
nohup python3 Temperature_MQTT.py >> "$LOG_DIR/temperature_mqtt_$DATE.log" 2>&1 &
sleep 5

# 启动温度订阅程序
echo "$(date '+%Y-%m-%d %H:%M:%S') - 正在启动温度订阅程序..." >> "$LOG_DIR/startup_$DATE.log"
nohup python3 Temperature_Subscription.py >> "$LOG_DIR/temperature_sub_$DATE.log" 2>&1 &
sleep 5

# 启动风速传感器程序
echo "$(date '+%Y-%m-%d %H:%M:%S') - 正在启动风速传感器程序..." >> "$LOG_DIR/startup_$DATE.log"
nohup python3 Wind_MQTT.py >> "$LOG_DIR/wind_mqtt_$DATE.log" 2>&1 &
sleep 5

# 启动风速订阅程序
echo "$(date '+%Y-%m-%d %H:%M:%S') - 正在启动风速订阅程序..." >> "$LOG_DIR/startup_$DATE.log"
nohup python3 Wind_Subscription.py >> "$LOG_DIR/wind_sub_$DATE.log" 2>&1 &
sleep 5

# 启动NTRIP程序
echo "$(date '+%Y-%m-%d %H:%M:%S') - 正在启动NTRIP程序..." >> "$LOG_DIR/startup_$DATE.log"
nohup python3 Ntrip.py >> "$LOG_DIR/ntrip_$DATE.log" 2>&1 &
sleep 5

# 启动GNSS订阅程序
echo "$(date '+%Y-%m-%d %H:%M:%S') - 正在启动GNSS订阅程序..." >> "$LOG_DIR/startup_$DATE.log"
nohup python3 GNSS_Subscription.py >> "$LOG_DIR/gnss_sub_$DATE.log" 2>&1 &

# 检查程序是否成功启动
echo "$(date '+%Y-%m-%d %H:%M:%S') - 所有程序启动完成，检查进程..." >> "$LOG_DIR/startup_$DATE.log"
ps aux | grep -E "Temperature_MQTT|Temperature_Subscription|Wind_MQTT|Wind_Subscription|Ntrip|GNSS_Subscription" >> "$LOG_DIR/startup_$DATE.log" 2>&1

echo "$(date '+%Y-%m-%d %H:%M:%S') - 启动脚本执行完成" >> "$LOG_DIR/startup_$DATE.log" 