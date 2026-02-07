#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GNSS数据采集与处理系统 - Ntrip客户端模块

该模块实现了GNSS数据的采集、处理和发布功能：
1. 通过串口接收RTK设备的NMEA数据
2. 连接NTRIP服务器获取差分数据
3. 通过MQTT协议发布处理后的位置数据
4. 将数据保存到本地CSV文件

作者: Pyc
版本: 3.0
日期: 2025-08-13
"""

import logging
import socket
import base64
import serial
import pynmea2
import datetime
import time
import paho.mqtt.client as mqtt
import json
import csv
import sys
import os
import platform
from datetime import datetime, timedelta
from file_manager import FileManager
# 导入配置文件
from Config_Ntrip import (MQTT_CONFIG, NTRIP_CONFIG, SERIAL_CONFIG,
                          LOG_CONFIG, CSV_CONFIG, LOG_DIR, DATA_DIR, SAMPLING_RATE,
                          LOG_DATE_DIR)  # 添加LOG_DATE_DIR导入
# 导入网络管理器和错误日志记录器
from network_manager import network_manager, ConnectionEvent
from error_logger import ErrorLogger

class GNSSNetClient:
    """
    GNSS网络客户端类
    
    负责管理GNSS数据的采集、处理和发布，包括：
    - 串口通信管理
    - NTRIP服务器连接
    - MQTT消息发布
    - 数据处理和存储
    """
    
    def __init__(self):
        """初始化GNSS网络客户端"""
        self.module_name = 'ntrip'  # 修改模块名为ntrip
        
        # 设置日志记录器
        self.logger = self._setup_logger()
        self.logger.info("Ntrip Net Client initialized")
        
        # 初始化错误日志记录器
        self.error_logger = ErrorLogger(self.module_name)
        self.logger.info("Error logger initialized")
        
        # 系统信息记录
        self._log_system_info()
        
        try:
            # 初始化文件管理器
            self.file_manager = FileManager(self.module_name)
            self.logger.info("文件管理器初始化成功")
            
            # 检查目录权限
            self._check_directory_permissions()
            
        except Exception as e:
            error_msg = f"文件管理器初始化失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("file_manager_init", error_msg)
            raise

        # 初始化连接相关属性
        self.ntrip_client = None
        self.mqtt_client = None
        self.RTK = None
        self.ntrip_initialized = False
        self.last_wait_log = time.time()
        self.last_ntrip_reconnect = 0
        self.last_mqtt_reconnect = 0
        self.last_file_check = time.time()
        
        # 初始化数据处理相关属性
        self.last_data = None
        self.last_data_time = None
        self.device_rate = 1.0  # 默认设备频率
        self.interpolation_enabled = False
        self.next_interpolation_time = 0
        
        # 添加CSV写入统计
        self.csv_write_count = 0
        self.csv_write_success = 0
        self.csv_write_fail = 0
        self.mqtt_publish_count = 0
        self.last_csv_log_time = time.time()
        self.csv_log_interval = 60  # 每60秒记录一次CSV写入统计
        
        # 添加数据修复统计
        self.last_data_repaired = False
        self.last_repair_type = []
        self.repaired_data_count = 0
        
        # 添加卫星数量监控
        self.satellites_history = []  # 存储最近的卫星数量记录
        self.max_history_size = 10    # 历史记录最大长度
        self.satellite_check_interval = 300  # 每5分钟检查一次卫星数量趋势
        self.last_satellite_check = time.time()
        self.satellite_threshold = 0.7  # 如果卫星数量下降到最大值的70%以下，触发警告
        self.max_satellites_seen = 0    # 记录观察到的最大卫星数
        self.start_time = time.time()   # 记录程序启动时间
        self.runtime_threshold = 1800   # 运行30分钟后才开始检测卫星数量下降
        
        # 添加资源管理
        self.resource_check_interval = 300  # 每5分钟检查一次资源使用情况
        self.last_resource_check = time.time()
        self.mqtt_inflight_messages = 0  # 正在传输中的MQTT消息数量
        self.max_inflight_messages = 100  # 最大允许的未确认消息数
        self.mqtt_message_queue = []     # MQTT消息队列，用于限制消息发布速率
        
        # 添加RTK设备状态重置
        self.rtk_reset_interval = 3600 * 8  # 每8小时重置一次RTK设备
        self.last_rtk_reset = time.time()
        self.rtk_reset_commands = [
            b"$PMTK104*37\r\n",  # 全冷启动命令
            b"$PMTK101*32\r\n",  # 热启动命令
            b"$PMTK000*32\r\n"   # 系统重置命令
        ]
        self.current_rtk_command_index = 0
        
        # 添加差分数据缓存管理
        self.diff_data_buffer = b""
        self.last_diff_data_time = time.time()
        self.diff_data_timeout = 10  # 差分数据超时时间（秒）
        
        # 添加网络管理器集成
        self._setup_network_manager()
        
        # 日志目录信息
        self.logger.info(f"日志目录: {LOG_DIR}")
        self.logger.info(f"日期子目录: {LOG_DATE_DIR}")
        self.logger.info(f"数据目录: {DATA_DIR}")
        self.logger.info(f"基础目录: {self.file_manager.base_dir}")
        self.logger.info(f"压缩目录: {self.file_manager.zip_dir}")
        self.logger.info(f"今日数据目录: {self.file_manager.data_dir}")
        self.logger.info(f"今日压缩目录: {self.file_manager.zip_dir}")

    def _check_directory_permissions(self):
        """检查目录权限"""
        # 检查目录是否存在
        directories = [
            LOG_DIR,
            DATA_DIR,
            LOG_DATE_DIR,
            self.file_manager.base_dir,  # 基础数据目录
            self.file_manager.zip_dir,   # 基础压缩目录
            self.file_manager.data_dir,  # 今日数据目录
            self.file_manager.zip_dir    # 今日压缩目录
        ]
        
        for directory in directories:
            if not os.path.exists(directory):
                try:
                    os.makedirs(directory, exist_ok=True)
                    self.logger.info(f"创建目录: {directory}")
                except Exception as e:
                    self.logger.error(f"创建目录失败: {directory}, 错误: {e}")
                    raise
        
        # 检查写入权限
        for directory in directories:
            if not os.access(directory, os.W_OK):
                self.logger.error(f"目录没有写入权限: {directory}")
                raise PermissionError(f"目录没有写入权限: {directory}")
            
        self.logger.info("目录权限检查通过")

    def _setup_logger(self):
        """设置日志记录器"""
        # 使用根日志记录器，避免显示模块名称
        logger = logging.getLogger()
        
        # 清除所有现有处理器
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            
        # 设置日志级别
        logger.setLevel(getattr(logging, LOG_CONFIG["level"]))
        
        # 确保日志目录存在
        os.makedirs(LOG_DATE_DIR, exist_ok=True)
            
        # 日志文件路径
        timestamp = datetime.now().strftime('%H%M%S')
        log_file = os.path.join(LOG_DATE_DIR, f'ntrip_net_{timestamp}.log')
        
        # 文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(getattr(logging, LOG_CONFIG["level"]))
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, LOG_CONFIG["level"]))
        
        # 格式化器
        formatter = logging.Formatter(
            LOG_CONFIG["format"],
            datefmt=LOG_CONFIG["date_format"]
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # 添加处理器
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        # 禁用其他模块的日志传播，避免重复日志
        for name in logging.root.manager.loggerDict:
            logging.getLogger(name).propagate = False
        
        # 记录日志文件路径
        logger.info(f"日志文件路径: {log_file}")
        
        return logger

    def _log_system_info(self):
        """记录系统信息"""
        self.logger.info("系统信息：")
        self.logger.info(f"    - 操作系统: {platform.system()}")
        self.logger.info(f"    - 当前工作目录: {os.getcwd()}")
        self.logger.info(f"    - 用户目录: {os.path.expanduser('~')}")
        self.logger.info(f"    - 脚本路径: {os.path.abspath(__file__)}")

    def on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.logger.info("成功连接到MQTT服务器")
            
            # 订阅断开旧会话消息主题
            disconnect_topic = f"{MQTT_CONFIG['topic']}/disconnect"
            self.mqtt_client.subscribe(disconnect_topic, qos=1)
            self.mqtt_client.message_callback_add(disconnect_topic, self._on_disconnect_message)
            
            # 发布在线状态
            status_topic = f"{MQTT_CONFIG['topic']}/status"
            status_payload = json.dumps({
                "status": "online",
                "client_id": MQTT_CONFIG["client_id"],
                "timestamp": time.time(),
                "module": self.module_name
            })
            
            self.mqtt_client.publish(
                status_topic,
                status_payload,
                qos=1,
                retain=True
            )
        else:
            error_msg = f"MQTT连接失败，返回码: {rc}"
            self.logger.error(error_msg)
            self.error_logger.log_error("mqtt_connect", error_msg)

    def _on_disconnect_message(self, client, userdata, message):
        """处理断开旧会话消息"""
        try:
            payload = json.loads(message.payload.decode())
            if payload.get("action") == "disconnect_old_session" and payload.get("client_id") == MQTT_CONFIG["client_id"]:
                # 如果收到的是针对当前客户端ID的断开消息，且不是自己发的
                timestamp = payload.get("timestamp", 0)
                current_time = time.time()
                
                # 如果消息是最近发送的（5秒内）
                if current_time - timestamp < 5:
                    self.logger.info("收到断开旧会话请求，正在断开连接")
                    # 断开连接
                    self.mqtt_client.disconnect()
        except Exception as e:
            error_msg = f"处理断开消息时出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("disconnect_message", error_msg)

    def on_mqtt_publish(self, client, userdata, mid):
        """MQTT发布回调"""
        self.logger.debug(f"消息发送成功，消息ID: {mid}")
        # 减少正在传输的消息计数
        self.mqtt_inflight_messages -= 1
        if self.mqtt_inflight_messages < 0:
            self.mqtt_inflight_messages = 0
            
    def on_mqtt_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        if rc != 0:
            error_msg = f"MQTT意外断开连接，返回码: {rc}"
            self.logger.error(error_msg)
            self.error_logger.log_error("mqtt_disconnect", error_msg)
        else:
            self.logger.info("MQTT连接已正常断开")



    def setup_ntrip(self):
        """设置NTRIP客户端"""
        try:
            self.ntrip_client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.ntrip_client.connect((NTRIP_CONFIG["ip"], NTRIP_CONFIG["port"]))
            self.ntrip_client.settimeout(5)

            # 构建NTRIP请求头
            mount_point = NTRIP_CONFIG["mountpoint"]
            auth = base64.b64encode(
                f"{NTRIP_CONFIG['username']}:{NTRIP_CONFIG['password']}".encode()
            ).decode()
            ntrip_request = (
                f"GET /{mount_point} HTTP/1.1\r\n"
                f"Host: {NTRIP_CONFIG['ip']}\r\n"
                f"Ntrip-Version: Ntrip/2.0\r\n"
                f"User-Agent: NTRIP python/1.0\r\n"
                f"Authorization: Basic {auth}\r\n"
                f"\r\n"
            )
            self.ntrip_client.send(ntrip_request.encode())

            # 等待并检查NTRIP响应
            response = self.ntrip_client.recv(1024)
            if b"ICY 200 OK" not in response:
                self.logger.error(f"NTRIP连接失败: {response}")
                raise ConnectionError("NTRIP服务器拒绝连接")
            self.logger.info(f"NTRIP连接成功: {response.decode('ascii', errors='ignore').strip()}")
            self.ntrip_client.settimeout(0.1)
            
        except Exception as e:
            self.logger.error(f"NTRIP设置失败: {str(e)}")
            raise

    def _disconnect_old_sessions(self):
        """
        断开可能存在的旧连接会话
        
        在建立新连接前，发送消息断开可能存在的旧连接，避免重复连接
        """
        try:
            # 创建一个临时客户端用于发布断开消息
            temp_client_id = f"temp_disconnect_{int(time.time())}"
            # 使用兼容旧版本的API
            temp_client = mqtt.Client(client_id=temp_client_id, clean_session=True)
            
            # 设置用户名密码
            temp_client.username_pw_set(
                MQTT_CONFIG["username"], 
                MQTT_CONFIG["password"]
            )
            
            # 连接服务器
            temp_client.connect(
                MQTT_CONFIG["broker"],
                MQTT_CONFIG["port"],
                keepalive=10
            )
            
            # 发布断开旧会话的消息
            client_id = MQTT_CONFIG["client_id"]
            disconnect_topic = f"{MQTT_CONFIG['topic']}/disconnect"
            disconnect_payload = json.dumps({
                "action": "disconnect_old_session",
                "client_id": client_id,
                "timestamp": time.time()
            })
            
            temp_client.publish(
                disconnect_topic,
                disconnect_payload,
                qos=1,
                retain=False
            )
            
            # 等待消息发送
            temp_client.loop_start()
            time.sleep(0.5)
            
            # 断开临时客户端
            temp_client.loop_stop()
            temp_client.disconnect()
            
            self.logger.info(f"已发送断开旧会话请求: {client_id}")
            
        except Exception as e:
            error_msg = f"断开旧会话时出错: {str(e)}"
            self.logger.warning(error_msg)
            self.error_logger.log_error("disconnect_old_sessions", error_msg)
            # 继续连接，不中断流程

    def setup_mqtt(self):
        """
        设置MQTT连接
        
        初始化MQTT客户端并连接到MQTT服务器
        
        Returns:
            bool: 设置是否成功
        """
        try:
            if self.mqtt_client:
                try:
                    self.mqtt_client.disconnect()
                    self.mqtt_client.loop_stop()
                except:
                    pass
            
            # 断开可能存在的旧会话
            self._disconnect_old_sessions()
            
            # 创建MQTT客户端，使用兼容旧版本的API
            self.mqtt_client = mqtt.Client(client_id=MQTT_CONFIG["client_id"])
            
            # 设置用户名和密码
            self.mqtt_client.username_pw_set(MQTT_CONFIG["username"], MQTT_CONFIG["password"])
            
            # 设置回调函数
            self.mqtt_client.on_connect = self.on_mqtt_connect
            self.mqtt_client.on_disconnect = self.on_mqtt_disconnect
            self.mqtt_client.on_publish = self.on_mqtt_publish
            
            # 连接MQTT服务器
            self.mqtt_client.connect(MQTT_CONFIG["broker"], MQTT_CONFIG["port"], MQTT_CONFIG["keepalive"])
            
            # 启动MQTT循环
            self.mqtt_client.loop_start()
            
            self.logger.info("MQTT客户端初始化成功")
            return True
        except Exception as e:
            error_msg = f"MQTT客户端初始化失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("mqtt_setup", error_msg)
            return False

    def publish_mqtt_message(self, topic, payload):
        """发布MQTT消息，带有流量控制"""
        try:
            # 检查是否超过最大未确认消息数
            if self.mqtt_inflight_messages >= self.max_inflight_messages:
                self.logger.warning(f"MQTT消息队列已满({self.mqtt_inflight_messages}/{self.max_inflight_messages})，将消息加入队列")
                if len(self.mqtt_message_queue) < 100:  # 限制队列大小
                    self.mqtt_message_queue.append((topic, payload))
                else:
                    self.logger.warning("MQTT消息队列已达到最大长度，丢弃消息")
                return False
                
            # 发布消息
            result = self.mqtt_client.publish(topic, payload, qos=self.mqtt_qos)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                self.mqtt_inflight_messages += 1
                self.mqtt_publish_count += 1
                return True
            else:
                self.logger.error(f"MQTT消息发布失败，错误码: {result.rc}")
                return False
                
        except Exception as e:
            self.logger.error(f"发布MQTT消息时出错: {e}")
            return False
            
    def process_mqtt_queue(self):
        """处理MQTT消息队列"""
        if not self.mqtt_message_queue:
            return
            
        # 检查是否可以发送更多消息
        if self.mqtt_inflight_messages < self.max_inflight_messages:
            # 获取队列中的第一条消息
            topic, payload = self.mqtt_message_queue.pop(0)
            self.logger.debug(f"从队列中发送MQTT消息，当前队列长度: {len(self.mqtt_message_queue)}")
            self.publish_mqtt_message(topic, payload)

    def setup_serial(self):
        """设置串口连接"""
        try:
            # 关闭现有连接
            if hasattr(self, 'RTK') and self.RTK is not None and self.RTK.is_open:
                self.RTK.close()
            
            # 创建新连接
            self.RTK = serial.Serial(
                port=SERIAL_CONFIG["port"],
                baudrate=SERIAL_CONFIG["baudrate"],
                bytesize=SERIAL_CONFIG["bytesize"],
                parity=SERIAL_CONFIG["parity"],
                stopbits=SERIAL_CONFIG["stopbits"],
                timeout=SERIAL_CONFIG["timeout"]
            )
            
            self.logger.info(f"串口 {SERIAL_CONFIG['port']} 已打开，波特率 {SERIAL_CONFIG['baudrate']}")
            return True
        except Exception as e:
            error_msg = f"打开串口失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("serial_setup", error_msg)
            return False

    def process_gga(self, msg):
        """处理GGA数据"""
        try:
            # 首先检查关键字段是否为None
            if msg.gps_qual is None:
                self.logger.warning(f"收到无效的GGA数据(无定位质量): {msg}")
                return
                
            if int(msg.gps_qual) > 0:
                try:
                    # 检查所有关键字段
                    if msg.latitude is None or msg.longitude is None or msg.altitude is None or msg.num_sats is None:
                        self.logger.warning(f"收到不完整的GGA数据: {msg}")
                        return
                        
                    lat = float(msg.latitude)
                    lon = float(msg.longitude)
                    alt = float(msg.altitude)
                    qual = int(msg.gps_qual)
                    sats = int(msg.num_sats)
                    
                    # 更新卫星数量监控
                    self.update_satellites_monitor(sats)
                    
                except (ValueError, TypeError) as e:
                    self.logger.error(f"GGA数据字段转换失败: {e}, raw={msg}")
                    return

                # 使用北京时间（UTC+8）
                beijing_time = datetime.utcnow() + timedelta(hours=8)
                payload = {
                    "timestamp": beijing_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "latitude": lat,
                    "longitude": lon,
                    "altitude": alt,
                    "fix_quality": qual,
                    "num_sat": sats
                }
                
                # 添加数据修复标记
                if hasattr(self, 'last_data_repaired') and self.last_data_repaired:
                    payload["data_repaired"] = True
                    payload["repair_type"] = ",".join(self.last_repair_type) if hasattr(self, 'last_repair_type') else "unknown"
                else:
                    payload["data_repaired"] = False
                
                # 更新最后一次数据
                current_time = time.time()
                if self.last_data is not None and self.last_data_time is not None:
                    # 估计实际设备频率
                    time_diff = current_time - self.last_data_time
                    if time_diff > 0.5:  # 避免太短的时间差
                        self.device_rate = 1.0 / time_diff
                        self.logger.debug(f"检测到设备实际输出频率: {self.device_rate:.2f}Hz")
                
                self.last_data = payload.copy()
                self.last_data_time = current_time
                
                # 计算下一次插值的时间
                if self.interpolation_enabled:
                    steps = max(1, int(SAMPLING_RATE / self.device_rate))
                    interval = 1.0 / SAMPLING_RATE
                    self.next_interpolation_time = current_time + interval
                
                # 记录quality变化
                if hasattr(self, 'last_quality') and self.last_quality != qual:
                    self.logger.info(f"=== RTK质量变化 ===")
                    self.logger.info(f"质量变化: {self.last_quality} -> {qual}")
                    self.logger.info(f"卫星数量: {sats}")
                    self.logger.info(f"位置: 纬度={lat:.6f}, 经度={lon:.6f}, 高度={alt:.2f}m")
                    
                    # 如果是修复后的数据导致质量变化，记录
                    if payload["data_repaired"]:
                        self.logger.info(f"注意: 此质量变化来自修复后的数据，修复类型: {payload['repair_type']}")
                    
                    # 如果质量降低，记录更多信息
                    if qual < self.last_quality and (self.last_quality == 4 or self.last_quality == 5):
                        self.logger.warning(f"RTK质量降低: {self.last_quality} -> {qual}")
                        self.logger.warning("可能原因: NTRIP连接问题、差分数据延迟或卫星信号变化")
                        # 检查NTRIP连接
                        self.check_ntrip_connection("$GPGGA,000000,000000.0000,N,000000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n")
                
                self.last_quality = qual
                
                self.logger.debug(f"准备写入数据: {payload}")
                # 使用新的MQTT发布方法
                self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(payload))
                self.logger.debug(
                    f"Publish(GGA): lat={msg.latitude:.6f}, lon={msg.longitude:.6f}, q={msg.gps_qual}"
                )
                self.save_to_csv(payload)
                self.logger.debug("CSV写入完成")
                
                # 检查是否需要记录CSV写入统计
                current_time = time.time()
                if current_time - self.last_csv_log_time > self.csv_log_interval:
                    self.last_csv_log_time = current_time
                    self.logger.info(f"=== CSV写入情况 ===")
                    self.logger.info(f"总写入尝试: {self.csv_write_count}次 (过去{self.csv_log_interval}秒)")
                    self.logger.info(f"成功写入: {self.csv_write_success}次")
                    self.logger.info(f"失败写入: {self.csv_write_fail}次")
                    self.logger.info(f"MQTT发布: {self.mqtt_publish_count}次")
                    self.logger.info(f"MQTT未确认消息: {self.mqtt_inflight_messages}个")
                    self.logger.info(f"MQTT队列长度: {len(self.mqtt_message_queue)}个")
                    self.logger.info(f"当前文件: {self.file_manager.current_file}")
                    self.logger.info(f"当前RTK质量: {qual} (卫星数: {sats})")
                    
                    # 添加修复数据统计
                    if hasattr(self, 'repaired_data_count'):
                        self.logger.info(f"修复数据: {self.repaired_data_count}次 ({(self.repaired_data_count/max(1, self.csv_write_count))*100:.1f}%)")
                    
                    # 重置计数器
                    self.csv_write_count = 0
                    self.csv_write_success = 0
                    self.csv_write_fail = 0
                    self.mqtt_publish_count = 0
                    if hasattr(self, 'repaired_data_count'):
                        self.repaired_data_count = 0
                
        except (ValueError, TypeError) as e:
            self.logger.error(f"数据类型转换失败: {e}, raw={msg}")
        except Exception as e:
            self.logger.error(f"GGA数据处理错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def process_rmc(self, msg):
        """处理RMC数据"""
        try:
            # 检查关键字段是否有效
            if msg.status is None:
                self.logger.warning(f"收到无效的RMC数据(无状态): {msg}")
                return
                
            if msg.status == 'A':
                try:
                    # 检查所有关键字段
                    if (msg.datetime is None or msg.latitude is None or 
                        msg.longitude is None or msg.spd_over_grnd is None or 
                        msg.true_course is None):
                        self.logger.warning(f"收到不完整的RMC数据: {msg}")
                        return
                        
                    # 尝试转换值，确保都是有效数字
                    lat = float(msg.latitude)
                    lon = float(msg.longitude)
                    speed = float(msg.spd_over_grnd)
                    course = float(msg.true_course)
                except (ValueError, TypeError) as e:
                    self.logger.error(f"RMC数据字段转换失败: {e}, raw={msg}")
                    return
                
                # 将UTC时间转换为北京时间（UTC+8）
                beijing_time = msg.datetime + timedelta(hours=8)
                payload = {
                    "timestamp": beijing_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "latitude": lat,
                    "longitude": lon,
                    "speed": speed,
                    "course": course
                }
                
                self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(payload))
                self.logger.info(
                    f"Publish(RMC): lat={msg.latitude:.6f}, lon={msg.longitude:.6f}"
                )
                self.save_to_csv(payload)
                
        except Exception as e:
            self.logger.error(f"RMC数据处理错误: {str(e)}")

    def start(self):
        """启动GNSS网络客户端"""
        try:
            # 设置各个组件
            self.setup_ntrip()
            self.setup_mqtt()
            self.setup_serial()
            
            # 添加NTRIP连接状态监控
            self.last_ntrip_check = time.time()
            self.ntrip_reconnect_count = 0
            self.max_reconnect_attempts = 5
            self.reconnect_interval = 60  # 重连间隔（秒）
            self.diff_data_count = 0      # 差分数据计数
            self.last_diff_log = time.time()  # 上次记录差分数据的时间
            self.diff_log_interval = 60   # 每分钟记录一次差分数据统计
            
            # 记录初始状态
            self.logger.info("=== NTRIP连接状态监控初始化 ===")
            self.logger.info(f"检查间隔: {300}秒, 最大重连次数: {self.max_reconnect_attempts}")
            self.logger.info("=== 卫星数量监控初始化 ===")
            self.logger.info(f"检查间隔: {self.satellite_check_interval}秒")
            self.logger.info(f"历史记录大小: {self.max_history_size}")
            self.logger.info(f"卫星数量阈值: {self.satellite_threshold * 100}%")
            
            # 启动文件管理定时任务
            def manage_files_task():
                while True:
                    try:
                        # 在每次管理文件前重新获取采样率
                        from Config_Ntrip import SAMPLING_RATE
                        self.logger.debug(f"文件管理任务使用采样率: {SAMPLING_RATE}Hz")
                        self.file_manager.manage_old_files()
                        time.sleep(3600)  # 每小时检查一次
                    except Exception as e:
                        self.logger.error(f"文件管理任务错误: {str(e)}")
            
            import threading
            threading.Thread(target=manage_files_task, daemon=True).start()
            
            # 主循环：串口+NTRIP
            while True:
                current_time = time.time()
                
                # 定期检查串口缓冲区状态
                if current_time - self.last_buffer_check > self.buffer_check_interval:
                    self.check_serial_buffer()
                    self.last_buffer_check = current_time
                
                # 定期检查资源使用情况
                if current_time - self.last_resource_check > self.resource_check_interval:
                    self.check_resources()
                    self.last_resource_check = current_time
                    
                # 定期重置RTK设备状态
                if current_time - self.last_rtk_reset > self.rtk_reset_interval:
                    self.reset_rtk_device()
                    self.last_rtk_reset = current_time
                    
                # 定期检查RTCM缓存状态
                if current_time - self.last_rtcm_cache_check > self.rtcm_cache_check_interval:
                    self.check_rtcm_cache()
                    self.last_rtcm_cache_check = current_time
                
                # 处理MQTT消息队列
                self.process_mqtt_queue()
                
                # 定期记录NTRIP连接状态
                if current_time - self.last_diff_log > self.diff_log_interval:
                    self.last_diff_log = current_time
                    self.logger.info(f"=== NTRIP状态报告 ===")
                    self.logger.info(f"已接收差分数据包: {self.diff_data_count}个 (过去{self.diff_log_interval}秒)")
                    self.logger.info(f"NTRIP初始化状态: {self.ntrip_initialized}")
                    self.logger.info(f"重连尝试次数: {self.ntrip_reconnect_count}/{self.max_reconnect_attempts}")
                    
                    # 添加RTCM统计信息
                    self.logger.info(f"RTCM总接收字节: {self.rtcm_stats['total_bytes']}")
                    self.logger.info(f"RTCM消息数量: {self.rtcm_stats['total_messages']}")
                    self.logger.info(f"RTCM不完整消息: {self.rtcm_stats['incomplete_messages']}")
                    self.logger.info(f"RTCM缓存大小: {len(self.rtcm_cache)}字节")
                    
                    # 记录消息类型统计
                    if self.rtcm_stats["message_types"]:
                        type_info = ", ".join([f"类型{k}: {v}条" for k, v in self.rtcm_stats["message_types"].items()])
                        self.logger.info(f"RTCM消息类型: {type_info}")
                    
                    self.diff_data_count = 0  # 重置计数器

                # 1) 读取串口一行，使用非阻塞方式
                if self.RTK.in_waiting > 0:
                    try:
                        line = self.RTK.readline()
                        if line.startswith(b"$"):
                            try:
                                nmea = line.decode("ascii", errors="ignore")
                                # 添加数据清理和校验
                                nmea = self.clean_nmea_data(nmea)
                                
                                if any(nmea.startswith(f"${p}") for p in ["GPGGA", "GNGGA", "GPRMC", "GNRMC"]):
                                    seg = nmea.split(',')

                                    if seg[0].upper().endswith("GGA"):
                                        # 检查NTRIP连接状态
                                        current_time = time.time()
                                        if current_time - self.last_ntrip_check > 300:  # 每5分钟检查一次
                                            self.last_ntrip_check = current_time
                                            self.logger.info("执行定期NTRIP连接检查...")
                                            self.check_ntrip_connection(nmea)
                                        
                                        if not self.ntrip_initialized:
                                            self.ntrip_client.send((nmea + "\r\n").encode())
                                            self.ntrip_initialized = True
                                            self.logger.info(f"Sent first GGA to NTRIP: {nmea.strip()}")

                                        try:
                                            # 验证校验和
                                            if self.verify_nmea_checksum(nmea):
                                                msg = pynmea2.parse(nmea)
                                                self.process_gga(msg)
                                            else:
                                                self.logger.warning(f"GGA校验和错误，跳过处理: {nmea.strip()}")
                                        except Exception as e:
                                            self.logger.error(f"Parse GGA error: {e}, raw={nmea.strip()}")

                                    elif seg[0].upper().endswith("RMC"):
                                        try:
                                            msg = pynmea2.parse(nmea)
                                            self.process_rmc(msg)
                                        except Exception as e:
                                            self.logger.error(f"Parse RMC error: {e}")
                            except UnicodeDecodeError:
                                pass
                    except Exception as e:
                        self.logger.error(f"读取串口数据时发生错误: {e}")
                        # 如果读取出错，清空缓冲区
                        self.RTK.reset_input_buffer()
                        self.logger.warning("串口读取错误，已清空输入缓冲区")

                if not self.ntrip_initialized and time.time() - self.last_wait_log > 5:
                    self.logger.info("Still waiting for $GGA sentence from RTK ...")
                    self.last_wait_log = time.time()

                try:
                    # 使用较小的缓冲区多次接收，避免大量数据一次性处理
                    self.ntrip_client.settimeout(0.1)
                    diff = self.ntrip_client.recv(1024)
                    if diff:
                        diff_size = len(diff)
                        self.diff_data_count += 1
                        self.rtcm_stats["total_bytes"] += diff_size
                        
                        # 处理RTCM数据
                        self.process_rtcm_data(diff)
                        
                        # 收到差分数据，重置重连计数器
                        self.ntrip_reconnect_count = 0
                        
                        # 每10个包记录一次详细信息
                        if self.diff_data_count % 10 == 0:
                            self.logger.debug(f"收到NTRIP差分数据: {diff_size}字节, 已接收{self.diff_data_count}个包")
                except socket.timeout:
                    pass
                except (ConnectionError, socket.error) as e:
                    self.logger.error(f"NTRIP连接错误: {str(e)}")
                    self.reconnect_ntrip()

                # 动态调整延迟时间，确保不会阻塞太久
                processing_time = time.time() - current_time
                sleep_time = max(0.001, (1.0 / SAMPLING_RATE) - processing_time)  # 确保至少休眠1毫秒
                time.sleep(sleep_time)

        except KeyboardInterrupt:
            self.logger.info("用户终止程序")
        except Exception as e:
            self.logger.error(f"程序运行错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
        finally:
            self.cleanup()

    def check_serial_buffer(self):
        """检查串口缓冲区状态"""
        try:
            # 获取当前输入缓冲区等待字节数
            in_waiting = self.RTK.in_waiting
            
            # 更新最大等待字节数
            if in_waiting > self.in_waiting_max:
                self.in_waiting_max = in_waiting
                
            # 记录缓冲区状态
            self.logger.info(f"=== 串口缓冲区状态 ===")
            self.logger.info(f"当前输入缓冲区: {in_waiting}字节")
            self.logger.info(f"历史最大值: {self.in_waiting_max}字节")
            
            # 如果缓冲区积累超过阈值，发出警告并清空
            if in_waiting > 4096:  # 4KB阈值
                self.logger.warning(f"串口缓冲区积累过多: {in_waiting}字节，执行清空操作")
                self.RTK.reset_input_buffer()
                self.logger.info("串口输入缓冲区已清空")
                
            # 检查输出缓冲区
            out_waiting = self.RTK.out_waiting
            if out_waiting > 1024:  # 1KB阈值
                self.logger.warning(f"串口输出缓冲区积累过多: {out_waiting}字节，执行清空操作")
                self.RTK.reset_output_buffer()
                self.logger.info("串口输出缓冲区已清空")
                
        except Exception as e:
            self.logger.error(f"检查串口缓冲区时发生错误: {e}")
            
    def cleanup(self):
        """清理资源"""
        try:
            # 清理MQTT资源
            if self.mqtt_client:
                try:
                    self.logger.info("正在关闭MQTT连接...")
                    self.mqtt_client.loop_stop()
                    self.mqtt_client.disconnect()
                except Exception as e:
                    self.logger.error(f"关闭MQTT连接时出错: {e}")
            
            # 清理串口资源
            if self.RTK:
                try:
                    self.logger.info("正在关闭串口连接...")
                    # 清空缓冲区再关闭
                    self.RTK.reset_input_buffer()
                    self.RTK.reset_output_buffer()
                    self.RTK.close()
                except Exception as e:
                    self.logger.error(f"关闭串口连接时出错: {e}")
            
            # 清理NTRIP资源
            if self.ntrip_client:
                try:
                    self.logger.info("正在关闭NTRIP连接...")
                    self.ntrip_client.close()
                except Exception as e:
                    self.logger.error(f"关闭NTRIP连接时出错: {e}")
            
            # 在程序结束时执行文件管理
            if self.file_manager:
                try:
                    self.logger.info("正在执行文件管理...")
                    self.file_manager.manage_old_files()
                except Exception as e:
                    self.logger.error(f"执行文件管理时出错: {e}")
                    
            # 触发垃圾回收
            try:
                import gc
                collected = gc.collect()
                self.logger.info(f"垃圾回收: 释放了 {collected} 个对象")
            except:
                pass
                
            self.logger.info("资源清理完成")
            
        except Exception as e:
            self.logger.error(f"清理资源时发生错误: {str(e)}")

    def clean_nmea_data(self, nmea):
        """清理NMEA数据，修复常见格式问题"""
        try:
            # 如果数据中包含多个NMEA语句，只保留第一个完整语句
            if nmea.count('$') > 1:
                # 找到第二个$的位置
                second_dollar = nmea.find('$', 1)
                if second_dollar > 0:
                    nmea = nmea[:second_dollar]
                    
            # 修复字段间可能存在的额外空格
            parts = nmea.split(',')
            for i in range(len(parts)):
                parts[i] = parts[i].strip()
            nmea = ','.join(parts)
            
            # 检查是否是GGA语句且需要修复
            if nmea.startswith('$GPGGA,') or nmea.startswith('$GNGGA,'):
                nmea = self.fix_gga_message(nmea)
                
            # 确保有完整的行尾
            if not nmea.endswith('\r\n'):
                if nmea.endswith('\n'):
                    nmea = nmea[:-1] + '\r\n'
                else:
                    nmea = nmea + '\r\n'
                    
            return nmea
        except Exception as e:
            self.logger.error(f"清理NMEA数据时出错: {e}")
            return nmea  # 返回原始数据

    def fix_gga_message(self, nmea):
        """修复GGA消息格式和校验和"""
        try:
            # 检查是否是GGA消息
            if not (nmea.startswith('$GPGGA,') or nmea.startswith('$GNGGA,')):
                return nmea
                
            # 标记是否进行了修复
            data_repaired = False
            repair_type = []
                
            # 分割消息
            parts = nmea.split(',')
            
            # GGA消息应该有15个字段（包括校验和部分）
            # $GPGGA,time,lat,N/S,lon,E/W,quality,satellites,hdop,altitude,M,geoid,M,age,ref*checksum
            expected_fields = 15
            
            # 检查字段数量
            if '*' in parts[-1]:
                # 最后一个字段包含校验和
                checksum_part = parts[-1].split('*')
                if len(checksum_part) == 2:
                    parts[-1] = checksum_part[0]
                    has_checksum = True
                    checksum = checksum_part[1].strip()
                else:
                    has_checksum = False
                    checksum = ''
                    data_repaired = True
                    repair_type.append("校验和格式")
            else:
                has_checksum = False
                checksum = ''
                data_repaired = True
                repair_type.append("缺少校验和")
            
            # 如果字段不足，尝试补全
            if len(parts) < expected_fields - 1:  # -1是因为校验和字段已被分离
                self.logger.debug(f"GGA消息字段不足，尝试补全: {nmea}")
                data_repaired = True
                repair_type.append("字段不足")
                
                # 确保至少有基本字段（时间、位置、质量、卫星数）
                if len(parts) >= 8:
                    # 提取关键信息
                    msg_type = parts[0]  # $GPGGA
                    time = parts[1]
                    lat = parts[2]
                    lat_dir = parts[3]
                    lon = parts[4]
                    lon_dir = parts[5]
                    quality = parts[6]
                    num_sats = parts[7]
                    
                    # 尝试提取HDOP，如果有的话
                    hdop = parts[8] if len(parts) > 8 else "1.0"
                    if len(parts) <= 8:
                        repair_type.append("补全HDOP")
                    
                    # 尝试提取高度，如果有的话
                    altitude = parts[9] if len(parts) > 9 else "0.0"
                    if len(parts) <= 9:
                        repair_type.append("补全高度")
                    
                    # 构建一个完整的GGA消息
                    new_parts = [
                        msg_type, time, lat, lat_dir, lon, lon_dir, 
                        quality, num_sats, hdop, altitude, "M", 
                        "-41.545", "M", "", "0000"
                    ]
                    
                    # 重新组合消息
                    nmea_without_checksum = ','.join(new_parts)
                    
                    # 计算新的校验和
                    new_checksum = self.calculate_nmea_checksum(nmea_without_checksum)
                    
                    # 组合最终消息
                    repaired_nmea = f"{nmea_without_checksum}*{new_checksum}\r\n"
                    
                    # 记录修复信息
                    self.logger.debug(f"GGA消息已修复: {', '.join(repair_type)}")
                    
                    # 存储修复标记，供数据处理使用
                    self.last_data_repaired = True
                    self.last_repair_type = repair_type
                    
                    return repaired_nmea
                else:
                    self.logger.warning(f"GGA消息字段过少，无法修复: {nmea}")
                    return nmea
            
            # 如果没有校验和，添加校验和
            if not has_checksum:
                nmea_without_checksum = ','.join(parts)
                new_checksum = self.calculate_nmea_checksum(nmea_without_checksum)
                repaired_nmea = f"{nmea_without_checksum}*{new_checksum}\r\n"
                
                # 记录修复信息
                self.logger.debug(f"GGA消息已修复: {', '.join(repair_type)}")
                
                # 存储修复标记，供数据处理使用
                self.last_data_repaired = True
                self.last_repair_type = repair_type
                
                return repaired_nmea
            
            # 如果没有进行修复，重置标记
            if not data_repaired:
                self.last_data_repaired = False
                self.last_repair_type = []
                
            return nmea
        except Exception as e:
            self.logger.error(f"修复GGA消息时出错: {e}")
            return nmea

    def calculate_nmea_checksum(self, nmea_without_checksum):
        """计算NMEA消息的校验和"""
        try:
            # 移除开头的$
            if nmea_without_checksum.startswith('$'):
                data = nmea_without_checksum[1:]
            else:
                data = nmea_without_checksum
                
            # 计算校验和（异或所有字符）
            calculated_checksum = 0
            for char in data:
                calculated_checksum ^= ord(char)
                
            # 转换为十六进制
            return format(calculated_checksum, '02X')
        except Exception as e:
            self.logger.error(f"计算校验和时出错: {e}")
            return "00"  # 返回默认校验和

    def verify_nmea_checksum(self, nmea):
        """验证NMEA数据的校验和"""
        try:
            # 检查是否有校验和
            if '*' not in nmea:
                return False
                
            # 分离数据和校验和
            checksum_index = nmea.rfind('*')
            if checksum_index == -1 or checksum_index + 3 > len(nmea):
                return False
                
            data = nmea[1:checksum_index]  # 不包含开头的$和结尾的*
            checksum = nmea[checksum_index+1:checksum_index+3]
            
            # 计算校验和（异或所有字符）
            calculated_checksum = 0
            for char in data:
                calculated_checksum ^= ord(char)
                
            # 转换为十六进制并比较
            calculated_hex = format(calculated_checksum, '02X')
            return calculated_hex.upper() == checksum.upper()
        except Exception as e:
            self.logger.error(f"校验和验证出错: {e}")
            return False

    def update_satellites_monitor(self, num_sats):
        """更新卫星数量监控"""
        try:
            # 更新最大卫星数
            if num_sats > self.max_satellites_seen:
                self.max_satellites_seen = num_sats
                self.logger.info(f"检测到新的最大卫星数量: {num_sats}")
                
            # 添加到历史记录
            self.satellites_history.append(num_sats)
            
            # 保持历史记录在指定大小内
            if len(self.satellites_history) > self.max_history_size:
                self.satellites_history.pop(0)
                
            # 检查是否需要分析卫星数量趋势
            current_time = time.time()
            if (current_time - self.last_satellite_check > self.satellite_check_interval and 
                current_time - self.start_time > self.runtime_threshold):
                self.analyze_satellite_trend()
                self.last_satellite_check = current_time
                
        except Exception as e:
            self.logger.error(f"更新卫星数量监控时出错: {e}")
            
    def analyze_satellite_trend(self):
        """分析卫星数量趋势"""
        try:
            if not self.satellites_history or self.max_satellites_seen == 0:
                return
                
            # 计算平均卫星数量
            avg_sats = sum(self.satellites_history) / len(self.satellites_history)
            current_sats = self.satellites_history[-1]
            max_sats = max(self.satellites_history)
            min_sats = min(self.satellites_history)
            
            self.logger.info(f"=== 卫星数量趋势分析 ===")
            self.logger.info(f"当前卫星数: {current_sats}")
            self.logger.info(f"平均卫星数: {avg_sats:.1f}")
            self.logger.info(f"最大卫星数: {max_sats}")
            self.logger.info(f"最小卫星数: {min_sats}")
            self.logger.info(f"历史记录: {self.satellites_history}")
            
            # 检查卫星数量是否显著下降
            if (self.max_satellites_seen > 0 and 
                current_sats < self.max_satellites_seen * self.satellite_threshold):
                self.logger.warning(f"卫星数量显著下降: 当前{current_sats}，历史最大{self.max_satellites_seen}")
                
                # 如果卫星数量持续低于阈值，考虑重置RTK设备
                if all(sat < self.max_satellites_seen * self.satellite_threshold 
                       for sat in self.satellites_history[-3:]):
                    self.logger.warning("卫星数量持续低于阈值，执行RTK设备重置")
                    self.reset_rtk_device()
                    
                    # 如果卫星数量极低，考虑自动重启程序
                    if current_sats < self.max_satellites_seen * 0.5:  # 低于50%
                        self.logger.error("卫星数量极低，执行自动重启程序")
                        self.auto_restart()
                    
        except Exception as e:
            self.logger.error(f"分析卫星数量趋势时出错: {e}")
            
    def auto_restart(self):
        """自动重启程序"""
        try:
            import sys
            import os
            
            self.logger.warning("=== 执行自动重启 ===")
            self.logger.warning(f"程序已运行: {(time.time() - self.start_time) / 3600:.2f}小时")
            
            # 清理资源
            self.cleanup()
            
            # 获取当前脚本路径
            script_path = os.path.abspath(__file__)
            self.logger.warning(f"重启脚本: {script_path}")
            
            # 记录重启时间
            restart_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.logger.warning(f"重启时间: {restart_time}")
            
            # 创建重启标记文件
            restart_marker = os.path.join(self.file_manager.data_dir, "restart_marker.txt")
            try:
                with open(restart_marker, "a") as f:
                    f.write(f"{restart_time}: 自动重启，原因: 卫星数量极低\n")
            except:
                pass
                
            # 构建重启命令
            python_exe = sys.executable
            self.logger.warning(f"Python解释器: {python_exe}")
            self.logger.warning("正在执行重启...")
            
            # 使用execl替换当前进程
            os.execl(python_exe, python_exe, script_path)
            
        except Exception as e:
            self.logger.error(f"自动重启失败: {e}")
            import traceback
            self.logger.error(traceback.format_exc())

    def check_ntrip_connection(self, nmea):
        """检查NTRIP连接状态并在必要时重连"""
        try:
            # 尝试发送GGA数据到NTRIP服务器
            self.logger.info("=== 检查NTRIP连接状态 ===")
            self.logger.info(f"NTRIP服务器: {NTRIP_CONFIG['ip']}:{NTRIP_CONFIG['port']}")
            self.logger.info(f"挂载点: {NTRIP_CONFIG['mountpoint']}")
            
            try:
                self.logger.info("发送GGA数据到NTRIP服务器...")
                self.ntrip_client.send((nmea + "\r\n").encode())
                # 尝试接收数据（非阻塞）
                self.ntrip_client.settimeout(5)  # 增加超时时间
                self.logger.info("等待NTRIP服务器响应...")
                response = self.ntrip_client.recv(1024)
                if response:
                    self.logger.info(f"NTRIP连接正常，收到差分数据: {len(response)}字节")
                    # 尝试解析RTCM消息类型
                    if len(response) > 3 and response[0] == 0xD3:
                        msg_length = (response[1] << 8) + response[2]
                        msg_type = (response[3] << 4) + (response[4] >> 4)
                        self.logger.info(f"RTCM消息类型: {msg_type}, 长度: {msg_length}字节")
                    self.ntrip_client.settimeout(0.1)  # 恢复原来的超时设置
                    return True
                else:
                    self.logger.warning("NTRIP服务器没有返回数据")
                    self.logger.warning("尝试发送标准GGA消息以激活差分数据流...")
                    
                    # 发送一个标准格式的GGA消息
                    standard_gga = "$GPGGA,000000,3042.1254,N,10402.7810,E,1,08,1.0,0.0,M,0.0,M,,0000*64\r\n"
                    self.ntrip_client.send(standard_gga.encode())
                    
                    # 再次尝试接收
                    try:
                        self.ntrip_client.settimeout(5)
                        response = self.ntrip_client.recv(1024)
                        if response:
                            self.logger.info(f"使用标准GGA消息成功激活差分数据流: {len(response)}字节")
                            self.ntrip_client.settimeout(0.1)
                            return True
                    except socket.timeout:
                        self.logger.warning("使用标准GGA消息仍未收到响应")
                    
                    self.ntrip_client.settimeout(0.1)
                    # 尝试重新连接
                    self.logger.warning("NTRIP服务器未响应，尝试重新连接...")
                    self.reconnect_ntrip()
                    return False
            except (socket.timeout, ConnectionError, socket.error) as e:
                self.logger.warning(f"NTRIP连接检查失败: {str(e)}")
                self.reconnect_ntrip()
                return False
        except Exception as e:
            self.logger.error(f"检查NTRIP连接时出错: {str(e)}")
            return False

    def reconnect_ntrip(self):
        """重新连接NTRIP服务器"""
        if self.ntrip_reconnect_count >= self.max_reconnect_attempts:
            self.logger.error(f"已达到最大重连次数({self.max_reconnect_attempts})，停止重连")
            return False
            
        self.ntrip_reconnect_count += 1
        self.logger.info(f"=== 尝试重新连接NTRIP服务器 (第{self.ntrip_reconnect_count}次) ===")
        
        try:
            # 关闭旧连接
            if self.ntrip_client:
                try:
                    self.logger.info("关闭旧的NTRIP连接...")
                    self.ntrip_client.close()
                except:
                    pass
            
            # 重新设置NTRIP客户端
            self.logger.info("建立新的NTRIP连接...")
            self.setup_ntrip()
            self.ntrip_initialized = False  # 重置初始化标志
            self.logger.info("NTRIP服务器重连成功")
            return True
        except Exception as e:
            self.logger.error(f"NTRIP服务器重连失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def check_resources(self):
        """检查资源使用情况"""
        try:
            import gc
            import psutil
            import os
            
            # 触发垃圾回收
            collected = gc.collect()
            self.logger.info(f"=== 资源使用情况 ===")
            self.logger.info(f"垃圾回收: 释放了 {collected} 个对象")
            
            # 获取进程信息
            process = psutil.Process(os.getpid())
            memory_info = process.memory_info()
            
            # 记录内存使用情况
            self.logger.info(f"内存使用: {memory_info.rss / 1024 / 1024:.2f} MB")
            self.logger.info(f"虚拟内存: {memory_info.vms / 1024 / 1024:.2f} MB")
            
            # 检查文件句柄
            try:
                open_files = process.open_files()
                self.logger.info(f"打开的文件数量: {len(open_files)}")
                
                # 如果打开的文件过多，记录详情
                if len(open_files) > 50:  # 设置一个合理的阈值
                    self.logger.warning(f"打开的文件数量过多: {len(open_files)}")
                    # 记录前10个文件
                    for i, file in enumerate(open_files[:10]):
                        self.logger.debug(f"打开的文件 {i+1}: {file.path}")
            except Exception as e:
                self.logger.error(f"检查文件句柄时出错: {e}")
                
            # 检查线程数量
            try:
                threads = process.threads()
                self.logger.info(f"线程数量: {len(threads)}")
            except:
                pass
                
            # 检查CPU使用率
            try:
                cpu_percent = process.cpu_percent(interval=0.1)
                self.logger.info(f"CPU使用率: {cpu_percent:.1f}%")
            except:
                pass
                
        except ImportError:
            self.logger.warning("无法导入psutil模块，跳过资源检查")
        except Exception as e:
            self.logger.error(f"检查资源使用情况时出错: {e}")

    def reset_rtk_device(self):
        """重置RTK设备状态"""
        try:
            # 获取当前重置命令
            reset_command = self.rtk_reset_commands[self.current_rtk_command_index]
            
            # 更新索引，循环使用不同的重置命令
            self.current_rtk_command_index = (self.current_rtk_command_index + 1) % len(self.rtk_reset_commands)
            
            self.logger.warning("=== 执行RTK设备重置 ===")
            self.logger.warning(f"已运行时间: {(time.time() - self.start_time) / 3600:.2f}小时")
            self.logger.warning(f"发送重置命令: {reset_command.decode().strip()}")
            
            # 保存当前设置
            current_port = self.RTK.port
            current_baudrate = self.RTK.baudrate
            current_timeout = self.RTK.timeout
            
            # 清空缓冲区
            self.RTK.reset_input_buffer()
            self.RTK.reset_output_buffer()
            
            # 发送重置命令
            self.RTK.write(reset_command)
            
            # 等待设备重启
            self.logger.info("等待RTK设备重启...")
            time.sleep(2)
            
            # 关闭并重新打开串口
            try:
                self.RTK.close()
            except:
                pass
                
            time.sleep(1)
            
            # 重新初始化串口
            try:
                self.RTK = serial.Serial(
                    current_port,
                    current_baudrate,
                    timeout=current_timeout
                )
                self.RTK.reset_input_buffer()
                self.RTK.reset_output_buffer()
                self.logger.info("RTK设备重置成功")
                
                # 重置相关状态变量
                self.satellites_history = []
                self.max_satellites_seen = 0
                
                # 重置NTRIP初始化状态
                self.ntrip_initialized = False
                
            except Exception as e:
                self.logger.error(f"重新初始化串口失败: {e}")
                
        except Exception as e:
            self.logger.error(f"重置RTK设备时出错: {e}")
            
    def check_rtcm_cache(self):
        """检查RTCM缓存状态"""
        try:
            cache_size = len(self.rtcm_cache)
            self.logger.debug(f"RTCM缓存状态: {cache_size}字节")
            
            # 如果缓存中有数据但长时间没有形成完整消息，清空缓存
            if cache_size > 0 and cache_size < 10:
                self.logger.debug(f"RTCM缓存中有少量数据({cache_size}字节)，可能是不完整消息的残留")
                
            # 如果缓存过大，清空
            if cache_size > self.rtcm_cache_max_size / 2:
                self.logger.warning(f"RTCM缓存较大({cache_size}字节)，清空缓存")
                self.rtcm_cache = bytearray()
                self.rtcm_stats["incomplete_messages"] += 1
                
        except Exception as e:
            self.logger.error(f"检查RTCM缓存状态时出错: {e}")
            # 出错时清空缓存
            self.rtcm_cache = bytearray()
            
    def check_rtk_status(self):
        """检查RTK设备状态"""
        try:
            # 发送状态查询命令
            self.RTK.write(b"$PMTK400*36\r\n")  # 查询版本信息
            
            # 等待响应
            start_time = time.time()
            response = b""
            
            while time.time() - start_time < 2:  # 等待最多2秒
                if self.RTK.in_waiting > 0:
                    response += self.RTK.read(self.RTK.in_waiting)
                    if b"PMTK" in response:
                        break
                time.sleep(0.1)
                
            # 记录响应
            if response:
                self.logger.info(f"RTK设备状态响应: {response.decode('ascii', errors='ignore').strip()}")
                return True
            else:
                self.logger.warning("RTK设备未响应状态查询")
                return False
                
        except Exception as e:
            self.logger.error(f"检查RTK设备状态时出错: {e}")
            return False

    def process_rtcm_data(self, data):
        """处理RTCM差分数据"""
        try:
            # 将新数据添加到缓存
            self.rtcm_cache.extend(data)
            
            # 检查缓存大小，如果超过最大值，清空
            if len(self.rtcm_cache) > self.rtcm_cache_max_size:
                self.logger.warning(f"RTCM缓存超过最大大小({self.rtcm_cache_max_size}字节)，清空缓存")
                self.rtcm_cache = bytearray()
                self.rtcm_stats["incomplete_messages"] += 1
                return
                
            # 处理缓存中的完整RTCM消息
            while len(self.rtcm_cache) >= 3:
                # 检查RTCM消息头
                if self.rtcm_cache[0] != 0xD3:
                    # 不是有效的RTCM消息，移除第一个字节
                    self.rtcm_cache.pop(0)
                    continue
                    
                # 获取消息长度
                if len(self.rtcm_cache) < 3:
                    break  # 数据不足，等待更多数据
                    
                msg_length = (self.rtcm_cache[1] << 8) | self.rtcm_cache[2]
                total_length = msg_length + 6  # 包括头部(3字节)和CRC(3字节)
                
                # 检查是否有完整的消息
                if len(self.rtcm_cache) < total_length:
                    break  # 数据不足，等待更多数据
                    
                # 提取完整的RTCM消息
                rtcm_msg = bytes(self.rtcm_cache[:total_length])
                
                # 从缓存中移除已处理的消息
                del self.rtcm_cache[:total_length]
                
                # 发送到RTK设备
                if self.RTK and self.RTK.is_open:
                    self.RTK.write(rtcm_msg)
                
                # 更新统计信息
                self.rtcm_stats["total_messages"] += 1
                
                # 提取并记录消息类型
                if len(rtcm_msg) > 4:
                    msg_type = ((rtcm_msg[3] & 0xFC) >> 2) | ((rtcm_msg[4] & 0xF0) >> 4)
                    if msg_type not in self.rtcm_stats["message_types"]:
                        self.rtcm_stats["message_types"][msg_type] = 0
                    self.rtcm_stats["message_types"][msg_type] += 1
                    
        except Exception as e:
            self.logger.error(f"处理RTCM数据时出错: {e}")
            # 出错时清空缓存
            self.rtcm_cache = bytearray()

    def _setup_network_manager(self):
        """设置网络管理器"""
        try:
            # 启动网络管理器
            network_manager.start()
            self.logger.info("Network manager started")
            
            # 注册NTRIP连接
            network_manager.register_connection(
                "ntrip",
                self._check_ntrip_connection,
                self._reconnect_ntrip,
                depends_on_network=True
            )
            # 移除这里的日志，避免重复
            
            # 注册MQTT连接
            network_manager.register_connection(
                "mqtt",
                self._check_mqtt_connection,
                self._reconnect_mqtt,
                depends_on_network=True
            )
            # 移除这里的日志，避免重复
            
            # 添加事件监听器
            network_manager.add_event_listener("ntrip", ConnectionEvent.CONNECTED, self._on_ntrip_connected)
            network_manager.add_event_listener("ntrip", ConnectionEvent.DISCONNECTED, self._on_ntrip_disconnected)
            network_manager.add_event_listener("mqtt", ConnectionEvent.CONNECTED, self._on_mqtt_connected)
            network_manager.add_event_listener("mqtt", ConnectionEvent.DISCONNECTED, self._on_mqtt_disconnected)
            network_manager.add_event_listener("*", ConnectionEvent.ERROR, self._on_connection_error)
            
            self.logger.info("Network manager setup completed")
        except Exception as e:
            error_msg = f"Failed to setup network manager: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("network_manager_setup", error_msg)
    
    def _check_ntrip_connection(self):
        """检查NTRIP连接状态"""
        try:
            if not self.ntrip_client:
                return False
                
            # 尝试发送一个简单的GGA消息来测试连接
            test_gga = "$GPGGA,000000,0000.0000,N,00000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n"
            
            try:
                self.ntrip_client.settimeout(2)
                self.ntrip_client.send(test_gga.encode())
                
                # 尝试接收响应
                self.ntrip_client.settimeout(0.5)
                response = self.ntrip_client.recv(1024)
                
                # 如果收到任何数据，认为连接正常
                return len(response) > 0
            except:
                return False
        except Exception as e:
            error_msg = f"检查NTRIP连接时出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("ntrip_connection_check", error_msg)
            return False
    
    def _reconnect_ntrip(self):
        """重新连接NTRIP服务器"""
        try:
            self.logger.info("尝试重新连接NTRIP服务器...")
            
            # 关闭现有连接
            if self.ntrip_client:
                try:
                    self.ntrip_client.close()
                except:
                    pass
                self.ntrip_client = None
            
            # 调用连接方法
            return self.connect_ntrip_server()
        except Exception as e:
            error_msg = f"NTRIP重连过程中出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("ntrip_reconnect", error_msg)
            return False
    
    def _check_mqtt_connection(self):
        """检查MQTT连接状态"""
        try:
            if not self.mqtt_client:
                return False
                
            return self.mqtt_client.is_connected()
        except Exception as e:
            error_msg = f"检查MQTT连接时出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("mqtt_connection_check", error_msg)
            return False
    
    def _reconnect_mqtt(self):
        """重新连接MQTT服务器"""
        try:
            self.logger.info("尝试重新连接MQTT服务器...")
            
            # 调用连接方法
            return self.setup_mqtt()
        except Exception as e:
            error_msg = f"MQTT重连过程中出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("mqtt_reconnect", error_msg)
            return False
    
    def _on_ntrip_connected(self, connection_id, *args, **kwargs):
        """NTRIP连接成功事件处理"""
        self.logger.info("NTRIP连接已建立")
    
    def _on_ntrip_disconnected(self, connection_id, *args, **kwargs):
        """NTRIP断开连接事件处理"""
        self.logger.warning("NTRIP连接已断开")
    
    def _on_mqtt_connected(self, connection_id, *args, **kwargs):
        """MQTT连接成功事件处理"""
        self.logger.info("MQTT连接已建立")
    
    def _on_mqtt_disconnected(self, connection_id, *args, **kwargs):
        """MQTT断开连接事件处理"""
        self.logger.warning("MQTT连接已断开")
    
    def _on_connection_error(self, connection_id, *args, **kwargs):
        """连接错误事件处理"""
        error_msg = f"连接 {connection_id} 发生错误"
        self.logger.error(error_msg)
        self.error_logger.log_error("connection_error", error_msg)

    def connect_ntrip_server(self):
        """
        连接NTRIP服务器
        
        建立与NTRIP服务器的TCP连接，发送认证请求
        
        Returns:
            bool: 连接是否成功
        """
        try:
            if self.ntrip_client:
                try:
                    self.ntrip_client.close()
                except:
                    pass
            
            # 创建socket连接
            self.ntrip_client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.ntrip_client.settimeout(NTRIP_CONFIG["timeout"])
            self.ntrip_client.connect((NTRIP_CONFIG["ip"], NTRIP_CONFIG["port"]))
            
            # 构建认证信息
            auth_str = f"{NTRIP_CONFIG['username']}:{NTRIP_CONFIG['password']}"
            auth = base64.b64encode(auth_str.encode()).decode()
            
            # 构建请求
            request = (
                f"GET /{NTRIP_CONFIG['mountpoint']} HTTP/1.0\r\n"
                f"User-Agent: NTRIP GNSS Client/1.0\r\n"
                f"Authorization: Basic {auth}\r\n"
                "\r\n"
            )
            
            # 发送请求
            self.ntrip_client.send(request.encode())
            
            # 接收响应
            response = self.ntrip_client.recv(1024)
            
            # 检查响应
            if b"ICY 200 OK" in response:
                self.logger.info("成功连接到NTRIP服务器")
                self.ntrip_initialized = True
                return True
            else:
                error_msg = f"NTRIP服务器返回错误: {response.decode('utf-8', errors='ignore')}"
                self.logger.error(error_msg)
                self.error_logger.log_error("ntrip_connect", error_msg)
                self.ntrip_client.close()
                self.ntrip_client = None
                return False
                
        except Exception as e:
            error_msg = f"连接NTRIP服务器失败: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("ntrip_connect", error_msg)
            if self.ntrip_client:
                try:
                    self.ntrip_client.close()
                except:
                    pass
                self.ntrip_client = None
            return False

    def publish_to_mqtt(self, data):
        """
        发布数据到MQTT
        
        将数据发布到MQTT服务器
        
        Args:
            data (dict): 要发布的数据
            
        Returns:
            bool: 发布是否成功
        """
        try:
            if not self.mqtt_client:
                self.logger.warning("MQTT客户端未初始化，无法发布数据")
                return False
            
            # 检查是否超过最大未确认消息数
            if self.mqtt_inflight_messages >= self.max_inflight_messages:
                self.logger.warning(f"MQTT未确认消息数量过多 ({self.mqtt_inflight_messages}/{self.max_inflight_messages})，跳过发布")
                return False
            
            # 发布消息
            result = self.mqtt_client.publish(
                MQTT_CONFIG["topic"],
                payload=json.dumps(data),
                qos=MQTT_CONFIG["qos"],
                retain=MQTT_CONFIG.get("retain", False)
            )
            
            # 更新统计
            self.mqtt_publish_count += 1
            self.mqtt_inflight_messages += 1
            
            # 检查发布结果
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                error_msg = f"MQTT发布失败，错误码: {result.rc}"
                self.logger.error(error_msg)
                self.error_logger.log_error("mqtt_publish", error_msg)
                return False
            
            return True
        except Exception as e:
            error_msg = f"MQTT发布过程中出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("mqtt_publish", error_msg)
            return False

    def process_nmea_data(self, data):
        """处理NMEA数据"""
        try:
            # 解析NMEA数据
            msg = pynmea2.parse(data)
            
            # 只处理GGA数据
            if msg.sentence_type != 'GGA':
                return None
            
            # 提取数据
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            lat = float(msg.latitude) if msg.latitude else 0.0
            lon = float(msg.longitude) if msg.longitude else 0.0
            alt = float(msg.altitude) if msg.altitude else 0.0
            qual = int(msg.gps_qual) if msg.gps_qual else 0
            num_sats = int(msg.num_sats) if msg.num_sats else 0
            
            # 检查数据有效性
            if lat == 0.0 and lon == 0.0:
                self.logger.warning("接收到无效的GPS坐标")
                return None
            
            # 构建数据对象
            data = {
                "timestamp": timestamp,
                "latitude": lat,
                "longitude": lon,
                "altitude": alt,
                "fix_quality": qual,
                "num_sat": num_sats,
                "data_repaired": False,
                "repair_type": [],
                "data_type": "raw",
                "has_ntrip": self.ntrip_client is not None,
                "is_smoothed": False
            }
            
            return data
        except Exception as e:
            error_msg = f"处理NMEA数据时出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("nmea_processing", error_msg)
            return None

    def run(self):
        """
        主循环
        
        持续运行的主循环，处理串口数据、NTRIP数据和定期任务
        """
        self.logger.info("开始主循环")
        
        try:
            while True:
                try:
                    # 检查串口连接
                    if not self.RTK or not self.RTK.is_open:
                        self.logger.error("串口连接已断开，尝试重新连接")
                        if not self.setup_serial():
                            time.sleep(1)
                            continue
                    
                    # 读取串口数据
                    if self.RTK.in_waiting > 0:
                        data = self.RTK.readline().decode('utf-8', errors='ignore').strip()
                        
                        # 处理NMEA数据
                        if data.startswith('$'):
                            processed_data = self.process_nmea_data(data)
                            if processed_data:
                                # 保存到CSV
                                self.save_to_csv(processed_data)
                                
                                # 发布到MQTT
                                self.publish_to_mqtt(processed_data)
                                
                                # 发送GGA到NTRIP服务器
                                if data.startswith('$GPGGA') or data.startswith('$GNGGA'):
                                    self.send_gga_to_ntrip(data)
                    
                    # 接收NTRIP差分数据
                    if self.ntrip_client:
                        try:
                            self.ntrip_client.settimeout(0.1)
                            diff_data = self.ntrip_client.recv(1024)
                            if diff_data:
                                self.RTK.write(diff_data)
                        except socket.timeout:
                            pass
                        except Exception as e:
                            error_msg = f"接收NTRIP差分数据时出错: {str(e)}"
                            self.logger.error(error_msg)
                            self.error_logger.log_error("ntrip_receive", error_msg)
                            # 尝试重连
                            if network_manager.is_running():
                                network_manager.force_reconnect("ntrip")
                    
                    # 定期任务
                    current_time = time.time()
                    
                    # 检查NTRIP连接
                    if self.ntrip_client is None and current_time - self.last_ntrip_reconnect > NTRIP_CONFIG["retry_interval"]:
                        self.last_ntrip_reconnect = current_time
                        self.logger.info("尝试重新连接NTRIP服务器")
                        self.connect_ntrip_server()
                    
                    # 检查MQTT连接
                    if not self.mqtt_client and current_time - self.last_mqtt_reconnect > 10:
                        self.last_mqtt_reconnect = current_time
                        self.logger.info("尝试重新连接MQTT服务器")
                        self.setup_mqtt()
                    
                    # 检查文件管理
                    if current_time - self.last_file_check > 3600:  # 每小时检查一次
                        self.last_file_check = current_time
                        self.file_manager.manage_old_files()
                    
                    # 检查资源使用情况
                    if current_time - self.last_resource_check > self.resource_check_interval:
                        self.last_resource_check = current_time
                        self.check_resources()
                    
                    # 小延时，减少CPU使用
                    time.sleep(0.001)
                    
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    error_msg = f"主循环中出现错误: {str(e)}"
                    self.logger.error(error_msg)
                    self.error_logger.log_error("main_loop", error_msg)
                    time.sleep(1)  # 出错后短暂暂停
        except KeyboardInterrupt:
            self.logger.info("程序被用户中断")
        finally:
            self.cleanup()

    def cleanup(self):
        """
        清理资源
        
        关闭所有连接，清理资源
        """
        self.logger.info("正在清理资源...")
        
        # 关闭串口
        if hasattr(self, 'RTK') and self.RTK and self.RTK.is_open:
            self.RTK.close()
            self.logger.info("串口已关闭")
        
        # 关闭NTRIP连接
        if self.ntrip_client:
            try:
                self.ntrip_client.close()
                self.logger.info("NTRIP连接已关闭")
            except:
                pass
        
        # 关闭MQTT连接
        if self.mqtt_client:
            try:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
                self.logger.info("MQTT连接已关闭")
            except:
                pass
        
        # 管理旧文件
        if hasattr(self, 'file_manager'):
            try:
                self.file_manager.manage_old_files()
                self.logger.info("文件管理器已清理旧文件")
            except Exception as e:
                error_msg = f"清理旧文件时出错: {str(e)}"
                self.logger.error(error_msg)
                self.error_logger.log_error("file_cleanup", error_msg)
        
        self.logger.info("资源清理完成")

    def save_to_csv(self, processed_data):
        """
        将处理后的数据保存到CSV文件
        
        Args:
            processed_data (dict): 要保存的处理后数据
            
        Returns:
            bool: 保存是否成功
        """
        try:
            # 确保所有键都是可哈希类型（字符串）
            # 如果有列表类型的值，将其转换为字符串
            sanitized_data = {}
            for key, value in processed_data.items():
                if isinstance(value, list):
                    sanitized_data[key] = ','.join(map(str, value))
                else:
                    sanitized_data[key] = value
            
            # 更新CSV写入计数
            self.csv_write_count += 1
            
            # 根据当前数据动态扩展字段
            fieldnames = list(CSV_CONFIG["fieldnames"])
            for key in sanitized_data.keys():
                if key not in fieldnames:
                    fieldnames.append(key)
            self.logger.debug(f"CSV字段: {fieldnames}")
            
            # 使用文件管理器写入数据
            if self.file_manager.write_data(sanitized_data, fieldnames):
                self.logger.debug(f"CSV写入成功 -> {self.file_manager.current_file}")
                self.csv_write_success += 1
                return True
            else:
                self.logger.error("CSV写入失败")
                self.csv_write_fail += 1
                return False
                
        except Exception as e:
            error_msg = f"CSV写入失败: {str(e)}\n数据: {processed_data}"
            self.logger.error(error_msg)
            self.error_logger.log_error("csv_write", error_msg)
            self.csv_write_fail += 1
            return False

    def send_gga_to_ntrip(self, gga_data):
        """
        将GGA数据发送到NTRIP服务器
        
        Args:
            gga_data (str): GGA格式的NMEA数据
            
        Returns:
            bool: 发送是否成功
        """
        try:
            if not self.ntrip_client:
                self.logger.warning("NTRIP客户端未连接，无法发送GGA数据")
                return False
                
            # 确保数据以\r\n结尾
            if not gga_data.endswith('\r\n'):
                gga_data += '\r\n'
                
            # 发送数据
            self.ntrip_client.send(gga_data.encode())
            self.logger.debug(f"已发送GGA数据到NTRIP服务器: {gga_data.strip()}")
            return True
            
        except Exception as e:
            error_msg = f"发送GGA数据到NTRIP服务器时出错: {str(e)}"
            self.logger.error(error_msg)
            self.error_logger.log_error("send_gga", error_msg)
            return False

def main():
    """
    主函数
    
    程序入口点，初始化客户端并启动主循环
    """
    try:
        # 创建GNSS网络客户端
        gnss_client = GNSSNetClient()
        
        # 连接NTRIP服务器
        if not gnss_client.connect_ntrip_server():
            gnss_client.logger.warning("无法连接到NTRIP服务器，将继续尝试重连...")
        
        # 设置MQTT
        if not gnss_client.setup_mqtt():
            gnss_client.logger.warning("无法连接到MQTT服务器，将继续尝试重连...")
        
        # 设置串口
        if not gnss_client.setup_serial():
            gnss_client.logger.error("无法打开串口，请检查配置")
            gnss_client.error_logger.log_error("serial_setup", "无法打开串口，请检查配置")
            return
        
        # 主循环
        gnss_client.run()
        
    except KeyboardInterrupt:
        print("\n程序已被用户终止")
    except Exception as e:
        error_msg = f"程序发生意外错误: {str(e)}"
        logging.error(error_msg)
        if 'gnss_client' in locals() and hasattr(gnss_client, 'error_logger'):
            gnss_client.error_logger.log_error("main", error_msg)
        print(f"发生意外错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 清理资源
        if 'gnss_client' in locals():
            gnss_client.cleanup()
            
        # 停止网络管理器
        network_manager.stop()
        
        print("程序已退出")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"程序启动失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)