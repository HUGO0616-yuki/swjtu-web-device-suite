#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rover.py - GNSS移动站实现
实现20Hz频率的GNSS数据采集、处理和发布
"""

import logging
import serial
import paho.mqtt.client as mqtt
import json
import threading
import queue
import time
import os
import sys
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

# 导入新模块
from SatelliteMonitor import SatelliteMonitor
from NetworkMonitor import NetworkMonitor
from recovery_manager import RecoveryManager
from buffer_manager import BufferManager
from webShow import WebDashboard
from Config_AutoManage import FILE_MANAGER_CONFIG, RECONNECT_CONFIG, MONITOR_CONFIG, RESET_CONFIG
# 使用importlib动态导入带连字符的模块
import importlib.util
import sys

# 获取当前目录
current_dir = os.path.dirname(os.path.abspath(__file__))

# 导入TCP-service模块
tcp_spec = importlib.util.spec_from_file_location("TCP_service", os.path.join(current_dir, "TCP-service.py"))
tcp_module = importlib.util.module_from_spec(tcp_spec)
sys.modules["TCP_service"] = tcp_module
tcp_spec.loader.exec_module(tcp_module)
TCPServer = tcp_module.TCPServer

# 导入mm-smoothing模块
mm_spec = importlib.util.spec_from_file_location("mm_smoothing", os.path.join(current_dir, "mm-smoothing.py"))
mm_module = importlib.util.module_from_spec(mm_spec)
sys.modules["mm_smoothing"] = mm_module
mm_spec.loader.exec_module(mm_module)
MillimeterPrecisionSmoother = mm_module.MillimeterPrecisionSmoother
from Config_AutoManage import TCP_SERVER_CONFIG, SMOOTHING_CONFIG
from collections import deque

# 导入配置和文件管理器
from Config_Rover import MQTT_CONFIG, SERIAL_CONFIG, LOG_CONFIG, SAMPLING_RATE
from file_manager import FileManager

# 设置缓冲区大小
BUFFER_SIZE = 1024 * 8  # 8KB缓冲区
MAX_QUEUE_SIZE = 1000   # 最大队列大小

class RoverStation:
    def __init__(self):
        """初始化移动站"""
        # 设置运行状态标志（确保在最开始就初始化）
        self.running = True
        
        # 设置日志
        self.setup_logging()
        self.logger.info("初始化GNSS移动站...")
        
        # 记录启动时间
        self.start_time = time.time()
        
        # 初始化文件管理器
        self.file_manager = FileManager('rover')
        
        # 初始化缓冲区管理器
        self.buffer_manager = BufferManager(logger=self.logger)
        
        # 初始化监控模块
        self.satellite_monitor = SatelliteMonitor(logger=self.logger)
        self.network_monitor = NetworkMonitor(logger=self.logger)
        
        # 初始化恢复管理器
        self.recovery_manager = RecoveryManager(logger=self.logger)
        
        # 初始化Web仪表盘
        self.web_dashboard = WebDashboard(port=8080, logger=self.logger)
        
        # 初始化串口和MQTT客户端
        self.serial = None
        self.mqtt_client = None
        
        # 初始化平滑处理器和TCP服务
        self._init_smoothing()
        self._init_tcp_service()
        
        # 数据缓冲区
        self.data_queue = queue.Queue(maxsize=MAX_QUEUE_SIZE)
        self.rtcm_buffer = bytearray()
        self.nmea_buffer = ""  # 持久NMEA缓冲区，用于累积和处理分片的NMEA语句
        
        # 状态跟踪
        self.last_rtcm_time = 0
        self.last_gpgga_time = 0
        self.rtcm_counter = 0
        self.gpgga_counter = 0
        self.last_quality = 0  # 用于跟踪定位质量变化
        self.position_data = {
            "time": "",
            "latitude": 0.0,
            "longitude": 0.0,
            "altitude": 0.0,
            "quality": 0,
            "satellites": 0,
            "hdop": 0.0,
            "status": "No Fix"
        }
        
        # 定义CSV字段
        self.csv_fields = [
            "Time (Beijing)",
            "Latitude",
            "Longitude",
            "Altitude (m)",
            "Quality",
            "Satellites",
            "HDOP",
            "Status",
            "Fix Type",
            "Speed (km/h)",
            "Course"
        ]
        
        # 设置自动重置
        self.last_rtk_reset = time.time()
        self.rtk_reset_commands = RESET_CONFIG["rtk_reset_commands"]
        self.rtk_reset_interval = RESET_CONFIG["rtk_reset_interval"]
        
        # 初始化组件
        self.setup_mqtt()
        self.setup_serial()
        
        # 注册缓冲区处理器
        self.buffer_manager.register_processor("rtcm", self._process_rtcm)
        self.buffer_manager.register_processor("gpgga", self._process_gpgga)
        
        # 注册重连回调
        self.recovery_manager.register_reconnect_callbacks(
            'mqtt',
            self._mqtt_reconnect,
            success_callback=self._on_mqtt_reconnect_success,
            failure_callback=self._on_mqtt_reconnect_failure
        )
        
        self.recovery_manager.register_reconnect_callbacks(
            'serial',
            self._serial_reconnect,
            success_callback=self._on_serial_reconnect_success,
            failure_callback=self._on_serial_reconnect_failure
        )
        
        # 注册网络状态回调
        self.network_monitor.register_status_callback("mqtt", self._on_mqtt_status_change)
        self.network_monitor.register_status_callback("serial", self._on_serial_status_change)
        
        # 配置Web仪表盘
        self.web_dashboard.set_status_provider(self._get_status_data)
        self.web_dashboard.set_config_updater(self._update_config)
        self.web_dashboard.set_command_executor(self._execute_command)
        
        # 启动监控和Web仪表盘
        self.satellite_monitor.start()
        self.network_monitor.start()
        self.web_dashboard.start()
        
        # 启动处理线程（self.running已在__init__开始处初始化）
        self.processor_thread = threading.Thread(target=self._data_processor, daemon=True)
        self.processor_thread.start()
        
        # 启动自动重置线程
        self.reset_thread = threading.Thread(target=self._auto_reset_task, daemon=True)
        self.reset_thread.start()
        
        self.logger.info("GNSS移动站初始化完成")

    def setup_logging(self):
        """设置日志记录"""
        self.logger = logging.getLogger("rover_station")
        # 强制设置为INFO级别
        self.logger.setLevel(logging.INFO)
        
        # 创建格式化器
        formatter = logging.Formatter(
            fmt=LOG_CONFIG["format"],
            datefmt=LOG_CONFIG["date_format"]
        )
        
        # 添加控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
        
        # 添加文件处理器
        file_handler = logging.FileHandler(LOG_CONFIG["filename"], encoding='utf-8')
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        
        self.logger.info("日志系统初始化完成")

    def setup_mqtt(self):
        """设置MQTT连接"""
        try:
            # 创建MQTT客户端
            client_id = f"{MQTT_CONFIG['client_id']}_{int(time.time())}"
            # 使用兼容1.x版本的回调API
            self.mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id)
            
            # 设置认证信息
            self.mqtt_client.username_pw_set(
                MQTT_CONFIG["username"],
                MQTT_CONFIG["password"]
            )
            
            # 设置回调函数
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_message = self._on_message
            self.mqtt_client.on_disconnect = self._on_disconnect
            
            # 连接到MQTT服务器
            self.mqtt_client.connect(
                MQTT_CONFIG["broker"],
                MQTT_CONFIG["port"],
                MQTT_CONFIG["keepalive"]
            )
            
            # 启动MQTT循环
            self.mqtt_client.loop_start()
            self.logger.info(f"MQTT客户端已连接到 {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
            
        except Exception as e:
            self.logger.error(f"MQTT连接失败: {str(e)}")
            raise

    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        # 更新网络监控状态
        self.network_monitor.update_connection_status("mqtt", rc == 0, f"返回码: {rc}" if rc != 0 else "")
        
        if rc == 0:
            self.logger.info("MQTT连接成功")
            # 订阅基站RTCM数据主题
            client.subscribe(MQTT_CONFIG["base_station_topic"], qos=MQTT_CONFIG["qos"])
            self.logger.info(f"已订阅主题: {MQTT_CONFIG['base_station_topic']}")
        else:
            self.logger.error(f"MQTT连接失败，返回码: {rc}")

    def _on_message(self, client, userdata, msg):
        """MQTT消息接收回调"""
        try:
            # 记录RTCM数据接收时间和计数
            self.last_rtcm_time = time.time()
            self.rtcm_counter += 1
            
            # 更新网络监控状态
            self.network_monitor.update_connection_status("mqtt", True)
            
            # 直接处理原始RTCM数据，不再使用JSON封装
            rtcm_data = msg.payload
            
            # 将详细日志改为DEBUG级别，减少输出
            rtcm_hex = ' '.join([f'{b:02x}' for b in rtcm_data[:20]])
            self.logger.debug(f"解码后RTCM数据前20字节: {rtcm_hex}")
            
            # 检查第一个字节是否为RTCM标识符(0xD3)
            if len(rtcm_data) > 0:
                self.logger.debug(f"RTCM数据第一个字节: 0x{rtcm_data[0]:02x} (应为0xd3)")
            
            # 验证RTCM数据
            if self._is_valid_rtcm(rtcm_data):
                # 使用缓冲区管理器处理RTCM数据
                self.buffer_manager.add_rtcm_data(rtcm_data)
                self.logger.debug(f"有效RTCM数据已加入缓冲区: {len(rtcm_data)} 字节")
            else:
                self.logger.warning(f"接收到无效的RTCM数据，长度: {len(rtcm_data)} 字节")
                
        except Exception as e:
            self.logger.error(f"处理MQTT消息时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调，触发自动重连"""
        # 更新网络监控状态
        self.network_monitor.update_connection_status("mqtt", False, f"返回码: {rc}" if rc != 0 else "")
        
        if rc != 0:
            self.logger.warning(f"MQTT意外断开连接，返回码: {rc}，触发自动重连")
            self.recovery_manager.trigger_reconnect("mqtt")

    def _is_valid_rtcm(self, data) -> bool:
        """验证RTCM数据有效性"""
        try:
            # 检查数据长度
            if len(data) < 3:
                return False
                
            # 检查RTCM3消息标识符 (0xD3)
            if data[0] != 0xD3:
                return False
                
            # 提取消息长度
            msg_length = (data[1] << 8) + data[2]
            
            # 验证数据长度
            if len(data) < msg_length + 6:  # 包括3字节头部和3字节CRC
                return False
                
            # 提取消息类型
            msg_type = ((data[3] & 0xFC) >> 2) | ((data[4] & 0xF0) >> 4)
            
            # 记录RTCM消息类型
            self.logger.debug(f"接收到RTCM消息类型: {msg_type}, 长度: {msg_length} 字节")
            
            return True
            
        except Exception as e:
            self.logger.error(f"RTCM数据验证出错: {str(e)}")
            return False

    def setup_serial(self):
        """设置串口连接"""
        try:
            # 记录串口配置
            self.logger.info(f"串口配置: 端口={SERIAL_CONFIG['port']}, 波特率={SERIAL_CONFIG['baudrate']}, 超时={SERIAL_CONFIG['timeout']}")
            
            # 创建串口连接
            self.serial = serial.Serial(
                port=SERIAL_CONFIG["port"],
                baudrate=SERIAL_CONFIG["baudrate"],
                timeout=SERIAL_CONFIG["timeout"],
                dsrdtr=SERIAL_CONFIG["dsrdtr"],
                rtscts=SERIAL_CONFIG["rtscts"],
                # 添加其他可能需要的参数
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            
            # 检查串口是否打开
            if not self.serial.is_open:
                self.serial.open()
                
            self.logger.info(f"串口已连接到 {SERIAL_CONFIG['port']}, 波特率: {SERIAL_CONFIG['baudrate']}")
            
            # 启动串口读取线程
            self.serial_thread = threading.Thread(target=self._serial_reader, daemon=True)
            self.serial_thread.start()
            
        except Exception as e:
            self.logger.error(f"串口连接失败: {str(e)}")
            raise

    def _serial_reader(self):
        """串口读取线程"""
        self.logger.info("串口读取线程已启动")
        
        # 为NMEA语句重组设置缓冲区
        partial_nmea_buffer = ""
        
        # 定义最小数据累积阈值 - 一个完整的GNGGA语句通常在100字节左右
        min_data_threshold = 200  # 字节，设置较大以确保能捕获完整的NMEA语句
        
        # 定义读取间隔 - 根据20Hz频率调整为40ms (略小于50ms的周期)
        read_interval = 0.04  # 秒
        
        # 最大等待时间，防止数据长时间不到达导致阻塞
        max_wait_time = 0.1  # 秒
        
        try:
            # 更新网络监控状态
            self.network_monitor.update_connection_status("serial", True)
            
            # 防御性检查，确保self.running存在
            if not hasattr(self, 'running'):
                self.running = True
                self.logger.warning("串口读取线程中发现self.running未初始化，已自动初始化")
            
            while getattr(self, 'running', True):  # 使用getattr提供默认值
                if not self.serial or not self.serial.is_open:
                    self.logger.error("串口未连接，尝试重新连接...")
                    self.network_monitor.update_connection_status("serial", False, "串口未连接")
                    self.recovery_manager.trigger_reconnect("serial")
                    time.sleep(1)
                    continue
                
                try:
                    # 实现基于帧的读取策略
                    start_wait_time = time.time()
                    
                    # 等待数据积累或超时
                    while self.serial.in_waiting < min_data_threshold:
                        # 检查是否已经有一些数据可读
                        if self.serial.in_waiting > 0 and time.time() - start_wait_time > max_wait_time:
                            break  # 超过最大等待时间，处理已有数据
                            
                        # 如果没有数据，短暂休眠避免CPU占用过高
                        if self.serial.in_waiting == 0:
                            time.sleep(0.001)  # 1ms
                            
                        # 检查是否达到读取间隔
                        if time.time() - start_wait_time > read_interval:
                            break
                    
                    # 如果有数据可读，进行读取
                    if self.serial.in_waiting > 0:
                        # 读取串口数据
                        data = self.serial.read(self.serial.in_waiting)
                        if data:
                            # 解码ASCII数据
                            try:
                                ascii_data = data.decode('ascii', errors='ignore')
                                
                                # 与部分缓冲区合并，确保跨读取周期的NMEA语句能被完整处理
                                ascii_data = partial_nmea_buffer + ascii_data
                                partial_nmea_buffer = ""  # 清空部分缓冲区
                                
                                # 记录接收到的数据（调试用）
                                self.logger.debug(f"串口接收: {ascii_data[:100]}..." if len(ascii_data) > 100 else f"串口接收: {ascii_data}")
                                
                                # 实现NMEA语句重组和智能处理
                                import re
                                
                                # 查找所有完整的NMEA语句（以$开头，包含校验和*XX结尾）
                                # 使用更精确的模式匹配完整NMEA语句
                                complete_nmea_pattern = r'\$[A-Z]{2,5}[^*$]*\*[0-9A-F]{2}'
                                complete_sentences = re.findall(complete_nmea_pattern, ascii_data)
                                
                                # 处理找到的完整语句
                                gngga_count = 0
                                for sentence in complete_sentences:
                                    if sentence.startswith('$GNGGA'):
                                        gngga_count += 1
                                        # 验证校验和
                                        if self._validate_nmea_checksum(sentence):
                                            # 不再记录每条GNGGA数据，改为在30秒统计中显示
                                            self.logger.debug(f"检测到完整GNGGA数据: {sentence}")
                                            
                                            # 直接将验证通过的GNGGA语句放入队列处理
                                            try:
                                                if not self.data_queue.full():
                                                    self.data_queue.put(("gpgga", sentence), block=False)
                                                    self.last_gpgga_time = time.time()  # 更新最后接收时间
                                                    self.gpgga_counter += 1  # 更新计数器
                                                else:
                                                    self.logger.warning("数据队列已满，丢弃GNGGA数据")
                                            except queue.Full:
                                                self.logger.warning("数据队列已满，丢弃GNGGA数据")
                                        else:
                                            self.logger.debug(f"校验和无效的GNGGA数据: {sentence}")
                                
                                # 查找可能的不完整NMEA语句（以$开头但没有校验和结尾）
                                # 这些将被保存到部分缓冲区，与下次读取的数据合并处理
                                last_dollar_pos = ascii_data.rfind('$')
                                if last_dollar_pos != -1:
                                    # 检查是否是不完整的语句（没有校验和或校验和不完整）
                                    remaining = ascii_data[last_dollar_pos:]
                                    if '*' not in remaining or len(remaining) - remaining.find('*') < 3:
                                        partial_nmea_buffer = remaining
                                        self.logger.debug(f"保存不完整NMEA片段到缓冲区: {partial_nmea_buffer}")
                                
                                # 如果没有找到完整的GNGGA语句，但有GNGGA标识，记录日志
                                if gngga_count == 0 and '$GNGGA' in ascii_data:
                                    # 不再记录每条不完整GNGGA数据，改为在30秒统计中显示
                                    self.logger.debug(f"检测到不完整GNGGA数据")
                                
                                # 使用缓冲区管理器处理NMEA数据
                                self.buffer_manager.add_nmea_data(ascii_data)
                            except Exception as e:
                                self.logger.error(f"解析串口数据时出错: {str(e)}")
                                import traceback
                                self.logger.error(traceback.format_exc())
                    
                    # 处理缓冲区中的消息 - 为20Hz高频率优化，增加处理批量
                    processed = self.buffer_manager.process_messages(max_count=50)  # 增大批处理量
                    if processed > 0:
                        self.logger.debug(f"处理了 {processed} 条消息")
                    
                    # 根据是否有部分缓冲区数据调整休眠时间
                    # 如果有部分数据，使用更短的休眠时间以尽快获取剩余数据
                    if partial_nmea_buffer:
                        time.sleep(0.0005)  # 0.5ms，更快地检查后续数据
                    else:
                        time.sleep(0.001)  # 1ms
                    
                except serial.SerialException as e:
                    self.logger.error(f"串口读取错误: {str(e)}")
                    self.network_monitor.update_connection_status("serial", False, str(e))
                    self.recovery_manager.trigger_reconnect("serial")
                    time.sleep(1)
                    
        except Exception as e:
            self.logger.error(f"串口读取线程异常: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            
    def _process_nmea_buffer(self):
        """处理NMEA缓冲区，提取完整的NMEA语句"""
        # 查找所有完整的NMEA语句
        sentences = []
        start_idx = self.nmea_buffer.find('$')
        
        # 如果缓冲区中没有NMEA语句的开始标记，清空缓冲区
        if start_idx == -1:
            if len(self.nmea_buffer) > 0:
                # 不再记录每次缓冲区操作
                self.nmea_buffer = ""
            return
            
        # 如果开始标记不在缓冲区开头，删除开始标记之前的所有内容
        if start_idx > 0:
            self.nmea_buffer = self.nmea_buffer[start_idx:]
            start_idx = 0
        
        # 循环提取所有完整的NMEA语句
        while start_idx != -1:
            # 查找下一个语句的开始（如果有的话）
            next_start = self.nmea_buffer.find('$', start_idx + 1)
            
            # 在当前语句中查找校验和标记
            asterisk_idx = self.nmea_buffer.find('*', start_idx)
            
            # 如果没有找到校验和标记，或者校验和标记在下一个语句之后，
            # 则当前语句不完整，需要等待更多数据
            if asterisk_idx == -1 or (next_start != -1 and asterisk_idx > next_start):
                break
                
            # 确保校验和后有两个字符（校验和值）
            if asterisk_idx + 3 <= len(self.nmea_buffer):
                # 提取完整的NMEA语句（包括校验和）
                end_idx = asterisk_idx + 3
                sentence = self.nmea_buffer[start_idx:end_idx]
                
                # 验证校验和
                if self._validate_nmea_checksum(sentence):
                    sentences.append(sentence)
                    # 不再记录每条NMEA语句详情
                else:
                    # 校验和无效时仍记录警告
                    self.logger.debug(f"NMEA语句校验和无效: {sentence[:30]}...")
                
                # 如果这是最后一个语句，从缓冲区中移除
                if next_start == -1:
                    self.nmea_buffer = self.nmea_buffer[end_idx:]
                    break
                else:
                    # 否则，移动到下一个语句
                    start_idx = next_start
                    self.nmea_buffer = self.nmea_buffer[end_idx:] if end_idx < next_start else self.nmea_buffer[next_start:]
                    start_idx = 0  # 重置开始索引，因为我们已经更新了缓冲区
            else:
                # 校验和不完整，需要等待更多数据
                break
        
        # 限制缓冲区大小，防止无限增长
        if len(self.nmea_buffer) > BUFFER_SIZE:
            self.logger.warning(f"NMEA缓冲区过大 ({len(self.nmea_buffer)} 字节)，截断至 {BUFFER_SIZE//2} 字节")
            # 保留后半部分，因为前半部分可能包含不完整的数据
            self.nmea_buffer = self.nmea_buffer[-BUFFER_SIZE//2:]
        
        # 处理提取的NMEA语句
        # 不再记录每次处理的NMEA语句数量和类型
        for sentence in sentences:
            
            # 处理GGA语句 (支持GPGGA和GNGGA格式)
            if sentence.startswith('$GPGGA') or sentence.startswith('$GNGGA'):
                # 记录GGA数据接收时间和计数
                self.last_gpgga_time = time.time()
                self.gpgga_counter += 1
                
                # 将GGA数据放入队列
                try:
                    if not self.data_queue.full():
                        self.data_queue.put(("gpgga", sentence), block=False)
                    else:
                        self.logger.warning("数据队列已满，丢弃GGA数据")
                except queue.Full:
                    self.logger.warning("数据队列已满，丢弃GGA数据")
    
    def _validate_nmea_checksum(self, sentence):
        """验证NMEA语句的校验和"""
        try:
            # 分离语句和校验和
            if '*' not in sentence:
                return False
                
            # 确保句子以$开头
            if not sentence.startswith('$'):
                return False
                
            # 提取校验和部分
            parts = sentence.split('*')
            if len(parts) != 2:
                return False
                
            message = parts[0]
            checksum = parts[1]
            
            # 确保校验和至少有两个字符
            if len(checksum) < 2:
                return False
            
            # 计算校验和
            calc_checksum = 0
            for c in message[1:]:  # 跳过$符号
                calc_checksum ^= ord(c)
                
            # 比较校验和（不区分大小写）
            expected = format(calc_checksum, '02X')
            actual = checksum[:2].upper()
            
            if expected != actual:
                self.logger.debug(f"校验和不匹配: 期望 {expected}，实际 {actual}，句子: {sentence}")
                
            return expected == actual
            
        except Exception as e:
            self.logger.error(f"校验和验证错误: {str(e)}")
            return False

    def _data_processor(self):
        """数据处理线程"""
        self.logger.info("数据处理线程已启动")
        
        last_status_time = time.time()
        status_interval = 30  # 每30秒输出一次状态统计信息
        
        try:
            # 防御性检查，确保self.running存在
            if not hasattr(self, 'running'):
                self.running = True
                self.logger.warning("数据处理线程中发现self.running未初始化，已自动初始化")
            
            while getattr(self, 'running', True):  # 使用getattr提供默认值
                try:
                    # 从队列获取数据，设置超时以便定期检查状态
                    # 首先检查是否需要输出状态信息（无论队列是否有数据）
                    current_time = time.time()
                    if current_time - last_status_time >= status_interval:
                        self._log_status()
                        last_status_time = current_time
                    
                    try:
                        # 使用较短的超时时间，确保能及时处理状态检查
                        data_type, data = self.data_queue.get(timeout=0.5)
                    except queue.Empty:
                        # 队列为空，继续下一次循环
                        continue
                    
                    # 处理不同类型的数据
                    if data_type == "rtcm":
                        self.logger.debug(f"处理RTCM数据，长度: {len(data)} 字节")
                        self._process_rtcm(data)
                    elif data_type == "gpgga":
                        self.logger.debug(f"处理GPGGA数据，长度: {len(data)} 字节")
                        self._process_gpgga(data)
                    
                    # 标记任务完成
                    self.data_queue.task_done()
                    
                except Exception as e:
                    self.logger.error(f"数据处理错误: {str(e)}")
                    import traceback
                    self.logger.error(traceback.format_exc())
                    
        except Exception as e:
            self.logger.error(f"数据处理线程异常: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _mqtt_reconnect(self) -> bool:
        """MQTT重连函数"""
        try:
            self.logger.info("尝试MQTT重连...")
            
            # 如果客户端已存在，先停止循环和断开连接
            if self.mqtt_client:
                try:
                    self.mqtt_client.loop_stop()
                    self.mqtt_client.disconnect()
                except:
                    pass
            
            # 重新创建MQTT客户端
            client_id = f"{MQTT_CONFIG['client_id']}_{int(time.time())}"
            self.mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id)
            
            # 设置认证信息
            self.mqtt_client.username_pw_set(
                MQTT_CONFIG["username"],
                MQTT_CONFIG["password"]
            )
            
            # 设置回调函数
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_message = self._on_message
            self.mqtt_client.on_disconnect = self._on_disconnect
            
            # 连接到MQTT服务器
            self.mqtt_client.connect(
                MQTT_CONFIG["broker"],
                MQTT_CONFIG["port"],
                MQTT_CONFIG["keepalive"]
            )
            
            # 启动MQTT循环
            self.mqtt_client.loop_start()
            
            # 等待连接结果
            time.sleep(2)
            
            # 通过网络监控器检查连接状态
            return self.network_monitor.connections["mqtt"]["status"]
            
        except Exception as e:
            self.logger.error(f"MQTT重连失败: {str(e)}")
            return False
    
    def _serial_reconnect(self) -> bool:
        """串口重连函数"""
        try:
            self.logger.info("尝试串口重连...")
            
            # 关闭现有串口
            if self.serial and self.serial.is_open:
                try:
                    self.serial.close()
                except:
                    pass
            
            # 重新创建串口连接
            self.serial = serial.Serial(
                port=SERIAL_CONFIG["port"],
                baudrate=SERIAL_CONFIG["baudrate"],
                timeout=SERIAL_CONFIG["timeout"],
                dsrdtr=SERIAL_CONFIG["dsrdtr"],
                rtscts=SERIAL_CONFIG["rtscts"],
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            
            # 检查串口是否打开
            if not self.serial.is_open:
                self.serial.open()
            
            # 更新网络监控状态
            self.network_monitor.update_connection_status("serial", True)
            
            return True
            
        except Exception as e:
            self.logger.error(f"串口重连失败: {str(e)}")
            self.network_monitor.update_connection_status("serial", False, str(e))
            return False
    
    def _on_mqtt_reconnect_success(self):
        """MQTT重连成功回调"""
        self.logger.info("MQTT重连成功")
        # 可以在这里添加额外的初始化代码
    
    def _on_mqtt_reconnect_failure(self):
        """MQTT重连失败回调"""
        self.logger.error("MQTT重连失败，已达到最大尝试次数")
        # 可以在这里添加失败后的处理代码
    
    def _on_serial_reconnect_success(self):
        """串口重连成功回调"""
        self.logger.info("串口重连成功")
        # 可以在这里添加额外的初始化代码
    
    def _on_serial_reconnect_failure(self):
        """串口重连失败回调"""
        self.logger.error("串口重连失败，已达到最大尝试次数")
        # 可以在这里添加失败后的处理代码
    
    def _on_mqtt_status_change(self, status):
        """MQTT状态变化回调"""
        if not status:
            # MQTT断开连接，尝试重连
            self.logger.warning("MQTT连接断开，触发自动重连")
            self.recovery_manager.trigger_reconnect("mqtt")
    
    def _on_serial_status_change(self, status):
        """串口状态变化回调"""
        if not status:
            # 串口断开连接，尝试重连
            self.logger.warning("串口连接断开，触发自动重连")
            self.recovery_manager.trigger_reconnect("serial")

    def _process_rtcm(self, rtcm_data):
        """处理RTCM数据"""
        try:
            if not self.serial or not self.serial.is_open:
                self.logger.error("串口未连接，无法发送RTCM数据")
                return
                
            # 将RTCM数据写入串口
            bytes_written = self.serial.write(rtcm_data)
            # 使用debug级别记录，减少日志输出
            self.logger.debug(f"RTCM数据已写入串口: {bytes_written} 字节")
            
        except Exception as e:
            self.logger.error(f"处理RTCM数据时出错: {str(e)}")

    def _auto_reset_task(self):
        """自动重置任务，定期重置RTK设备"""
        self.logger.info("自动重置线程已启动")
        
        # 防御性检查，确保self.running存在
        if not hasattr(self, 'running'):
            self.running = True
            self.logger.warning("自动重置线程中发现self.running未初始化，已自动初始化")
        
        while getattr(self, 'running', True):  # 使用getattr提供默认值
            try:
                current_time = time.time()
                
                # 检查是否达到重置间隔
                if current_time - self.last_rtk_reset >= self.rtk_reset_interval:
                    self._reset_rtk_device()
                    self.last_rtk_reset = current_time
                
                # 休眠一段时间
                time.sleep(60)  # 每分钟检查一次
                
            except Exception as e:
                self.logger.error(f"自动重置任务异常: {str(e)}")
                time.sleep(300)  # 出错后等待5分钟再继续
    
    def _reset_rtk_device(self):
        """重置RTK设备"""
        if not self.serial or not self.serial.is_open:
            self.logger.error("串口未连接，无法重置RTK设备")
            return
        
        self.logger.info("执行RTK设备重置...")
        
        for cmd in self.rtk_reset_commands:
            try:
                self.serial.write(cmd)
                self.logger.info(f"发送RTK重置命令: {cmd}")
                time.sleep(1)  # 等待命令处理
            except Exception as e:
                self.logger.error(f"发送RTK重置命令时出错: {str(e)}")
    
    def _get_status_data(self):
        """获取状态数据，用于Web仪表盘"""
        try:
            # 获取各模块的状态数据
            satellite_stats = self.satellite_monitor.get_statistics()
            network_stats = self.network_monitor.get_statistics()
            buffer_stats = self.buffer_manager.get_statistics()
            
            # 构建状态数据
            status_data = {
                "system": {
                    "uptime": time.time() - self.start_time,
                    "position": {
                        "latitude": self.position_data["latitude"],
                        "longitude": self.position_data["longitude"],
                        "altitude": self.position_data["altitude"]
                    },
                    "status": self.position_data["status"],
                    "time": self.position_data["time"]
                },
                "satellite": satellite_stats,
                "network": network_stats,
                "buffer": buffer_stats
            }
            
            # 添加TCP服务状态
            if hasattr(self, 'tcp_server') and self.tcp_server:
                status_data['tcp_server'] = self.tcp_server.get_status()
            else:
                status_data['tcp_server'] = {"enabled": False}
            
            # 添加平滑处理状态
            if hasattr(self, 'smoother') and self.smoother:
                status_data['smoothing'] = {
                    "enabled": True,
                    "window_size": len(self.smoothing_window) if self.smoothing_window else 0,
                    "window_capacity": self.smoothing_window.maxlen if self.smoothing_window else 0,
                    "plane_threshold_mm": SMOOTHING_CONFIG.get('plane_threshold_mm', 3.0),
                    "height_threshold_mm": SMOOTHING_CONFIG.get('height_threshold_mm', 5.0)
                }
            else:
                status_data['smoothing'] = {"enabled": False}
            
            return status_data
        except Exception as e:
            self.logger.error(f"获取状态数据时出错: {str(e)}")
            return {"error": str(e)}
    
    def _update_config(self, config_data):
        """更新配置，用于Web仪表盘"""
        try:
            if config_data is None:
                # 返回当前配置
                return {
                    "data_retention_days": FILE_MANAGER_CONFIG["data_retention_days"],
                    "csv_split_interval": FILE_MANAGER_CONFIG["csv_split_interval"],
                    "auto_compress": FILE_MANAGER_CONFIG["auto_compress"]
                }
            
            # 更新文件管理器配置
            if "data_retention_days" in config_data:
                FILE_MANAGER_CONFIG["data_retention_days"] = config_data["data_retention_days"]
            
            if "csv_split_interval" in config_data:
                FILE_MANAGER_CONFIG["csv_split_interval"] = config_data["csv_split_interval"]
            
            if "auto_compress" in config_data:
                FILE_MANAGER_CONFIG["auto_compress"] = config_data["auto_compress"]
            
            # 应用配置到文件管理器
            self.file_manager.config.update(FILE_MANAGER_CONFIG)
            
            self.logger.info(f"配置已更新: {config_data}")
            return {"success": True}
        except Exception as e:
            self.logger.error(f"更新配置时出错: {str(e)}")
            return {"error": str(e)}
    
    def _execute_command(self, command_data):
        """执行命令，用于Web仪表盘"""
        try:
            command = command_data.get("command", "")
            
            if command == "restart":
                # 重启服务
                self.logger.info("执行重启命令")
                threading.Thread(target=self._restart_service, daemon=True).start()
                return {"success": True, "message": "服务正在重启"}
            
            elif command == "reset_rtk":
                # 重置RTK设备
                self._reset_rtk_device()
                return {"success": True, "message": "RTK设备已重置"}
            
            elif command == "clear_buffer":
                # 清空缓冲区
                self.buffer_manager.serial_buffer.clear()
                self.buffer_manager.rtcm_buffer.clear()
                self.buffer_manager.nmea_buffer = ""
                self.buffer_manager.message_queue.clear()
                return {"success": True, "message": "缓冲区已清空"}
            
            else:
                return {"error": f"未知命令: {command}"}
        except Exception as e:
            self.logger.error(f"执行命令时出错: {str(e)}")
            return {"error": str(e)}
    
    def _restart_service(self):
        """重启服务"""
        try:
            self.logger.info("准备重启服务...")
            time.sleep(1)
            
            # 清理资源
            self.cleanup()
            
            # 等待资源释放
            time.sleep(2)
            
            # 重新创建实例
            new_instance = RoverStation()
            new_instance.run()
            
        except Exception as e:
            self.logger.error(f"重启服务时出错: {str(e)}")

    def _init_smoothing(self):
        """初始化平滑处理器"""
        try:
            if SMOOTHING_CONFIG.get('enabled', False):
                self.smoother = MillimeterPrecisionSmoother(
                    k_neighbors=SMOOTHING_CONFIG.get('k_neighbors', 30),
                    h_factor=SMOOTHING_CONFIG.get('h_factor', 2.5),
                    polynomial_order=SMOOTHING_CONFIG.get('polynomial_order', 2),
                    logger=self.logger
                )
                self.smoothing_window = deque(maxlen=SMOOTHING_CONFIG.get('window_size', 60))
                self.logger.info("平滑处理器已初始化")
            else:
                self.smoother = None
                self.smoothing_window = None
                self.logger.info("平滑处理器未启用")
        except Exception as e:
            self.logger.error(f"初始化平滑处理器时出错: {str(e)}")
            self.smoother = None
            self.smoothing_window = None
    
    def _init_tcp_service(self):
        """初始化TCP服务"""
        try:
            if TCP_SERVER_CONFIG.get('enabled', False):
                server_address = (TCP_SERVER_CONFIG.get('host', '0.0.0.0'), 
                                TCP_SERVER_CONFIG.get('port', 9999))
                self.tcp_server = TCPServer(server_address, self.logger, TCP_SERVER_CONFIG)
                self.tcp_server_thread = self.tcp_server.start()
                self.logger.info(f"TCP服务已启动，监听地址: {server_address}")
            else:
                self.tcp_server = None
                self.logger.info("TCP服务未启用")
        except Exception as e:
            self.logger.error(f"初始化TCP服务时出错: {str(e)}")
            self.tcp_server = None

    def _process_gpgga(self, gpgga_data):
        """处理GPGGA/GNGGA数据"""
        try:
            self.logger.debug(f"开始处理GGA数据: {gpgga_data}")
            
            # 解析GPGGA/GNGGA数据
            if not self._parse_gpgga(gpgga_data):
                self.logger.warning(f"GGA数据解析失败: {gpgga_data}")
                return
                
            # 发布位置数据
            self._publish_position()
            
            # 保存到CSV文件并发送到TCP服务
            self._process_and_distribute_data()
            
        except Exception as e:
            self.logger.error(f"处理GGA数据时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _parse_gpgga(self, gpgga) -> bool:
        """解析GPGGA/GNGGA数据，更新卫星监控状态"""
        try:
            # 注意：校验和验证已经在_process_nmea_buffer中完成
            # 这里只需要进行格式验证和数据提取
                
            # 分割字段
            parts = gpgga.split(',')
            
            # GNGGA格式通常有15个字段
            # $GNGGA,time,lat,N/S,lon,E/W,quality,numSV,HDOP,alt,M,sep,M,age,refID*cs
            if len(parts) < 15:
                self.logger.debug(f"GPGGA字段不足: {len(parts)}/15")
                return False

            # 提取并验证字段
            time_str = parts[1].strip()
            lat_str = parts[2].strip()
            lat_dir = parts[3].strip()
            lon_str = parts[4].strip()
            lon_dir = parts[5].strip()
            quality = int(parts[6]) if parts[6].strip() else 0
            satellites = int(parts[7]) if parts[7].strip() else 0
            hdop = float(parts[8]) if parts[8].strip() else 0.0
            altitude = float(parts[9]) if parts[9].strip() else 0.0

            # 检查坐标是否有效
            if not lat_str or not lon_str:
                self.logger.debug("无效的坐标数据")
                return False

            # 转换坐标
            lat = float(lat_str)
            lat_deg = int(lat / 100)
            lat_min = lat - lat_deg * 100
            latitude = lat_deg + lat_min / 60

            lon = float(lon_str)
            lon_deg = int(lon / 100)
            lon_min = lon - lon_deg * 100
            longitude = lon_deg + lon_min / 60

            if lat_dir == 'S':
                latitude = -latitude
            if lon_dir == 'W':
                longitude = -longitude

            # 更新位置数据
            beijing_time = self._convert_to_beijing_time(time_str)
            status = self._get_quality_description(quality)
            
            self.position_data.update({
                "time": beijing_time,
                "latitude": round(latitude, 8),
                "longitude": round(longitude, 8),
                "altitude": round(altitude, 2),
                "quality": quality,
                "satellites": satellites,
                "hdop": round(hdop, 2),
                "status": status
            })
            
            # 更新卫星监控
            self.satellite_monitor.update_satellite_count(
                satellites,
                quality
            )
            
            # 记录位置信息
            if quality >= 4:  # RTK固定解或浮点解
                self.logger.info(f"\n=== 高精度GNSS定位 ({beijing_time}) ===")
                self.logger.info(f"定位状态: {status}")
                self.logger.info(f"坐标: {latitude:.8f}°N, {longitude:.8f}°E")
                self.logger.info(f"海拔: {altitude:.2f}m")
                self.logger.info(f"卫星数: {satellites}颗")
                self.logger.info(f"HDOP: {hdop:.1f}")
            else:
                pass  # 不再记录每次GNSS定位的详细信息，只在状态日志中显示
            
            return True
            
        except Exception as e:
            self.logger.error(f"GPGGA解析错误: {str(e)}")
            return False

    def _get_quality_description(self, quality):
        """获取RTK状态描述"""
        status_map = {
            0: "无定位",
            1: "单点定位",
            2: "差分定位",
            4: "RTK固定解",
            5: "RTK浮点解"
        }
        return status_map.get(quality, f"未知状态({quality})")

    def _convert_to_beijing_time(self, gps_time):
        """将GPS时间转换为北京时间"""
        try:
            if not gps_time or len(gps_time) < 6:
                return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            # 解析GPS时间 (HHMMSS.SS)
            hours = int(gps_time[:2])
            minutes = int(gps_time[2:4])
            seconds = float(gps_time[4:])

            # 获取当前UTC时间
            current_utc = datetime.utcnow()
            
            # 创建GPS时间的datetime对象（使用当前日期）
            gps_datetime = current_utc.replace(
                hour=hours,
                minute=minutes,
                second=int(seconds),
                microsecond=int((seconds % 1) * 1000000)
            )

            # 转换为北京时间（UTC+8）
            beijing_time = gps_datetime + timedelta(hours=8)

            # 处理日期变更
            if beijing_time.day != current_utc.day:
                # 如果转换后的北京时间和UTC时间不是同一天，需要调整日期
                if hours >= 16:  # UTC时间在16:00之后，北京时间应该是第二天
                    beijing_time = beijing_time + timedelta(days=1)
                elif hours < 16:  # UTC时间在16:00之前，北京时间应该是当天
                    beijing_time = beijing_time - timedelta(days=1)

            # 返回格式化的时间字符串，精确到毫秒
            return beijing_time.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        except Exception as e:
            self.logger.error(f"时间转换错误: {str(e)}")
            # 发生错误时返回当前北京时间
            return (datetime.now() + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

    def _publish_position(self):
        """发布位置数据到MQTT"""
        try:
            # 创建要发布的数据
            mqtt_data = {
                "timestamp": self.position_data["time"],
                "latitude": self.position_data["latitude"],
                "longitude": self.position_data["longitude"],
                "altitude": self.position_data["altitude"],
                "quality": self.position_data["quality"],
                "satellites": self.position_data["satellites"],
                "hdop": self.position_data["hdop"],
                "status": self.position_data["status"]
            }
            
            # 发布到MQTT
            self.mqtt_client.publish(
                MQTT_CONFIG["topic"],
                json.dumps(mqtt_data),
                qos=MQTT_CONFIG["qos"]
            )
            
            # 不再记录每次MQTT发布的日志
            
        except Exception as e:
            self.logger.error(f"发布位置数据时出错: {str(e)}")

    def _process_and_distribute_data(self):
        """处理数据并分发到CSV和TCP"""
        try:
            # 创建原始数据副本
            final_data = self.position_data.copy()
            is_smoothed = False
            
            # 应用平滑处理（如果启用）- 只有当定位质量为4（RTK固定解）时才进行平滑
            if self.smoother and self.smoothing_window is not None and self.position_data['quality'] == 4:
                # 检查是否需要清空窗口
                if hasattr(self, 'last_quality') and self.last_quality != 4:
                    # 质量从非RTK固定解变为RTK固定解，清空窗口
                    self.smoothing_window.clear()
                    self.logger.info("定位质量变为RTK固定解，清空平滑窗口重新收集高质量数据")
                
                # 添加到滑动窗口
                point_data = {
                    'lon': self.position_data['longitude'],
                    'lat': self.position_data['latitude'],
                    'alt': self.position_data['altitude']
                }
                self.smoothing_window.append(point_data)
                
                # 记录当前窗口填充状态
                if len(self.smoothing_window) < self.smoothing_window.maxlen:
                    self.logger.debug(f"RTK固定解点累计中: {len(self.smoothing_window)}/{self.smoothing_window.maxlen}")
                
                # 当窗口填满后开始平滑处理
                if len(self.smoothing_window) == self.smoothing_window.maxlen:
                    try:
                        # 转换为列表并进行平滑
                        window_list = list(self.smoothing_window)
                        smoothed_result = self.smoother.smooth_points(window_list)
                        
                        # 获取最新点的平滑结果
                        latest_smoothed = smoothed_result[-1]
                        
                        # 获取精度信息
                        plane_accuracy_mm = latest_smoothed.get('plane_accuracy_mm', float('inf'))
                        height_accuracy_mm = latest_smoothed.get('height_accuracy_mm', float('inf'))
                        
                        # 阈值判断
                        plane_threshold = SMOOTHING_CONFIG.get('plane_threshold_mm', 3.0)
                        height_threshold = SMOOTHING_CONFIG.get('height_threshold_mm', 5.0)
                        
                        if plane_accuracy_mm <= plane_threshold and height_accuracy_mm <= height_threshold:
                            # 精度达标，使用平滑结果，但保留原始时间戳
                            final_data['longitude'] = latest_smoothed['lon']
                            final_data['latitude'] = latest_smoothed['lat']
                            final_data['altitude'] = latest_smoothed['alt']
                            is_smoothed = True
                            self.logger.debug(f"使用平滑数据输出 (平面精度: {plane_accuracy_mm:.2f}mm, 高程精度: {height_accuracy_mm:.2f}mm)")
                        else:
                            # 精度不达标，使用原始数据
                            self.logger.debug(f"使用原始数据输出 (平面精度: {plane_accuracy_mm:.2f}mm, 高程精度: {height_accuracy_mm:.2f}mm)")
                    except Exception as e:
                        self.logger.error(f"平滑处理失败: {str(e)}")
                        import traceback
                        self.logger.debug(traceback.format_exc())
            elif self.smoother and self.position_data['quality'] != 4:
                # 如果有平滑器但不是RTK固定解，记录日志
                self.logger.debug(f"当前定位质量 {self.position_data['quality']} ({self._get_fix_type(self.position_data['quality'])})，不进行平滑处理")
                
                # 如果之前是RTK固定解，现在不是，则清空窗口
                if hasattr(self, 'last_quality') and self.last_quality == 4:
                    self.smoothing_window.clear()
                    self.logger.info("定位质量从RTK固定解变为其他状态，清空平滑窗口")
            
            # 1. 发送到TCP服务
            if hasattr(self, 'tcp_server') and self.tcp_server and self.tcp_server.running:
                try:
                    # 创建TCP数据包
                    tcp_data = {
                        "timestamp": final_data["time"],
                        "latitude": final_data["latitude"],
                        "longitude": final_data["longitude"],
                        "altitude": final_data["altitude"],
                        "quality": final_data["quality"],
                        "satellites": final_data["satellites"],
                        "hdop": final_data["hdop"],
                        "status": final_data["status"],
                        "is_smoothed": is_smoothed
                    }
                    
                    # 增强错误处理：使用重试机制
                    max_retries = 3
                    retry_count = 0
                    retry_delay = 0.01  # 10ms
                    
                    while retry_count < max_retries:
                        try:
                            # 避免队列满时阻塞
                            if not self.tcp_server.data_queue.full():
                                self.tcp_server.data_queue.put(tcp_data, block=False)
                                break  # 成功发送，退出重试循环
                            else:
                                # 如果队列满，尝试清理旧数据
                                if retry_count == 0:  # 只在第一次重试时清理
                                    try:
                                        # 尝试从队列中移除最早的数据点
                                        self.tcp_server.data_queue.get_nowait()
                                        self.logger.debug("队列满，已移除最早的数据点")
                                    except queue.Empty:
                                        pass  # 队列可能已经被其他线程清空
                                
                                retry_count += 1
                                if retry_count < max_retries:
                                    time.sleep(retry_delay * (2 ** retry_count))  # 指数退避策略
                                else:
                                    self.logger.warning(f"TCP发送队列持续满载，放弃数据点后继续")
                        except Exception as e:
                            retry_count += 1
                            if retry_count >= max_retries:
                                raise  # 重新抛出异常，由外层处理
                            time.sleep(retry_delay * (2 ** retry_count))
                except Exception as e:
                    self.logger.error(f"发送数据到TCP服务失败: {str(e)}")
                    import traceback
                    self.logger.debug(traceback.format_exc())
                    
                    # 如果发送失败，检查TCP服务状态并尝试恢复
                    if not self.tcp_server.running:
                        self.logger.warning("TCP服务已停止，尝试重启...")
                        try:
                            # 尝试重启 TCP 服务
                            self._init_tcp_service()
                            if self.tcp_server and self.tcp_server.running:
                                self.logger.info("TCP服务重启成功")
                        except Exception as restart_error:
                            self.logger.error(f"TCP服务重启失败: {str(restart_error)}")
            
            # 2. 保存到CSV文件
            self._save_to_csv(final_data, is_smoothed)
            
            # 记录当前质量状态用于下次比较
            self.last_quality = self.position_data['quality']
            
        except Exception as e:
            self.logger.error(f"处理和分发数据时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
    
    def _save_to_csv(self, data, is_smoothed=False):
        """保存位置数据到CSV文件"""
        try:
            # 准备CSV数据
            csv_data = {
                "Time (Beijing)": data["time"],
                "Latitude": str(data["latitude"]),
                "Longitude": str(data["longitude"]),
                "Altitude (m)": str(data["altitude"]),
                "Quality": str(data["quality"]),
                "Satellites": str(data["satellites"]),
                "HDOP": str(data["hdop"]),
                "Status": data["status"],
                "Fix Type": self._get_fix_type(data["quality"]),
                "Speed (km/h)": "",  # 暂时没有速度数据
                "Course": ""         # 暂时没有方向数据
            }
            
            # 添加平滑标记（可选）
            if is_smoothed:
                csv_data["Smoothed"] = "Yes"
            
            # 使用文件管理器写入数据
            self.file_manager.write_data(csv_data, self.csv_fields)
            
        except Exception as e:
            self.logger.error(f"保存CSV数据时出错: {str(e)}")

    def _get_fix_type(self, quality):
        """获取定位类型的详细描述"""
        fix_types = {
            0: "无定位",
            1: "单点定位",
            2: "差分定位",
            4: "RTK固定解",
            5: "RTK浮点解",
            6: "惯导定位"
        }
        return fix_types.get(quality, f"未知类型({quality})")

    def _log_status(self):
        """增强状态日志，添加监控信息"""
        current_time = time.time()
        rtcm_age = current_time - self.last_rtcm_time if self.last_rtcm_time > 0 else float('inf')
        # GGA数据可能是GPGGA或GNGGA格式
        gga_age = current_time - self.last_gpgga_time if self.last_gpgga_time > 0 else float('inf')
        
        # 计算30秒内的数据接收速率
        elapsed_time = min(30, current_time - (current_time - 30))
        gga_rate = self.gpgga_counter / elapsed_time if elapsed_time > 0 else 0
        
        self.logger.info("\n=== 系统状态统计 (30秒) ===")
        self.logger.info(f"队列状态: {self.data_queue.qsize()}/{MAX_QUEUE_SIZE}")
        self.logger.info(f"RTCM数据: {self.rtcm_counter}条 (最后接收: {rtcm_age:.1f}秒前)")
        self.logger.info(f"GGA数据: {self.gpgga_counter}条 (接收频率: {gga_rate:.2f}Hz)")
        
        if self.position_data["quality"] > 0:
            self.logger.info(f"当前位置: {self.position_data['latitude']:.8f}°N, {self.position_data['longitude']:.8f}°E")
            self.logger.info(f"定位状态: {self.position_data['status']} (卫星: {self.position_data['satellites']}颗, HDOP: {self.position_data['hdop']})")
        
        # 获取卫星和网络统计信息
        sat_stats = self.satellite_monitor.get_statistics()
        net_stats = self.network_monitor.get_statistics()
        buffer_stats = self.buffer_manager.get_statistics()
        
        # 记录监控统计信息
        self.logger.info("\n=== 监控统计信息 ===")
        
        # 卫星信息
        self.logger.info(f"卫星数量: 当前 {sat_stats['satellite_count']['current']}颗, "
                         f"最大 {sat_stats['satellite_count']['max']}颗, "
                         f"最近平均 {sat_stats['satellite_count']['avg_recent']:.1f}颗")
        
        # RTK质量信息
        rtk_ratio = sat_stats['quality']['rtk_ratio']
        self.logger.info(f"RTK固定解比例: {rtk_ratio:.1%}")
        
        # 定位质量分布
        quality_stats = sat_stats['quality']['stats']
        total = quality_stats['total']
        if total > 0:
            self.logger.info(f"定位质量分布: "
                            f"无定位 {quality_stats['no_fix']/total:.1%}, "
                            f"单点 {quality_stats['single_point']/total:.1%}, "
                            f"差分 {quality_stats['dgps']/total:.1%}, "
                            f"RTK固定 {quality_stats['rtk_fixed']/total:.1%}, "
                            f"RTK浮点 {quality_stats['rtk_float']/total:.1%}")
        
        # 网络状态信息
        mqtt_status = "已连接" if net_stats['mqtt']['status'] else "已断开"
        serial_status = "已连接" if net_stats['serial']['status'] else "已断开"
        internet_status = "已连接" if net_stats['internet']['status'] else "已断开"
        
        self.logger.info(f"网络状态: MQTT {mqtt_status}, 串口 {serial_status}, 互联网 {internet_status}")
        self.logger.info(f"MQTT重连次数: {net_stats['mqtt']['reconnect_count']}, "
                         f"串口重连次数: {net_stats['serial']['reconnect_count']}")
        
        # 缓冲区信息
        self.logger.info(f"缓冲区状态: 串口 {buffer_stats['serial_buffer_size']}/{buffer_stats['serial_buffer_capacity']} ({buffer_stats['serial_buffer_size']/buffer_stats['serial_buffer_capacity']*100:.1f}%), "
                         f"RTCM {buffer_stats['rtcm_buffer_size']}/{buffer_stats['rtcm_buffer_capacity']} ({buffer_stats['rtcm_buffer_size']/buffer_stats['rtcm_buffer_capacity']*100:.1f}%), "
                         f"队列 {buffer_stats['queue_size']}/{buffer_stats['queue_capacity']} ({buffer_stats['queue_size']/buffer_stats['queue_capacity']*100:.1f}%)")
        
        # 缓冲区处理统计
        self.logger.info(f"处理统计: RTCM消息 {buffer_stats['rtcm_messages_received']}条, "
                         f"NMEA语句 {buffer_stats['nmea_sentences_parsed']}条, "
                         f"队列峰值 {buffer_stats['queue_high_water_mark']}")
        
        # 重置缓冲区统计
        self.buffer_manager.reset_statistics()
        
        # 检查数据接收是否正常
        if rtcm_age > 10:
            self.logger.warning(f"RTCM数据接收异常，已 {rtcm_age:.1f} 秒未收到数据")
        if gga_age > 5:
            self.logger.warning(f"GGA数据接收异常，已 {gga_age:.1f} 秒未收到数据")
            
        # 重置计数器，准备下一个统计周期
        self.rtcm_counter = 0
        self.gpgga_counter = 0
        
        # 输出一个明显的分隔线，让监控信息更加醒目
        self.logger.info("=" * 50)

    def run(self):
        """运行移动站"""
        self.logger.info("GNSS移动站开始运行...")
        
        try:
            # 主循环
            while True:
                try:
                    # 主线程只负责保持程序运行和处理用户输入
                    time.sleep(1)
                except KeyboardInterrupt:
                    self.logger.info("接收到退出信号，正在关闭...")
                    break
                    
        except Exception as e:
            self.logger.error(f"运行时错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
        finally:
            self.cleanup()

    def cleanup(self):
        """清理资源"""
        self.logger.info("正在清理资源...")
        
        # 停止线程
        self.running = False
        
        # 停止监控模块
        self.satellite_monitor.stop()
        self.network_monitor.stop()
        
        # 停止Web仪表盘
        self.web_dashboard.stop()
        
        # 关闭TCP服务
        if hasattr(self, 'tcp_server') and self.tcp_server:
            try:
                self.tcp_server.stop()
                self.logger.info("TCP服务已关闭")
            except Exception as e:
                self.logger.error(f"关闭TCP服务时出错: {str(e)}")
        
        # 关闭串口
        if self.serial and self.serial.is_open:
            try:
                self.serial.close()
                self.logger.info("串口已关闭")
            except Exception as e:
                self.logger.error(f"关闭串口时出错: {str(e)}")
        
        # 关闭MQTT连接
        if self.mqtt_client:
            try:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
                self.logger.info("MQTT连接已关闭")
            except Exception as e:
                self.logger.error(f"关闭MQTT连接时出错: {str(e)}")
        
        # 文件管理器不需要显式停止
        
        self.logger.info("GNSS移动站已关闭")


if __name__ == "__main__":
    # 创建并运行移动站
    rover = RoverStation()
    rover.run()
