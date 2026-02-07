# TODO 订阅端代码，接收所有移动端数据，保存至csv
import paho.mqtt.client as mqtt
import json
import csv
import os
import logging
from datetime import datetime
import time
from Config_Subscriber import *
from buffer_manager import BufferManager
from typing import Dict, Any, List
import threading
import pynmea2
import serial
import glob
from file_manager import FileManager

# 常量定义
MAX_POINTS = 1000  # 最大位置点数
MAX_ATTEMPTS = 10  # 最大重连次数


class GNSSSubscriber:
    def __init__(self):
        self.setup_logging()
        self.buffer_manager = BufferManager({
            'max_buffer_size': DATA_CONFIG.get('buffer_size', 1000),
            'flush_interval': DATA_CONFIG.get('flush_interval', 5),
            'batch_size': DATA_CONFIG.get('batch_size', 100),
            'queue_size': DATA_CONFIG.get('queue_size', 5000)
        })
        self.mqtt_client = None
        self.file_managers = {}  # 每个rover使用独立的文件管理器
        self.position_data = {}
        self.reconnect_attempts = 0
        self.setup_data_directory()
        self.setup_mqtt()
        self._start_buffer_processor()

    def setup_logging(self):
        """Setup logging configuration"""
        try:
            # 确保日志目录存在
            log_dir = LOG_CONFIG["log_dir"]
            os.makedirs(log_dir, exist_ok=True)
            
            log_file = os.path.join(log_dir, f"subscriber_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
            logging.basicConfig(
                level=LOG_CONFIG["level"],
                format=LOG_CONFIG["format"],
                datefmt=LOG_CONFIG["date_format"],
                handlers=[
                    logging.FileHandler(log_file),
                    logging.StreamHandler()
                ]
            )
            self.logger = logging.getLogger(__name__)
            self.logger.info("GNSS Subscriber initialized")
            self.logger.info(f"日志文件路径: {log_file}")
        except Exception as e:
            print(f"设置日志时出错: {str(e)}")
            raise

    def setup_data_directory(self):
        """Setup directory for storing rover data"""
        try:
            # 获取基础目录的绝对路径
            base_dir = DATA_CONFIG["base_dir"]
            if not os.path.isabs(base_dir):
                # 如果是相对路径，转换为绝对路径
                base_dir = os.path.abspath(os.path.join(os.getcwd(), base_dir))
            self.data_dir = base_dir
            
            self.logger.info(f"系统信息:")
            self.logger.info(f"  - 操作系统: {os.name}")
            self.logger.info(f"  - 当前工作目录: {os.getcwd()}")
            self.logger.info(f"  - 用户目录: {os.path.expanduser('~')}")
            
            # 创建目录结构
            dirs_to_create = [
                self.data_dir,
                os.path.join(self.data_dir, 'csv'),
                os.path.join(self.data_dir, 'csv', datetime.now().strftime('%Y%m%d'))
            ]
            
            for dir_path in dirs_to_create:
                try:
                    if not os.path.exists(dir_path):
                        os.makedirs(dir_path, mode=0o755)
                        self.logger.info(f"创建目录: {dir_path}")
                    
                    # 检查目录权限
                    if not os.access(dir_path, os.W_OK):
                        self.logger.error(f"警告: 目录无写入权限: {dir_path}")
                        # 尝试修改权限
                        try:
                            os.chmod(dir_path, 0o755)
                            self.logger.info(f"已修改目录权限: {dir_path}")
                        except Exception as e:
                            self.logger.error(f"修改目录权限失败: {str(e)}")
                    
                    # 验证目录存在性和权限
                    dir_status = {
                        "存在": os.path.exists(dir_path),
                        "是目录": os.path.isdir(dir_path),
                        "可读": os.access(dir_path, os.R_OK),
                        "可写": os.access(dir_path, os.W_OK),
                        "可执行": os.access(dir_path, os.X_OK)
                    }
                    self.logger.info(f"目录状态 {dir_path}:")
                    for key, value in dir_status.items():
                        self.logger.info(f"  - {key}: {value}")
                    
                except Exception as e:
                    self.logger.error(f"创建或检查目录失败 {dir_path}: {str(e)}")
                    raise
            
        except Exception as e:
            self.logger.error(f"设置数据目录时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise

    def setup_mqtt(self):
        """Setup MQTT connection"""
        try:
            client_id = f"{MQTT_CONFIG['client_id']}_{int(time.time())}"
            
            # 使用基础的兼容方式初始化
            self.mqtt_client = mqtt.Client(protocol=mqtt.MQTTv311)
            
            # 设置认证信息
            self.mqtt_client.username_pw_set(MQTT_CONFIG["username"], MQTT_CONFIG["password"])
            
            # 设置回调
            self.mqtt_client.on_connect = self.on_connect
            self.mqtt_client.on_message = self.on_message
            self.mqtt_client.on_disconnect = self.on_disconnect
            
            # 记录连接信息
            self.logger.info(f"MQTT连接配置:")
            self.logger.info(f"  - Broker: {MQTT_CONFIG['broker']}")
            self.logger.info(f"  - Port: {MQTT_CONFIG['port']}")
            self.logger.info(f"  - Client ID: {client_id}")
            self.logger.info(f"  - Username: {MQTT_CONFIG['username']}")
            
            # 尝试连接
            self.mqtt_client.connect(MQTT_CONFIG["broker"], MQTT_CONFIG["port"], MQTT_CONFIG["keepalive"])
            self.mqtt_client.loop_start()
            self.logger.info("MQTT客户端初始化成功")
            
        except Exception as e:
            self.logger.error(f"MQTT客户端设置失败: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise

    def on_connect(self, client, userdata, flags, rc):
        """MQTT connection callback"""
        if rc == 0:
            self.logger.info("Successfully connected to MQTT broker")
            self.reconnect_attempts = 0  # 重置重连计数
            # 连接成功后订阅主题
            client.subscribe(SUBSCRIBE_CONFIG["topic_pattern"], qos=MQTT_CONFIG["qos"])
        else:
            self.reconnect_attempts += 1
            self.logger.error(f"Failed to connect to MQTT broker with result code {rc}")
            if self.reconnect_attempts <= SUBSCRIBE_CONFIG["max_reconnect_attempts"]:
                self.logger.info(f"Attempting to reconnect... (Attempt {self.reconnect_attempts})")
             
                time.sleep(SUBSCRIBE_CONFIG["reconnect_delay"])
                try:
                    client.reconnect()
                except Exception as e:
                    self.logger.error(f"Reconnection attempt failed: {e}")
            else:
                self.logger.error("Maximum reconnection attempts reached")

    def on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.logger.warning(f"MQTT disconnected with result code {rc}")
        if rc != 0:  # 非正常断开
            try:
                if self.reconnect_attempts <= SUBSCRIBE_CONFIG["max_reconnect_attempts"]:
                    self.logger.info("Attempting to reconnect...")
                    time.sleep(SUBSCRIBE_CONFIG["reconnect_delay"])
                    client.reconnect()
                else:
                    self.logger.error("Maximum reconnection attempts reached in disconnect handler")
            except Exception as e:
                self.logger.error(f"Error during MQTT reconnect: {e}")
                self.cleanup()  # 如果重连失败，执行清理

    def _ensure_file_manager(self, rover_id: str):
        """确保rover的文件管理器存在"""
        try:
            # 规范化rover_id
            safe_rover_id = str(rover_id).replace('/', '_').replace('\\', '_')
            manager_id = f'subscriber_{safe_rover_id}'
            
            if manager_id not in self.file_managers:
                self.logger.info(f"为Rover {rover_id} 创建新的文件管理器")
                self.logger.info(f"当前工作目录: {os.getcwd()}")
                self.logger.info(f"数据目录: {self.data_dir}")
                
                # 确保CSV目录存在
                csv_dir = os.path.join(self.data_dir, 'csv')
                daily_dir = os.path.join(csv_dir, datetime.now().strftime('%Y%m%d'))
                
                # 检查并创建目录
                for dir_path in [csv_dir, daily_dir]:
                    if not os.path.exists(dir_path):
                        os.makedirs(dir_path, mode=0o755)
                        self.logger.info(f"创建目录: {dir_path}")
                
                try:
                    # 创建文件管理器
                    self.file_managers[manager_id] = FileManager('subscriber')  # 使用基础模块名
                    
                    # 验证文件管理器创建
                    if manager_id in self.file_managers:
                        self.logger.info(f"文件管理器创建成功: {manager_id}")
                        # 验证文件创建
                        self.verify_file_creation(safe_rover_id)
                    else:
                        self.logger.error(f"文件管理器创建失败: {manager_id}")
                except Exception as e:
                    self.logger.error(f"创建文件管理器时出错: {str(e)}")
                    raise
            
            return self.file_managers[manager_id]
            
        except Exception as e:
            self.logger.error(f"创建文件管理器失败 (Rover {rover_id}): {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise

    def verify_file_creation(self, rover_id: str):
        """验证文件是否被创建"""
        try:
            manager_id = f'subscriber_{rover_id}'
            if manager_id in self.file_managers:
                file_manager = self.file_managers[manager_id]
                # 获取当前CSV文件路径
                current_file = file_manager.get_current_file_path()
                
                if current_file:
                    self.logger.info(f"检查文件: {current_file}")
                    # 检查文件状态
                    file_status = {
                        "存在": os.path.exists(current_file),
                        "是文件": os.path.isfile(current_file),
                        "可读": os.access(current_file, os.R_OK),
                        "可写": os.access(current_file, os.W_OK)
                    }
                    for key, value in file_status.items():
                        self.logger.info(f"  - {key}: {value}")
                    
                    if os.path.exists(current_file):
                        self.logger.info(f"文件已创建: {current_file}")
                        # 检查文件大小
                        file_size = os.path.getsize(current_file)
                        self.logger.info(f"文件大小: {file_size} 字节")
                        return True
                    else:
                        self.logger.error(f"文件未创建: {current_file}")
                        # 检查父目录权限
                        parent_dir = os.path.dirname(current_file)
                        if os.path.exists(parent_dir):
                            dir_status = {
                                "目录存在": True,
                                "可读": os.access(parent_dir, os.R_OK),
                                "可写": os.access(parent_dir, os.W_OK),
                                "可执行": os.access(parent_dir, os.X_OK)
                            }
                            self.logger.info(f"父目录状态 {parent_dir}:")
                            for key, value in dir_status.items():
                                self.logger.info(f"  - {key}: {value}")
                        else:
                            self.logger.error(f"父目录不存在: {parent_dir}")
                        return False
                else:
                    self.logger.error("未能获取文件路径")
                    return False
        except Exception as e:
            self.logger.error(f"验证文件创建失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def _process_batch(self, rover_id: str, data_batch: List[Dict]):
        """处理数据批次"""
        try:
            if not rover_id or not data_batch:
                self.logger.warning("空的rover_id或data_batch")
                return

            # 获取文件管理器
            try:
                file_manager = self._ensure_file_manager(rover_id)
                self.logger.info(f"获取到文件管理器: {rover_id}")
            except Exception as e:
                self.logger.error(f"获取文件管理器失败 (Rover {rover_id}): {str(e)}")
                return

            # 定义字段
            fieldnames = [
                "Time (Beijing)",
                "Raw Data",
                "Latitude",
                "Longitude",
                "Altitude (m)",
                "Quality",
                "Satellites",
                "HDOP",
                "Status"
            ]

            # 记录处理的数据量
            self.logger.info(f"处理数据批次: {len(data_batch)} 条记录")

            # 批量写入数据
            for index, data in enumerate(data_batch):
                try:
                    processed_data = {
                        "Time (Beijing)": data.get("time", ""),
                        "Raw Data": data.get("raw_data", ""),
                        "Latitude": data.get("latitude", ""),
                        "Longitude": data.get("longitude", ""),
                        "Altitude (m)": data.get("altitude", ""),
                        "Quality": data.get("quality", ""),
                        "Satellites": data.get("satellites", ""),
                        "HDOP": data.get("hdop", ""),
                        "Status": data.get("status", "")
                    }
                    
                    # 记录每条数据的写入
                    self.logger.debug(f"写入第 {index+1} 条数据")
                    file_manager.write_data(processed_data, fieldnames)
                    
                except Exception as e:
                    self.logger.error(f"处理第 {index+1} 条数据时出错: {str(e)}")
                    continue

            # 更新位置数据
            if rover_id not in self.position_data:
                self.position_data[rover_id] = []

            # 添加新位置数据
            new_positions = []
            for data in data_batch:
                try:
                    lat = float(data.get("latitude", 0))
                    lon = float(data.get("longitude", 0))
                    if lat != 0 and lon != 0:
                        new_positions.append([lat, lon])
                except (ValueError, TypeError) as e:
                    self.logger.warning(f"无效的位置数据 (Rover {rover_id}): {e}")
                    continue

            self.position_data[rover_id].extend(new_positions)

            # 清理超出限制的位置数据
            if len(self.position_data[rover_id]) > MAX_POINTS:
                self.position_data[rover_id] = self.position_data[rover_id][-MAX_POINTS:]

        except Exception as e:
            self.logger.error(f"处理数据批次时出错 (Rover {rover_id}): {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise

    def _start_buffer_processor(self):
        """启动缓冲区处理线程"""
        def processor():
            while True:
                try:
                    for rover_id in list(self.buffer_manager.buffer.keys()):
                        if self.buffer_manager._should_flush(rover_id):
                            data_batch = self.buffer_manager.get_buffer_data(rover_id)
                            if data_batch:
                                self.logger.info(f"处理缓冲数据: Rover {rover_id}, {len(data_batch)} 条记录")
                                self._process_batch(rover_id, data_batch)
                    time.sleep(0.1)
                except Exception as e:
                    self.logger.error(f"Buffer processor error: {e}")
                    import traceback
                    self.logger.error(traceback.format_exc())

        threading.Thread(target=processor, daemon=True).start()
        self.logger.info("缓冲区处理线程已启动")

    def on_message(self, client, userdata, msg):
        """MQTT消息回调处理"""
        try:
            rover_id = msg.topic.split('/')[-1]
            json_data = json.loads(msg.payload.decode())

            # 添加数据到缓冲区
            if self.buffer_manager.add_data(rover_id, json_data):
                self.logger.debug(f"Buffer full for rover {rover_id}, triggering flush")

            self.logger.info(f"Received data from rover {rover_id} - Data length: {len(msg.payload)} bytes")

        except Exception as e:
            self.logger.error(f"Error processing message: {e}")
            self.logger.error(f"Topic: {msg.topic}")
            self.logger.error(f"Payload length: {len(msg.payload)} bytes")
            import traceback
            self.logger.error(traceback.format_exc())

    def cleanup(self):
        """Cleanup resources"""
        try:
            if self.mqtt_client:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
            
            # 管理所有rover的文件
            for rover_id, file_manager in self.file_managers.items():
                try:
                    self.logger.info(f"清理 Rover {rover_id} 的文件...")
                    file_manager.manage_old_files()
                except Exception as e:
                    self.logger.error(f"清理 Rover {rover_id} 的文件时出错: {e}")
            
            self.logger.info("GNSS Subscriber shutdown complete")
        except Exception as e:
            self.logger.error(f"清理资源时出错: {e}")
            import traceback
            self.logger.error(traceback.format_exc())

    def run(self):
        """Main execution loop"""
        try:
            self.logger.info("Starting GNSS Subscriber...")
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.logger.info("Shutting down GNSS Subscriber...")
        except Exception as e:
            self.logger.error(f"Unexpected error: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
        finally:
            self.cleanup()


if __name__ == '__main__':
    subscriber = GNSSSubscriber()
    subscriber.run()
