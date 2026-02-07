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
from config import SUBSCRIPTION_CONFIG, SUBSCRIPTION_LOG_CONFIG, SUBSCRIPTION_CSV_CONFIG, LOG_DIR, DATA_DIR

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

        # 数据存储配置
        self.data_buffer = []
        self.buffer_size = SUBSCRIPTION_CONFIG['BUFFER_SIZE']
        self.current_date = datetime.datetime.now().strftime("%Y%m%d")
        self.csv_filename = os.path.join(DATA_DIR, f"wind_data_{self.current_date}.csv")

        # 初始化MQTT客户端
        self.client = mqtt.Client(client_id=self.MQTT_CLIENT_ID, callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        # self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
        #                           client_id=self.MQTT_CLIENT_ID)
        self.client.username_pw_set(self.MQTT_USERNAME, self.MQTT_PASSWORD)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect

        # 初始化日志
        self.setup_logging()

    def setup_logging(self):
        """配置日志系统"""
        log_filename = SUBSCRIPTION_LOG_CONFIG['FILE']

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

            # 添加到数据缓冲区
            self.data_buffer.append({
                "Timestamp": payload.get("timestamp"),
                "Wind Speed (m/s)": payload.get("wind_speed"),
                "Wind Direction (°)": payload.get("wind_direction"),
                "Direction Name": payload.get("direction_name"),
            })

            # 检查是否需要保存数据
            if len(self.data_buffer) >= self.buffer_size:
                self.save_to_csv()

        except json.JSONDecodeError as e:
            self.logger.error(f"JSON解析错误: {e}")
        except Exception as e:
            self.logger.error(f"消息处理错误: {e}")

    def save_to_csv(self):
        """将缓冲区的数据保存到CSV"""
        if not self.data_buffer:
            return

        try:
            # 检查是否需要创建新文件（按日期）
            current_date = datetime.datetime.now().strftime("%Y%m%d")
            if current_date != self.current_date:
                self.current_date = current_date
                self.csv_filename = os.path.join(DATA_DIR, f"wind_data_{self.current_date}.csv")
                self.data_buffer = []  # 新的一天，清空缓冲区
                return

            # 创建DataFrame
            df_new = pd.DataFrame(self.data_buffer)

            # 检查文件是否存在
            file_exists = os.path.exists(self.csv_filename)

            # 保存到CSV
            if file_exists:
                # 追加模式，不包含列名
                df_new.to_csv(self.csv_filename, 
                            mode='a', 
                            header=False, 
                            index=False,
                            encoding=SUBSCRIPTION_CSV_CONFIG['ENCODING'],
                            sep=SUBSCRIPTION_CSV_CONFIG['SEPARATOR'])
            else:
                # 新文件，包含列名
                df_new.to_csv(self.csv_filename, 
                            mode='w', 
                            header=True, 
                            index=False,
                            encoding=SUBSCRIPTION_CSV_CONFIG['ENCODING'],
                            sep=SUBSCRIPTION_CSV_CONFIG['SEPARATOR'])

            self.logger.info(f"成功保存{len(self.data_buffer)}条数据到 {self.csv_filename}")

            # 清空缓冲区
            self.data_buffer = []

        except PermissionError:
            self.logger.error("CSV文件被占用，请关闭文件后重试")
        except Exception as e:
            self.logger.error(f"保存数据到CSV失败: {e}")

    def run(self):
        """运行订阅端"""
        try:
            self.logger.info("启动风速风向数据订阅端...")
            self.client.connect(self.MQTT_BROKER, self.MQTT_PORT, 60)

            # 定时保存数据（即使缓冲区未满）
            self.client.loop_start()
            while True:
                time.sleep(SUBSCRIPTION_CONFIG['SAVE_INTERVAL'])
                if self.data_buffer:
                    self.save_to_csv()

        except KeyboardInterrupt:
            self.logger.info("用户终止程序")
            # 保存剩余数据
            if self.data_buffer:
                self.save_to_csv()
            self.client.disconnect()
            self.logger.info("已断开MQTT连接")
        except Exception as e:
            self.logger.error(f"程序运行错误: {e}")
            sys.exit(1)


if __name__ == '__main__':
    subscriber = WindDataSubscriber()
    subscriber.run()