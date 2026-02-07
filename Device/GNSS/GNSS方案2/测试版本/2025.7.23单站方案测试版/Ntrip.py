#TODO GNSS客户端，采用MQTT协议发送数据
import logging
import socket
import base64
import serial
import pynmea2
import datetime
import time
import json
import csv
import sys
import os
import platform
import numpy as np
import math
import socket
from mqtt_manager import MQTTManager
from datetime import datetime, timedelta
from file_manager import FileManager
from Millimeter_level_smoothing import MillimeterPrecisionSmoother  # 导入毫米级平滑处理器
# 导入配置文件
from Config_Ntrip import (MQTT_CONFIG, NTRIP_CONFIG, SERIAL_CONFIG,
                          LOG_CONFIG, CSV_CONFIG, LOG_DIR, DATA_DIR, SAMPLING_RATE,
                          LOG_DATE_DIR, SMOOTHING_CONFIG)  # 添加SMOOTHING_CONFIG导入

class GNSSNetClient:
    def __init__(self):
        """初始化GNSS网络客户端"""
        self.module_name = 'ntrip'  # 修改模块名为ntrip
        
        # 设置日志记录器
        self.logger = self._setup_logger()
        self.logger.info("Ntrip Net Client initialized")
        
        # 系统信息记录
        self._log_system_info()
        
        # 初始化文件管理器 - 分别为原始数据和平滑数据创建文件管理器
        self.raw_file_manager = None
        self.smoothed_file_manager = None
        try:
            # 确保基础目录存在
            os.makedirs(DATA_DIR, exist_ok=True)
            
            # 初始化文件管理器
            self.raw_file_manager = FileManager(f"{self.module_name}_raw")
            self.smoothed_file_manager = FileManager(f"{self.module_name}_smoothed")
            self.logger.info("文件管理器初始化成功")
            
            # 检查目录权限
            self._check_directory_permissions()
            
        except Exception as e:
            self.logger.error(f"文件管理器初始化失败: {str(e)}")
            self.logger.warning("将继续运行，但不会保存数据到CSV文件")
            # 不抛出异常，继续运行
            
        # 检查断电恢复状态
        self.check_recovery_status()

        # 初始化其他组件
        self.ntrip_client = None
        self.mqtt_client = None  # 将使用MQTTManager替代
        self.RTK = None
        self.ntrip_initialized = False
        self.last_wait_log = time.time()
        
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
        self.mqtt_publish_count = 0  # 保留，用于记录尝试发布的消息数量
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
        self.mqtt_inflight_messages = 0  # 用于记录当前MQTT统计信息
        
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
            "incomplete_messages": 0,
            "message_types": {}
        }
        self.rtcm_cache_check_interval = 60  # 每60秒检查一次缓存状态
        self.last_rtcm_cache_check = time.time()
        
        # 添加毫米级平滑处理功能
        self.smoother = None
        if SMOOTHING_CONFIG["enabled"]:
            self.smoother = MillimeterPrecisionSmoother(
                k_neighbors=SMOOTHING_CONFIG["k_neighbors"],
                h_factor=SMOOTHING_CONFIG["h_factor"],
                polynomial_order=SMOOTHING_CONFIG["polynomial_order"],
                logger=self.logger
            )
            self.logger.info(f"毫米级平滑处理器初始化成功，邻域点数: {SMOOTHING_CONFIG['k_neighbors']}")
        
        # 收集的点数据，用于平滑处理
        self.collected_points = []
        self.max_points_to_collect = SMOOTHING_CONFIG["max_points"]
        self.last_smoothing_time = 0     # 上次平滑处理的时间
        self.smoothing_interval = SMOOTHING_CONFIG["smoothing_interval"]  # 定期平滑处理的间隔（秒）
        self.min_points_for_smoothing = SMOOTHING_CONFIG["min_points"]    # 进行平滑处理的最小点数
        self.quality_threshold = SMOOTHING_CONFIG["quality_threshold"]    # 数据质量阈值

    def _check_directory_permissions(self):
        """检查目录权限"""
        self.logger.info("开始检查目录权限...")
        
        # 如果文件管理器未初始化，则跳过
        if self.raw_file_manager is None or self.smoothed_file_manager is None:
            self.logger.warning("文件管理器未初始化，跳过目录权限检查")
            return
            
        dir_paths = [
            self.raw_file_manager.base_data_dir,  # 原始数据基础数据目录
            self.raw_file_manager.base_zip_dir,   # 原始数据基础压缩目录
            self.raw_file_manager.data_dir,       # 原始数据今日数据目录
            self.raw_file_manager.zip_dir,        # 原始数据今日压缩目录
            self.smoothed_file_manager.base_data_dir,  # 平滑数据基础数据目录
            self.smoothed_file_manager.base_zip_dir,   # 平滑数据基础压缩目录
            self.smoothed_file_manager.data_dir,       # 平滑数据今日数据目录
            self.smoothed_file_manager.zip_dir,        # 平滑数据今日压缩目录
            LOG_DIR,                                   # 日志基础目录
            LOG_DATE_DIR                               # 今日日志目录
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
            log_file = os.path.join(LOG_DATE_DIR, f'ntrip_net_{timestamp}.log')
            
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

    def check_recovery_status(self):
        """检查是否需要恢复之前的状态"""
        status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ntrip_status.json")
        
        try:
            # 创建新的状态文件
            status = {
                "start_time": time.time(),
                "pid": os.getpid(),
                "hostname": socket.gethostname() if hasattr(socket, 'gethostname') else 'unknown',
                "version": "1.0.0",
                "module": self.module_name
            }
            
            # 检查是否存在旧状态文件
            if os.path.exists(status_file):
                try:
                    with open(status_file, 'r') as f:
                        old_status = json.load(f)
                    
                    # 如果旧状态文件存在且非正常退出
                    if "shutdown_complete" not in old_status or not old_status["shutdown_complete"]:
                        # 计算上次运行距今的时间
                        last_start = old_status.get("start_time", 0)
                        elapsed = time.time() - last_start
                        
                        self.logger.warning(f"检测到程序可能非正常退出，上次运行于 {elapsed:.1f} 秒前")
                        self.logger.warning("执行恢复流程...")
                        
                        # 尝试恢复MQTT消息
                        if hasattr(self, 'mqtt_client') and self.mqtt_client:
                            self.mqtt_client.enable_message_persistence(True)
                            # 确保加载所有持久化消息
                            if hasattr(self.mqtt_client, '_load_persistent_messages'):
                                self.mqtt_client._load_persistent_messages()
                                self.logger.info("已尝试恢复MQTT消息")
                        
                        # 标记恢复状态
                        status["recovery"] = True
                        status["recovered_from"] = old_status.get("pid", "unknown")
                        status["recovery_time"] = time.time()
                except Exception as e:
                    self.logger.warning(f"无法读取旧状态文件，创建新状态: {str(e)}")
            
            # 写入新状态文件
            with open(status_file, 'w') as f:
                json.dump(status, f)
            
            self.logger.info(f"状态文件已更新: {status_file}")
            
        except Exception as e:
            self.logger.error(f"检查恢复状态时出错: {str(e)}")

    def write_to_csv(self, data, is_smoothed=False):
        """将数据写入CSV"""
        try:
            # 如果文件管理器未初始化，则跳过
            if (is_smoothed and self.smoothed_file_manager is None) or \
               (not is_smoothed and self.raw_file_manager is None):
                self.logger.debug(f"文件管理器未初始化，跳过CSV写入 (is_smoothed={is_smoothed})")
                return
                
            # 更新CSV写入计数
            self.csv_write_count += 1
            
            # 根据当前数据动态扩展字段
            fieldnames = list(CSV_CONFIG["fieldnames"])
            for key in data.keys():
                if key not in fieldnames:
                    fieldnames.append(key)
            self.logger.debug(f"CSV字段: {fieldnames}")
            
            # 标记数据是否为平滑数据
            data["smoothed"] = is_smoothed
            
            # 使用文件管理器写入数据
            if is_smoothed:
                # 写入平滑数据
                if self.smoothed_file_manager.write_data(data, fieldnames):
                    self.logger.debug(f"平滑数据CSV写入成功 -> {self.smoothed_file_manager.current_file}")
                    self.csv_write_success += 1
                else:
                    self.logger.error("平滑数据CSV写入失败")
                    self.csv_write_fail += 1
            else:
                # 写入原始数据
                if self.raw_file_manager.write_data(data, fieldnames):
                    self.logger.debug(f"原始数据CSV写入成功 -> {self.raw_file_manager.current_file}")
                    self.csv_write_success += 1
                else:
                    self.logger.error("原始数据CSV写入失败")
                    self.csv_write_fail += 1
                
        except Exception as e:
            self.logger.error(f"CSV写入失败: {str(e)}\n数据: {data}")
            self.csv_write_fail += 1
            import traceback
            self.logger.error(traceback.format_exc())

    def setup_ntrip(self):
        """设置NTRIP客户端"""
        try:
            # 记录详细的连接信息
            self.logger.info("=== NTRIP连接详情 ===")
            self.logger.info(f"服务器IP: {NTRIP_CONFIG['ip']}")
            self.logger.info(f"服务器端口: {NTRIP_CONFIG['port']}")
            self.logger.info(f"挂载点: {NTRIP_CONFIG['mountpoint']}")
            self.logger.info(f"用户名: {NTRIP_CONFIG['username']}")
            self.logger.info(f"超时设置: {NTRIP_CONFIG['timeout']}秒")
            
            # 尝试解析IP地址
            try:
                import socket
                ip_info = socket.gethostbyname(NTRIP_CONFIG["ip"])
                self.logger.info(f"IP解析结果: {ip_info}")
            except Exception as e:
                self.logger.warning(f"IP解析失败: {str(e)}")
            
            # 尝试ping服务器
            try:
                import subprocess
                ping_result = subprocess.run(
                    ["ping", "-c", "1", "-W", "2", NTRIP_CONFIG["ip"]], 
                    stdout=subprocess.PIPE, 
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=3
                )
                self.logger.info(f"Ping测试: {'成功' if ping_result.returncode == 0 else '失败'}")
                if ping_result.returncode != 0:
                    self.logger.warning(f"Ping输出: {ping_result.stdout}")
            except Exception as e:
                self.logger.warning(f"Ping测试执行失败: {str(e)}")
            
            # 创建socket连接
            self.logger.info("创建socket连接...")
            self.ntrip_client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            
            # 设置连接超时
            self.ntrip_client.settimeout(NTRIP_CONFIG["timeout"])
            self.logger.info(f"设置连接超时: {NTRIP_CONFIG['timeout']}秒")
            
            # 尝试连接
            self.logger.info(f"尝试连接到 {NTRIP_CONFIG['ip']}:{NTRIP_CONFIG['port']}...")
            self.ntrip_client.connect((NTRIP_CONFIG["ip"], NTRIP_CONFIG["port"]))
            self.logger.info("Socket连接成功")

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
            
            # 记录请求头（隐藏密码）
            log_request = ntrip_request.replace(auth, "******")
            self.logger.debug(f"NTRIP请求头:\n{log_request}")
            
            # 发送请求
            self.logger.info("发送NTRIP请求...")
            self.ntrip_client.send(ntrip_request.encode())
            self.logger.info("NTRIP请求已发送")

            # 等待并检查NTRIP响应
            self.logger.info("等待NTRIP响应...")
            response = self.ntrip_client.recv(1024)
            
            if response:
                self.logger.info(f"收到响应: {len(response)}字节")
                self.logger.debug(f"响应内容: {response[:100]}")
                
                if b"ICY 200 OK" in response:
                    self.logger.info("NTRIP连接成功")
                    self.ntrip_client.settimeout(0.1)
                    return True
                else:
                    self.logger.error(f"NTRIP连接失败: 服务器拒绝请求")
                    self.logger.error(f"响应内容: {response.decode('ascii', errors='ignore')}")
                    self.ntrip_client.close()
                    self.ntrip_client = None
                    return False
            else:
                self.logger.error("NTRIP连接失败: 未收到响应")
                self.ntrip_client.close()
                self.ntrip_client = None
                return False
                
        except socket.timeout as e:
            self.logger.error(f"NTRIP连接超时: {str(e)}")
            if hasattr(self, 'ntrip_client') and self.ntrip_client:
                self.ntrip_client.close()
            self.ntrip_client = None
            return False
        except socket.error as e:
            self.logger.error(f"NTRIP Socket错误: {str(e)}")
            if hasattr(self, 'ntrip_client') and self.ntrip_client:
                self.ntrip_client.close()
            self.ntrip_client = None
            return False
        except Exception as e:
            self.logger.error(f"NTRIP设置失败: {str(e)}")
            import traceback
            self.logger.error(f"错误详情: {traceback.format_exc()}")
            if hasattr(self, 'ntrip_client') and self.ntrip_client:
                self.ntrip_client.close()
            self.ntrip_client = None
            return False

    def publish_mqtt_message(self, topic, payload):
        """发布MQTT消息，使用MQTTManager的消息队列和持久化功能"""
        try:
            # 无论MQTT是否连接，都尝试添加消息
            # MQTTManager会处理消息队列、重试和持久化
            if self.mqtt_client:
                result = self.mqtt_client.add_message(topic, payload, qos=self.mqtt_qos)
                if result:
                    self.mqtt_publish_count += 1
                    return True
                else:
                    self.logger.warning(f"MQTT消息添加到队列失败: {topic}")
                    return False
            else:
                self.logger.warning("MQTT客户端未初始化，无法发送消息")
                return False
                
        except Exception as e:
            self.logger.error(f"发布MQTT消息时出错: {e}")
            return False
            
    def process_mqtt_queue(self):
        """处理MQTT消息队列 - 在使用MQTTManager后，此方法主要用于监控MQTT状态"""
        if self.mqtt_client:
            # 获取MQTT管理器的状态信息
            stats = self.mqtt_client.get_stats()
            
            # 更新本地统计变量，用于记录
            self.mqtt_inflight_messages = stats["queued_messages"]
            
            # 检查MQTT连接状态
            current_time = time.time()
            
            # 如果到了检查重连的时间，执行连接检查
            if hasattr(self, 'mqtt_reconnect_timer') and (current_time - self.mqtt_reconnect_timer) > self.mqtt_reconnect_interval:
                self.mqtt_reconnect_timer = current_time
                
                # 如果未连接，尝试重连
                if not stats["connected"]:
                    self.check_mqtt_connection()
            
            # 普通状态记录（每分钟一次）
            elif not stats["connected"] and current_time % 60 < 1:  # 每分钟只记录一次
                self.logger.warning(f"MQTT连接状态: {stats['connection_status']}")
                self.logger.warning(f"消息队列: {stats['queued_messages']}/{stats['queue_max_size']}")
                if stats['persistence_enabled']:
                    self.logger.warning(f"持久化队列: {stats['persistence_queue_size']}条消息")
        else:
            # MQTT客户端未初始化
            self.mqtt_inflight_messages = 0

    def setup_serial(self):
        """设置串口"""
        try:
            self.RTK = serial.Serial(
                SERIAL_CONFIG["port"],
                SERIAL_CONFIG["baudrate"],
                timeout=SERIAL_CONFIG["timeout"]
            )
            # 清空串口缓冲区
            self.RTK.reset_input_buffer()
            self.RTK.reset_output_buffer()
            self.logger.info("串口缓冲区已清空")
            self.logger.info("等待RTK模块定位...")
            
            # 添加缓冲区监控变量
            self.buffer_check_interval = 60  # 每60秒检查一次缓冲区
            self.last_buffer_check = time.time()
            self.in_waiting_max = 0  # 记录最大输入等待字节数
            
        except Exception as e:
            self.logger.error(f"串口设置失败: {str(e)}")
            raise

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
                        self.check_ntrip_connection("$GPGGA,000000,0000.0000,N,00000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n")
                
                self.last_quality = qual
                
                self.logger.debug(f"准备写入数据: {payload}")
                
                # 先写入本地CSV文件，确保数据不会丢失（原始数据）
                self.write_to_csv(payload, is_smoothed=False)
                self.logger.debug("原始数据CSV写入完成")
                
                # 如果数据质量符合要求，收集用于平滑处理的点
                should_process_smoothing = False
                if self.smoother and qual >= self.quality_threshold:
                    # 收集点数据用于平滑处理
                    point = [lon, lat, alt]  # 点格式为[经度, 纬度, 高度]
                    self.collected_points.append(point)
                    self.logger.debug(f"收集点数据: 当前已收集 {len(self.collected_points)} 个点")
                    
                    # 如果收集的点足够多，进行平滑处理
                    if len(self.collected_points) >= self.max_points_to_collect:
                        should_process_smoothing = True
                        self.logger.info(f"点数量触发平滑处理: {len(self.collected_points)} >= {self.max_points_to_collect}")
                    
                    # 检查是否需要定期进行平滑处理
                    time_since_last_smoothing = current_time - self.last_smoothing_time
                    if (time_since_last_smoothing >= self.smoothing_interval and 
                        len(self.collected_points) >= self.min_points_for_smoothing):
                        should_process_smoothing = True
                        self.logger.info(f"时间间隔触发平滑处理: {time_since_last_smoothing:.1f}秒 >= {self.smoothing_interval}秒, 点数: {len(self.collected_points)}")
                
                # 执行平滑处理
                smoothed_data = None
                if should_process_smoothing:
                    smoothed_data = self._perform_smoothing(payload)
                    self.last_smoothing_time = current_time
                    
                    if smoothed_data:
                        # 写入平滑后的数据到CSV
                        self.write_to_csv(smoothed_data, is_smoothed=True)
                        self.logger.info("平滑数据CSV写入完成")
                        
                        # 发送平滑后的数据到MQTT
                        self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(smoothed_data))
                        self.logger.info(
                            f"Publish(Smoothed GGA): lat={smoothed_data['latitude']:.6f}, lon={smoothed_data['longitude']:.6f}, "
                            f"q={smoothed_data['fix_quality']}"
                        )
                else:
                    # 如果没有执行平滑处理，使用原始数据发送MQTT
                    self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(payload))
                    self.logger.debug(
                        f"Publish(GGA): lat={msg.latitude:.6f}, lon={msg.longitude:.6f}, q={msg.gps_qual}"
                    )
                
                # 检查是否需要记录CSV写入统计
                current_time = time.time()
                if current_time - self.last_csv_log_time > self.csv_log_interval:
                    self.last_csv_log_time = current_time
                    
                    # 获取MQTT统计
                    mqtt_stats = {}
                    if self.mqtt_client:
                        mqtt_stats = self.mqtt_client.get_stats()
                    
                    self.logger.info(f"=== CSV写入情况 ===")
                    self.logger.info(f"总写入尝试: {self.csv_write_count}次 (过去{self.csv_log_interval}秒)")
                    self.logger.info(f"成功写入: {self.csv_write_success}次")
                    self.logger.info(f"失败写入: {self.csv_write_fail}次")
                    self.logger.info(f"MQTT发布: {self.mqtt_publish_count}次")
                    
                    # 更新MQTT状态信息
                    if mqtt_stats:
                        self.logger.info(f"MQTT连接状态: {mqtt_stats['connection_status']}")
                        self.logger.info(f"MQTT队列状态: {mqtt_stats['queued_messages']}/{mqtt_stats['queue_max_size']}")
                        self.logger.info(f"MQTT已发送: {mqtt_stats['sent_messages']}条")
                        if mqtt_stats['persistence_enabled']:
                            self.logger.info(f"MQTT持久化队列: {mqtt_stats['persistence_queue_size']}条")
                    else:
                        self.logger.info("MQTT未连接")
                        
                    # 文件管理器状态
                    if self.raw_file_manager:
                        self.logger.info(f"原始数据文件: {self.raw_file_manager.current_file}")
                    else:
                        self.logger.info("原始数据文件管理器未初始化")
                        
                    if self.smoothed_file_manager:
                        self.logger.info(f"平滑数据文件: {self.smoothed_file_manager.current_file}")
                    else:
                        self.logger.info("平滑数据文件管理器未初始化")
                        
                    self.logger.info(f"当前RTK质量: {qual} (卫星数: {sats})")
                    
                    # 添加平滑数据统计
                    if self.smoother:
                        self.logger.info(f"收集的点数: {len(self.collected_points)}")
                        if hasattr(self, 'last_smoothing_time'):
                            time_since_smoothing = current_time - self.last_smoothing_time
                            self.logger.info(f"距上次平滑: {time_since_smoothing:.1f}秒")
                    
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
                
                # 先写入本地CSV文件，确保数据不会丢失
                self.write_to_csv(payload)
                
                # 然后尝试发布MQTT消息，但不影响主程序流程
                self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(payload))
                self.logger.info(
                    f"Publish(RMC): lat={msg.latitude:.6f}, lon={msg.longitude:.6f}"
                )
                
        except Exception as e:
            self.logger.error(f"RMC数据处理错误: {str(e)}")

    def start(self):
        """启动GNSS网络客户端"""
        try:
            # 设置各个组件
            ntrip_connected = self.setup_ntrip()
            if not ntrip_connected:
                self.logger.warning("NTRIP连接失败，但将继续运行其他功能")
            
            mqtt_connected = False
            try:
                mqtt_connected = self.setup_mqtt()
                if not mqtt_connected:
                    self.logger.warning("MQTT连接失败，但将继续运行其他功能")
            except Exception as e:
                self.logger.error(f"MQTT设置失败: {str(e)}")
                self.logger.warning("将继续运行，但不会发布MQTT消息")
            
            serial_connected = False
            try:
                self.setup_serial()
                serial_connected = True
            except Exception as e:
                self.logger.error(f"串口设置失败: {str(e)}")
                self.logger.warning("将继续运行，但无法与GNSS接收机通信")
            
            # 记录组件状态
            self.logger.info("=== 组件状态 ===")
            self.logger.info(f"NTRIP连接: {'成功' if ntrip_connected else '失败'}")
            self.logger.info(f"MQTT连接: {'成功' if mqtt_connected else '失败'}")
            self.logger.info(f"串口连接: {'成功' if serial_connected else '失败'}")
            
            # 添加NTRIP连接状态监控
            self.last_ntrip_check = time.time()
            self.ntrip_reconnect_count = 0
            self.max_reconnect_attempts = 5
            self.reconnect_interval = 60  # 重连间隔（秒）
            self.diff_data_count = 0      # 差分数据计数
            self.last_diff_log = time.time()  # 上次记录差分数据的时间
            self.diff_log_interval = 60   # 每分钟记录一次差分数据统计
            
            # 添加MQTT连接检查
            self.mqtt_check_interval = 60  # 每60秒检查一次MQTT连接
            self.last_mqtt_check = time.time()
            
            # 记录初始状态
            self.logger.info("=== NTRIP连接状态监控初始化 ===")
            self.logger.info(f"检查间隔: {300}秒, 最大重连次数: {self.max_reconnect_attempts}")
            self.logger.info("=== 卫星数量监控初始化 ===")
            self.logger.info(f"检查间隔: {self.satellite_check_interval}秒")
            self.logger.info(f"历史记录大小: {self.max_history_size}")
            self.logger.info(f"卫星数量阈值: {self.satellite_threshold * 100}%")
            self.logger.info("=== MQTT连接监控初始化 ===")
            self.logger.info(f"检查间隔: {self.mqtt_check_interval}秒")
            
            # 记录毫米级平滑处理初始状态
            if self.smoother:
                self.logger.info("=== 毫米级平滑处理初始化 ===")
                self.logger.info(f"邻域搜索点数: {SMOOTHING_CONFIG['k_neighbors']}")
                self.logger.info(f"带宽因子: {SMOOTHING_CONFIG['h_factor']}")
                self.logger.info(f"多项式阶数: {SMOOTHING_CONFIG['polynomial_order']}")
                self.logger.info(f"最大收集点数: {self.max_points_to_collect}")
                self.logger.info(f"最小平滑点数: {self.min_points_for_smoothing}")
                self.logger.info(f"平滑处理间隔: {self.smoothing_interval}秒")
                self.logger.info(f"数据质量阈值: {self.quality_threshold} (数值越大越精确)")
            
            # 启动文件管理定时任务
            def manage_files_task():
                while True:
                    try:
                        # 在每次管理文件前重新获取采样率
                        from Config_Ntrip import SAMPLING_RATE
                        self.logger.debug(f"文件管理任务使用采样率: {SAMPLING_RATE}Hz")
                        # 分别管理原始数据和平滑数据文件
                        if self.raw_file_manager:
                            self.raw_file_manager.manage_old_files()
                        if self.smoothed_file_manager:
                            self.smoothed_file_manager.manage_old_files()
                        time.sleep(3600)  # 每小时检查一次
                    except Exception as e:
                        self.logger.error(f"文件管理任务错误: {str(e)}")
            
            # 只有在文件管理器初始化成功时才启动文件管理线程
            if self.raw_file_manager or self.smoothed_file_manager:
                import threading
                threading.Thread(target=manage_files_task, daemon=True).start()
                self.logger.info("文件管理定时任务已启动")
            else:
                self.logger.warning("文件管理器未初始化，跳过文件管理定时任务")
            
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
                
                # 定期检查MQTT连接状态
                if current_time - self.last_mqtt_check > self.mqtt_check_interval:
                    self.check_mqtt_connection()
                    self.last_mqtt_check = current_time
                
                # 处理MQTT消息队列
                self.process_mqtt_queue()
                
                # 定期检查NTRIP连接状态
                if current_time - self.last_ntrip_check > 300:  # 每5分钟检查一次
                    self.last_ntrip_check = current_time
                    if not self.ntrip_client:
                        self.logger.info("NTRIP未连接，尝试重新连接...")
                        ntrip_connected = self.setup_ntrip()
                        if ntrip_connected:
                            self.logger.info("NTRIP重连成功")
                        else:
                            self.logger.warning("NTRIP重连失败，将在下次检查时重试")
                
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
                if self.RTK and self.RTK.is_open and self.RTK.in_waiting > 0:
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
                                        
                                        if not self.ntrip_initialized and self.ntrip_client:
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
                        if self.RTK and self.RTK.is_open:
                            self.RTK.reset_input_buffer()
                            self.logger.warning("串口读取错误，已清空输入缓冲区")

                if not self.ntrip_initialized and time.time() - self.last_wait_log > 5:
                    self.logger.info("Still waiting for $GGA sentence from RTK ...")
                    self.last_wait_log = time.time()

                # 接收NTRIP数据
                if self.ntrip_client:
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
                    except Exception as e:
                        self.logger.error(f"接收NTRIP数据时出错: {str(e)}")
                        # 如果发生未知错误，尝试重连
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
            self.logger.info("=== 开始清理资源 ===")
            
            # 标记正常关闭
            status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ntrip_status.json")
            try:
                if os.path.exists(status_file):
                    with open(status_file, 'r') as f:
                        status = json.load(f)
                    
                    status["shutdown_complete"] = True
                    status["shutdown_time"] = time.time()
                    status["uptime"] = time.time() - status.get("start_time", time.time())
                    
                    with open(status_file, 'w') as f:
                        json.dump(status, f)
                    self.logger.info("状态文件已更新为正常关闭")
            except Exception as e:
                self.logger.warning(f"无法更新状态文件: {str(e)}")
            
            # 清理MQTT资源
            if self.mqtt_client:
                try:
                    self.logger.info("正在关闭MQTT连接...")
                    self.mqtt_client.disconnect()
                    # 获取最终统计
                    stats = self.mqtt_client.get_detailed_stats()
                    self.logger.info(f"MQTT统计: 已发送消息 {stats['sent_messages']}条，失败 {stats['failed_messages']}条")
                    if stats['persistence_enabled']:
                        self.logger.info(f"持久化队列中有 {stats['persistence_queue_size']}条消息")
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
            try:
                self.logger.info("正在执行文件管理...")
                if hasattr(self, 'raw_file_manager') and self.raw_file_manager:
                    self.raw_file_manager.manage_old_files()
                if hasattr(self, 'smoothed_file_manager') and self.smoothed_file_manager:
                    self.smoothed_file_manager.manage_old_files()
            except Exception as e:
                self.logger.error(f"执行文件管理时出错: {e}")
            
            # 如果有平滑处理数据，记录统计信息
            if hasattr(self, 'smoother') and self.smoother and hasattr(self, 'collected_points') and len(self.collected_points) > 0:
                self.logger.info(f"平滑处理统计: 收集了 {len(self.collected_points)} 个点")
                
            # 触发垃圾回收
            try:
                import gc
                collected = gc.collect()
                self.logger.info(f"垃圾回收: 释放了 {collected} 个对象")
            except:
                pass
                
            self.logger.info("=== 资源清理完成 ===")
            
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
                        self.auto_restart(reason="卫星数量极低")
                    
        except Exception as e:
            self.logger.error(f"分析卫星数量趋势时出错: {e}")
            
    def auto_restart(self, reason="未指定原因"):
        """自动重启程序"""
        try:
            import sys
            import os
            
            self.logger.warning("=== 执行自动重启 ===")
            self.logger.warning(f"程序已运行: {(time.time() - self.start_time) / 3600:.2f}小时")
            self.logger.warning(f"重启原因: {reason}")
            
            # 清理资源
            self.cleanup()
            
            # 获取当前脚本路径
            script_path = os.path.abspath(__file__)
            self.logger.warning(f"重启脚本: {script_path}")
            
            # 记录重启时间
            restart_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.logger.warning(f"重启时间: {restart_time}")
            
            # 创建重启标记文件
            restart_marker = os.path.join(
                self.raw_file_manager.data_dir if hasattr(self, 'raw_file_manager') else os.path.dirname(script_path),
                "restart_marker.txt"
            )
            try:
                with open(restart_marker, "a") as f:
                    f.write(f"{restart_time}: 自动重启，原因: {reason}\n")
            except Exception as e:
                self.logger.error(f"无法写入重启标记文件: {str(e)}")
                
            # 更新状态文件
            status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ntrip_status.json")
            try:
                if os.path.exists(status_file):
                    with open(status_file, 'r') as f:
                        status = json.load(f)
                    
                    status["restart"] = True
                    status["restart_time"] = time.time()
                    status["restart_reason"] = reason
                    
                    with open(status_file, 'w') as f:
                        json.dump(status, f)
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

    def setup_mqtt(self):
        """设置MQTT连接"""
        try:
            # 使用MQTTManager替代直接的MQTT客户端
            self.logger.info("初始化MQTT管理器...")
            self.mqtt_client = MQTTManager(mqtt_config=MQTT_CONFIG, module_name=self.module_name)
            
            # 设置MQTT重连检查定时器
            self.mqtt_reconnect_timer = time.time()
            self.mqtt_reconnect_interval = 60  # 每60秒检查一次MQTT连接
            self.mqtt_failure_count = 0  # MQTT连接失败计数
            self.mqtt_last_success = time.time()  # 上次MQTT连接成功时间
            
            # 启用消息持久化，确保MQTT断线时数据不丢失
            self.mqtt_client.enable_message_persistence(True)
            self.logger.info("MQTT消息持久化已启用")
            
            # 连接MQTT服务器
            if self.mqtt_client.connect():
                self.logger.info(f"MQTT连接成功: {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
                # 获取MQTT配置中的QoS
                self.mqtt_qos = MQTT_CONFIG.get("qos", 0)
                self.logger.info(f"MQTT QoS设置为: {self.mqtt_qos}")
                return True
            else:
                self.logger.error("MQTT连接失败")
                # 尽管连接失败，程序仍可继续运行，本地数据处理和存储不受影响
                return False
                
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            # 返回False但不抛出异常，确保程序可以继续运行
            self.mqtt_client = None
            return False

    def check_mqtt_connection(self):
        """主动检查MQTT连接状态并尝试重连"""
        if not self.mqtt_client:
            # 如果MQTT客户端未初始化，尝试重新设置
            self.logger.warning("MQTT客户端未初始化，尝试重新设置...")
            self.setup_mqtt()
            return
            
        stats = self.mqtt_client.get_stats()
        current_time = time.time()
        
        # 如果MQTT已连接，更新状态
        if stats["connected"]:
            self.mqtt_failure_count = 0
            self.mqtt_last_success = current_time
            return
            
        # 如果MQTT未连接，记录并尝试重连
        self.logger.warning(f"检测到MQTT连接断开，状态: {stats['connection_status']}")
        self.logger.warning(f"消息队列: {stats['queued_messages']}/{stats['queue_max_size']}")
        if stats['persistence_enabled']:
            self.logger.warning(f"持久化队列: {stats['persistence_queue_size']}条消息")
            
        # 增加失败计数
        self.mqtt_failure_count += 1
        
        # 尝试重连
        self.logger.info(f"尝试重新连接MQTT服务器 (第{self.mqtt_failure_count}次)...")
        
        # 断开旧连接（如果有）
        try:
            self.mqtt_client.disconnect()
        except:
            pass
            
        # 重新连接
        if self.mqtt_client.connect():
            self.logger.info("MQTT重连成功")
            self.mqtt_failure_count = 0
            self.mqtt_last_success = current_time
        else:
            self.logger.error("MQTT重连失败")
            
            # 检查是否需要重启应用
            if self.mqtt_failure_count >= 10 and (current_time - self.mqtt_last_success) > 3600:
                self.logger.error("MQTT连接持续失败超过1小时，执行自动重启...")
                self.auto_restart(reason="MQTT连接持续失败")

    def _perform_smoothing(self, data):
        """执行平滑处理并输出结果"""
        try:
            if not self.smoother or not SMOOTHING_CONFIG["enabled"]:
                self.logger.warning("平滑处理未启用")
                return None
                
            if len(self.collected_points) < self.min_points_for_smoothing:
                self.logger.debug(f"平滑处理条件不满足: 点数={len(self.collected_points)}/{self.min_points_for_smoothing}")
                return None
                
            self.logger.info(f"执行平滑处理: 点数={len(self.collected_points)}, 质量={data.get('fix_quality', 0)}, 卫星={data.get('num_sat', 0)}")
            
            # 进行平滑处理
            points_array = np.array(self.collected_points)
            
            try:
                self.logger.debug(f"平滑处理输入: 形状={points_array.shape}, 首点=[{points_array[0][0]:.7f}, {points_array[0][1]:.7f}, {points_array[0][2]:.3f}]")
                smoothed_points = self.smoother.process(points_array)
                self.logger.debug(f"平滑处理输出: 形状={smoothed_points.shape if smoothed_points is not None else 'None'}")
                
                # 检查平滑结果是否有效
                if len(smoothed_points) == 0 or np.isnan(smoothed_points).any():
                    self.logger.warning("平滑处理结果无效，跳过此次处理")
                    return None
                    
                # 更新最后一个点的平滑结果
                if len(smoothed_points) > 0:
                    last_smoothed = smoothed_points[-1]
                    
                    # 创建平滑后的数据副本
                    smoothed_data = data.copy()
                    
                    # 更新平滑后的坐标
                    smoothed_data["longitude"] = last_smoothed[0]
                    smoothed_data["latitude"] = last_smoothed[1]
                    smoothed_data["altitude"] = last_smoothed[2]
                    
                    # 计算原始坐标和平滑坐标的差异
                    orig_lon = data.get("longitude", 0.0)
                    orig_lat = data.get("latitude", 0.0)
                    orig_alt = data.get("altitude", 0.0)
                    
                    diff_lon = abs(last_smoothed[0] - orig_lon) * 111320 * math.cos(math.radians(orig_lat))  # 经度差(米)
                    diff_lat = abs(last_smoothed[1] - orig_lat) * 111320  # 纬度差(米)
                    diff_alt = abs(last_smoothed[2] - orig_alt)  # 高度差(米)
                    
                    self.logger.info(
                        f"平滑结果: 原始=[{orig_lon:.7f}, {orig_lat:.7f}, {orig_alt:.3f}], "
                        f"平滑后=[{last_smoothed[0]:.7f}, {last_smoothed[1]:.7f}, {last_smoothed[2]:.3f}], "
                        f"差异(米)=[经度:{diff_lon:.3f}, 纬度:{diff_lat:.3f}, 高度:{diff_alt:.3f}]"
                    )
                    
                    return smoothed_data
                    
            except Exception as e:
                self.logger.error(f"平滑算法处理失败: {str(e)}", exc_info=True)
                return None
                
            # 保留最新的一部分点，丢弃旧点
            self.collected_points = self.collected_points[-self.max_points_to_collect:]
                
        except Exception as e:
            self.logger.error(f"执行平滑处理时出错: {str(e)}", exc_info=True)
            return None

if __name__ == '__main__':
    try:
        client = GNSSNetClient()
        client.start()
    except Exception as e:
        print(f"程序启动失败: {str(e)}")
        sys.exit(1)