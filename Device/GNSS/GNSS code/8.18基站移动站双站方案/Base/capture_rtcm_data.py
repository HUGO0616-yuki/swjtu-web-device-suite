#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import paho.mqtt.client as mqtt
import time
import logging
import sys
import os
from datetime import datetime

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger()

# MQTT配置
MQTT_CONFIG = {
    "broker": "8.137.34.245",
    "port": 1883,
    "base_topic": "GPS/Base/RTCM",
    "username": "Test",  # 使用移动站的凭据订阅数据
    "password": "root123.",
    "client_id": "rtcm_capture_client"
}

# 保存目录
SAVE_DIR = "./captured_rtcm"
os.makedirs(SAVE_DIR, exist_ok=True)

# 全局变量
data_file = None
total_bytes = 0
start_time = None
message_count = 0

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        logger.info("已连接到MQTT服务器")
        client.subscribe(MQTT_CONFIG["base_topic"], qos=2)
        logger.info(f"订阅主题: {MQTT_CONFIG['base_topic']}")
    else:
        logger.error(f"连接失败，错误码: {rc}")

def on_message(client, userdata, msg):
    global data_file, total_bytes, message_count
    
    if data_file:
        data_file.write(msg.payload)
        total_bytes += len(msg.payload)
        message_count += 1
        
        # 每接收10个数据包显示一次状态
        if message_count % 10 == 0:
            logger.info(f"已捕获: {message_count} 条消息, {total_bytes/1024:.2f} KB")

def main():
    global data_file, start_time, total_bytes, message_count
    
    # 创建数据文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = os.path.join(SAVE_DIR, f"rtcm_data_{timestamp}.bin")
    data_file = open(file_path, 'wb')
    
    # 初始化状态
    start_time = time.time()
    total_bytes = 0
    message_count = 0
    
    # 设置MQTT客户端
    client = mqtt.Client(client_id=MQTT_CONFIG["client_id"])
    client.username_pw_set(MQTT_CONFIG["username"], MQTT_CONFIG["password"])
    client.on_connect = on_connect
    client.on_message = on_message
    
    try:
        # 连接MQTT服务器
        client.connect(MQTT_CONFIG["broker"], MQTT_CONFIG["port"], 60)
        client.loop_start()
        
        logger.info(f"开始捕获RTCM数据到文件: {file_path}")
        logger.info("按Ctrl+C停止捕获")
        
        # 运行直到用户中断
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        duration = time.time() - start_time
        logger.info("\n捕获已停止")
        logger.info(f"共捕获: {message_count} 条消息")
        logger.info(f"共捕获: {total_bytes} 字节 ({total_bytes/1024:.2f} KB)")
        logger.info(f"捕获时间: {duration:.2f} 秒")
        logger.info(f"平均速率: {total_bytes/duration/1024:.2f} KB/s")
        logger.info(f"平均消息频率: {message_count/duration:.2f} 条/秒")
        logger.info(f"数据已保存到: {file_path}")
        
    finally:
        if data_file:
            data_file.close()
        client.loop_stop()
        client.disconnect()

if __name__ == "__main__":
    main()
