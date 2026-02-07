import serial
import time
import crcmod
from datetime import datetime
import paho.mqtt.client as mqtt
import json
import logging
import csv
import os
from Config_Wind import (
    SERIAL_CONFIG, MQTT_CONFIG, CSV_CONFIG,
    WIND_DIRECTIONS, LOG_CONFIG, DATA_CONFIG
)
from file_manager import FileManager  # 添加FileManager导入

# 配置日志系统
# 创建文件处理器（英文日志）
file_handler = logging.FileHandler(LOG_CONFIG['FILE'])
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

# 创建控制台处理器（中文日志）
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

# 配置根日志记录器
logging.basicConfig(
    level=getattr(logging, LOG_CONFIG['LEVEL']),
    handlers=[file_handler, console_handler]
)
logger = logging.getLogger(__name__)


class WindSensor:
    def __init__(self, port=SERIAL_CONFIG['DEFAULT_PORT'],
                 baudrate=SERIAL_CONFIG['DEFAULT_BAUDRATE'],
                 address=SERIAL_CONFIG['DEFAULT_ADDRESS']):
        """
        初始化风速风向传感器
        :param port: 串口名称
        :param baudrate: 波特率
        :param address: 设备地址
        """
        # 串口配置
        self.port = port
        self.baudrate = baudrate
        self.address = address
        self.serial_conn = None
        self.serial_connected = False
        self.last_serial_reconnect = 0
        self.serial_reconnect_interval = 5  # 串口重连间隔（秒）

        # MQTT配置
        self.mqtt_client = None
        self.mqtt_connected = False
        self.last_mqtt_reconnect = 0
        self.mqtt_reconnect_interval = 5  # MQTT重连间隔（秒）

        # 初始化文件管理器
        self.module_name = 'wind'
        try:
            self.file_manager = FileManager(self.module_name)
            logger.info("文件管理器初始化成功")
            print("文件管理器初始化成功")
        except Exception as e:
            logger.error(f"文件管理器初始化失败: {e}")
            print(f"文件管理器初始化失败: {e}")
            raise

        # 创建CRC16 Modbus计算器
        self.crc16 = crcmod.mkCrcFun(0x18005, rev=True, initCrc=0xFFFF, xorOut=0x0000)

        # 初始化时间控制变量
        self.last_display_time = 0
        self.last_csv_save_time = 0
        self.last_mqtt_publish_time = 0

        # 使用英文记录到文件，中文显示到控制台
        logger.info(f"Wind sensor initialized - Port={port}, Baudrate={baudrate}, Address={address}")
        print(f"风速传感器初始化完成 - 端口={port}, 波特率={baudrate}, 地址={address}")

    def init_mqtt(self):
        """初始化MQTT连接"""
        try:
            if self.mqtt_client:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()

            self.mqtt_client = mqtt.Client(
                client_id=f"wind_sensor_{int(time.time())}",
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2
            )
            self.mqtt_client.username_pw_set(
                MQTT_CONFIG['USERNAME'],
                MQTT_CONFIG['PASSWORD']
            )
            self.mqtt_client.on_connect = self.on_mqtt_connect
            self.mqtt_client.on_disconnect = self.on_mqtt_disconnect
            self.mqtt_client.on_publish = self.on_mqtt_publish

            self.mqtt_client.connect(
                MQTT_CONFIG['BROKER'],
                MQTT_CONFIG['PORT'],
                MQTT_CONFIG['KEEPALIVE']
            )
            self.mqtt_client.loop_start()
            logger.info("MQTT client initialized successfully")
            print("MQTT客户端初始化成功")
            return True
        except Exception as e:
            logger.error(f"MQTT initialization failed: {e}", exc_info=True)
            print(f"MQTT初始化失败: {e}")
            return False

    def reconnect_mqtt(self):
        """重连MQTT"""
        current_time = time.time()
        if not self.mqtt_connected and (current_time - self.last_mqtt_reconnect) >= self.mqtt_reconnect_interval:
            logger.info("Attempting to reconnect MQTT...")
            print("正在尝试重新连接MQTT...")
            self.last_mqtt_reconnect = current_time
            return self.init_mqtt()
        return False

    def on_mqtt_connect(self, client, userdata, flags, rc, properties=None):
        """MQTT连接回调"""
        if rc == 0:
            self.mqtt_connected = True
            logger.info("Successfully connected to MQTT broker")
            print("成功连接到MQTT服务器")
        else:
            self.mqtt_connected = False
            logger.error(f"MQTT connection failed with code: {rc}")
            print(f"MQTT连接失败，错误代码: {rc}")

    def on_mqtt_disconnect(self, client, userdata, rc, properties=None, reason_code=None):
        """MQTT断开连接回调"""
        self.mqtt_connected = False
        logger.warning(f"Disconnected from MQTT broker with code: {rc}")
        print(f"与MQTT服务器断开连接，错误代码: {rc}")

    def on_mqtt_publish(self, client, userdata, mid, properties=None, reason_code=None, user_data=None):
        """MQTT发布成功回调"""
        logger.debug(f"Message published successfully (message ID: {mid})")

    def connect_serial(self):
        """连接串口"""
        try:
            if self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.close()

            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=SERIAL_CONFIG['BYTESIZE'],
                parity=SERIAL_CONFIG['PARITY'],
                stopbits=SERIAL_CONFIG['STOPBITS'],
                timeout=SERIAL_CONFIG['TIMEOUT']
            )
            self.serial_connected = True
            logger.info(f"Successfully connected to serial port {self.port} at {self.baudrate} baud")
            print(f"成功连接到串口 {self.port}，波特率 {self.baudrate}")
            return True
        except Exception as e:
            self.serial_connected = False
            logger.error(f"Serial connection failed: {e}", exc_info=True)
            print(f"串口连接失败: {e}")
            return False

    def reconnect_serial(self):
        """重连串口"""
        current_time = time.time()
        if not self.serial_connected and (current_time - self.last_serial_reconnect) >= self.serial_reconnect_interval:
            logger.info("Attempting to reconnect serial port...")
            print("正在尝试重新连接串口...")
            self.last_serial_reconnect = current_time
            return self.connect_serial()
        return False

    def disconnect(self):
        """断开所有连接"""
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
            self.serial_connected = False
            logger.info("Serial connection closed")
            print("串口连接已关闭")

        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
            self.mqtt_connected = False
            logger.info("MQTT connection closed")
            print("MQTT连接已关闭")

    def calculate_crc(self, data):
        """计算Modbus RTU CRC校验码"""
        return self.crc16(data)

    def send_command(self, command):
        """发送命令并接收响应"""
        if not self.serial_conn or not self.serial_conn.is_open:
            logger.error("Serial port not connected")
            print("串口未连接")
            return None

        try:
            self.serial_conn.write(command)
            time.sleep(0.1)
            response = self.serial_conn.read_all()

            if len(response) == 0:
                logger.warning("No response received")
                print("未收到响应")
                return None

            return response
        except Exception as e:
            logger.error(f"Communication error: {e}", exc_info=True)
            print(f"通信错误: {e}")
            return None

    def read_wind_data(self):
        """读取风速和风向数据"""
        if not self.serial_connected:
            if not self.reconnect_serial():
                return None, None

        command = bytearray([
            self.address,
            0x03,
            0x00, 0x00,
            0x00, 0x02,
        ])

        crc = self.calculate_crc(command)
        command.append(crc & 0xFF)
        command.append((crc >> 8) & 0xFF)

        response = self.send_command(command)

        if not response:
            self.serial_connected = False
            return None, None

        if len(response) < 9:
            logger.warning(f"Insufficient response data length: {response.hex()}")
            print(f"响应数据长度不足: {response.hex()}")
            self.serial_connected = False
            return None, None

        received_crc = response[-2] | (response[-1] << 8)
        calculated_crc = self.calculate_crc(response[:-2])

        if received_crc != calculated_crc:
            logger.warning(f"CRC check failed: received {hex(received_crc)}, calculated {hex(calculated_crc)}")
            print(f"CRC校验失败: 接收 {hex(received_crc)}, 计算 {hex(calculated_crc)}")
            self.serial_connected = False
            return None, None

        wind_speed_raw = (response[3] << 8) | response[4]
        wind_direction_raw = (response[5] << 8) | response[6]

        wind_speed = wind_speed_raw / DATA_CONFIG['DATA_MULTIPLIER']
        wind_direction = wind_direction_raw / DATA_CONFIG['DATA_MULTIPLIER']

        return wind_speed, wind_direction

    def get_wind_direction_cardinal(self, degrees):
        """将风向度数转换为16方位表示法"""
        if degrees is None:
            return "未知"

        degrees = degrees % 360
        index = round(degrees / 22.5) % 16
        return WIND_DIRECTIONS[index]

    def should_update_display(self):
        """检查是否应该更新显示"""
        current_time = time.time()
        if current_time - self.last_display_time >= DATA_CONFIG['DISPLAY_INTERVAL']:
            self.last_display_time = current_time
            return True
        return False

    def should_publish_mqtt(self):
        """检查是否应该发布MQTT消息"""
        current_time = time.time()
        if current_time - self.last_mqtt_publish_time >= DATA_CONFIG['MQTT_PUBLISH_INTERVAL']:
            self.last_mqtt_publish_time = current_time
            return True
        return False

    def publish_data(self, wind_speed, wind_direction, direction_name, timestamp):
        """发布数据到MQTT"""
        if not self.mqtt_connected:
            if not self.reconnect_mqtt():
                return False

        payload = {
            "timestamp": timestamp,
            "wind_speed": wind_speed,
            "wind_direction": wind_direction,
            "direction_name": direction_name,
            "device_address": self.address,
            "device_port": self.port
        }

        try:
            result = self.mqtt_client.publish(
                MQTT_CONFIG['TOPIC'],
                payload=json.dumps(payload, ensure_ascii=False),
                qos=MQTT_CONFIG['QOS'],
                retain=False
            )
            return result.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as e:
            self.mqtt_connected = False
            logger.error(f"Failed to publish MQTT message: {e}", exc_info=True)
            print(f"发布MQTT消息失败: {e}")
            return False

    def init_csv(self):
        """初始化CSV文件"""
        try:
            if not os.path.exists(CSV_CONFIG['FILENAME']):
                with open(CSV_CONFIG['FILENAME'], 'w', newline='', encoding=CSV_CONFIG['ENCODING']) as f:
                    writer = csv.writer(f)
                    writer.writerow(CSV_CONFIG['COLUMNS'])
                logger.info(f"Created new CSV file: {CSV_CONFIG['FILENAME']}")
                print(f"创建新的CSV文件: {CSV_CONFIG['FILENAME']}")

            self.csv_initialized = True
            return True
        except Exception as e:
            logger.error(f"CSV initialization failed: {e}", exc_info=True)
            print(f"CSV初始化失败: {e}")
            return False

    def save_to_csv(self, wind_speed, wind_direction, direction_name, timestamp):
        """保存数据到CSV文件"""
        try:
            # 准备数据
            data = {
                'timestamp': timestamp,
                'wind_speed': wind_speed,
                'wind_direction': wind_direction,
                'direction_name': direction_name
            }
            
            # 使用文件管理器写入数据
            if self.file_manager.write_data(data, CSV_CONFIG['fieldnames']):
                logger.debug(f"数据已保存到CSV文件")
            return True
            else:
                logger.error("保存数据到CSV文件失败")
            return False
                
        except Exception as e:
            logger.error(f"保存数据到CSV时出错: {e}")
            print(f"保存数据到CSV时出错: {e}")
            return False

    def should_save_csv(self):
        """检查是否应该保存CSV"""
        current_time = time.time()
        if current_time - self.last_csv_save_time >= CSV_CONFIG['SAVE_INTERVAL']:
            self.last_csv_save_time = current_time
            return True
        return False


def clear_screen():
    """清空控制台屏幕"""
    print("\033c", end="")


def display_wind_data(wind_speed, wind_direction, direction_name, timestamp):
    """格式化显示风速风向数据"""
    print(f"时间: {timestamp}")
    print("=" * 40)
    print(f"风速: {wind_speed:>7.2f} m/s")
    print(f"风向: {wind_direction:>7.1f}° ({direction_name})")
    print("=" * 40)
    print("按Ctrl+C退出")


def main():
    sensor = WindSensor()

    if not sensor.connect_serial():
        logger.error("Failed to connect to sensor, exiting...")
        print("连接传感器失败，程序退出...")
        return

    if not sensor.init_mqtt():
        logger.warning("MQTT initialization failed, continuing without MQTT publishing")
        print("MQTT初始化失败，将继续运行但不发布数据")

    if not sensor.init_csv():
        logger.warning("CSV initialization failed, continuing without CSV saving")
        print("CSV初始化失败，将继续运行但不保存数据到CSV")

    logger.info("Successfully connected to wind sensor, starting real-time monitoring...")
    logger.info(f"Display interval: {DATA_CONFIG['DISPLAY_INTERVAL']}s")
    logger.info(f"CSV save interval: {CSV_CONFIG['SAVE_INTERVAL']}s")
    logger.info(f"MQTT publish interval: {DATA_CONFIG['MQTT_PUBLISH_INTERVAL']}s")

    print("成功连接到风速传感器，开始实时监测...")
    print(f"显示更新间隔: {DATA_CONFIG['DISPLAY_INTERVAL']}秒")
    print(f"CSV保存间隔: {CSV_CONFIG['SAVE_INTERVAL']}秒")
    print(f"MQTT发布间隔: {DATA_CONFIG['MQTT_PUBLISH_INTERVAL']}秒")

    try:
        last_speed = 0
        last_direction = 0
        last_direction_name = "未知"
        retry_count = 0

        while True:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            wind_speed, wind_direction = sensor.read_wind_data()

            if wind_speed is not None and wind_direction is not None:
                last_speed = wind_speed
                last_direction = wind_direction
                last_direction_name = sensor.get_wind_direction_cardinal(wind_direction)
                retry_count = 0  # 重置重试计数
            else:
                retry_count += 1
                if retry_count >= DATA_CONFIG['MAX_RETRY_COUNT']:
                    logger.error(f"Failed to read data after {DATA_CONFIG['MAX_RETRY_COUNT']} attempts")
                    print(f"读取数据失败，已重试{DATA_CONFIG['MAX_RETRY_COUNT']}次")
                    retry_count = 0
                time.sleep(DATA_CONFIG['RETRY_DELAY'])
                continue

            # 根据配置的时间间隔更新显示
            if sensor.should_update_display():
                clear_screen()
                display_wind_data(last_speed, last_direction, last_direction_name, now)

            # 根据配置的时间间隔保存CSV
            if sensor.should_save_csv():
                sensor.save_to_csv(last_speed, last_direction, last_direction_name, now)

            # 根据配置的时间间隔发布MQTT消息
            if sensor.should_publish_mqtt():
                sensor.publish_data(last_speed, last_direction, last_direction_name, now)

            # 控制主循环频率
            time.sleep(DATA_CONFIG['REFRESH_INTERVAL'])

    except KeyboardInterrupt:
        logger.info("Monitoring stopped by user")
        print("用户中断监测")
    except Exception as e:
        logger.error(f"Main program error: {e}", exc_info=True)
        print(f"主程序错误: {e}")
    finally:
        sensor.disconnect()
        logger.info("Program exited")
        print("程序已退出")


if __name__ == "__main__":
    main()