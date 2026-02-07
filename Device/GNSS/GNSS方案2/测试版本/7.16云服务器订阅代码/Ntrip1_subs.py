# TODO GNSS订阅端，客户端采用MQTT协议发送数据，订阅端订阅并存有数据
import paho.mqtt.client as mqtt
import json
import csv
import datetime
import time
import logging
import sys
import os
import platform
import re
import threading
from datetime import datetime
from file_manager import FileManager
from buffer_manager import BufferManager  # 添加缓冲区管理器导入

class NtripNetClient:
    def __init__(self):
        """初始化Ntrip网络客户端"""
        self.module_name = 'ntrip'
        
        # 获取执行文件名，提取编号（如果有）
        script_name = os.path.basename(sys.argv[0]).replace('.py', '')
        self.instance_id = ''
        
        # 改进的实例ID提取逻辑
        if script_name.startswith('Ntrip'):
            # 方式1: 直接匹配NtripX_subs格式
            match = re.search(r'Ntrip(\d+)_subs', script_name)
            if match:
                self.instance_id = match.group(1)
            # 方式2: 匹配Ntrip_net_X格式
            elif '_' in script_name and script_name != 'Ntrip_net':
                parts = script_name.split('_')
                if len(parts) > 2 and parts[0].lower() == 'ntrip' and parts[1].lower() == 'net':
                    self.instance_id = parts[2]
        
        # 设置基础目录
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        # 修改目录命名，确保与文件名一致
        self.data_dir = os.path.join(self.base_dir, 'data', f'Ntrip{self.instance_id}')
        self.log_dir = os.path.join(self.data_dir, 'log')
        self.csv_dir = os.path.join(self.data_dir, 'csv')
        
        # 创建必要的目录
        for dir_path in [self.data_dir, self.log_dir, self.csv_dir]:
            os.makedirs(dir_path, exist_ok=True)
        
        # 设置日志记录器
        self.logger = self._setup_logger()
        self.logger.info(f"Ntrip Net Client {self.instance_id} initialized")
        
        # 定义数据字段
        self.fieldnames = ['timestamp', 'status', 'latitude', 'longitude', 
                          'altitude', 'num_sat', 'fix_quality']
        
        # 系统信息记录
        self._log_system_info()
        
        # 初始化缓冲区管理器
        self.buffer_manager = BufferManager({
            'max_buffer_size': 1000,  # 最大缓冲区大小
            'flush_interval': 5,      # 刷新间隔（秒）
            'batch_size': 100,        # 批处理大小
            'queue_size': 5000        # 队列大小
        })
        self.logger.info("缓冲区管理器初始化成功")
        
        try:
            # 初始化文件管理器，指定csv目录
            self.file_manager = FileManager(self.module_name)
            self.file_manager.data_dir = self.csv_dir  # 直接设置CSV存储目录
            
            # 记录文件管理器路径信息
            self.logger.info("文件管理器配置信息：")
            self.logger.info(f"    - 数据根目录: {self.data_dir}")
            self.logger.info(f"    - 日志目录: {self.log_dir}")
            self.logger.info(f"    - CSV目录: {self.csv_dir}")
            
            # 检查目录权限
            self._check_directory_permissions()
            
            self.logger.info("文件管理器初始化成功")
        except Exception as e:
            self.logger.error(f"文件管理器初始化失败: {str(e)}")
            raise

        # MQTT配置 - 根据实例ID设置不同的主题
        self.MQTT_BROKER = "8.137.34.245"
        self.MQTT_PORT = 1883
        self.MQTT_TOPIC = f"GPS/Ntrip/{self.instance_id}"
        self.MQTT_CLIENT_ID = f"ntrip{self.instance_id}_{int(time.time())}"
        self.mqtt_client = None
        
        # 启动缓冲区处理线程
        self._start_buffer_processor()

    def _check_directory_permissions(self):
        """检查目录权限"""
        for dir_path in [self.data_dir, self.log_dir, self.csv_dir]:
            dir_status = {
                "存在": os.path.exists(dir_path),
                "是目录": os.path.isdir(dir_path),
                "可读": os.access(dir_path, os.R_OK),
                "可写": os.access(dir_path, os.W_OK),
                "可执行": os.access(dir_path, os.X_OK)
            }
            
            self.logger.info(f"目录 {dir_path} 状态：")
            for key, value in dir_status.items():
                self.logger.info(f"    - {key}: {value}")

    def _setup_logger(self):
        """设置日志记录器"""
        # 使用实例ID创建唯一的日志记录器名称
        logger_name = f"{self.module_name}{self.instance_id}"
        logger = logging.getLogger(logger_name)
        
        if not logger.handlers:  # 避免重复添加处理器
            logger.setLevel(logging.INFO)
            
            # 日志文件路径（在log目录下）
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            log_file = os.path.join(self.log_dir, f'ntrip{self.instance_id}_{timestamp}.log')
            
            # 文件处理器
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.INFO)
            
            # 控制台处理器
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
        self.logger.info(f"    - 实例ID: {self.instance_id}")
        self.logger.info(f"    - MQTT主题: {self.MQTT_TOPIC}")

    def _start_buffer_processor(self):
        """启动缓冲区处理线程"""
        def processor():
            while True:
                try:
                    # 使用'default'作为缓冲区键
                    buffer_key = 'default'
                    if self.buffer_manager._should_flush(buffer_key):
                        data_batch = self.buffer_manager.get_buffer_data(buffer_key)
                        if data_batch:
                            self.logger.info(f"处理缓冲数据: {len(data_batch)} 条记录")
                            self._process_batch(data_batch)
                    time.sleep(0.1)  # 短暂休眠，减少CPU使用
                except Exception as e:
                    self.logger.error(f"缓冲区处理错误: {str(e)}")
                    import traceback
                    self.logger.error(traceback.format_exc())

        # 启动守护线程
        thread = threading.Thread(target=processor, daemon=True)
        thread.start()
        self.logger.info("缓冲区处理线程已启动")

    def _process_batch(self, data_batch):
        """批量处理数据"""
        try:
            # 记录处理的数据量
            self.logger.info(f"批量处理 {len(data_batch)} 条数据")
            
            # 批量写入数据
            success_count = 0
            for data in data_batch:
                try:
                    if self.file_manager.write_data(data, self.fieldnames):
                        success_count += 1
                except Exception as e:
                    self.logger.error(f"写入单条数据时出错: {str(e)}")
            
            # 记录处理结果
            self.logger.info(f"成功写入 {success_count}/{len(data_batch)} 条数据")
            
        except Exception as e:
            self.logger.error(f"批量处理数据时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        self.logger.info(f"MQTT连接状态: {rc}")
        if rc == 0:
            self.logger.info("成功连接到MQTT服务器")
            client.subscribe(self.MQTT_TOPIC)
            self.logger.info(f"订阅主题: {self.MQTT_TOPIC}")
        else:
            self.logger.error(f"连接失败，返回码: {rc}")

    def on_message(self, client, userdata, msg):
        """MQTT消息处理回调"""
        try:
            payload = json.loads(msg.payload.decode())
            self.logger.info(f"接收到数据 @ {payload.get('timestamp', 'unknown')}")
            
            # 添加到缓冲区而不是直接写入
            self.buffer_manager.add_data('default', payload)
            
            # 如果缓冲区已满，记录日志
            if len(self.buffer_manager.buffer.get('default', [])) >= self.buffer_manager.max_buffer_size:
                self.logger.debug("缓冲区已满，等待处理")
                
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON解析错误: {str(e)}")
        except Exception as e:
            self.logger.error(f"数据处理错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())

    def setup_mqtt(self):
        """设置MQTT客户端"""
        try:
            self.mqtt_client = mqtt.Client(client_id=self.MQTT_CLIENT_ID)
            
            # 根据实例ID设置不同的用户名
            if self.instance_id == '1':
                self.mqtt_client.username_pw_set("Basestation", "root123.")
            elif self.instance_id == '2':
                self.mqtt_client.username_pw_set("Ntrip2", "root123.")
            elif self.instance_id == '3':
                self.mqtt_client.username_pw_set("Ntrip3", "root123.")
            else:
                # 默认用户名
                self.mqtt_client.username_pw_set(f"Ntrip{self.instance_id}", "root123.")
            
            self.mqtt_client.on_connect = self.on_connect
            self.mqtt_client.on_message = self.on_message
            
            self.logger.info(f"正在连接MQTT服务器: {self.MQTT_BROKER}:{self.MQTT_PORT}")
            self.mqtt_client.connect(self.MQTT_BROKER, self.MQTT_PORT, 60)
            
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {str(e)}")
            raise

    def start(self):
        """启动Ntrip网络客户端"""
        try:
            # 设置MQTT
            self.setup_mqtt()
            
            # 启动文件管理定时任务
            def manage_files_task():
                while True:
                    try:
                        self.file_manager.manage_old_files()
                        time.sleep(3600)  # 每小时检查一次
                    except Exception as e:
                        self.logger.error(f"文件管理任务错误: {str(e)}")
            
            threading.Thread(target=manage_files_task, daemon=True).start()
            
            self.logger.info("开始监听MQTT消息...")
            self.mqtt_client.loop_forever()
            
        except KeyboardInterrupt:
            self.logger.info("用户终止程序")
            if self.mqtt_client:
                self.mqtt_client.disconnect()
                self.logger.info("已断开MQTT连接")
        except Exception as e:
            self.logger.error(f"程序运行错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise

if __name__ == '__main__':
    try:
        client = NtripNetClient()
        client.start()
    except Exception as e:
        print(f"程序启动失败: {str(e)}")
        sys.exit(1) 