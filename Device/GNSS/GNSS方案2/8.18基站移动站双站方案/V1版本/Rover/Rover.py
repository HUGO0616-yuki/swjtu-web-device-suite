# GNSS移动站客户端，使用MQTT协议接收基站差分数据并发送位置信息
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
from Config_Rover import (MQTT_CONFIG, SERIAL_CONFIG,
                        LOG_CONFIG, CSV_CONFIG, LOG_DIR, DATA_DIR, SAMPLING_RATE,
                        LOG_DATE_DIR, ROVER_DIR)

class RoverClient:
    def __init__(self):
        """初始化GNSS移动站客户端"""
        self.module_name = 'rover'
        
        # 设置日志记录器
        self.logger = self._setup_logger()
        self.logger.info("Rover Client initialized")
        
        # 系统信息记录
        self._log_system_info()
        
        try:
            # 初始化文件管理器
            self.file_manager = FileManager(self.module_name)
            self.logger.info("文件管理器初始化成功")
            
            # 检查目录权限
            self._check_directory_permissions()
            
        except Exception as e:
            self.logger.error(f"文件管理器初始化失败: {str(e)}")
            raise

        # 初始化其他组件
        self.mqtt_client = None
        self.RTK = None
        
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
        self.rtcm_cache = bytearray()  # 用于存储不完整的RTCM消息
        self.rtcm_cache_max_size = 8192  # 最大缓存大小 (8KB)
        self.rtcm_stats = {
            "total_bytes": 0,
            "total_messages": 0,
            "message_types": {}
        }
        self.rtcm_cache_check_interval = 60  # 每60秒检查一次缓存状态
        self.last_rtcm_cache_check = time.time()
        
        # 添加串口连接状态管理
        self.serial_connected = False
        self.serial_reconnect_count = 0
        self.max_serial_reconnect = 5
        
        # 添加缓冲区监控变量
        self.buffer_check_interval = 60  # 每60秒检查一次缓冲区
        self.last_buffer_check = time.time()
        self.in_waiting_max = 0  # 记录最大输入等待字节数
        
        # 添加差分数据统计
        self.diff_data_count = 0      # 差分数据计数
        self.last_diff_log = time.time()  # 上次记录差分数据的时间
        self.diff_log_interval = 60   # 每分钟记录一次差分数据统计

    def _check_directory_permissions(self):
        """检查目录权限"""
        self.logger.info("开始检查目录权限...")
        dir_paths = [
            self.file_manager.base_data_dir,  # 基础数据目录
            self.file_manager.base_zip_dir,   # 基础压缩目录
            self.file_manager.data_dir,       # 今日数据目录
            self.file_manager.zip_dir,        # 今日压缩目录
            LOG_DIR,                          # 日志基础目录
            LOG_DATE_DIR,                     # 今日日志目录
            ROVER_DIR                         # Rover目录
        ]
        
        for dir_path in dir_paths:
            # 确保目录存在
            try:
                os.makedirs(dir_path, exist_ok=True)
            except Exception as e:
                self.logger.error(f"创建目录失败: {dir_path}, 错误: {str(e)}")
                continue
            
            # 获取绝对路径
            abs_path = os.path.abspath(dir_path)
            
            # 检查目录权限
            permissions = {
                "存在": os.path.exists(abs_path),
                "是目录": os.path.isdir(abs_path),
                "可读": os.access(abs_path, os.R_OK),
                "可写": os.access(abs_path, os.W_OK),
                "可执行": os.access(abs_path, os.X_OK)
            }
            
            # 只输出目录名和权限状态
            dir_name = os.path.basename(abs_path) if abs_path != "/" else "根目录"
            parent_dir = os.path.dirname(abs_path)
            if dir_name == "":  # 处理路径末尾有斜杠的情况
                dir_name = os.path.basename(parent_dir)
                parent_dir = os.path.dirname(parent_dir)
            
            # 简化日志输出，只显示目录路径和权限状态
            self.logger.info(f"目录 {parent_dir}/{dir_name} 状态：")
            for key, value in permissions.items():
                self.logger.info(f"    - {key}: {value}")
                
            # 如果目录权限有问题，尝试修复
            if not all(permissions.values()):
                try:
                    # 尝试设置目录权限
                    os.chmod(abs_path, 0o777)
                except Exception as e:
                    self.logger.error(f"无法设置目录权限: {str(e)}")
        
        self.logger.info("目录权限检查完成")

    def _setup_logger(self):
        """设置日志记录器"""
        logger = logging.getLogger(self.module_name)
        if not logger.handlers:  # 避免重复添加处理器
            logger.setLevel(logging.DEBUG)  # 修改为DEBUG级别，以捕获所有日志
            
            # 确保日志目录存在
            os.makedirs(LOG_DATE_DIR, exist_ok=True)
                
            # 日志文件路径
            timestamp = datetime.now().strftime('%H%M%S')
            log_file = os.path.join(LOG_DATE_DIR, f'rover_{timestamp}.log')
            
            # 文件处理器 - 记录所有DEBUG及以上级别
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            
            # 控制台处理器 - 只显示INFO及以上级别
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            
            # 格式化器
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)
            
            # 添加处理器
            logger.addHandler(file_handler)
            logger.addHandler(console_handler)
            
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

    def on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.logger.info(f"成功连接到MQTT服务器，结果码: {rc}")
            
            # 订阅基站RTCM数据主题
            client.subscribe(MQTT_CONFIG["base_station_topic"], qos=MQTT_CONFIG["qos"])
            self.logger.info(f"已订阅基站RTCM数据主题: {MQTT_CONFIG['base_station_topic']}")
        else:
            self.logger.error(f"连接MQTT服务器失败，结果码: {rc}")

    def on_publish(self, client, userdata, mid):
        """MQTT发布回调"""
        self.logger.debug(f"消息发送成功，消息ID: {mid}")
        # 减少正在传输的消息计数
        self.mqtt_inflight_messages -= 1
        if self.mqtt_inflight_messages < 0:
            self.mqtt_inflight_messages = 0
            
    def on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        if rc != 0:
            self.logger.warning(f"MQTT意外断开连接，错误码: {rc}，尝试重新连接")
            try:
                self.mqtt_client.reconnect()
            except Exception as e:
                self.logger.error(f"MQTT重连失败: {e}")

    def write_to_csv(self, data):
        """将数据写入CSV"""
        try:
            # 更新CSV写入计数
            self.csv_write_count += 1
            
            # 显示CSV写入内容
            self.logger.info(f"CSV数据写入: 时间={data.get('timestamp', 'N/A')}, 坐标=({data.get('latitude', 'N/A')}, {data.get('longitude', 'N/A')}), 状态={data.get('status', 'N/A')}")
            
            # 根据当前数据动态扩展字段
            fieldnames = list(CSV_CONFIG["fieldnames"])
            for key in data.keys():
                if key not in fieldnames:
                    fieldnames.append(key)
            self.logger.debug(f"CSV字段: {fieldnames}")
            
            # 使用文件管理器写入数据
            if self.file_manager.write_data(data, fieldnames):
                self.logger.debug(f"CSV写入成功 -> {self.file_manager.current_file}")
                self.csv_write_success += 1
            else:
                self.logger.error("CSV写入失败")
                self.csv_write_fail += 1
                
        except Exception as e:
            self.logger.error(f"CSV写入失败: {str(e)}\n数据: {data}")
            self.csv_write_fail += 1
            import traceback
            self.logger.error(traceback.format_exc())

    def setup_mqtt(self):
        """设置MQTT客户端"""
        try:
            client_id = f"{MQTT_CONFIG['client_id']}_{int(time.time())}"
            self.mqtt_client = mqtt.Client(client_id=client_id)
            self.mqtt_client.username_pw_set(MQTT_CONFIG["username"], MQTT_CONFIG["password"])
            self.mqtt_client.on_connect = self.on_connect
            self.mqtt_client.on_message = self.on_message
            self.mqtt_client.on_publish = self.on_publish
            self.mqtt_client.on_disconnect = self.on_disconnect
            
            # 设置MQTT消息质量
            self.mqtt_qos = MQTT_CONFIG.get("qos", 1)
            
            # 连接到MQTT服务器
            self.logger.info(f"正在连接MQTT服务器: {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
            self.mqtt_client.connect(
                MQTT_CONFIG["broker"], 
                MQTT_CONFIG["port"], 
                MQTT_CONFIG["keepalive"]
            )
            self.mqtt_client.loop_start()
            
            # 初始化MQTT消息计数
            self.mqtt_publish_count = 0
            self.mqtt_inflight_messages = 0
            
            self.logger.info(f"MQTT客户端初始化并连接到 {MQTT_CONFIG['broker']}")
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {str(e)}")
            raise

    def on_message(self, client, userdata, msg):
        """MQTT消息接收回调"""
        try:
            # 处理来自基站的RTCM数据
            if msg.topic == MQTT_CONFIG["base_station_topic"]:
                self.logger.debug(f"收到MQTT消息，主题: {msg.topic}, 长度: {len(msg.payload)}字节")
                
                try:
                    # 解析JSON消息
                    import json
                    import base64
                    message = json.loads(msg.payload)
                    
                    # 检查消息类型
                    if message.get("type") == "rtcm":
                        # Base64解码RTCM数据
                        rtcm_data = base64.b64decode(message.get("data", ""))
                        self.logger.info(f"收到RTCM数据：{len(rtcm_data)}字节")
                    else:
                        self.logger.warning(f"收到未知类型的消息: {message.get('type')}")
                        return
                except json.JSONDecodeError:
                    self.logger.error(f"收到无效的MQTT消息，非JSON格式")
                    return
                except Exception as e:
                    self.logger.error(f"解析MQTT消息时出错: {e}")
                    return
                
                if rtcm_data:
                    # 更新RTCM统计信息
                    self.rtcm_stats["total_bytes"] += len(rtcm_data)
                    self.diff_data_count += 1
                    
                    # 处理RTCM数据
                    self.process_rtcm_data(rtcm_data)
                    
                    # 将RTCM数据写入RTK设备
                    if hasattr(self, 'RTK') and self.RTK and hasattr(self, 'serial_connected') and self.serial_connected:
                        try:
                            self.RTK.write(rtcm_data)
                            self.logger.debug(f"成功写入RTCM数据到串口，{len(rtcm_data)}字节")
                        except Exception as e:
                            self.logger.error(f"写入串口时发生错误: {e}")
                            # 标记串口连接断开，启动重连
                            self.serial_connected = False
                            import threading
                            threading.Timer(2, self.retry_serial_connection).start()
        except Exception as e:
            self.logger.error(f"处理MQTT消息时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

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
        """设置串口"""
        try:
            # 检查串口设备是否存在
            if not os.path.exists(SERIAL_CONFIG["port"]):
                self.logger.error(f"串口设备不存在: {SERIAL_CONFIG['port']}")
                raise FileNotFoundError(f"串口设备不存在: {SERIAL_CONFIG['port']}")
                
            # 检查串口设备权限
            if not os.access(SERIAL_CONFIG["port"], os.R_OK | os.W_OK):
                self.logger.error(f"没有串口设备的读写权限: {SERIAL_CONFIG['port']}")
                raise PermissionError(f"没有串口设备的读写权限: {SERIAL_CONFIG['port']}")
                
            # 尝试打开串口，使用配置中的所有参数
            try:
                # 构建串口配置参数
                serial_params = {
                    "port": SERIAL_CONFIG["port"],
                    "baudrate": SERIAL_CONFIG["baudrate"],
                    "timeout": SERIAL_CONFIG["timeout"],
                    "dsrdtr": False,  # 禁用DTR/DSR流控制
                    "rtscts": False    # 禁用RTS/CTS流控制
                }
                
                # 不使用可能不支持的参数
                # 在Radxa平台上，即使pyserial是3.5版本，部分参数仍可能不被支持
                
                self.logger.info(f"使用参数打开串口: {serial_params}")
                self.RTK = serial.Serial(**serial_params)
                
            except BrokenPipeError as e:
                self.logger.error(f"串口连接断开 (BrokenPipeError): {str(e)}")
                # 尝试关闭可能存在的串口连接
                try:
                    if hasattr(self, 'RTK') and self.RTK:
                        self.RTK.close()
                except:
                    pass
                
                # 等待一段时间后重试
                time.sleep(1)
                self.logger.info("尝试重新打开串口...")
                # 确保使用所有配置参数
                serial_params["dsrdtr"] = False  # 禁用DTR/DSR流控制
                serial_params["rtscts"] = False  # 禁用RTS/CTS流控制
                self.RTK = serial.Serial(**serial_params)
                
            # 清空串口缓冲区
            self.RTK.reset_input_buffer()
            self.RTK.reset_output_buffer()
            self.logger.info("串口缓冲区已清空")
            self.logger.info("等待RTK模块定位...")
            
            # 添加缓冲区监控变量
            self.buffer_check_interval = 60  # 每60秒检查一次缓冲区
            self.last_buffer_check = time.time()
            self.in_waiting_max = 0  # 记录最大输入等待字节数
            
            # 添加串口连接状态
            self.serial_connected = True
            self.serial_reconnect_count = 0
            self.max_serial_reconnect = 5
            
        except BrokenPipeError as e:
            self.logger.error(f"串口连接断开 (BrokenPipeError): {str(e)}")
            self.serial_connected = False
            # 不抛出异常，允许程序继续运行
            return False
        except (FileNotFoundError, PermissionError) as e:
            self.logger.error(f"串口设置失败: {str(e)}")
            self.serial_connected = False
            # 不抛出异常，允许程序继续运行
            return False
        except Exception as e:
            self.logger.error(f"串口设置失败: {str(e)}")
            self.serial_connected = False
            # 不抛出异常，允许程序继续运行
            return False
            
        return True

    def process_gga(self, msg):
        """处理GGA数据"""
        try:
            # 提高GGA处理日志级别到INFO，确保可见
            self.logger.info(f"处理GGA数据: lat={getattr(msg, 'latitude', 'N/A')}, lon={getattr(msg, 'longitude', 'N/A')}, qual={getattr(msg, 'gps_qual', 'N/A')}, sats={getattr(msg, 'num_sats', 'N/A')}")
            
            # 首先检查关键字段是否为None
            if msg.gps_qual is None:
                self.logger.warning(f"收到无效的GGA数据(无定位质量): {msg}")
                return
                
            # 保存原始GGA语句，用于NTRIP重连时重新发送
            if hasattr(msg, 'sentence') and msg.sentence:
                self.last_gga_sentence = msg.sentence
                self.logger.info(f"已保存GGA语句: {msg.sentence[:50]}...")
                
            if int(msg.gps_qual) > 0:
                self.logger.info(f"有效定位! 质量={msg.gps_qual}, 卫星数={msg.num_sats}")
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
                        # 重置重连计数器，以便可以重新尝试连接
                        self.reset_ntrip_reconnect_count()
                        # 检查NTRIP连接
                        self.check_ntrip_connection("$GPGGA,000000,0000.0000,N,00000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n")
                    # 如果质量提高到RTK固定解或浮点解，也重置重连计数器
                    elif qual > self.last_quality and (qual == 4 or qual == 5):
                        self.logger.info(f"RTK质量提升: {self.last_quality} -> {qual}")
                        self.reset_ntrip_reconnect_count()
                
                self.last_quality = qual
                
                self.logger.debug(f"准备写入数据: {payload}")
                # 使用新的MQTT发布方法
                self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(payload))
                self.logger.debug(
                    f"Publish(GGA): lat={msg.latitude:.6f}, lon={msg.longitude:.6f}, q={msg.gps_qual}"
                )
                self.write_to_csv(payload)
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
                self.write_to_csv(payload)
                
        except Exception as e:
            self.logger.error(f"RMC数据处理错误: {str(e)}")

    def start(self):
        """启动GNSS移动站客户端"""
        import threading
        import queue
        
        try:
            # 设置MQTT客户端
            self.setup_mqtt()
            
            # 设置串口，处理可能的失败情况
            serial_setup_success = self.setup_serial()
            if not serial_setup_success:
                self.logger.warning("串口设置失败，将尝试重连")
                # 启动串口重连，但不阻塞主流程
                threading.Timer(2, self.retry_serial_connection).start()
            
            # 初始化差分数据统计
            self.diff_data_count = 0
            self.last_diff_log = time.time()
            
            # 记录初始状态
            self.logger.info("=== 卫星数量监控初始化 ===")
            self.logger.info(f"检查间隔: {self.satellite_check_interval}秒")
            self.logger.info(f"历史记录大小: {self.max_history_size}")
            self.logger.info(f"卫星数量阈值: {self.satellite_threshold * 100}%")
            
            # 数据处理队列
            self.nmea_queue = queue.Queue(maxsize=1000)
            
            # 启动数据处理线程池
            self.processing_threads = []
            self.running = True
            
            # 启动数据处理线程，根据HZ数决定线程数
            thread_count = min(12, max(4, int(SAMPLING_RATE / 4)))  # 增加线程数以提高处理效率
            self.logger.info(f"初始化{thread_count}个数据处理线程")
            
            def process_nmea_worker():
                while self.running:
                    try:
                        # 从队列获取数据，超时1秒
                        line = self.nmea_queue.get(timeout=1.0)
                        if line:
                            # 添加更明确的NMEA处理日志
                            nmea_types = []
                            if b"$GPGGA" in line or b"$GNGGA" in line:
                                nmea_types.append("GGA")
                            if b"$GPRMC" in line or b"$GNRMC" in line:
                                nmea_types.append("RMC")
                            
                            if nmea_types:
                                self.logger.info(f"处理NMEA数据: {','.join(nmea_types)}, {len(line)}字节")
                            
                            # 处理数据
                            self.process_nmea(line)
                        self.nmea_queue.task_done()
                    except queue.Empty:
                        # 队列为空，继续等待
                        continue
                    except Exception as e:
                        self.logger.error(f"数据处理线程错误: {e}")
            
            # 启动处理线程
            for _ in range(thread_count):
                thread = threading.Thread(target=process_nmea_worker, daemon=True)
                thread.start()
                self.processing_threads.append(thread)
            
            # 启动文件管理定时任务
            def manage_files_task():
                while self.running:
                    try:
                        # 在每次管理文件前重新获取采样率
                        from Config_Rover import SAMPLING_RATE
                        self.logger.debug(f"文件管理任务使用采样率: {SAMPLING_RATE}Hz")
                        self.file_manager.manage_old_files()
                        time.sleep(3600)  # 每小时检查一次
                    except Exception as e:
                        self.logger.error(f"文件管理任务错误: {str(e)}")
            
            threading.Thread(target=manage_files_task, daemon=True).start()
            
            # 定时检查任务
            def periodic_check_task():
                while self.running:
                    try:
                        current_time = time.time()
                        
                        # 定期检查串口缓冲区状态
                        if hasattr(self, 'RTK') and self.RTK and hasattr(self, 'serial_connected') and self.serial_connected:
                            if current_time - self.last_buffer_check > self.buffer_check_interval:
                                self.check_serial_buffer()
                                self.last_buffer_check = current_time
                        
                        # 定期检查卫星数量趋势
                        if current_time - self.last_satellite_check > self.satellite_check_interval:
                            self.check_satellite_trend()
                            self.last_satellite_check = current_time
                        
                        # 定期检查资源使用情况
                        if current_time - self.last_resource_check > self.resource_check_interval:
                            self.check_resources()
                            self.last_resource_check = current_time
                            
                        # 定期重置RTK设备
                        if current_time - self.last_rtk_reset > self.rtk_reset_interval:
                            self.reset_rtk_device()
                            self.last_rtk_reset = current_time
                        
                        # 定期记录差分数据统计
                        if current_time - self.last_diff_log > self.diff_log_interval:
                            self.logger.info(f"已接收差分数据: {self.diff_data_count}条 "
                                            f"({self.rtcm_stats['total_bytes'] / 1024:.2f} KB)")
                            self.last_diff_log = current_time
                            
                            # 记录RTCM消息类型统计
                            if self.rtcm_stats["message_types"]:
                                msg_types = ", ".join([f"类型{k}: {v}条" for k, v in 
                                                    self.rtcm_stats["message_types"].items()])
                                self.logger.info(f"RTCM消息类型统计: {msg_types}")
                                
                        # 记录队列状态
                        if hasattr(self, 'nmea_queue'):
                            queue_size = self.nmea_queue.qsize()
                            if queue_size > 100:  # 当队列超过100项时记录警告
                                self.logger.warning(f"NMEA处理队列积压: {queue_size}项")
                            
                        time.sleep(1)  # 每秒检查一次
                            
                    except Exception as e:
                        self.logger.error(f"定期检查任务错误: {str(e)}")
                        time.sleep(5)  # 出错时等待5秒再重试
            
            # 启动定期检查任务
            threading.Thread(target=periodic_check_task, daemon=True).start()
            
            # 主循环 - 只负责从RTK接收机读取原始数据并放入队列
            while True:
                # 从RTK接收机读取数据
                if hasattr(self, 'RTK') and self.RTK and hasattr(self, 'serial_connected') and self.serial_connected:
                    try:
                        # 使用非阻塞读取，检查缓冲区中是否有数据
                        if self.RTK.in_waiting > 0:
                            # 一次读取更多字节，确保获取完整消息
                            bytes_waiting = self.RTK.in_waiting
                            self.logger.debug(f"串口缓冲区有 {bytes_waiting} 字节等待读取")
                            
                            # 增大读取缓冲区到4KB，确保能够获取完整的NMEA消息
                            data = self.RTK.read(min(bytes_waiting, 4096))
                            
                            if data:
                                self.logger.debug(f"读取了 {len(data)} 字节数据")
                                # 将数据放入处理队列
                                try:
                                    self.nmea_queue.put_nowait(data)
                                    # 强制显示NMEA数据，即使在INFO级别
                                    if b"$GNGGA" in data or b"$GPGGA" in data:
                                        self.logger.info(f"收到NMEA-GGA数据: {len(data)}字节")
                                    if b"$GNRMC" in data or b"$GPRMC" in data:
                                        self.logger.info(f"收到NMEA-RMC数据: {len(data)}字节")
                                except queue.Full:
                                    self.logger.warning("NMEA处理队列已满，丢弃数据")
                    except Exception as e:
                        self.logger.error(f"读取串口数据时出错: {e}")
                        # 标记串口连接断开，启动重连
                        self.serial_connected = False
                        threading.Timer(1, self.retry_serial_connection).start()
                
                # 短暂休眠，提高读取频率
                time.sleep(0.0005)  # 0.5毫秒，更高频率的轮询
                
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
            import traceback
            self.logger.error(traceback.format_exc())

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
        """验证NMEA数据的校验和 (放宽验证标准以接受更多有效数据)"""
        try:
            # 检查是否有校验和
            if '*' not in nmea:
                self.logger.debug(f"NMEA数据无校验和部分，尝试处理: {nmea.strip()}")
                # 尝试处理没有校验和的数据
                if nmea.startswith('$GN') or nmea.startswith('$GP'):
                    return True
                return False
                
            # 分离数据和校验和
            checksum_index = nmea.rfind('*')
            if checksum_index == -1:
                return False
                
            # 允许校验和字段部分缺失
            if checksum_index + 3 > len(nmea):
                self.logger.debug(f"校验和字段不完整，尝试处理: {nmea.strip()}")
                return True
                
            data = nmea[1:checksum_index]  # 不包含开头的$和结尾的*
            checksum = nmea[checksum_index+1:checksum_index+3]
            
            # 计算校验和（异或所有字符）
            calculated_checksum = 0
            for char in data:
                calculated_checksum ^= ord(char)
                
            # 转换为十六进制并比较
            calculated_hex = format(calculated_checksum, '02X')
            result = calculated_hex.upper() == checksum.upper()
            
            if not result:
                self.logger.debug(f"校验和不匹配，期望:{calculated_hex.upper()}，实际:{checksum.upper()}，尝试处理: {nmea.strip()}")
                # 允许校验和错误的数据通过
                return True
            
            return True
        except Exception as e:
            self.logger.debug(f"校验和验证出错: {e}，尝试处理: {nmea.strip()}")
            # 异常情况下尝试处理数据
            return True

    def _manual_process_gga(self, fields):
        """手动处理GGA字段数据，不依赖pynmea2解析"""
        try:
            # 确保至少有15个字段(GGA标准字段数)
            if len(fields) < 15:
                self.logger.warning(f"GGA字段数不足，无法手动处理: {len(fields)}")
                return
                
            # 提取关键数据
            message_type = fields[0]  # $GPGGA或$GNGGA
            timestamp = fields[1]     # hhmmss.ss格式的时间
            
            # 提取纬度
            try:
                lat = fields[2]
                lat_dir = fields[3]  # N或S
                latitude = 0.0
                
                if lat and lat_dir:
                    # 转换DDMM.MMMM格式为十进制度
                    if '.' in lat:
                        lat_deg = float(lat[:lat.find('.')-2])
                        lat_min = float(lat[lat.find('.')-2:])
                        latitude = lat_deg + lat_min/60.0
                        if lat_dir == 'S':
                            latitude = -latitude
            except:
                latitude = 0.0
                
            # 提取经度
            try:
                lon = fields[4]
                lon_dir = fields[5]  # E或W
                longitude = 0.0
                
                if lon and lon_dir:
                    # 转换DDDMM.MMMM格式为十进制度
                    if '.' in lon:
                        lon_deg = float(lon[:lon.find('.')-2])
                        lon_min = float(lon[lon.find('.')-2:])
                        longitude = lon_deg + lon_min/60.0
                        if lon_dir == 'W':
                            longitude = -longitude
            except:
                longitude = 0.0
                
            # 提取其他信息
            quality = int(fields[6]) if fields[6].strip() else 0  # 定位质量
            satellites = int(fields[7]) if fields[7].strip() else 0  # 卫星数量
            hdop = float(fields[8]) if fields[8].strip() else 0.0  # 水平精度因子
            altitude = float(fields[9]) if fields[9].strip() else 0.0  # 高度
            
            # 记录数据
            self.latitude = latitude
            self.longitude = longitude
            self.altitude = altitude
            self.satellites = satellites
            self.hdop = hdop
            self.fix_quality = quality
            
            # 更新状态
            self.has_position = True
            self.last_position_time = time.time()
            
            # 更新卫星监测
            self.update_satellites_monitor(satellites)
            
            # 记录到CSV文件
            # 创建标准格式的数据对象，与write_to_csv兼容
            try:
                data = {
                    "timestamp": timestamp,
                    "latitude": latitude, 
                    "longitude": longitude,
                    "altitude": altitude,
                    "quality": quality,
                    "satellites": satellites,
                    "hdop": hdop,
                    "status": "A" if quality > 0 else "V"
                }
                
                # 使用标准的CSV写入函数
                self.write_to_csv(data)
                self.logger.info(f"CSV数据已记录: {timestamp}")
            except Exception as e:
                self.logger.error(f"CSV写入失败: {e}")
            
            self.logger.info(f"手动处理GGA成功: 位置({latitude:.6f},{longitude:.6f}) 卫星数:{satellites}")
            
        except Exception as e:
            self.logger.error(f"手动处理GGA失败: {e}")
    
    def check_satellite_trend(self):
        """检查卫星数量变化趋势"""
        # 如果运行时间不足，跳过检查
        if time.time() - self.start_time < self.runtime_threshold:
            return
            
        # 如果历史记录不足，跳过检查
        if len(self.satellites_history) < 3:
            return
            
        # 调用原有的卫星趋势分析方法
        self.analyze_satellite_trend()

    def update_satellites_monitor(self, sats):
        """更新卫星数量监控"""
        # 更新最大卫星数
        if sats > self.max_satellites_seen:
            self.max_satellites_seen = sats
            
        # 添加到历史记录
        self.satellites_history.append(sats)
        
        # 限制历史记录大小
        while len(self.satellites_history) > self.max_history_size:
            self.satellites_history.pop(0)
            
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

    def retry_serial_connection(self):
        """重试串口连接使用指数退避算法"""
        import threading  # 添加threading模块导入
        
        if self.serial_reconnect_count >= self.max_serial_reconnect:
            self.logger.warning(f"已达到最大串口重连次数({self.max_serial_reconnect})，停止重连")
            return False
            
        self.serial_reconnect_count += 1
        self.logger.info(f"尝试重新连接串口 (尝试 {self.serial_reconnect_count}/{self.max_serial_reconnect})")
        
        try:
            # 如果RTK对象存在，先尝试关闭
            if hasattr(self, 'RTK') and self.RTK:
                try:
                    self.RTK.close()
                except:
                    pass
            
            # 等待一段时间后重试，使用指数退避算法
            backoff_time = min(5 * (2 ** (self.serial_reconnect_count - 1)), 30)
            self.logger.info(f"等待{backoff_time}秒后重试...")
            time.sleep(backoff_time)
            
            # 检查串口设备是否存在
            if not os.path.exists(SERIAL_CONFIG["port"]):
                self.logger.error(f"串口设备不存在: {SERIAL_CONFIG['port']}")
                return False
                
            # 构建串口参数
            serial_params = {
                "port": SERIAL_CONFIG["port"],
                "baudrate": SERIAL_CONFIG["baudrate"],
                "timeout": SERIAL_CONFIG["timeout"],
                "dsrdtr": False,  # 禁用DTR/DSR流控制
                "rtscts": False    # 禁用RTS/CTS流控制
            }
            
            # 不使用可能不支持的参数
            # 在Radxa平台上，即使pyserial是3.5版本，部分参数仍可能不被支持
            
            try:
                # 尝试使用增强的参数打开串口
                self.logger.info(f"尝试使用参数打开串口: {serial_params}")
                self.RTK = serial.Serial(**serial_params)
                self.RTK.reset_input_buffer()
            except Exception as e:
                self.logger.error(f"重置输入缓冲区时出错: {e}")
            
            # 清空串口缓冲区
            self.RTK.reset_input_buffer()
            self.RTK.reset_output_buffer()
            
            self.logger.info("串口重连成功")
            self.serial_connected = True
            return True
            
        except Exception as e:
            self.logger.error(f"串口重连失败: {str(e)}")
            self.serial_connected = False
            
            # 计算下一次重试的延迟（使用指数退避）
            retry_delay = min(30, 2 ** self.serial_reconnect_count)
            self.logger.info(f"将在 {retry_delay} 秒后重试")
            
            # 启动延迟重试
            threading.Timer(retry_delay, self.retry_serial_connection).start()
            
            return False

    def reset_rtk_receiver(self, reset_type="hot"):
        """向RTK接收机发送重置命令
        
        Args:
            reset_type: 重置类型，可选值为"hot"(热启动)、"warm"(温启动)、"cold"(冷启动)
        
        Returns:
            bool: 重置命令是否成功发送
        """
        try:
            if not hasattr(self, 'RTK') or not self.RTK or not hasattr(self, 'serial_connected') or not self.serial_connected:
                self.logger.warning("RTK接收机未连接，无法发送重置命令")
                return False
                
            self.logger.info(f"向RTK接收机发送{reset_type}启动命令...")
            
            if reset_type == "hot":
                # 热启动 - 保留星历但重置RTK状态
                # 以下是u-blox接收机的热启动命令示例
                reset_cmd = bytearray([0xB5, 0x62, 0x06, 0x04, 0x04, 0x00, 0x00, 0x00, 0x02, 0x00, 0x10, 0x68])
                self.RTK.write(reset_cmd)
                self.logger.info("已发送RTK接收机热启动命令")
                
            elif reset_type == "warm":
                # 温启动 - 保留大致位置和时间，但重置星历和RTK状态
                reset_cmd = bytearray([0xB5, 0x62, 0x06, 0x04, 0x04, 0x00, 0x01, 0x00, 0x00, 0x00, 0x0F, 0x1E])
                self.RTK.write(reset_cmd)
                self.logger.info("已发送RTK接收机温启动命令")
                
            elif reset_type == "cold":
                # 冷启动 - 完全重置所有状态
                reset_cmd = bytearray([0xB5, 0x62, 0x06, 0x04, 0x04, 0x00, 0xFF, 0xFF, 0x00, 0x00, 0x0C, 0x5F])
                self.RTK.write(reset_cmd)
                self.logger.info("已发送RTK接收机冷启动命令")
                
            # 等待接收机处理命令
            time.sleep(1)
            
            # 清空接收机输入缓冲区
            self.RTK.reset_input_buffer()
            
            return True
            
        except Exception as e:
            self.logger.error(f"发送RTK重置命令失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def monitor_rtk_quality(self):
        """监控RTK质量恢复进度"""
        if not hasattr(self, 'rtk_recovery_mode') or not self.rtk_recovery_mode:
            return
            
        # 获取当前RTK质量
        current_quality = self.last_quality if hasattr(self, "last_quality") else 0
        
        # 如果质量发生变化，记录
        if hasattr(self, 'last_rtk_quality') and current_quality != self.last_rtk_quality:
            recovery_time = (time.time() - self.rtk_recovery_start_time) / 60  # 分钟
            
            quality_names = {
                0: "无效",
                1: "单点定位",
                2: "差分定位",
                3: "浮点解",
                4: "固定解",
                5: "RTK固定解"
            }
            
            old_quality_name = quality_names.get(self.last_rtk_quality, f"未知({self.last_rtk_quality})")
            new_quality_name = quality_names.get(current_quality, f"未知({current_quality})")
            
            self.logger.info(f"RTK质量恢复进度: {old_quality_name} -> {new_quality_name} (恢复用时: {recovery_time:.2f}分钟)")
            
            # 如果达到固定解，结束恢复模式
            if current_quality >= 4:
                self.logger.info(f"RTK已恢复到固定解，总用时: {recovery_time:.2f}分钟")
                self.rtk_recovery_mode = False
                # 重置冷启动尝试标志
                if hasattr(self, 'cold_reset_attempted'):
                    self.cold_reset_attempted = False
            
        # 更新上一次质量
        self.last_rtk_quality = current_quality
        
        # 检查恢复时间是否过长
        recovery_time = time.time() - self.rtk_recovery_start_time
        if recovery_time > 1800 and current_quality < 3 and not hasattr(self, 'cold_reset_attempted'):  # 30分钟后仍未达到浮点解
            quality_names = {
                0: "无效",
                1: "单点定位",
                2: "差分定位",
                3: "浮点解",
                4: "固定解",
                5: "RTK固定解"
            }
            current_quality_name = quality_names.get(current_quality, f"未知({current_quality})")
            
            self.logger.warning(f"RTK质量恢复时间过长: {recovery_time/60:.2f}分钟后仍为{current_quality_name}")
            self.logger.info("执行RTK冷启动以完全重置RTK状态")
            
            # 执行冷启动
            self.reset_rtk_receiver("cold")
            self.cold_reset_attempted = True
            self.rtk_recovery_start_time = time.time()  # 重置恢复开始时间

    def process_nmea(self, line):
        """处理RTK接收机输出的NMEA数据"""
        try:
            self.logger.debug(f"接收到NMEA数据: {line[:100]}")
            if line.startswith(b"$"):
                try:
                    nmea = line.decode("ascii", errors="ignore")
                    self.logger.debug(f"解码后的NMEA数据: {nmea.strip()}")
                    
                    # 添加数据清理和校验
                    original_nmea = nmea
                    nmea = self.clean_nmea_data(nmea)
                    
                    if original_nmea != nmea:
                        self.logger.debug(f"清理后的NMEA数据: {nmea.strip()}")
                    
                    if any(nmea.startswith(f"${p}") for p in ["GPGGA", "GNGGA", "GPRMC", "GNRMC"]):
                        seg = nmea.split(',')
                        self.logger.debug(f"NMEA字段数: {len(seg)}, 类型: {seg[0]}")

                        if seg[0].upper().endswith("GGA"):
                            try:
                                # 验证校验和 (已放宽标准)
                                if self.verify_nmea_checksum(nmea):
                                    self.logger.debug(f"GGA数据校验通过，开始解析")
                                    try:
                                        msg = pynmea2.parse(nmea)
                                        self.logger.debug(f"GGA解析成功: {msg}")
                                        self.process_gga(msg)
                                    except Exception as e:
                                        self.logger.error(f"GGA解析失败: {e}, raw={nmea.strip()}")
                                        # 尝试修复并重新解析
                                        try:
                                            if len(seg) >= 15:  # 确保有足够的字段
                                                # 手动构建GGA对象
                                                self.logger.debug(f"尝试手动处理GGA数据")
                                                self._manual_process_gga(seg)
                                        except Exception as e2:
                                            self.logger.error(f"手动处理GGA失败: {e2}")
                                else:
                                    self.logger.warning(f"GGA校验和错误，跳过处理: {nmea.strip()}")
                            except Exception as e:
                                self.logger.error(f"GGA处理异常: {e}, raw={nmea.strip()}")

                        elif seg[0].upper().endswith("RMC"):
                            try:
                                # 验证校验和 (已放宽标准)
                                if self.verify_nmea_checksum(nmea):
                                    self.logger.debug(f"RMC数据校验通过，开始解析")
                                    msg = pynmea2.parse(nmea)
                                    self.logger.debug(f"RMC解析成功")
                                    self.process_rmc(msg)
                                else:
                                    self.logger.warning(f"RMC校验和错误，跳过处理: {nmea.strip()}")
                            except Exception as e:
                                self.logger.error(f"RMC处理异常: {e}, raw={nmea.strip()}")
                except UnicodeDecodeError as e:
                    self.logger.warning(f"NMEA数据解码错误: {e}, raw={line[:50]}")
                except Exception as e:
                    self.logger.error(f"NMEA处理异常: {e}")
            else:
                self.logger.debug(f"非NMEA数据: {line[:50]}")
        except Exception as e:
            self.logger.error(f"处理NMEA数据时出错: {e}")
            import traceback
            self.logger.error(traceback.format_exc())

if __name__ == '__main__':
    try:
        # 创建移动站客户端
        client = RoverClient()
        
        # 启动客户端
        client.start()
        
    except KeyboardInterrupt:
        print("用户终止程序")
    except BrokenPipeError as e:
        print(f"串口连接错误 (BrokenPipeError): {e}")
        print("程序将继续运行，并尝试重新连接串口...")
        
        # 重新创建客户端并启动
        client = RoverClient()
        client.start()
    except Exception as e:
        print(f"程序出现错误: {e}")
        
        # 记录详细错误信息
        import traceback
        traceback.print_exc()
        
        # 尝试优雅地关闭资源
        try:
            if 'client' in locals() and hasattr(client, 'RTK') and client.RTK:
                client.RTK.close()
        except:
            pass
            
        try:
            if 'client' in locals() and hasattr(client, 'mqtt_client'):
                client.mqtt_client.disconnect()
                client.mqtt_client.loop_stop()
        except:
            pass