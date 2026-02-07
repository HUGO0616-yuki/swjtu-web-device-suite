#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import paho.mqtt.client as mqtt
import time
import logging
import sys
import os
import argparse
import struct
import threading
from collections import deque

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger()

# MQTT配置
MQTT_CONFIG = {
    "broker": "8.137.34.245",
    "port": 1883,
    "base_topic": "GPS/Base/RTCM",
    "username": "Test",
    "password": "root123.",
    "client_id": "rtcm_simulator_client"
}

# 全局变量
running = True

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        logger.info("已连接到MQTT服务器")
    else:
        logger.error(f"连接失败，错误码: {rc}")

def extract_rtcm_messages(data):
    """从二进制数据中提取RTCM消息"""
    messages = []
    i = 0
    
    while i < len(data):
        # 查找RTCM消息头 (0xD3)
        if i + 3 <= len(data) and data[i] == 0xD3:
            # 获取消息长度
            msg_length = (data[i+1] << 8) | data[i+2]
            total_length = msg_length + 6  # 包括头部(3字节)和CRC(3字节)
            
            # 确保数据足够
            if i + total_length <= len(data):
                messages.append(data[i:i+total_length])
                i += total_length
            else:
                # 数据不足一个完整消息
                i += 1
        else:
            i += 1
    
    return messages

def simulate_fixed_rate(client, file_path, rate=10.0, loop=False):
    """以固定频率发送RTCM数据
    
    Args:
        client: MQTT客户端
        file_path: RTCM数据文件路径
        rate: 发送频率(Hz)
        loop: 是否循环发送
    """
    global running
    
    if not os.path.exists(file_path):
        logger.error(f"文件不存在: {file_path}")
        return
    
    logger.info(f"开始以固定频率 {rate}Hz 模拟发送RTCM数据")
    logger.info(f"从文件读取: {file_path}")
    
    try:
        # 读取文件并提取消息
        with open(file_path, 'rb') as f:
            all_data = f.read()
        
        # 提取所有RTCM消息
        messages = extract_rtcm_messages(all_data)
        if not messages:
            logger.error("未能从文件中提取到有效的RTCM消息")
            return
            
        logger.info(f"成功提取 {len(messages)} 条RTCM消息")
        
        # 创建消息队列，用于循环发送
        message_queue = deque(messages)
        
        # 计算消息间隔时间(秒)
        interval = 1.0 / rate
        logger.info(f"消息发送间隔: {interval*1000:.2f}毫秒")
        
        # 统计变量
        messages_sent = 0
        bytes_sent = 0
        start_time = time.time()
        last_stats_time = start_time
        stats_interval = 5.0  # 每5秒输出一次统计信息
        
        # 计算下次发送时间
        next_send_time = start_time
        
        # 开始固定频率发送
        logger.info("开始按固定频率发送数据...")
        
        while running:
            current_time = time.time()
            
            # 检查是否需要输出统计信息
            if current_time - last_stats_time >= stats_interval:
                elapsed = current_time - start_time
                msg_rate = messages_sent / elapsed
                logger.info(f"=== 发送统计(过去{stats_interval}秒) ===")
                logger.info(f"已发送: {messages_sent}条消息, {bytes_sent/1024:.2f}KB")
                logger.info(f"平均发送率: {msg_rate:.2f}Hz")
                if len(message_queue) < len(messages):
                    logger.info(f"队列中剩余消息: {len(message_queue)}/{len(messages)}")
                last_stats_time = current_time
            
            # 检查是否到达发送时间
            if current_time >= next_send_time:
                # 从队列中获取消息
                if not message_queue and loop:
                    # 如果队列为空且循环模式，重新填充队列
                    message_queue = deque(messages)
                    logger.info("已重新填充消息队列")
                
                if message_queue:
                    # 获取下一条消息
                    msg = message_queue.popleft()
                    
                    # 发送消息
                    client.publish(MQTT_CONFIG["base_topic"], msg, qos=1)
                    messages_sent += 1
                    bytes_sent += len(msg)
                    
                    # 提取并显示RTCM消息类型
                    if len(msg) > 4 and msg[0] == 0xD3:
                        msg_type = ((msg[3] & 0xFC) >> 2) | ((msg[4] & 0xF0) >> 4)
                        logger.debug(f"发送RTCM消息: 类型={msg_type}, 长度={len(msg)}字节")
                    
                    # 计算下一次发送时间
                    next_send_time = start_time + (messages_sent * interval)
                elif not loop:
                    logger.info("所有消息发送完毕，退出")
                    break
                
                # 计算下一次发送前的等待时间
                next_wait = next_send_time - time.time()
                if next_wait > 0:
                    time.sleep(next_wait)
            else:
                # 短暂休眠，避免CPU使用率过高
                time.sleep(0.001)
    
    except KeyboardInterrupt:
        logger.info("接收到用户中断")
    except Exception as e:
        logger.error(f"发送过程中出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        elapsed = time.time() - start_time
        logger.info("=== 发送完成 ===")
        logger.info(f"总计发送: {messages_sent}条消息, {bytes_sent/1024:.2f}KB")
        logger.info(f"总用时: {elapsed:.2f}秒")
        if elapsed > 0:
            logger.info(f"平均发送率: {messages_sent/elapsed:.2f}Hz")

def simulate_rtcm(client, file_path, loop=False, speed=1.0, chunk_size=1024, real_timing=False):
    """原始模拟函数，不使用固定频率"""
    global running
    
    if not os.path.exists(file_path):
        logger.error(f"文件不存在: {file_path}")
        return
    
    file_size = os.path.getsize(file_path)
    logger.info(f"开始模拟发送RTCM数据: {file_path}")
    logger.info(f"文件大小: {file_size/1024:.2f} KB")
    logger.info(f"循环模式: {'是' if loop else '否'}")
    logger.info(f"速度倍率: {speed}x")
    logger.info(f"真实时序: {'是' if real_timing else '否'}")
    
    try:
        loop_count = 0
        while running:
            loop_count += 1
            logger.info(f"开始第 {loop_count} 轮发送")
            
            with open(file_path, 'rb') as f:
                bytes_sent = 0
                messages_sent = 0
                start_time = time.time()
                
                if real_timing:
                    # 真实时序模式：提取所有RTCM消息
                    all_data = f.read()
                    messages = extract_rtcm_messages(all_data)
                    
                    if messages:
                        logger.info(f"共提取到 {len(messages)} 条RTCM消息")
                        
                        for i, msg in enumerate(messages):
                            if not running:
                                break
                                
                            client.publish(MQTT_CONFIG["base_topic"], msg, qos=1)
                            bytes_sent += len(msg)
                            messages_sent += 1
                            
                            # 显示进度
                            if i % 10 == 0:
                                progress = (i + 1) / len(messages) * 100
                                logger.info(f"进度: {progress:.2f}% ({i+1}/{len(messages)} 条消息)")
                            
                            # 控制发送速度
                            time.sleep(0.1 / speed)
                else:
                    # 块模式：直接发送数据块
                    while True:
                        chunk = f.read(chunk_size)
                        if not chunk or not running:
                            break
                            
                        # 发送数据
                        client.publish(MQTT_CONFIG["base_topic"], chunk, qos=1)
                        bytes_sent += len(chunk)
                        messages_sent += 1
                        
                        # 显示进度
                        if messages_sent % 10 == 0:
                            progress = bytes_sent / file_size * 100
                            logger.info(f"进度: {progress:.2f}% ({bytes_sent/1024:.2f}/{file_size/1024:.2f} KB)")
                        
                        # 控制发送速度
                        time.sleep(0.1 / speed)
                
                # 一轮发送完毕
                duration = time.time() - start_time
                logger.info(f"第 {loop_count} 轮发送完成: {bytes_sent} 字节, {messages_sent} 条消息")
                logger.info(f"用时: {duration:.2f} 秒, 速率: {bytes_sent/duration/1024:.2f} KB/s")
                
                if not loop or not running:
                    break
                    
                logger.info("循环模式: 等待5秒后开始下一轮发送...")
                time.sleep(5)
                
    except Exception as e:
        logger.error(f"发送过程中出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())

def keyboard_listener():
    """键盘监听线程，支持用户输入控制"""
    global running
    
    print("控制命令：")
    print("- 按 'q' 退出程序")
    print("- 按 's' 查看当前状态")
    print("- 按 'h' 查看帮助")
    
    while running:
        try:
            cmd = input()
            if cmd.lower() == 'q':
                print("正在停止发送...")
                running = False
            elif cmd.lower() == 's':
                print("程序正在运行中...")
            elif cmd.lower() == 'h':
                print("\n--- 模拟器控制命令 ---")
                print("q: 退出程序")
                print("s: 查看状态")
                print("h: 显示本帮助")
                print("----------------------\n")
        except:
            break

def main():
    global running
    
    parser = argparse.ArgumentParser(description="RTCM数据模拟器 - 模拟基站发送RTCM差分数据")
    parser.add_argument("--file", "-f", required=True, help="RTCM数据文件路径")
    parser.add_argument("--loop", "-l", action="store_true", help="循环发送数据")
    parser.add_argument("--speed", "-s", type=float, default=1.0, help="发送速度倍率(不适用于固定频率模式)")
    parser.add_argument("--chunk", "-c", type=int, default=1024, help="每次发送的数据块大小(字节)(不适用于固定频率模式)")
    parser.add_argument("--real-timing", "-r", action="store_true", help="使用真实RTCM消息时序发送(不适用于固定频率模式)")
    parser.add_argument("--rate", "-R", type=float, help="以固定频率发送RTCM消息(Hz)，例如10.0表示10Hz")
    parser.add_argument("--username", "-u", type=str, default=MQTT_CONFIG["username"], help="MQTT用户名")
    parser.add_argument("--password", "-p", type=str, default=MQTT_CONFIG["password"], help="MQTT密码")
    parser.add_argument("--broker", "-b", type=str, default=MQTT_CONFIG["broker"], help="MQTT服务器地址")
    parser.add_argument("--topic", "-t", type=str, default=MQTT_CONFIG["base_topic"], help="MQTT主题")
    
    args = parser.parse_args()
    
    # 更新MQTT配置
    MQTT_CONFIG["username"] = args.username
    MQTT_CONFIG["password"] = args.password
    MQTT_CONFIG["broker"] = args.broker
    MQTT_CONFIG["base_topic"] = args.topic
    
    # 连接MQTT
    client = mqtt.Client(client_id=MQTT_CONFIG["client_id"])
    client.username_pw_set(MQTT_CONFIG["username"], MQTT_CONFIG["password"])
    client.on_connect = on_connect
    
    try:
        client.connect(MQTT_CONFIG["broker"], MQTT_CONFIG["port"], 60)
        client.loop_start()
        
        # 等待连接建立
        time.sleep(1)
        
        # 启动键盘监听线程
        keyboard_thread = threading.Thread(target=keyboard_listener)
        keyboard_thread.daemon = True
        keyboard_thread.start()
        
        # 发布状态消息
        status_msg = f"RTCM模拟器已启动 - 文件:{os.path.basename(args.file)}"
        client.publish(MQTT_CONFIG["base_topic"] + "/status", status_msg, qos=1, retain=True)
        
        # 根据是否指定固定频率选择不同的模拟模式
        if args.rate:
            # 固定频率模式
            logger.info(f"使用固定频率模式: {args.rate}Hz")
            simulate_fixed_rate(client, args.file, args.rate, args.loop)
        else:
            # 原始模拟模式
            simulate_rtcm(client, args.file, args.loop, args.speed, args.chunk, args.real_timing)
        
    except KeyboardInterrupt:
        logger.info("接收到用户中断")
    except Exception as e:
        logger.error(f"发生错误: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        running = False
        # 发布离线状态消息
        try:
            client.publish(MQTT_CONFIG["base_topic"] + "/status", "RTCM模拟器已停止", qos=1, retain=True)
            time.sleep(0.5)  # 给MQTT客户端一点时间发送最后的消息
        except:
            pass
        client.loop_stop()
        client.disconnect()
        logger.info("已断开与MQTT服务器的连接")

if __name__ == "__main__":
    main()