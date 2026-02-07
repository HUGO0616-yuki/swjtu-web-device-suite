"""
NTRIP订阅系统 - 配置驱动的多数据源订阅
使用现有的buffer_manager.py和file_manager.py管理数据
"""
import paho.mqtt.client as mqtt
import json
import time
import logging
import sys
import os
import threading
import signal
from datetime import datetime
import configparser
import queue

# 导入多线程文件写入管理器
from multi_writer import multi_writer

# 全局变量
running = True
subscribers = {}
config_path = "ntrip_config.ini"

def setup_logger(name, log_dir, level=logging.INFO):
    """设置日志记录器"""
    if not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)
        
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    if not logger.handlers:
        # 日志文件路径
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(log_dir, f'{name}_{timestamp}.log')
        
        # 文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        
        # 格式化器
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # 添加处理器
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
    return logger

# 创建主日志记录器
logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
logger = setup_logger("ntrip_subscriber", logs_dir)

class NtripSubscriber:
    """单个NTRIP数据源的订阅者"""
    
    def __init__(self, subscriber_id, config):
        """
        初始化NTRIP订阅者
        
        Args:
            subscriber_id: 订阅者ID
            config: 配置字典
        """
        self.id = subscriber_id
        self.config = config
        self.module_name = config.get('module_name', 'ntrip')
        
        # 设置目录
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        
        # 使用完整的section名称作为订阅者ID
        self.subscriber_id = subscriber_id
        
        # 创建日志目录
        self.logs_dir = os.path.join(self.base_dir, 'logs')
        os.makedirs(self.logs_dir, exist_ok=True)
        
        # 设置日志记录器
        self.logger = setup_logger(f"{self.subscriber_id}", self.logs_dir)
        
        # 定义数据字段
        self.fieldnames = config.get('fieldnames', 
                                    ['timestamp', 'status', 'latitude', 'longitude', 
                                     'altitude', 'num_sat', 'fix_quality'])
        
        # 初始化状态
        self.mqtt_client = None
        self.is_running = False
        self.last_data_time = None
        self.data_count = 0
        self.error_count = 0
        
        # 确保数据目录存在
        self.project_root = os.path.dirname(self.base_dir)  # 项目根目录
        self.data_dir = os.path.join(self.project_root, 'data')
        os.makedirs(self.data_dir, exist_ok=True)
        self.logger.info(f"确保数据目录存在: {self.data_dir}")
        
        # 使用多线程文件写入管理器
        try:
            # 获取当前订阅者的数据目录
            data_dir = multi_writer.get_data_dir(self.subscriber_id)
            if data_dir is None:
                # 首次使用，获取写入器会自动创建
                multi_writer.get_writer(self.subscriber_id)
                data_dir = multi_writer.get_data_dir(self.subscriber_id)
                
            self.logger.info(f"多线程文件写入管理器初始化成功，数据目录: {data_dir}")
            
            # 验证目录是否可写
            test_file = os.path.join(data_dir, "test_write.tmp")
            try:
                with open(test_file, 'w') as f:
                    f.write("test")
                os.remove(test_file)
                self.logger.info(f"数据目录可写: {data_dir}")
            except Exception as e:
                self.logger.error(f"数据目录写入测试失败: {str(e)}")
        except Exception as e:
            self.logger.error(f"多线程文件写入管理器初始化失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise
        
        # MQTT配置
        self.mqtt_broker = config.get('broker', '8.137.34.245')
        self.mqtt_port = int(config.get('port', 1883))
        self.mqtt_topic = config.get('topic', f"GPS/Ntrip/{self.id}")
        self.mqtt_username = config.get('username', f"Ntrip{self.id}")
        self.mqtt_password = config.get('password', "root123.")
        self.mqtt_client_id = f"{self.module_name}{self.id}_{int(time.time())}"
        
        self.logger.info(f"NTRIP订阅者 {self.id} 初始化完成")
    
    def start(self):
        """启动订阅者"""
        if self.is_running:
            self.logger.warning("订阅者已在运行中")
            return
            
        try:
            # 创建MQTT客户端
            self.mqtt_client = mqtt.Client(client_id=self.mqtt_client_id)
            self.mqtt_client.username_pw_set(self.mqtt_username, self.mqtt_password)
            
            # 设置回调
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_message = self._on_message
            self.mqtt_client.on_disconnect = self._on_disconnect
            
            # 不再需要启动缓冲区处理和文件管理线程
            self.logger.info("使用简单文件写入器，无需启动额外的处理线程")
            
            # 连接MQTT服务器
            self.logger.info(f"正在连接MQTT服务器 {self.mqtt_broker}:{self.mqtt_port}")
            self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, 60)
            
            # 在新线程中启动MQTT循环
            self.mqtt_thread = threading.Thread(
                target=self._mqtt_loop,
                name=f"mqtt_{self.id}",
                daemon=True
            )
            self.mqtt_thread.start()
            
            self.is_running = True
            self.logger.info(f"订阅者 {self.id} 已启动")
            return True
        except Exception as e:
            self.logger.error(f"启动订阅者时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False
    
    def stop(self):
        """停止订阅者"""
        if not self.is_running:
            return
            
        try:
            self.logger.info(f"正在停止订阅者 {self.id}")
            
            # 断开MQTT连接
            if self.mqtt_client:
                self.mqtt_client.disconnect()
                
            self.is_running = False
            self.logger.info(f"订阅者 {self.id} 已停止")
            
        except Exception as e:
            self.logger.error(f"停止订阅者时出错: {str(e)}")
    
    def _mqtt_loop(self):
        """MQTT循环线程"""
        try:
            self.mqtt_client.loop_forever()
        except Exception as e:
            self.logger.error(f"MQTT循环出错: {str(e)}")
            self.is_running = False
    
    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.logger.info(f"已连接到MQTT服务器，订阅主题: {self.mqtt_topic}")
            client.subscribe(self.mqtt_topic)
        else:
            self.logger.error(f"连接MQTT服务器失败，错误码: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.logger.warning(f"与MQTT服务器断开连接，错误码: {rc}")
        
        # 如果不是客户端主动断开连接，尝试重新连接
        if rc != 0 and self.is_running:
            self.logger.info("尝试重新连接MQTT服务器...")
            try:
                client.reconnect()
            except:
                self.logger.error("重新连接失败，将在后台继续尝试")
                # MQTT客户端会自动尝试重新连接
    
    def _on_message(self, client, userdata, msg):
        """MQTT消息回调"""
        try:
            payload = json.loads(msg.payload.decode())
            timestamp = payload.get('timestamp', 'unknown')
            
            # 更新状态
            self.last_data_time = datetime.now()
            self.data_count += 1
            
            # 每收到100条消息记录一次日志
            if self.data_count % 100 == 0:
                self.logger.info(f"已接收 {self.data_count} 条数据")
            
            # 确保数据包含所有必要字段
            if 'fix_quality' not in payload:
                # 如果没有fix_quality字段，尝试从其他字段推断
                payload['fix_quality'] = self._determine_status(payload)
            
            if 'accuracy' not in payload:
                payload['accuracy'] = self._calculate_accuracy(payload)
            
            # 保存最近的数据用于预览
            if not hasattr(self, 'recent_data'):
                self.recent_data = []
            self.recent_data.append(payload)
            # 只保留最新的50条数据
            if len(self.recent_data) > 50:
                self.recent_data = self.recent_data[-50:]
            
            # 直接写入CSV文件
            # 记录原始数据键和字段名
            self.logger.info(f"原始数据键: {list(payload.keys())}")
            self.logger.info(f"字段名: {self.fieldnames}")
            
            # 确保字段名与数据键对应
            # 如果字段名是'latitude'但数据键是'lat'，进行映射
            mapped_data = {}
            key_mapping = {
                'latitude': ['lat', 'latitude'],
                'longitude': ['lon', 'longitude'],
                'altitude': ['alt', 'altitude', 'height'],
                'num_sat': ['num_sat', 'satellites', 'sats'],
                'status': ['status', 'fix_status'],
                'fix_quality': ['fix_quality', 'quality'],
                'accuracy': ['accuracy', 'precision']
            }
            
            for field in self.fieldnames:
                # 检查是否需要映射
                if field in key_mapping:
                    # 尝试所有可能的键
                    for key in key_mapping[field]:
                        if key in payload:
                            mapped_data[field] = payload[key]
                            break
                    # 如果没有找到匹配的键，使用空字符串
                    if field not in mapped_data:
                        mapped_data[field] = ''
                else:
                    # 直接使用字段名作为键
                    mapped_data[field] = payload.get(field, '')
            
            # 添加时间戳字段
            if 'timestamp' in self.fieldnames and 'timestamp' not in mapped_data:
                mapped_data['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            self.logger.info(f"映射后的数据: {mapped_data}")
            
            # 使用多线程文件写入管理器写入映射后的数据
            result = multi_writer.write_data(self.subscriber_id, mapped_data, self.fieldnames)
            if not result:
                self.logger.warning(f"写入数据失败: {mapped_data}")
            elif self.data_count % 10 == 0:  # 每10条记录一次成功写入
                current_file = multi_writer.get_current_file(self.subscriber_id)
                self.logger.info(f"数据成功写入CSV文件: {current_file}")
                
                # 获取写入统计
                stats = multi_writer.get_stats()
                if self.subscriber_id in stats:
                    stat = stats[self.subscriber_id]
                    self.logger.info(f"写入统计: 成功={stat['write_count']}, 失败={stat['error_count']}")
            
            # 记录日志，确认数据已接收
            if self.data_count % 10 == 0:  # 每10条记录一次详细日志
                self.logger.debug(f"接收到数据: {payload}")
            
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON解析错误: {str(e)}")
            self.error_count += 1
        except Exception as e:
            self.logger.error(f"处理消息时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            self.error_count += 1
            
    def _determine_status(self, data):
        """根据数据确定状态"""
        try:
            # 直接使用fix_quality作为状态
            if 'fix_quality' in data:
                return data['fix_quality']
            
            # 如果没有fix_quality，则根据卫星数判断
            num_sat = data.get('num_sat', 0)
            if num_sat >= 50:
                return "RTK fixed"
            elif num_sat >= 40:
                return "RTK float"
            elif num_sat >= 30:
                return "DGPS"
            else:
                return "Single"
        except Exception as e:
            self.logger.error(f"确定状态出错: {str(e)}")
            return "未知"
            
    def _calculate_accuracy(self, data):
        """计算精度"""
        try:
            # 这里根据实际数据格式计算精度
            # 示例: 假设精度与卫星数相关
            num_sat = data.get('num_sat', 0)
            if num_sat > 0:
                # 简单示例，实际应用中应根据GNSS原理计算
                return f"{0.1 + 10.0/num_sat:.2f}m"
            else:
                return "未知"
        except Exception as e:
            self.logger.error(f"计算精度出错: {str(e)}")
            return "未知"
    
    def _start_buffer_processor(self):
        """启动缓冲区处理线程"""
        def processor():
            while self.is_running or len(self.buffer_manager.buffer.get('default', [])) > 0:
                try:
                    buffer_key = 'default'
                    if self.buffer_manager._should_flush(buffer_key):
                        data_batch = self.buffer_manager.get_buffer_data(buffer_key)
                        if data_batch:
                            self._process_batch(data_batch)
                    time.sleep(0.1)
                except Exception as e:
                    self.logger.error(f"缓冲区处理错误: {str(e)}")
            
            self.logger.info("缓冲区处理线程已退出")
            
        threading.Thread(target=processor, daemon=True).start()
        self.logger.info("缓冲区处理线程已启动")
    
    def _process_batch(self, data_batch):
        """处理批量数据"""
        if not data_batch:
            self.logger.warning("收到空的数据批次，跳过处理")
            return
            
        try:
            # 记录开始处理批次
            self.logger.info(f"开始处理批次数据，共 {len(data_batch)} 条，类型: {type(data_batch)}")
            self.logger.info(f"文件管理器目录: {self.file_manager.data_dir}")
            self.logger.info(f"字段名列表: {self.fieldnames}")
            
            # 检查当前CSV文件
            current_file = self.file_manager.get_current_file_path()
            if current_file:
                self.logger.info(f"当前CSV文件: {current_file}")
                if os.path.exists(current_file):
                    file_size = os.path.getsize(current_file)
                    self.logger.info(f"文件存在，大小: {file_size} 字节")
                else:
                    self.logger.warning(f"当前CSV文件不存在: {current_file}")
            else:
                self.logger.info("当前没有活动的CSV文件，将在写入时创建")
            
            # 确保字段名包含fix_quality和精度
            if 'fix_quality' not in self.fieldnames:
                self.fieldnames.append('fix_quality')
                self.logger.info("已添加'fix_quality'字段到字段名列表")
            if 'accuracy' not in self.fieldnames:
                self.fieldnames.append('accuracy')
                self.logger.info("已添加'accuracy'字段到字段名列表")
            
            # 先尝试使用文件管理器的批量写入
            try:
                # 确保所有数据都有必要的字段
                self.logger.info("开始处理数据字段...")
                for i, data in enumerate(data_batch):
                    if 'fix_quality' not in data:
                        data['fix_quality'] = self._determine_status(data)
                    if 'accuracy' not in data:
                        data['accuracy'] = self._calculate_accuracy(data)
                    # 记录第一条和最后一条数据的详细信息
                    if i == 0 or i == len(data_batch) - 1:
                        self.logger.info(f"处理后的数据样本 #{i}: {data}")
                
                # 尝试使用批量写入
                if hasattr(self.file_manager, '_flush_buffer'):
                    self.logger.info(f"尝试批量写入 {len(data_batch)} 条数据")
                    self.logger.info(f"文件管理器目录: {self.file_manager.data_dir}")
                    self.logger.info(f"当前文件路径: {self.file_manager.current_file}")
                    
                    # 将数据添加到文件管理器的缓冲区
                    with self.file_manager.buffer_lock:
                        self.logger.info(f"添加数据到缓冲区，当前缓冲区大小: {len(self.file_manager.buffer)}")
                        self.file_manager.buffer.extend(data_batch)
                        self.logger.info(f"添加后缓冲区大小: {len(self.file_manager.buffer)}")
                    
                    # 刷新缓冲区
                    self.logger.info("开始刷新缓冲区...")
                    self.file_manager._flush_buffer(self.fieldnames)
                    self.logger.info("缓冲区刷新完成")
                    
                    # 验证文件是否已创建
                    current_file = self.file_manager.get_current_file_path()
                    self.logger.info(f"验证文件创建: {current_file}")
                    if current_file and os.path.exists(current_file):
                        file_size = os.path.getsize(current_file)
                        self.logger.info(f"批量处理完成后，CSV文件: {current_file}, 大小: {file_size} 字节")
                        
                        # 尝试读取文件前几行，确认内容
                        try:
                            with open(current_file, 'r', encoding='utf-8') as f:
                                first_lines = [next(f) for _ in range(min(5, file_size // 50))]
                            self.logger.info(f"文件内容前几行: {first_lines}")
                        except Exception as read_err:
                            self.logger.error(f"读取文件内容失败: {str(read_err)}")
                    else:
                        self.logger.warning(f"批量处理完成后，CSV文件不存在或未设置: {current_file}")
                    
                    return
            except Exception as batch_err:
                self.logger.error(f"批量写入失败，尝试逐条写入: {str(batch_err)}")
                import traceback
                self.logger.error(traceback.format_exc())
            
            # 如果批量写入失败，则逐条写入数据
            self.logger.info("开始逐条写入数据")
            success_count = 0
            for i, data in enumerate(data_batch):
                try:
                    # 确保数据包含fix_quality和精度字段
                    if 'fix_quality' not in data:
                        data['fix_quality'] = self._determine_status(data)
                    if 'accuracy' not in data:
                        data['accuracy'] = self._calculate_accuracy(data)
                    
                    # 记录每100条数据的处理进度
                    if i > 0 and i % 100 == 0:
                        self.logger.info(f"已处理 {i}/{len(data_batch)} 条数据")
                    
                    # 记录第一条和最后一条数据的详细信息，用于调试
                    if i == 0 or i == len(data_batch) - 1:
                        self.logger.info(f"数据样本 #{i}: {data}")
                        
                    result = self.file_manager.write_data(data, self.fieldnames)
                    if result:
                        success_count += 1
                    else:
                        self.logger.warning(f"写入数据返回失败: {data}")
                except Exception as e:
                    self.logger.error(f"写入数据时出错: {str(e)}")
                    import traceback
                    self.logger.error(traceback.format_exc())
                    
            # 记录成功率
            if len(data_batch) > 0:
                success_rate = (success_count / len(data_batch)) * 100
                self.logger.info(f"批量处理 {len(data_batch)} 条数据，成功率: {success_rate:.1f}%")
                if success_rate < 100:
                    self.logger.warning(f"数据写入不完全，成功率仅为 {success_rate:.1f}%")
            
            # 验证文件是否已创建
            current_file = self.file_manager.get_current_file_path()
            if current_file and os.path.exists(current_file):
                file_size = os.path.getsize(current_file)
                self.logger.info(f"处理完成后，CSV文件: {current_file}, 大小: {file_size} 字节")
            else:
                self.logger.warning(f"处理完成后，CSV文件不存在或未设置: {current_file}")
            
        except Exception as e:
            self.logger.error(f"处理数据批次时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
    
    def _start_file_manager(self):
        """启动文件管理线程"""
        def file_manager_task():
            while self.is_running:
                try:
                    self.file_manager.manage_old_files()
                except Exception as e:
                    self.logger.error(f"文件管理任务出错: {str(e)}")
                finally:
                    # 每小时检查一次
                    time.sleep(3600)
        
        threading.Thread(target=file_manager_task, daemon=True).start()
        self.logger.info("文件管理线程已启动")
    
    def get_status(self):
        """获取订阅者状态"""
        mqtt_connected = False
        if self.mqtt_client:
            mqtt_connected = self.mqtt_client.is_connected()
        
        return {
            "id": self.id,
            "running": self.is_running,
            "mqtt_connected": mqtt_connected,
            "last_data_time": self.last_data_time.strftime('%Y-%m-%d %H:%M:%S') if self.last_data_time else "未收到数据",
            "data_count": self.data_count,
            "error_count": self.error_count,
            "buffer_size": "不适用", # 不再使用缓冲区
            "topic": self.mqtt_topic,
            "data_dir": multi_writer.get_data_dir(self.subscriber_id) or "未设置",
            "current_file": multi_writer.get_current_file(self.subscriber_id) or "未创建"
        }

def load_config():
    """加载配置文件"""
    global config_path
    
    # 确保配置路径存在
    if not os.path.isabs(config_path):
        config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), config_path)
        
    # 检查配置文件是否存在，不存在则创建默认配置
    if not os.path.exists(config_path):
        logger.info(f"配置文件 {config_path} 不存在，创建默认配置")
        create_default_config(config_path)
    
    # 加载配置
    config = configparser.ConfigParser()
    config.read(config_path, encoding='utf-8')
    
    return config

def create_default_config(config_path):
    """创建默认配置文件"""
    config = configparser.ConfigParser()
    
    # 全局配置
    config['GLOBAL'] = {
        'check_interval': '30',  # 状态检查间隔（秒）
        'auto_restart': 'true',  # 是否自动重启
        'data_dir': 'data'       # 数据根目录
    }
    
    # 默认三个NTRIP订阅者配置
    for i in range(1, 4):
        section = f'NTRIP{i}'
        config[section] = {
            'enabled': 'true',
            'module_name': 'ntrip',
            'broker': '8.137.34.245',
            'port': '1883',
            'topic': f'GPS/Ntrip/{i}',
            'username': f'Ntrip{i}' if i > 1 else 'Basestation',
            'password': 'root123.',
            'buffer_size': '1000',
            'flush_interval': '5',
            'batch_size': '100',
            'queue_size': '5000'
        }
    
    # 写入配置文件
    with open(config_path, 'w', encoding='utf-8') as f:
        config.write(f)
    
    logger.info(f"默认配置文件已创建: {config_path}")

def start_subscriber(subscriber_id, config):
    """启动单个订阅者"""
    try:
        logger.info(f"启动订阅者 {subscriber_id}")
        subscriber = NtripSubscriber(subscriber_id, dict(config))
        success = subscriber.start()
        if success:
            subscribers[subscriber_id] = subscriber
            logger.info(f"订阅者 {subscriber_id} 启动成功")
            return True
        else:
            logger.error(f"订阅者 {subscriber_id} 启动失败")
            return False
    except Exception as e:
        logger.error(f"启动订阅者 {subscriber_id} 时出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def stop_subscriber(subscriber_id):
    """停止单个订阅者"""
    if subscriber_id in subscribers:
        logger.info(f"停止订阅者 {subscriber_id}")
        subscribers[subscriber_id].stop()
        del subscribers[subscriber_id]
        logger.info(f"订阅者 {subscriber_id} 已停止")
        return True
    else:
        logger.warning(f"找不到订阅者 {subscriber_id}")
        return False

def start_all_subscribers():
    """启动所有已配置的订阅者"""
    config = load_config()
    
    # 启动所有enabled=true的订阅者
    for section in config.sections():
        if section == 'GLOBAL':
            continue
            
        if config.getboolean(section, 'enabled', fallback=False):
            # 使用完整的section名称作为ID
            subscriber_id = section
            start_subscriber(subscriber_id, config[section])
    
    logger.info(f"已启动 {len(subscribers)} 个订阅者")

def stop_all_subscribers():
    """停止所有订阅者"""
    for subscriber_id in list(subscribers.keys()):
        stop_subscriber(subscriber_id)
    
    logger.info("所有订阅者已停止")

def check_subscribers():
    """检查所有订阅者的状态，重启异常的订阅者"""
    config = load_config()
    auto_restart = config.getboolean('GLOBAL', 'auto_restart', fallback=True)
    
    for subscriber_id, subscriber in list(subscribers.items()):
        try:
            status = subscriber.get_status()
            
            # 检查是否需要重启
            if auto_restart and not status['mqtt_connected'] and subscriber.is_running:
                logger.warning(f"订阅者 {subscriber_id} MQTT连接已断开，尝试重启")
                stop_subscriber(subscriber_id)
                
                # 重新加载配置
                # 如果subscriber_id已经是完整的section名称
                section = subscriber_id
                if section in config and config.getboolean(section, 'enabled', fallback=False):
                    start_subscriber(subscriber_id, config[section])
                    
        except Exception as e:
            logger.error(f"检查订阅者 {subscriber_id} 状态时出错: {str(e)}")

def start_monitor():
    """启动监控线程"""
    def monitor_task():
        while running:
            try:
                check_subscribers()
                
                # 显示状态
                logger.info(f"当前有 {len(subscribers)} 个订阅者在运行")
                for subscriber_id, subscriber in subscribers.items():
                    status = subscriber.get_status()
                    logger.info(f"订阅者 {subscriber_id}: 连接={status['mqtt_connected']}, 数据量={status['data_count']}")
                
                # 检查间隔
                config = load_config()
                interval = config.getint('GLOBAL', 'check_interval', fallback=30)
                time.sleep(interval)
                
            except Exception as e:
                logger.error(f"监控线程出错: {str(e)}")
                time.sleep(30)  # 出错后等待30秒
    
    threading.Thread(target=monitor_task, daemon=True).start()
    logger.info("监控线程已启动")

def signal_handler(sig, frame):
    """处理信号"""
    global running
    logger.info(f"收到信号 {sig}，准备停止服务")
    running = False
    stop_all_subscribers()
    sys.exit(0)

def create_gui():
    """创建简单的GUI界面 - 已废弃，请使用ntrip_gui.py"""
    logger.warning("旧版GUI界面已废弃，请使用新版ntrip_gui.py")
    print("旧版GUI界面已废弃，请使用新版ntrip_gui.py")

def main():
    """主函数"""
    global config_path
    
    # 解析命令行参数
    import argparse
    parser = argparse.ArgumentParser(description="NTRIP订阅系统")
    parser.add_argument("--config", "-c", help="配置文件路径")
    parser.add_argument("--gui", "-g", action="store_true", help="启用图形界面")
    args = parser.parse_args()
    
    if args.config:
        config_path = args.config
    
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # 启动所有订阅者
        start_all_subscribers()
        
        # 启动监控线程
        start_monitor()
        
        if args.gui:
            # 启动GUI
            create_gui()
        else:
            # 命令行模式
            logger.info("NTRIP订阅系统已启动，按 Ctrl+C 停止")
            while running:
                time.sleep(1)
                
    except KeyboardInterrupt:
        logger.info("收到用户中断，停止系统")
    except Exception as e:
        logger.error(f"系统运行出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        stop_all_subscribers()
        
    return 0

if __name__ == "__main__":
    sys.exit(main()) 