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
# 导入网络管理器
from network_manager import network_manager, ConnectionEvent, ConnectionStatus

# 在文件开头添加全局变量，控制是否使用网络管理器
USE_NETWORK_MANAGER = True  # 启用网络管理器，减少连接误判

class GNSSNetClient:
    def __init__(self):
        """初始化GNSS网络客户端"""
        # 配置基本参数
        self.module_name = "gnss_net"
        self.logger = self._setup_logger()
        self.logger.info("初始化GNSS网络客户端...")
        
        # 初始化串口参数
        self.RTK = None
        self.rtk_buffer = None
        
        # 初始化NTRIP客户端
        self.ntrip_client = None
        self.ntrip_initialized = False
        self.ntrip_host = None
        self.ntrip_port = None
        self.ntrip_user = None
        self.ntrip_password = None
        self.ntrip_mountpoint = None
        self.ntrip_reconnect_count = 0
        self.max_reconnect_attempts = 10
        self.ntrip_reconnect_delay = 5
        self.ntrip_pause = False
        
        # 初始化MQTT参数
        self.mqtt_client = None
        self.mqtt_qos = 0
        self.mqtt_config = {}
        self.mqtt_publish_count = 0
        self.mqtt_inflight_messages = 0
        self.mqtt_reconnect_timer = time.time()
        self.mqtt_reconnect_interval = 60  # 默认每60秒检查一次MQTT连接
        self.mqtt_dynamic_interval = True  # 启用动态调整MQTT重连间隔
        self.mqtt_fast_reconnect = False   # 是否处于快速重连模式
        self.mqtt_failure_count = 0        # MQTT连接失败计数
        self.mqtt_last_success = time.time()  # 上次MQTT连接成功时间
        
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
        
        # 初始化文件管理器
        self.raw_file_manager = None
        self.smoothed_file_manager = None
        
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
        
        # 网络管理器相关
        self.use_network_manager = USE_NETWORK_MANAGER
        self.network_manager_initialized = False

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

    def write_to_csv(self, data, data_type="raw"):
        """将数据写入CSV
        
        Args:
            data: 要写入的数据字典
            data_type: 数据类型，可选值为"raw"(原始NMEA数据)、"rtk"(RTK高精度数据)、"smoothed"(平滑处理后的毫米级数据)
        """
        try:
            # 检查对应的文件管理器是否初始化
            file_manager = None
            if data_type == "raw":
                file_manager = self.raw_file_manager
            elif data_type == "rtk":
                file_manager = self.rtk_file_manager
            elif data_type == "smoothed":
                file_manager = self.smoothed_file_manager
            else:
                self.logger.error(f"未知的数据类型: {data_type}")
                return
                
            if file_manager is None:
                self.logger.debug(f"文件管理器未初始化，跳过CSV写入 (data_type={data_type})")
                return
                
            # 更新CSV写入计数
            self.csv_write_count += 1
            
            # 获取所有可能的字段
            all_fieldnames = list(CSV_CONFIG["fieldnames"])
            
            # 创建数据副本，确保包含所有必要的字段
            data_copy = data.copy()
            
            # 标记数据类型
            data_copy["data_type"] = data_type
            
            # 确保所有字段都有默认值
            for field in all_fieldnames:
                if field not in data_copy:
                    if field == "smoothed":
                        data_copy[field] = (data_type == "smoothed")
                    elif field == "is_smoothed":
                        data_copy[field] = (data_type == "smoothed")
                    elif field == "has_ntrip":
                        data_copy[field] = (self.ntrip_client is not None)
                    elif field == "smoothing_time":
                        data_copy[field] = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if data_type == "smoothed" else ""
                    elif field == "data_repaired":
                        data_copy[field] = False
                    elif field == "repair_type":
                        data_copy[field] = ""
                    else:
                        data_copy[field] = ""
            
            # 使用文件管理器写入数据
            if file_manager.write_data(data_copy, all_fieldnames):
                self.logger.debug(f"{data_type}数据CSV写入成功 -> {file_manager.current_file}")
                self.csv_write_success += 1
            else:
                self.logger.error(f"{data_type}数据CSV写入失败")
                self.csv_write_fail += 1
                
        except Exception as e:
            self.logger.error(f"CSV写入失败: {str(e)}")
            self.csv_write_fail += 1
            import traceback
            self.logger.error(traceback.format_exc())

    def setup_ntrip(self):
        """设置NTRIP客户端"""
        try:
            # 保存连接参数
            self.ntrip_host = NTRIP_CONFIG["ip"]
            self.ntrip_port = NTRIP_CONFIG["port"]
            self.ntrip_user = NTRIP_CONFIG["username"]
            self.ntrip_password = NTRIP_CONFIG["password"]
            self.ntrip_mountpoint = NTRIP_CONFIG["mountpoint"]
            
            # 创建Socket
            self.ntrip_client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            
            # 设置超时
            timeout = NTRIP_CONFIG.get("timeout", 5)
            self.ntrip_client.settimeout(timeout)
            self.logger.info(f"设置连接超时: {timeout}秒")
            
            # 尝试连接
            self.logger.info(f"尝试连接到 {NTRIP_CONFIG['ip']}:{NTRIP_CONFIG['port']}...")
            
            # 使用阻塞模式进行连接
            try:
                self.ntrip_client.connect((NTRIP_CONFIG["ip"], NTRIP_CONFIG["port"]))
                self.logger.info("Socket连接成功")
            except socket.error as e:
                if e.errno == 115:  # Operation now in progress
                    self.logger.info("连接正在进行中，等待完成...")
                    # 使用select等待连接完成
                    import select
                    readable, writable, exceptional = select.select([], [self.ntrip_client], [], timeout)
                    
                    if self.ntrip_client not in writable:
                        self.logger.error("连接超时")
                        self.ntrip_client.close()
                        self.ntrip_client = None
                        return False
                else:
                    raise  # 重新抛出其他错误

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
            try:
                response = self.ntrip_client.recv(1024)
                
                if response:
                    self.logger.info(f"收到响应: {len(response)}字节")
                    self.logger.debug(f"响应内容: {response[:100]}")
                    
                    if b"ICY 200 OK" in response:
                        self.logger.info("NTRIP连接成功")
                        # 连接成功后再设置非阻塞模式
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
            except socket.error as e:
                if e.errno == 11:  # Resource temporarily unavailable
                    self.logger.warning("暂时无响应数据，将继续尝试...")
                    # 设置短超时并再次尝试
                    self.ntrip_client.settimeout(2)
                    try:
                        response = self.ntrip_client.recv(1024)
                        if b"ICY 200 OK" in response:
                            self.logger.info("NTRIP连接成功")
                            self.ntrip_client.settimeout(0.1)
                            return True
                    except:
                        self.logger.error("NTRIP连接失败: 无法获取响应")
                        self.ntrip_client.close()
                        self.ntrip_client = None
                        return False
                else:
                    raise  # 重新抛出其他错误
                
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
            # 检查MQTT客户端
            if not self.mqtt_client:
                self.logger.warning("MQTT客户端未初始化，无法发送消息")
                return False
            
            # 获取队列状态
            stats = self.mqtt_client.get_stats()
            queue_usage = stats.get("queue_usage", 0)
            reception_paused = stats.get("reception_paused", False)
            
            # 区分关键消息和普通消息
            is_critical = topic.endswith('/status') or topic.endswith('/heartbeat') or topic.endswith('/error')
            
            # 如果消息接收已暂停且不是关键消息，则丢弃
            if reception_paused and not is_critical:
                self.logger.warning(f"MQTT消息接收已暂停，非关键消息已丢弃: {topic}")
                return False
                
            # 检查队列使用率，如果超过80%且不是关键消息，则丢弃
            if queue_usage > 0.8 and not is_critical:
                self.logger.warning(f"MQTT队列使用率过高 ({queue_usage:.2f})，非关键消息已丢弃: {topic}")
                return False
            
            # 添加消息到队列
            result = self.mqtt_client.add_message(topic, payload, qos=self.mqtt_qos)
            if result:
                self.mqtt_publish_count += 1
                return True
            else:
                if not is_critical:
                    # 非关键消息添加失败，只记录日志
                    self.logger.warning(f"MQTT消息添加到队列失败: {topic}")
                else:
                    # 关键消息添加失败，进行重试
                    self.logger.error(f"关键MQTT消息添加到队列失败，尝试强制添加: {topic}")
                    # 检查网络连接，可能需要重连
                    self.check_mqtt_connection()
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
            
            # 根据连接状态动态调整重连频率
            if hasattr(self, 'mqtt_dynamic_interval') and self.mqtt_dynamic_interval:
                if not stats.get("connected", False):
                    # 如果未连接，检查是否应该进入快速重连模式
                    disconnect_duration = current_time - self.mqtt_last_success
                    
                    # 动态调整重连间隔
                    if disconnect_duration > 1800:  # 30分钟以上
                        # 极长时间断联，每10秒尝试一次
                        if self.mqtt_reconnect_interval != 10:
                            self.logger.warning(f"MQTT长时间断联({int(disconnect_duration/60)}分钟)，切换到快速重连模式(10秒)")
                        self.mqtt_reconnect_interval = 10
                        self.mqtt_fast_reconnect = True
                    elif disconnect_duration > 600:  # 10分钟以上
                        # 长时间断联，每30秒尝试一次
                        if self.mqtt_reconnect_interval != 30:
                            self.logger.warning(f"MQTT中等时间断联({int(disconnect_duration/60)}分钟)，切换到中速重连模式(30秒)")
                        self.mqtt_reconnect_interval = 30
                        self.mqtt_fast_reconnect = True
                    elif disconnect_duration > 60:  # 1分钟以上
                        # 短时间断联，每60秒尝试一次（默认值）
                        self.mqtt_reconnect_interval = 60
                        self.mqtt_fast_reconnect = False
                else:
                    # 如果已连接，恢复正常重连间隔
                    if self.mqtt_reconnect_interval != 60:
                        self.mqtt_reconnect_interval = 60
                        if self.mqtt_fast_reconnect:
                            self.logger.info("MQTT连接已恢复，返回正常检查间隔(60秒)")
                        self.mqtt_fast_reconnect = False
            
            # 如果到了检查重连的时间，执行连接检查
            if (current_time - self.mqtt_reconnect_timer) > self.mqtt_reconnect_interval:
                self.mqtt_reconnect_timer = current_time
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
                        self.check_ntrip_connection("$GPGGA,000000,000000,N,00000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n")
                
                self.last_quality = qual
                
                # 增加定位数据的日志输出，确保即使NTRIP连接失败也能看到数据
                ntrip_status = "已连接" if (self.ntrip_client is not None) else "未连接"
                self.logger.info(f"定位数据: 纬度={lat:.6f}, 经度={lon:.6f}, 高度={alt:.2f}m, 质量={qual}, 卫星={sats}, NTRIP={ntrip_status}")
                
                # 第一步：处理并保存原始NMEA数据到raw目录
                raw_payload = payload.copy()
                raw_payload["has_ntrip"] = (self.ntrip_client is not None)
                self.write_to_csv(raw_payload, data_type="raw")
                self.logger.debug("原始NMEA数据已保存到raw目录")
                
                # 第二步：如果NTRIP连接成功，处理并保存RTK高精度数据到rtk目录
                if self.ntrip_client is not None:
                    rtk_payload = payload.copy()
                    rtk_payload["has_ntrip"] = True
                    self.write_to_csv(rtk_payload, data_type="rtk")
                    self.logger.debug("RTK高精度数据已保存到rtk目录")
                    
                    # 发布RTK数据到MQTT
                    self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(rtk_payload))
                    self.logger.debug(f"Publish(RTK): lat={rtk_payload['latitude']:.6f}, lon={rtk_payload['longitude']:.6f}, q={rtk_payload['fix_quality']}")
                    
                    # 第三步：如果数据质量符合要求，进行平滑处理并保存到smooth目录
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
                    if should_process_smoothing:
                        smoothed_data = self._perform_smoothing(rtk_payload)
                        self.last_smoothing_time = current_time
                        
                        if smoothed_data:
                            # 写入平滑后的数据到smooth目录
                            self.write_to_csv(smoothed_data, data_type="smoothed")
                            self.logger.info("平滑处理数据已保存到smooth目录")
                            
                            # 发送平滑后的数据到MQTT
                            self.publish_mqtt_message(MQTT_CONFIG["topic"] + "/smooth", json.dumps(smoothed_data))
                            self.logger.info(
                                f"Publish(Smoothed): lat={smoothed_data['latitude']:.6f}, lon={smoothed_data['longitude']:.6f}, "
                                f"q={smoothed_data['fix_quality']}"
                            )
                else:
                    # 如果NTRIP未连接，只发布原始数据到MQTT
                    self.publish_mqtt_message(MQTT_CONFIG["topic"], json.dumps(raw_payload))
                    self.logger.debug(
                        f"Publish(Raw): lat={raw_payload['latitude']:.6f}, lon={raw_payload['longitude']:.6f}, q={raw_payload['fix_quality']}"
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
                    
                    if self.rtk_file_manager:
                        self.logger.info(f"RTK数据文件: {self.rtk_file_manager.current_file}")
                    else:
                        self.logger.info("RTK数据文件管理器未初始化")
                        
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
            self.logger.info("启动GNSS网络客户端...")
            
            # 检查是否已有实例在运行
            if self._check_already_running():
                self.logger.error("检测到另一个Ntrip实例正在运行，退出程序!")
                return False
            
            # 创建PID文件
            try:
                pid_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ntrip.pid")
                with open(pid_file, 'w') as f:
                    f.write(str(os.getpid()))
                self.logger.info(f"已创建PID文件: {pid_file}")
            except Exception as e:
                self.logger.warning(f"创建PID文件失败: {str(e)}")
            
            # 设置网络管理器
            self.use_network_manager = USE_NETWORK_MANAGER
            self.network_manager_initialized = False
            
            # 初始化文件管理器
            from file_manager import FileManager
            self.raw_file_manager = FileManager("ntrip_raw")  # 原始NMEA数据
            self.rtk_file_manager = FileManager("ntrip_rtk")  # RTK高精度数据
            self.smoothed_file_manager = FileManager("ntrip_smoothed")  # 平滑处理后的毫米级数据
            self.logger.info("文件管理器初始化成功")
            
            # 初始化统计信息
            self.stats = {
                "ntrip_data_received": 0,
                "gnss_data_received": 0,
                "messages_sent": 0,
                "errors": 0
            }
            self.ntrip_receive_count = 0
            self.gnss_receive_count = 0
            
            # 初始化网络管理器（如果启用）
            if self.use_network_manager:
                self._init_network_manager()
            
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
            
            # 设置各种检查间隔
            self.last_ntrip_check = time.time()
            self.last_wait_log = time.time()
            self.diff_data_count = 0
            self.diff_log_interval = 300  # 每5分钟记录一次差分数据状态
            self.last_diff_log = time.time()
            self.last_mqtt_check = time.time()
            self.mqtt_check_interval = self.mqtt_reconnect_interval  # 初始设置为默认值
            self.last_rtk_reset = time.time()
            self.rtk_reset_interval = 86400  # 每24小时重置一次RTK设备
            self.last_buffer_check = time.time()
            self.buffer_check_interval = 3600  # 每小时检查一次缓冲区状态
            self.last_rtcm_cache_check = time.time()
            self.rtcm_cache_check_interval = 3600  # 每小时检查一次RTCM缓存状态
            self.last_resource_check = time.time()
            self.resource_check_interval = 1800  # 每30分钟检查一次资源使用情况
            
            # 添加NTRIP连接状态监控
            self.ntrip_reconnect_count = 0
            self.max_reconnect_attempts = 5
            self.reconnect_interval = 60  # 重连间隔（秒）
            self.diff_data_count = 0      # 差分数据计数
            self.last_diff_log = time.time()  # 上次记录差分数据的时间
            self.diff_log_interval = 60   # 每分钟记录一次差分数据统计
            
            # 网络管理器动态调整间隔
            if self.use_network_manager and self.network_manager_initialized:
                # 使用网络管理器的动态频率调整
                self.logger.info("启用网络管理器动态频率调整")
                # 注意：检查间隔已在_init_network_manager方法中设置，这里不再重复设置
            else:
                # 添加MQTT连接检查（传统方式）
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
                
                # 定期执行的维护任务
                self._perform_periodic_tasks(current_time)
                
                # 处理MQTT消息队列
                self.process_mqtt_queue()
                
                # 处理NTRIP数据
                self._process_ntrip_data()
                
                # 处理GNSS数据
                self._process_gnss_data()
                    
                # 轻松一点，降低CPU使用率
                time.sleep(0.01)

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
            
            # 停止网络管理器
            if self.use_network_manager and self.network_manager_initialized:
                try:
                    self.logger.info("正在停止网络管理器...")
                    network_manager.stop()
                except Exception as e:
                    self.logger.error(f"停止网络管理器时出错: {e}")
            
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
        # 如果使用网络管理器，则通过网络管理器检查
        if self.use_network_manager and self.network_manager_initialized:
            is_connected = network_manager.check_connection("ntrip")
            
            # 如果连接正常且需要发送NMEA数据，则发送
            if is_connected and nmea and self.ntrip_client:
                try:
                    self.ntrip_client.send(nmea.encode())
                except:
                    pass
                    
            return is_connected
        
        # 否则使用原始方法检查
        try:
            # 尝试发送GGA数据到NTRIP服务器
            self.logger.info("=== 检查NTRIP连接状态 ===")
            self.logger.info(f"NTRIP服务器: {NTRIP_CONFIG['ip']}:{NTRIP_CONFIG['port']}")
            self.logger.info(f"挂载点: {NTRIP_CONFIG['mountpoint']}")
            
            try:
                self.logger.info("发送GGA数据到NTRIP服务器...")
                self.ntrip_client.send((nmea + "\r\n").encode())
                
                # 保存原始超时设置
                original_timeout = self.ntrip_client.gettimeout()
                
                # 尝试接收数据（使用较短的超时时间）
                self.ntrip_client.settimeout(0.5)  # 只等待0.5秒
                self.logger.info("等待NTRIP服务器响应...")
                
                try:
                    response = self.ntrip_client.recv(1024)
                    if response:
                        self.logger.info(f"NTRIP连接正常，收到差分数据: {len(response)}字节")
                        # 尝试解析RTCM消息类型
                        if len(response) > 3 and response[0] == 0xD3:
                            msg_length = (response[1] << 8) + response[2]
                            msg_type = (response[3] << 4) + (response[4] >> 4)
                            self.logger.info(f"RTCM消息类型: {msg_type}, 长度: {msg_length}字节")
                        self.ntrip_client.settimeout(original_timeout)
                        
                        # 重置失败计数
                        if hasattr(self, 'ntrip_check_failures'):
                            self.ntrip_check_failures = 0
                        return True
                except socket.timeout:
                    # 超时但不一定表示连接断开
                    self.logger.info("NTRIP服务器暂时没有数据返回，但连接可能正常")
                    
                    # 增加连接失败计数
                    if not hasattr(self, 'ntrip_check_failures'):
                        self.ntrip_check_failures = 0
                    self.ntrip_check_failures += 1
                    
                    # 只有连续多次检查失败才判断为连接断开
                    if self.ntrip_check_failures >= 3:
                        self.logger.warning(f"NTRIP连接连续{self.ntrip_check_failures}次无响应，尝试重新连接...")
                        self.reconnect_ntrip()
                        return False
                    else:
                        self.logger.info(f"NTRIP服务器暂时没有数据返回，但连接可能正常 (失败计数: {self.ntrip_check_failures}/3)")
                        self.ntrip_client.settimeout(original_timeout)
                        return True  # 仍然认为连接正常
                
                # 恢复原始超时设置
                self.ntrip_client.settimeout(original_timeout)
                
                # 如果代码执行到这里，说明没有收到数据也没有超时
                # 尝试发送标准GGA消息
                self.logger.warning("NTRIP服务器没有返回数据，尝试发送标准GGA消息...")
                standard_gga = "$GPGGA,000000,3042.1254,N,10402.7810,E,1,08,1.0,0.0,M,0.0,M,,0000*64\r\n"
                self.ntrip_client.send(standard_gga.encode())
                
                # 再次尝试接收
                try:
                    self.ntrip_client.settimeout(0.5)
                    response = self.ntrip_client.recv(1024)
                    if response:
                        self.logger.info(f"使用标准GGA消息成功激活差分数据流: {len(response)}字节")
                        self.ntrip_client.settimeout(original_timeout)
                        return True
                except socket.timeout:
                    # 再次超时，增加失败计数
                    if not hasattr(self, 'ntrip_check_failures'):
                        self.ntrip_check_failures = 0
                    self.ntrip_check_failures += 1
                    
                    if self.ntrip_check_failures >= 3:
                        self.logger.warning(f"使用标准GGA消息仍未收到响应，连续失败次数: {self.ntrip_check_failures}")
                        self.ntrip_client.settimeout(original_timeout)
                        # 尝试重新连接
                        self.reconnect_ntrip()
                        return False
                    else:
                        self.logger.info(f"使用标准GGA消息仍未收到响应，但连接可能正常 (失败计数: {self.ntrip_check_failures}/3)")
                        self.ntrip_client.settimeout(original_timeout)
                        return True
                
                self.ntrip_client.settimeout(original_timeout)
                return False
                
            except (ConnectionError, socket.error) as e:
                # 这些异常表示实际的连接问题
                self.logger.warning(f"NTRIP连接检查失败: {str(e)}")
                self.reconnect_ntrip()
                return False
        except Exception as e:
            self.logger.error(f"检查NTRIP连接时出错: {str(e)}")
            return False

    def reconnect_ntrip(self):
        """重新连接NTRIP服务器"""
        # 如果使用网络管理器，则通过网络管理器重连
        if self.use_network_manager and self.network_manager_initialized:
            self.logger.info("通过网络管理器重连NTRIP服务器...")
            return network_manager.force_reconnect("ntrip")
        
        # 否则使用原始方式重连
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
            # 先检查是否有现有连接并断开
            if self.mqtt_client:
                try:
                    self.logger.info("检测到现有MQTT连接，尝试断开...")
                    self.mqtt_client.disconnect()
                    time.sleep(1)  # 等待断开完成
                except:
                    pass
            
            # 使用MQTTManager替代直接的MQTT客户端
            self.logger.info("初始化MQTT管理器...")
            self.mqtt_client = MQTTManager(mqtt_config=MQTT_CONFIG, module_name=self.module_name)
            
            # 设置MQTT重连检查定时器
            self.mqtt_reconnect_timer = time.time()
            self.mqtt_reconnect_interval = 60  # 默认每60秒检查一次MQTT连接
            self.mqtt_failure_count = 0  # MQTT连接失败计数
            self.mqtt_last_success = time.time()  # 上次MQTT连接成功时间
            self.mqtt_fast_reconnect = False  # 是否处于快速重连模式
            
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
        # 如果使用网络管理器，则通过网络管理器检查
        if self.use_network_manager and self.network_manager_initialized:
            return network_manager.check_connection("mqtt")
        
        # 否则使用原始方法检查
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
            
            # 检查是否之前消息接收被暂停
            if stats.get("reception_paused", False):
                self.logger.info("检测到消息接收已暂停，检查队列状态")
                # 如果队列使用率已降至安全水平，恢复接收
                queue_usage = stats.get("queue_usage", 0)
                if queue_usage <= 0.7:  # 低于70%时恢复接收
                    self.logger.info("队列使用率已降至安全水平，恢复消息接收")
                    self.mqtt_client.resume_message_reception()
            
            return True
            
        # 计算断联时间
        disconnect_duration = current_time - self.mqtt_last_success
        
        # 如果MQTT未连接，记录并尝试重连
        self.logger.warning(f"检测到MQTT连接断开，状态: {stats['connection_status']}, 断联时间: {int(disconnect_duration)}秒")
        self.logger.warning(f"消息队列: {stats['queued_messages']}/{stats['queue_max_size']}")
        if stats.get('persistence_enabled', False):
            self.logger.warning(f"持久化队列: {stats.get('persistence_queue_size', 0)}条消息")
            
        # 增加失败计数
        self.mqtt_failure_count += 1
        
        # 检查是否需要进行网络重置
        if disconnect_duration > 3600:  # 断联超过1小时
            # 每小时尝试一次网络重置
            if disconnect_duration % 3600 < 120:  # 在每小时的前2分钟触发重置
                self.logger.error(f"MQTT连接断开超过{int(disconnect_duration/3600)}小时，执行网络重置...")
                self.reset_network_connection()
                return False
                
        # 检测网络连接
        has_network = self._check_network_connection()
        
        if has_network:
            self.logger.info(f"网络连接正常，尝试立即重连MQTT服务器 (第{self.mqtt_failure_count}次)...")
            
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
                # 恢复到正常重连间隔
                self.mqtt_reconnect_interval = 60
                self.mqtt_fast_reconnect = False
                return True
            else:
                self.logger.error("MQTT重连失败")
                
                # 极端情况下，完全重置MQTT连接
                if self.mqtt_failure_count > 30:  # 连续30次失败后重置
                    self.logger.warning("MQTT连接持续失败，尝试完全重置连接...")
                    self.mqtt_client = None
                    self.setup_mqtt()
                return False
        else:
            self.logger.warning(f"网络连接不可用，暂时不尝试MQTT重连 (断联时间: {int(disconnect_duration)}秒)")
            # 暂停接收消息，避免队列溢出
            if hasattr(self.mqtt_client, 'reception_paused') and not self.mqtt_client.reception_paused:
                self.mqtt_client.pause_message_reception()
                
            # 如果断联时间过长，记录特殊日志
            if disconnect_duration > 3600:
                self.logger.error(f"MQTT连接断开超过1小时，尝试重置网络...")
                # 这里可以添加重置网络的命令，例如：
                # os.system("sudo ifconfig eth0 down && sudo ifconfig eth0 up")
                # 或者创建一个信号文件，让外部脚本处理网络重置
                try:
                    with open("/tmp/reset_network", "w") as f:
                        f.write(f"MQTT连接断开时间: {int(disconnect_duration)}秒\n")
                except:
                    pass
            return False

    # 已删除 _check_network_connection 方法，使用网络管理器替代
    
    def reset_network_connection(self):
        """重置网络连接，适用于长时间断联的情况"""
        # 如果使用网络管理器，则通过网络管理器重置网络
        if self.use_network_manager and self.network_manager_initialized:
            self.logger.info("通过网络管理器重置网络连接...")
            # 强制检查网络
            network_manager.check_network(force=True)
            # 强制重连MQTT和NTRIP
            network_manager.force_reconnect("mqtt")
            network_manager.force_reconnect("ntrip")
            return True
            
        # 如果未使用网络管理器，则使用原始方式重置
        try:
            self.logger.warning("执行网络连接重置程序...")
            
            # 先尝试重置EC20模块（如果存在）
            import os
            import subprocess
            import time
            
            # 检查EC20状态脚本是否存在
            status_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "status_ec20_ntrip.sh")
            stop_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stop_ec20_ntrip.sh")
            start_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_ec20_ntrip.sh")
            
            # 创建重置标志文件
            reset_flag_file = "/tmp/ec20_reset_in_progress"
            if os.path.exists(reset_flag_file):
                # 如果标志文件存在且创建时间不超过5分钟，则不执行重置
                file_time = os.path.getctime(reset_flag_file)
                if time.time() - file_time < 300:
                    self.logger.warning("EC20重置正在进行中，跳过本次重置")
                    return False
                    
            # 创建新的重置标志文件
            with open(reset_flag_file, "w") as f:
                f.write(f"Reset started at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                
            self.logger.warning("停止EC20服务...")
            if os.path.exists(stop_script):
                subprocess.call(["bash", stop_script])
                time.sleep(5)  # 等待服务停止
                
            self.logger.warning("启动EC20服务...")
            if os.path.exists(start_script):
                subprocess.call(["bash", start_script])
                time.sleep(10)  # 等待服务启动
                
            # 检查EC20状态
            if os.path.exists(status_script):
                self.logger.info("检查EC20状态...")
                try:
                    status = subprocess.check_output(["bash", status_script]).decode().strip()
                    self.logger.info(f"EC20状态: {status}")
                except:
                    self.logger.error("无法获取EC20状态")
                    
            # 删除重置标志文件
            if os.path.exists(reset_flag_file):
                os.remove(reset_flag_file)
                
            # 重新设置MQTT连接
            self.logger.info("重置MQTT连接...")
            if self.mqtt_client:
                try:
                    self.mqtt_client.disconnect()
                except:
                    pass
                    
            time.sleep(5)
            self.mqtt_client = None
            self.setup_mqtt()
            
            return True
            
        except Exception as e:
            self.logger.error(f"重置网络连接失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def _perform_smoothing(self, data):
        """执行平滑处理并输出结果
        
        Args:
            data: 要进行平滑处理的数据字典，通常是RTK高精度数据
            
        Returns:
            平滑处理后的数据字典，如果处理失败则返回None
        """
        try:
            if not self.smoother or not SMOOTHING_CONFIG["enabled"]:
                self.logger.warning("平滑处理未启用")
                return None
                
            if len(self.collected_points) < self.min_points_for_smoothing:
                self.logger.debug(f"平滑处理条件不满足: 点数={len(self.collected_points)}/{self.min_points_for_smoothing}")
                return None
                
            # 记录平滑处理的详细信息
            self.logger.info(f"执行平滑处理: 点数={len(self.collected_points)}, 质量={data.get('fix_quality', 0)}, 卫星={data.get('num_sat', 0)}")
            self.logger.info(f"平滑处理参数: k_neighbors={self.smoother.k_neighbors}, h_factor={self.smoother.h_factor}, polynomial_order={self.smoother.polynomial_order}")
            
            # 进行平滑处理
            points_array = np.array(self.collected_points)
            
            try:
                # 记录输入数据的详细信息
                self.logger.debug(f"平滑处理输入: 形状={points_array.shape}, 首点=[{points_array[0][0]:.7f}, {points_array[0][1]:.7f}, {points_array[0][2]:.3f}]")
                
                # 执行平滑处理
                smoothed_points = self.smoother.process(points_array)
                self.logger.debug(f"平滑处理输出: 形状={smoothed_points.shape if smoothed_points is not None else 'None'}")
                
                # 检查平滑结果是否有效
                if smoothed_points is None or len(smoothed_points) == 0 or np.isnan(smoothed_points).any():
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
                    
                    # 计算坐标差异（米）
                    diff_lon = abs(last_smoothed[0] - orig_lon) * 111320 * math.cos(math.radians(orig_lat))  # 经度差(米)
                    diff_lat = abs(last_smoothed[1] - orig_lat) * 111320  # 纬度差(米)
                    diff_alt = abs(last_smoothed[2] - orig_alt)  # 高度差(米)
                    
                    # 计算总体差异（米）
                    total_diff = math.sqrt(diff_lon**2 + diff_lat**2 + diff_alt**2)
                    
                    # 记录详细的平滑结果
                    self.logger.info(
                        f"平滑结果: 原始=[{orig_lon:.7f}, {orig_lat:.7f}, {orig_alt:.3f}], "
                        f"平滑后=[{last_smoothed[0]:.7f}, {last_smoothed[1]:.7f}, {last_smoothed[2]:.3f}], "
                        f"差异(米)=[经度:{diff_lon:.3f}, 纬度:{diff_lat:.3f}, 高度:{diff_alt:.3f}, 总体:{total_diff:.3f}]"
                    )
                    
                    # 添加平滑处理的元数据
                    smoothed_data["smoothing_info"] = {
                        "points_used": len(self.collected_points),
                        "diff_meters": {
                            "lon": diff_lon,
                            "lat": diff_lat,
                            "alt": diff_alt,
                            "total": total_diff
                        },
                        "smoothing_params": {
                            "k_neighbors": self.smoother.k_neighbors,
                            "h_factor": self.smoother.h_factor,
                            "polynomial_order": self.smoother.polynomial_order
                        }
                    }
                    
                    # 添加平滑处理标记
                    smoothed_data["is_smoothed"] = True
                    smoothed_data["smoothing_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    
                    return smoothed_data
                    
            except Exception as e:
                self.logger.error(f"平滑算法处理失败: {str(e)}", exc_info=True)
                return None
                
            # 保留最新的一部分点，丢弃旧点
            if len(self.collected_points) > self.max_points_to_collect:
                self.collected_points = self.collected_points[-self.max_points_to_collect:]
                self.logger.debug(f"保留最新的 {self.max_points_to_collect} 个点，丢弃旧点")
                
        except Exception as e:
            self.logger.error(f"执行平滑处理时出错: {str(e)}", exc_info=True)
            return None

    def _perform_periodic_tasks(self, current_time):
        """执行定期维护任务"""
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
        
        # 定期输出系统状态
        if not hasattr(self, 'last_status_check'):
            self.last_status_check = current_time
            self.status_check_interval = 60  # 每60秒检查一次系统状态
        
        if current_time - self.last_status_check > self.status_check_interval:
            self.check_system_status()
            self.last_status_check = current_time
        
        # 如果不使用网络管理器，则使用原始方式检查连接
        if not self.use_network_manager or not self.network_manager_initialized:
            # 更新MQTT检查间隔为动态计算的值
            self.mqtt_check_interval = self.mqtt_reconnect_interval
            
            # 定期检查MQTT连接状态
            if current_time - self.last_mqtt_check > self.mqtt_check_interval:
                self.check_mqtt_connection()
                self.last_mqtt_check = current_time

    def check_system_status(self):
        """检查并输出系统状态"""
        try:
            self.logger.info("=== 系统状态检查 ===")
            
            # 1. 检查RTK设备状态
            rtk_status = "已连接" if (self.RTK and self.RTK.is_open) else "未连接"
            self.logger.info(f"RTK设备状态: {rtk_status}")
            if self.RTK and self.RTK.is_open:
                self.logger.info(f"RTK设备端口: {self.RTK.port}, 波特率: {self.RTK.baudrate}")
                if hasattr(self, 'gnss_receive_count'):
                    self.logger.info(f"已接收GNSS数据: {self.gnss_receive_count}条")
                if hasattr(self, 'last_gnss_data_time'):
                    time_since_last = time.time() - self.last_gnss_data_time
                    self.logger.info(f"距离上次接收GNSS数据: {time_since_last:.1f}秒")
            
            # 2. 检查NTRIP连接状态
            ntrip_status = "已连接" if self.ntrip_client is not None else "未连接"
            self.logger.info(f"NTRIP连接状态: {ntrip_status}")
            if self.ntrip_client is not None:
                self.logger.info(f"NTRIP服务器: {self.ntrip_host}:{self.ntrip_port}, 挂载点: {self.ntrip_mountpoint}")
                if hasattr(self, 'ntrip_receive_count'):
                    self.logger.info(f"已接收NTRIP数据: {self.ntrip_receive_count}条")
            else:
                self.logger.info(f"NTRIP重连次数: {self.ntrip_reconnect_count}/{self.max_reconnect_attempts}")
            
            # 3. 检查MQTT连接状态
            mqtt_status = "未初始化"
            if self.mqtt_client:
                mqtt_stats = self.mqtt_client.get_stats()
                mqtt_status = "已连接" if mqtt_stats.get('connected', False) else "未连接"
                self.logger.info(f"MQTT连接状态: {mqtt_status}")
                self.logger.info(f"MQTT服务器: {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
                self.logger.info(f"MQTT队列状态: {mqtt_stats.get('queued_messages', 0)}/{mqtt_stats.get('queue_max_size', 0)}")
                self.logger.info(f"MQTT已发送消息: {mqtt_stats.get('sent_messages', 0)}条")
            else:
                self.logger.info("MQTT客户端未初始化")
            
            # 4. 检查数据处理状态
            if hasattr(self, 'last_data') and self.last_data:
                self.logger.info(f"最后一次定位: 纬度={self.last_data.get('latitude', 0):.6f}, 经度={self.last_data.get('longitude', 0):.6f}")
                self.logger.info(f"定位质量: {self.last_data.get('fix_quality', 0)}, 卫星数: {self.last_data.get('num_sat', 0)}")
            
            # 5. 检查平滑处理状态
            if self.smoother:
                self.logger.info(f"平滑处理状态: 已收集点数={len(self.collected_points)}/{self.max_points_to_collect}")
                if hasattr(self, 'last_smoothing_time'):
                    time_since_smoothing = time.time() - self.last_smoothing_time
                    self.logger.info(f"距离上次平滑处理: {time_since_smoothing:.1f}秒")
            
            # 6. 检查文件管理器状态
            if self.raw_file_manager:
                self.logger.info(f"原始数据文件: {self.raw_file_manager.current_file}")
                self.logger.info(f"原始数据行数: {self.raw_file_manager.current_line_count}")
            
            if self.rtk_file_manager:
                self.logger.info(f"RTK数据文件: {self.rtk_file_manager.current_file}")
                self.logger.info(f"RTK数据行数: {self.rtk_file_manager.current_line_count}")
            
            if self.smoothed_file_manager:
                self.logger.info(f"平滑数据文件: {self.smoothed_file_manager.current_file}")
                self.logger.info(f"平滑数据行数: {self.smoothed_file_manager.current_line_count}")
            
            # 7. 检查运行时间
            uptime = time.time() - self.start_time
            hours, remainder = divmod(uptime, 3600)
            minutes, seconds = divmod(remainder, 60)
            self.logger.info(f"系统已运行: {int(hours)}小时{int(minutes)}分钟{int(seconds)}秒")
            
            self.logger.info("=== 系统状态检查完成 ===")
            
        except Exception as e:
            self.logger.error(f"检查系统状态时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _process_ntrip_data(self):
        """处理NTRIP差分数据"""
        try:
            if not self.ntrip_client or self.ntrip_pause:
                return
                
            if hasattr(self.ntrip_client, 'is_alive'):
                # 如果ntrip_client有is_alive方法，则使用它
                if self.ntrip_client.is_alive():
                    rtcm_data = self.ntrip_client.get_data()
                    self._handle_rtcm_data(rtcm_data)
            else:
                # 如果是socket对象，检查它是否连接
                try:
                    # 尝试非阻塞方式接收数据
                    self.ntrip_client.setblocking(0)
                    rtcm_data = self.ntrip_client.recv(1024)
                    self._handle_rtcm_data(rtcm_data)
                except BlockingIOError:
                    # 没有数据可读，这是正常的
                    pass
                except Exception as e:
                    self.logger.debug(f"NTRIP接收数据时出错: {str(e)}")
        except Exception as e:
            self.logger.error(f"NTRIP数据处理错误: {str(e)}")
    
    def _handle_rtcm_data(self, rtcm_data):
        """处理RTCM数据"""
        if not rtcm_data:
            return
            
        self.process_rtcm_data(rtcm_data)
        if hasattr(self, 'stats'):
            self.stats["ntrip_data_received"] += len(rtcm_data)
            if hasattr(self, 'ntrip_receive_count'):
                self.ntrip_receive_count += 1

    def _process_gnss_data(self):
        """处理GNSS接收机数据"""
        try:
            if not self.RTK or not self.RTK.is_open:
                self.logger.warning("RTK设备未连接或连接已关闭")
                # 尝试重新连接
                self._reconnect_serial()
                return
                
            # 检查rtk_buffer是否已初始化
            if self.rtk_buffer is None:
                self._initialize_rtk_buffer()
                self.logger.info("RTK缓冲区已初始化")
            else:
                try:
                    # 使用缓冲区管理器获取数据
                    data = self.rtk_buffer.read_data()
                    if data:
                        self.logger.debug(f"从RTK缓冲区读取到 {len(data)} 字节数据")
                        self._handle_gnss_data(data)
                    else:
                        # 如果没有数据，检查是否需要重置RTK设备
                        current_time = time.time()
                        if hasattr(self, 'last_gnss_data_time') and current_time - self.last_gnss_data_time > 10:
                            self.logger.warning(f"已超过10秒未收到GNSS数据，上次接收时间: {datetime.fromtimestamp(self.last_gnss_data_time).strftime('%H:%M:%S')}")
                            # 检查RTK设备状态
                            if hasattr(self, 'check_rtk_status'):
                                self.check_rtk_status()
                except (IOError, OSError) as e:
                    if "device reports readiness to read but returned no data" in str(e):
                        self.logger.error(f"读取串口数据时出错: {str(e)}")
                        self.logger.warning("检测到串口连接问题，尝试重新连接...")
                        self._reconnect_serial()
                    else:
                        raise
                
        except Exception as e:
            self.logger.error(f"GNSS数据处理错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
    
    def _reconnect_serial(self):
        """重新连接串口"""
        try:
            self.logger.info("尝试重新连接RTK设备...")
            
            # 关闭现有连接
            if self.RTK and self.RTK.is_open:
                try:
                    self.RTK.close()
                    self.logger.info("已关闭现有RTK连接")
                except:
                    pass
            
            # 等待一段时间
            time.sleep(1)
            
            # 重新打开串口
            try:
                self.setup_serial()
                self.logger.info("RTK设备重新连接成功")
                
                # 重置缓冲区
                self.rtk_buffer = None
                self._initialize_rtk_buffer()
                
                return True
            except Exception as e:
                self.logger.error(f"RTK设备重新连接失败: {str(e)}")
                return False
                
        except Exception as e:
            self.logger.error(f"重新连接RTK设备时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False
    
    def _initialize_rtk_buffer(self):
        """初始化RTK缓冲区管理器"""
        try:
            from buffer_manager import SerialBufferManager
            self.rtk_buffer = SerialBufferManager(self.RTK, logger=self.logger)
            self.logger.info("串口缓冲区管理器已初始化")
        except ImportError:
            # 如果无法导入，则直接从串口读取
            self.logger.warning("无法导入SerialBufferManager，将直接从串口读取数据")
            if self.RTK.in_waiting > 0:
                data = self.RTK.read(self.RTK.in_waiting)
                self._handle_gnss_data(data)
    
    def _handle_gnss_data(self, data):
        """处理GNSS数据"""
        if not data:
            return
            
        if hasattr(self, 'stats'):
            self.stats["gnss_data_received"] += len(data)
            
        # 记录接收时间
        self.last_gnss_data_time = time.time()
        
        # 处理RTK数据
        self.handle_rtk_data(data)
        
        if hasattr(self, 'gnss_receive_count'):
            self.gnss_receive_count += 1
            # 每100条数据记录一次统计信息
            if self.gnss_receive_count % 100 == 0:
                self.logger.info(f"已接收 {self.gnss_receive_count} 条GNSS数据，总字节数: {self.stats['gnss_data_received']}")

    def handle_rtk_data(self, data):
        """处理RTK数据
        
        Args:
            data: 从RTK设备接收的原始数据
        """
        try:
            if not data:
                return
                
            # 解码数据（假设是ASCII编码）
            try:
                decoded_data = data.decode('ascii', errors='replace')
            except (UnicodeDecodeError, AttributeError):
                # 如果解码失败，尝试将bytes转换为str
                if isinstance(data, bytes):
                    decoded_data = str(data)[2:-1]  # 去掉b'...'
                else:
                    decoded_data = str(data)
            
            # 处理NMEA语句
            lines = decoded_data.split('\r\n')
            valid_lines = 0
            gga_count = 0
            rmc_count = 0
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                    
                # 检查是否是有效的NMEA语句
                if line.startswith('$'):
                    valid_lines += 1
                    try:
                        # 使用pynmea2解析NMEA语句
                        msg = pynmea2.parse(line)
                        
                        # 根据语句类型进行处理
                        if msg.sentence_type == 'GGA':
                            gga_count += 1
                            if hasattr(self, 'process_gga'):
                                self.process_gga(msg)
                        elif msg.sentence_type == 'RMC':
                            rmc_count += 1
                            if hasattr(self, 'process_rmc'):
                                self.process_rmc(msg)
                        else:
                            # 记录其他类型的NMEA语句
                            self.logger.debug(f"接收到其他类型NMEA消息: {msg.sentence_type}")
                    except Exception as e:
                        self.logger.debug(f"解析NMEA语句出错: {str(e)}, 原始数据: {line}")
            
            # 记录处理结果
            if valid_lines > 0:
                self.logger.debug(f"处理了 {valid_lines} 条NMEA语句，其中GGA: {gga_count}, RMC: {rmc_count}")
                
                # 如果没有GGA语句，记录警告
                if gga_count == 0:
                    self.logger.warning("未接收到GGA语句，无法获取定位数据")
                    
                # 记录NTRIP连接状态
                ntrip_status = "已连接" if (self.ntrip_client is not None) else "未连接"
                self.logger.debug(f"NTRIP状态: {ntrip_status}")
                        
        except Exception as e:
            self.logger.error(f"处理RTK数据时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def _init_network_manager(self):
        """初始化网络管理器"""
        try:
            self.logger.info("初始化网络管理器...")
            
            # 启动网络管理器
            network_manager.start()
            
            # 注册NTRIP连接
            network_manager.register_connection(
                "ntrip",
                lambda: self._check_ntrip_for_network_manager(),
                lambda: self._reconnect_ntrip_for_network_manager(),
                depends_on_network=True
            )
            
            # 注册MQTT连接
            network_manager.register_connection(
                "mqtt",
                lambda: self._check_mqtt_for_network_manager(),
                lambda: self._reconnect_mqtt_for_network_manager(),
                depends_on_network=True
            )
            
            # 添加事件监听器
            network_manager.add_event_listener("*", ConnectionEvent.CONNECTED, self._on_connection_event)
            network_manager.add_event_listener("*", ConnectionEvent.DISCONNECTED, self._on_connection_event)
            network_manager.add_event_listener("*", ConnectionEvent.ERROR, self._on_connection_event)
            network_manager.add_event_listener("*", ConnectionEvent.RECONNECTING, self._on_connection_event)
            network_manager.add_event_listener("*", ConnectionEvent.UNSTABLE, self._on_connection_event)
            network_manager.add_event_listener("*", ConnectionEvent.STABLE, self._on_connection_event)
            
            # 设置动态检查频率 - 增加检查间隔，减少误判
            network_manager.set_connection_interval("ntrip", 60)  # 从30秒改为60秒
            network_manager.set_connection_interval("mqtt", 120)   # 从60秒改为120秒
            
            # 执行初始网络检查
            network_manager.check_network(force=True)
            
            self.network_manager_initialized = True
            self.logger.info("网络管理器初始化成功")
            
        except Exception as e:
            self.logger.error(f"初始化网络管理器失败: {str(e)}")
            self.use_network_manager = False
    
    def _check_ntrip_for_network_manager(self):
        """为网络管理器提供的NTRIP连接检查方法"""
        try:
            if not self.ntrip_client:
                return False
                
            # 根据对象类型选择不同的检查方法
            if hasattr(self.ntrip_client, 'is_alive'):
                # 如果有is_alive方法，使用它
                return self.ntrip_client.is_alive()
            else:
                # 如果是socket对象，尝试发送数据
                try:
                    # 保存原始超时设置
                    original_timeout = self.ntrip_client.gettimeout()
                    
                    # 设置较短的超时时间
                    self.ntrip_client.settimeout(2)
                    
                    # 发送一个简单的GGA消息来测试连接
                    test_gga = "$GPGGA,000000,0000.0000,N,00000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n"
                    self.ntrip_client.send(test_gga.encode())
                    
                    # 尝试接收响应
                    self.ntrip_client.settimeout(0.5)
                    try:
                        response = self.ntrip_client.recv(1024)
                        # 恢复原始超时设置
                        self.ntrip_client.settimeout(original_timeout)
                        # 如果收到数据，连接肯定正常
                        if len(response) > 0:
                            # 重置失败计数
                            if hasattr(self, 'ntrip_check_failures'):
                                self.ntrip_check_failures = 0
                            return True
                    except (socket.timeout, BlockingIOError):
                        # 超时或无数据可读，增加失败计数
                        if not hasattr(self, 'ntrip_check_failures'):
                            self.ntrip_check_failures = 0
                        self.ntrip_check_failures += 1
                        
                        # 只有连续多次检查失败才判断为连接断开
                        if self.ntrip_check_failures >= 3:
                            self.logger.warning(f"NTRIP连接连续{self.ntrip_check_failures}次无响应")
                            return False
                        else:
                            # 少于3次失败，仍然认为连接正常
                            self.logger.info(f"NTRIP服务器暂时没有数据返回，但连接可能正常 (失败计数: {self.ntrip_check_failures}/3)")
                            self.ntrip_client.settimeout(original_timeout)
                            return True
                    
                    # 恢复原始超时设置
                    self.ntrip_client.settimeout(original_timeout)
                    return False
                    
                except Exception as e:
                    self.logger.debug(f"NTRIP连接检查失败: {str(e)}")
                    return False
        except Exception as e:
            self.logger.error(f"检查NTRIP连接时出错: {str(e)}")
            return False
    
    def _reconnect_ntrip_for_network_manager(self):
        """为网络管理器提供的NTRIP重连方法"""
        try:
            self.logger.info("尝试重新连接NTRIP服务器...")
            
            # 关闭现有连接
            if self.ntrip_client:
                try:
                    self.ntrip_client.close()
                except:
                    pass
                self.ntrip_client = None
            
            # 重新设置NTRIP连接
            return self.setup_ntrip()
        except Exception as e:
            self.logger.error(f"重连NTRIP服务器时出错: {str(e)}")
            return False
    
    def _check_mqtt_for_network_manager(self):
        """为网络管理器提供的MQTT连接检查方法"""
        try:
            if not self.mqtt_client:
                return False
                
            # 获取MQTT客户端状态
            if hasattr(self.mqtt_client, 'get_stats'):
                stats = self.mqtt_client.get_stats()
                return stats.get('connected', False)
            else:
                # 如果没有get_stats方法，尝试直接访问connected属性
                return getattr(self.mqtt_client, 'connected', False)
        except Exception as e:
            self.logger.error(f"检查MQTT连接时出错: {str(e)}")
            return False
    
    def _reconnect_mqtt_for_network_manager(self):
        """为网络管理器提供的MQTT重连方法"""
        try:
            self.logger.info("尝试重新连接MQTT服务器...")
            
            # 断开现有连接
            if self.mqtt_client:
                try:
                    self.mqtt_client.disconnect()
                except:
                    pass
            
            # 重新连接
            return self.setup_mqtt()
        except Exception as e:
            self.logger.error(f"重连MQTT服务器时出错: {str(e)}")
            return False
    
    def _on_connection_event(self, connection_id, event_type, data):
        """处理连接事件"""
        if event_type == ConnectionEvent.CONNECTED:
            self.logger.info(f"连接已恢复: {connection_id}")
            
            # 特定连接恢复后的处理逻辑
            if connection_id == "ntrip":
                self.logger.info("NTRIP连接已恢复，可以继续接收差分数据")
                # 重置NTRIP相关计数器
                self.ntrip_reconnect_count = 0
            elif connection_id == "mqtt":
                self.logger.info("MQTT连接已恢复，可以继续发送位置数据")
                # 重置MQTT相关计数器
                if hasattr(self, 'mqtt_failure_count'):
                    self.mqtt_failure_count = 0
                if hasattr(self, 'mqtt_last_success'):
                    self.mqtt_last_success = time.time()
                
        elif event_type == ConnectionEvent.DISCONNECTED:
            self.logger.warning(f"连接已断开: {connection_id}")
            
            # 特定连接断开后的处理逻辑
            if connection_id == "ntrip":
                self.logger.warning("NTRIP连接已断开，无法接收差分数据")
            elif connection_id == "mqtt":
                self.logger.warning("MQTT连接已断开，无法发送位置数据")
                
        elif event_type == ConnectionEvent.ERROR:
            self.logger.error(f"连接错误: {connection_id}, 错误: {data.get('error', '未知错误')}")
            
        elif event_type == ConnectionEvent.RECONNECTING:
            self.logger.info(f"正在重连: {connection_id}, 尝试次数: {data.get('attempt', 0)}")
            
        elif event_type == ConnectionEvent.UNSTABLE:
            self.logger.warning(f"连接不稳定: {connection_id}, 原因: {data.get('reason', '未知')}")
            
        elif event_type == ConnectionEvent.STABLE:
            self.logger.info(f"连接稳定: {connection_id}, 连接质量: {data.get('quality', 0)}%")

    def _check_already_running(self):
        """检查程序是否已经在运行"""
        try:
            import psutil
            current_pid = os.getpid()
            current_process = psutil.Process(current_pid)
            current_cmd = " ".join(current_process.cmdline())
            
            # 查找相同命令行的其他进程
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    if proc.pid == current_pid:
                        continue  # 跳过当前进程
                    
                    if proc.info['cmdline'] and len(proc.info['cmdline']) > 0:
                        cmd = " ".join(proc.info['cmdline'])
                        # 检查是否是相同的Python脚本
                        if "python" in cmd and "Ntrip.py" in cmd and proc.pid != current_pid:
                            self.logger.warning(f"检测到另一个Ntrip实例正在运行 (PID: {proc.pid})!")
                            return True
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    pass
                    
            return False
        except ImportError:
            self.logger.warning("无法导入psutil模块，跳过进程检查")
            return False
        except Exception as e:
            self.logger.error(f"检查进程时出错: {str(e)}")
            return False

if __name__ == '__main__':
    try:
        client = GNSSNetClient()
        client.start()
    except Exception as e:
        print(f"程序启动失败: {str(e)}")
        sys.exit(1)