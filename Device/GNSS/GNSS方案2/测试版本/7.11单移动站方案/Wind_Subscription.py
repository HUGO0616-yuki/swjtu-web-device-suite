import warnings
import paho.mqtt.client as mqtt
import json
import pandas as pd
import datetime
import time
import logging
import sys
import os
from typing import Dict, Any
from Config_Wind import SUBSCRIPTION_CONFIG, SUBSCRIPTION_LOG_CONFIG, SUBSCRIPTION_CSV_CONFIG, LOG_DIR, DATA_DIR
from file_manager import FileManager

# 忽略警告
warnings.filterwarnings("ignore", category=DeprecationWarning)


class WindDataSubscriber:
    def __init__(self):
        # 从配置文件加载MQTT配置
        self.MQTT_BROKER = SUBSCRIPTION_CONFIG['BROKER']
        self.MQTT_PORT = SUBSCRIPTION_CONFIG['PORT']
        self.MQTT_TOPIC = SUBSCRIPTION_CONFIG['TOPIC']
        self.MQTT_CLIENT_ID = f"wind_subscriber_{int(time.time())}"
        self.MQTT_USERNAME = SUBSCRIPTION_CONFIG['USERNAME']
        self.MQTT_PASSWORD = SUBSCRIPTION_CONFIG['PASSWORD']

        # 初始化日志
        self.setup_logging()
        
        # 初始化文件管理器
        self.module_name = 'wind'
        try:
            self.file_manager = FileManager(self.module_name)
            self.logger.info("文件管理器初始化成功")
        except Exception as e:
            self.logger.error(f"文件管理器初始化失败: {str(e)}")
            raise

        # 数据存储配置
        self.data_buffer = []
        self.buffer_size = SUBSCRIPTION_CONFIG['BUFFER_SIZE']
        self.csv_fieldnames = ["Timestamp", "Wind Speed (m/s)", "Wind Direction (°)", "Direction Name"]

        # 初始化MQTT客户端
        self.client = mqtt.Client(client_id=self.MQTT_CLIENT_ID, callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        # self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
        #                           client_id=self.MQTT_CLIENT_ID)
        self.client.username_pw_set(self.MQTT_USERNAME, self.MQTT_PASSWORD)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect

    def setup_logging(self):
        """配置日志系统"""
        # 获取基础日志目录
        log_base_dir = os.path.dirname(SUBSCRIPTION_LOG_CONFIG['FILE'])
        
        # 按日期创建子目录
        today = datetime.datetime.now().strftime('%Y%m%d')
        log_date_dir = os.path.join(log_base_dir, today)
        
        # 确保日期目录存在
        try:
            os.makedirs(log_date_dir, exist_ok=True)
            print(f"创建日志日期目录: {log_date_dir}")
        except Exception as e:
            print(f"创建日志日期目录失败: {str(e)}")
            # 如果创建失败，回退到基础目录
            log_date_dir = log_base_dir
            
        # 创建日志文件路径
        timestamp = datetime.datetime.now().strftime('%H%M%S')
        log_filename = os.path.join(log_date_dir, f'wind_subscription_{timestamp}.log')

        # 确保日志目录存在
        os.makedirs(os.path.dirname(log_filename), exist_ok=True)

        # 删除已存在的日志文件
        try:
            if os.path.exists(log_filename):
                os.remove(log_filename)
                print(f"成功删除旧日志文件: {log_filename}")
        except Exception as e:
            print(f"删除旧日志文件失败: {str(e)}")
            sys.exit(1)

        logging.basicConfig(
            level=getattr(logging, SUBSCRIPTION_LOG_CONFIG['LEVEL']),
            format=SUBSCRIPTION_LOG_CONFIG['FORMAT'],
            handlers=[
                logging.FileHandler(log_filename),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)

    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        """MQTT连接回调"""
        if reason_code == 0:
            self.logger.info(f"成功连接到MQTT代理: {self.MQTT_BROKER}")
            client.subscribe(self.MQTT_TOPIC, qos=1)
            self.logger.info(f"已订阅主题: {self.MQTT_TOPIC}")
        else:
            self.logger.error(f"连接失败，原因代码: {reason_code}")

    def on_disconnect(self, client, userdata, reason_code, properties=None):
        """MQTT断开连接回调"""
        self.logger.warning(f"与MQTT代理断开连接，原因代码: {reason_code}")
        # 尝试重新连接
        try:
            client.reconnect()
        except Exception as e:
            self.logger.error(f"重新连接失败: {e}")

    def on_message(self, client, userdata, msg):
        """MQTT消息回调"""
        try:
            payload = json.loads(msg.payload.decode())
            self.logger.info(f"收到数据 @ {payload.get('timestamp')}")

            # 准备数据
            data = {
                "Timestamp": payload.get("timestamp"),
                "Wind Speed (m/s)": payload.get("wind_speed"),
                "Wind Direction (°)": payload.get("wind_direction"),
                "Direction Name": payload.get("direction_name"),
            }

            # 使用文件管理器写入数据
            success = self.file_manager.write_data(data, self.csv_fieldnames)
            if not success:
                self.logger.error("写入数据失败")
                # 添加到数据缓冲区作为备份
                self.data_buffer.append(data)
            
            # 如果缓冲区数据过多，尝试保存
            if len(self.data_buffer) >= self.buffer_size:
                self.save_buffer_to_csv()

        except json.JSONDecodeError as e:
            self.logger.error(f"JSON解析错误: {e}")
        except Exception as e:
            self.logger.error(f"消息处理错误: {e}")

    def save_buffer_to_csv(self):
        """将缓冲区的数据保存到CSV（备份方法）"""
        if not self.data_buffer:
            return

        try:
            # 创建备份文件名
            backup_filename = os.path.join(
                self.file_manager.data_dir, 
                f"wind_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            )
            
            # 创建DataFrame
            df_new = pd.DataFrame(self.data_buffer)
            
            # 保存到CSV
            df_new.to_csv(
                backup_filename, 
                mode='w', 
                header=True, 
                index=False,
                encoding=SUBSCRIPTION_CSV_CONFIG['ENCODING'],
                sep=SUBSCRIPTION_CSV_CONFIG['SEPARATOR']
            )

            self.logger.info(f"成功保存{len(self.data_buffer)}条缓冲数据到备份文件 {backup_filename}")

            # 清空缓冲区
            self.data_buffer = []

        except Exception as e:
            self.logger.error(f"保存缓冲数据到CSV失败: {e}")

    def run(self):
        """运行订阅端"""
        try:
            self.logger.info("启动风速风向数据订阅端...")
            self.client.connect(self.MQTT_BROKER, self.MQTT_PORT, 60)

            # 定时保存数据和管理文件
            self.client.loop_start()
            last_file_check = time.time()
            
            while True:
                time.sleep(SUBSCRIPTION_CONFIG['SAVE_INTERVAL'])
                
                # 如果有缓冲数据，尝试保存
                if self.data_buffer:
                    self.save_buffer_to_csv()
                
                # 每小时检查一次旧文件
                current_time = time.time()
                if current_time - last_file_check > 3600:  # 1小时
                    self.file_manager.manage_old_files()
                    last_file_check = current_time

        except KeyboardInterrupt:
            self.logger.info("用户终止程序")
            # 保存剩余数据
            if self.data_buffer:
                self.save_buffer_to_csv()
            self.client.disconnect()
            self.logger.info("已断开MQTT连接")
        except Exception as e:
            self.logger.error(f"程序运行错误: {e}")
            sys.exit(1)


if __name__ == '__main__':
    subscriber = WindDataSubscriber()
    subscriber.run()