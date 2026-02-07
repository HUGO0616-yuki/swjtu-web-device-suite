import serial
import time
import struct
from datetime import datetime
import paho.mqtt.client as mqtt
import json
import logging
import csv
import os
from Config_Temper import (
    SERIAL_CONFIG, MQTT_CONFIG, CSV_CONFIG,
    TEMPERATURE_THRESHOLDS, LOG_CONFIG, DATA_CONFIG,
    LOG_DATE_DIR  # 添加日期目录导入
)
from file_manager import FileManager  # 添加FileManager导入
from error_logger import ErrorLogger  # 引入错误日志记录器
from network_manager import network_manager, ConnectionEvent  # 引入网络管理器

# 配置日志系统
# 确保日志目录存在
os.makedirs(os.path.dirname(LOG_CONFIG['FILE']), exist_ok=True)

# 创建文件处理器（英文日志）
file_handler = logging.FileHandler(LOG_CONFIG['FILE'])
file_handler.setFormatter(logging.Formatter(LOG_CONFIG['FORMAT']))

# 创建控制台处理器（中文日志）
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter(LOG_CONFIG['FORMAT']))

# 配置根日志记录器
logging.basicConfig(
    level=getattr(logging, LOG_CONFIG['LEVEL']),
    handlers=[file_handler, console_handler]
)
logger = logging.getLogger(__name__)

# 初始化错误日志记录器
error_logger = ErrorLogger('temperature_sensor')

# 记录日志文件路径
logger.info(f"日志文件路径: {LOG_CONFIG['FILE']}")


class TemperatureSensor:
    def __init__(self, port=SERIAL_CONFIG['DEFAULT_PORT'],
                 baudrate=SERIAL_CONFIG['DEFAULT_BAUDRATE'],
                 address=SERIAL_CONFIG['DEFAULT_ADDRESS']):
        """
        初始化温度湿度传感器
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
        self.mqtt_reconnect_interval = 60  # MQTT重连间隔（秒）
        self.mqtt_reconnect_count = 0      # 当前重连次数
        self.mqtt_max_reconnect = 5        # 最大重连次数
        self.mqtt_reconnect_reset_time = time.time()  # 重连计数器重置时间
        self.mqtt_reconnect_reset_interval = 3600     # 1小时重置重连计数器
        self.last_network_check = time.time()         # 上次网络检查时间
        self.network_check_interval = 60              # 网络检查间隔（秒）

        # 初始化文件管理器
        self.module_name = 'temperature'
        try:
            self.file_manager = FileManager(self.module_name)
            logger.info("文件管理器初始化成功")
            print("文件管理器初始化成功")
        except Exception as e:
            error_msg = f"文件管理器初始化失败: {e}"
            logger.error(error_msg)
            error_logger.log_error("file_manager_init", error_msg)
            print(error_msg)
            raise

        # 初始化时间控制变量
        self.last_display_time = 0
        self.last_csv_save_time = 0
        self.last_mqtt_publish_time = 0

        # 注册到网络管理器
        self._register_with_network_manager()

        # 使用英文记录到文件，中文显示到控制台
        logger.info(f"Temperature sensor initialized - Port={port}, Baudrate={baudrate}, Address={address}")
        print(f"温度传感器初始化完成 - 端口={port}, 波特率={baudrate}, 地址={address}")

    def _register_with_network_manager(self):
        """注册到网络管理器"""
        try:
            # 注册MQTT连接
            network_manager.register_connection(
                "temperature_mqtt",
                self._check_mqtt_connection,
                self.init_mqtt,
                depends_on_network=True
            )
            
            # 添加事件监听器
            network_manager.add_event_listener("temperature_mqtt", ConnectionEvent.CONNECTED, self._on_mqtt_connected)
            network_manager.add_event_listener("temperature_mqtt", ConnectionEvent.DISCONNECTED, self._on_mqtt_disconnected)
            
            logger.info("Temperature sensor registered with network manager")
        except Exception as e:
            error_msg = f"Failed to register with network manager: {e}"
            logger.error(error_msg)
            error_logger.log_error("network_registration", error_msg)

    def _check_mqtt_connection(self):
        """检查MQTT连接状态"""
        return self.mqtt_connected

    def _on_mqtt_connected(self, connection_id, client=None, userdata=None, flags=None):
        """MQTT连接成功事件处理"""
        logger.info(f"MQTT connection {connection_id} is now connected")
        print(f"MQTT连接 {connection_id} 已建立")
        # 重置重连计数器
        if hasattr(self, 'mqtt_reconnect_count'):
            self.mqtt_reconnect_count = 0

    def _on_mqtt_disconnected(self, connection_id, client=None, userdata=None, rc=None):
        """MQTT断开连接事件处理"""
        logger.warning(f"MQTT connection {connection_id} is disconnected")
        print(f"MQTT连接 {connection_id} 已断开")

    def init_mqtt(self):
        """初始化MQTT连接"""
        try:
            if self.mqtt_client:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()

            # 使用paho-mqtt 2.1.0的初始化方式
            self.mqtt_client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION1,
                client_id=f"temp_sensor_{int(time.time())}"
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
            error_msg = f"MQTT initialization failed: {e}"
            logger.error(error_msg, exc_info=True)
            error_logger.log_error("mqtt_init", error_msg)
            print(f"MQTT初始化失败: {e}")
            return False

    def reconnect_mqtt(self):
        """重连MQTT"""
        current_time = time.time()
        
        # 检查是否需要重置重连计数器
        if current_time - self.mqtt_reconnect_reset_time > self.mqtt_reconnect_reset_interval:
            if self.mqtt_reconnect_count > 0:
                logger.info(f"MQTT重连计数器重置: {self.mqtt_reconnect_count} -> 0 (已经过{self.mqtt_reconnect_reset_interval/60:.1f}分钟)")
                self.mqtt_reconnect_count = 0
            self.mqtt_reconnect_reset_time = current_time
        
        # 检查是否超过最大重连次数
        if self.mqtt_reconnect_count >= self.mqtt_max_reconnect:
            logger.warning(f"已达到最大MQTT重连次数({self.mqtt_max_reconnect})，等待重置")
            return False
        
        # 优先使用网络管理器进行重连
        if hasattr(network_manager, 'running') and network_manager.running:
            network_manager.force_reconnect("temperature_mqtt")
            return network_manager.check_connection("temperature_mqtt")
        
        # 网络管理器不可用时，使用传统方式重连
        if not self.mqtt_connected and (current_time - self.last_mqtt_reconnect) >= self.mqtt_reconnect_interval:
            logger.info(f"尝试MQTT重连 (第{self.mqtt_reconnect_count + 1}/{self.mqtt_max_reconnect}次)")
            print(f"正在尝试重新连接MQTT... (第{self.mqtt_reconnect_count + 1}次)")
            self.last_mqtt_reconnect = current_time
            self.mqtt_reconnect_count += 1
            return self.init_mqtt()
        
        return False

    def on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.mqtt_connected = True
            logger.info("Successfully connected to MQTT broker")
            print("成功连接到MQTT服务器")
        else:
            self.mqtt_connected = False
            error_msg = f"MQTT connection failed with code: {rc}"
            logger.error(error_msg)
            error_logger.log_error("mqtt_connection", error_msg)
            print(f"MQTT连接失败，错误代码: {rc}")

    def on_mqtt_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.mqtt_connected = False
        logger.warning(f"Disconnected from MQTT broker with code: {rc}")
        print(f"与MQTT服务器断开连接，错误代码: {rc}")

    def on_mqtt_publish(self, client, userdata, mid):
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
            error_msg = f"Serial connection failed: {e}"
            logger.error(error_msg, exc_info=True)
            error_logger.log_error("serial_connection", error_msg)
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
            error_msg = f"Communication error: {e}"
            logger.error(error_msg, exc_info=True)
            error_logger.log_error("serial_communication", error_msg)
            print(f"通信错误: {e}")
            return None

    def read_temperature_data(self):
        """读取温度和湿度数据"""
        if not self.serial_connected:
            if not self.reconnect_serial():
                return None, None

        try:
            # 根据RS485温湿度传感器的Modbus RTU协议
            # 发送读取命令：设备地址(1字节) + 功能码(1字节) + 起始寄存器地址(2字节) + 寄存器数量(2字节) + CRC校验(2字节)
            command = bytearray([
                self.address,  # 设备地址
                0x03,  # 功能码：读取保持寄存器
                0x00, 0x00,  # 起始寄存器地址 0x0000
                0x00, 0x02  # 读取2个寄存器（湿度和温度）
            ])

            # 计算CRC校验
            crc = 0xFFFF
            for pos in command:
                crc ^= pos
                for i in range(8):
                    if crc & 1:
                        crc >>= 1
                        crc ^= 0xA001
                    else:
                        crc >>= 1
            command.append(crc & 0xFF)  # CRC低字节
            command.append((crc >> 8) & 0xFF)  # CRC高字节

            logger.info(f"发送Modbus命令: {command.hex()}")
            print(f"发送Modbus命令: {command.hex()}")

            response = self.send_command(command)

            if not response:
                logger.warning("未收到响应")
                print("未收到响应")
                return None, None

            logger.info(f"收到响应: {response.hex()}")
            print(f"收到响应: {response.hex()}")

            # 检查响应长度是否正确
            if len(response) < 9:  # 至少需要9字节: 地址(1) + 功能码(1) + 字节数(1) + 数据(4) + CRC(2)
                logger.warning(f"响应数据长度不足: {len(response)}")
                print(f"响应数据长度不足: {len(response)}")
                return None, None

            # 检查设备地址和功能码是否匹配
            if response[0] != self.address or response[1] != 0x03:
                logger.warning(f"响应地址或功能码不匹配: {response[0]}, {response[1]}")
                print(f"响应地址或功能码不匹配: {response[0]}, {response[1]}")
                return None, None

            # 检查数据长度
            data_len = response[2]
            if data_len != 4:  # 应该返回4个字节的数据(2个寄存器)
                logger.warning(f"数据长度不正确: {data_len}")
                print(f"数据长度不正确: {data_len}")
                return None, None

            # 解析湿度数据 (第一个寄存器)
            humi_raw = (response[3] << 8) | response[4]
            humidity = humi_raw / 10.0

            # 解析温度数据 (第二个寄存器)
            temp_raw = (response[5] << 8) | response[6]

            # 处理温度的负值 (使用二进制补码)
            if temp_raw > 32767:  # 如果最高位为1，表示负数
                temperature = (temp_raw - 65536) / 10.0
            else:
                temperature = temp_raw / 10.0

            logger.info(f"解析到温度: {temperature}°C, 湿度: {humidity}%")
            print(f"解析到温度: {temperature}°C, 湿度: {humidity}%")

            return temperature, humidity

        except Exception as e:
            error_msg = f"读取温度数据错误: {e}"
            logger.error(error_msg, exc_info=True)
            error_logger.log_error("temperature_read", error_msg)
            print(f"读取温度数据错误: {e}")
            return None, None

    def get_temperature_status(self, temperature):
        """根据温度值获取状态描述"""
        if temperature is None:
            return "未知"
        elif temperature < TEMPERATURE_THRESHOLDS['LOW']:
            return "低温"
        elif temperature > TEMPERATURE_THRESHOLDS['CRITICAL']:
            return "危险高温"
        elif temperature > TEMPERATURE_THRESHOLDS['HIGH']:
            return "高温"
        else:
            return "正常"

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

    def publish_data(self, temperature, humidity, status, timestamp):
        """发布数据到MQTT"""
        try:
            # 检查网络管理器
            network_available = False
            try:
                if hasattr(network_manager, 'running') and network_manager.running:
                    network_available = True
                elif hasattr(network_manager, 'is_running') and callable(getattr(network_manager, 'is_running')):
                    network_available = network_manager.is_running()
                else:
                    # 如果网络管理器不可用，假设网络正常
                    network_available = True
                    logger.debug("网络管理器状态未知，假设网络可用")
            except Exception as e:
                logger.warning(f"检查网络状态时出错: {e}")
                # 假设网络正常
                network_available = True
                
            if network_available:
                if not self.mqtt_connected:
                    if not self.reconnect_mqtt():
                        return False
                
                payload = {
                    "timestamp": timestamp,
                    "temperature": temperature,
                    "humidity": humidity,
                    "status": status,
                    "device_address": self.address,
                    "device_port": self.port,
                    "connection_status": "Normal" if self.serial_connected else "Reconnecting"
                }
                
                try:
                    result = self.mqtt_client.publish(
                        MQTT_CONFIG['TOPIC'],
                        payload=json.dumps(payload, ensure_ascii=False),
                        qos=MQTT_CONFIG['QOS'],
                        retain=False
                    )
                    if result.rc == mqtt.MQTT_ERR_SUCCESS:
                        logger.info(f"Published data to MQTT: temp={temperature}°C, humidity={humidity}%")
                        print(f"已发布数据到MQTT: 温度={temperature}°C, 湿度={humidity}%")
                        return True
                    else:
                        error_msg = f"Failed to publish MQTT message, error code: {result.rc}"
                        logger.error(error_msg)
                        error_logger.log_error("mqtt_publish", error_msg)
                        print(f"发布MQTT消息失败，错误代码: {result.rc}")
                        return False
                except Exception as e:
                    error_msg = f"MQTT publish error: {e}"
                    logger.error(error_msg, exc_info=True)
                    error_logger.log_error("mqtt_publish", error_msg)
                    print(f"MQTT发布错误: {e}")
                    return False
            else:
                logger.warning("网络不可用，跳过MQTT发布")
                return False
                
        except Exception as e:
            error_msg = f"发布数据时出错: {e}"
            logger.error(error_msg, exc_info=True)
            error_logger.log_error("data_publish", error_msg)
            print(f"发布数据时出错: {e}")
            return False

    def save_to_csv(self, temperature, humidity, timestamp):
        """保存数据到CSV文件"""
        try:
            # 准备数据
            data = {
                'timestamp': timestamp,
                'temperature': temperature,
                'humidity': humidity,
                'device_address': self.address
            }
            
            # 使用文件管理器写入数据
            if self.file_manager.write_data(data, CSV_CONFIG['fieldnames']):
                logger.debug(f"数据已保存到CSV文件")
                return True
            else:
                error_msg = "保存数据到CSV文件失败"
                logger.error(error_msg)
                error_logger.log_error("csv_write", error_msg)
                return False

        except Exception as e:
            error_msg = f"保存数据到CSV时出错: {e}"
            logger.error(error_msg)
            error_logger.log_error("csv_write", error_msg)
            print(f"保存数据到CSV时出错: {e}")
            return False

    def should_save_csv(self):
        """检查是否应该保存CSV"""
        current_time = time.time()
        if current_time - self.last_csv_save_time >= CSV_CONFIG['SAVE_INTERVAL']:
            self.last_csv_save_time = current_time
            return True
        return False

    def check_network_connection(self):
        """检查网络连接状态"""
        try:
            # 尝试ping一个可靠的服务器
            response = os.system("ping -c 1 -W 2 8.8.8.8 > /dev/null 2>&1")
            if response == 0:
                # 网络连接正常，重置重连计数器
                if self.mqtt_reconnect_count > 0:
                    logger.info(f"检测到网络连接正常，重置MQTT重连计数器: {self.mqtt_reconnect_count} -> 0")
                    self.mqtt_reconnect_count = 0
                return True
            else:
                logger.debug("网络连接检查失败")
                return False
        except Exception as e:
            logger.error(f"网络连接检查出错: {e}")
            return False


def clear_screen():
    """清除屏幕"""
    os.system('cls' if os.name == 'nt' else 'clear')


def display_temperature_data(temperature, humidity, status, timestamp):
    """显示温度湿度数据"""
    clear_screen()
    print("\n" + "=" * 40)
    print(f"时间: {timestamp}")
    print(f"温度: {temperature:.1f}°C" if temperature is not None else "温度: 读取失败")
    print(f"湿度: {humidity:.1f}%" if humidity is not None else "湿度: 读取失败")
    print(f"状态: {status}")
    print("=" * 40)


def main():
    """主函数"""
    try:
        # 启动网络管理器
        if hasattr(network_manager, 'start'):
            network_manager.start()
            logger.info("Network manager started")
        
        # 创建温度传感器实例
        sensor = TemperatureSensor()

        # 连接串口
        if not sensor.connect_serial():
            error_msg = "Failed to connect to serial port"
            logger.error(error_msg)
            error_logger.log_error("serial_init", error_msg)
            print("无法连接到串口，请检查连接和设置")
            return

        # 初始化MQTT
        sensor.init_mqtt()

        print("按Ctrl+C退出程序")
        
        # 记录上次网络检查时间
        last_network_check = time.time()

        # 主循环
        while True:
            current_time = time.time()
            
            # 定期检查网络连接
            if current_time - last_network_check > sensor.network_check_interval:
                sensor.check_network_connection()
                last_network_check = current_time
            
            # 如果MQTT断开，尝试重连
            if not sensor.mqtt_connected:
                sensor.reconnect_mqtt()
            
            # 读取温度湿度数据
            temperature, humidity = sensor.read_temperature_data()

            # 获取当前时间戳
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            # 获取温度状态
            status = sensor.get_temperature_status(temperature)

            # 更新显示
            if sensor.should_update_display():
                display_temperature_data(temperature, humidity, status, timestamp)

            # 发布MQTT消息
            if sensor.should_publish_mqtt():
                sensor.publish_data(temperature, humidity, status, timestamp)

            # 保存到CSV
            if sensor.should_save_csv():
                sensor.save_to_csv(temperature, humidity, timestamp)

            # 延时
            time.sleep(0.1)

    except KeyboardInterrupt:
        print("\n程序已被用户终止")
    except Exception as e:
        error_msg = f"Unexpected error: {e}"
        logger.error(error_msg, exc_info=True)
        error_logger.log_error("main_loop", error_msg)
        print(f"发生意外错误: {e}")
    finally:
        if 'sensor' in locals():
            sensor.disconnect()
        # 停止网络管理器
        if hasattr(network_manager, 'stop'):
            network_manager.stop()
        print("程序已退出")


if __name__ == "__main__":
    main() 