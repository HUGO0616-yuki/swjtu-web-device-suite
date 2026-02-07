"""
基站程序 - 接收GNSS数据并提取RTCM差分数据转发给移动站
"""
import logging
import serial
import paho.mqtt.client as mqtt
import json
import datetime
import time
import os
import sys
import threading
import queue
import importlib
from datetime import timedelta

# 动态导入配置
try:
    from Config_Base import BASE_SERIAL_CONFIG, MQTT_CONFIG, BASE_MQTT_AUTH
    from Config_Base import SAMPLING_RATE, LOG_CONFIG, BASE_LOG_DIR, RTCM_CONFIG
except ImportError as e:
    print(f"导入配置文件时出错: {e}")
    sys.exit(1)

# 导入数据处理模块
try:
    from nmea_parser import NMEAParser
    from rtcm_processor import RTCMProcessor, VALID_RTCM_TYPES
except ImportError as e:
    print(f"导入处理模块时出错: {e}")
    sys.exit(1)


class BaseStation:
    """基站类 - 负责接收GNSS数据并提取RTCM差分数据"""
    
    def __init__(self):
        """初始化基站"""
        # 设置日志系统
        self.setup_logging()
        self.logger.info("开始初始化基站...")
        
        # 初始化连接对象
        self.gps = None
        self.mqtt_client = None
        
        # 初始化数据处理器 - 移除NMEA解析器，只保留RTCM处理器
        self.rtcm_processor = RTCMProcessor(self.logger)
        
        # 数据处理队列 - 增大缓冲区和队列大小
        self.data_queue = queue.Queue(maxsize=10000)  # 增大队列容量
        self.rtcm_buffer = bytearray()  # RTCM数据缓冲区
        self.max_buffer_size = 32768  # 32KB缓冲区
        
        # 线程控制
        self.running = False
        self.threads = []
        
        # 性能监控
        self.start_time = time.time()
        self.last_status_time = time.time()
        self.status_interval = 60  # 每60秒输出一次状态
        
        # 基本统计数据
        self.stats = {
            "total_bytes": 0,
            "rtcm_messages": 0,
            "mqtt_published": 0,
            "mqtt_errors": 0,
            "reconnects": 0
        }
        
        # RTCM详细统计
        self.rtcm_stats = {
            "total": 0,        # 接收到的RTCM消息总数
            "complete": 0,     # 完整的RTCM消息数
            "padded": 0,       # 被补充的RTCM消息数
            "truncated": 0,    # 被截断的RTCM消息数
            "discarded": 0,    # 被丢弃的RTCM消息数
            "by_type": {},     # 按类型统计
            "start_time": time.time()  # 统计开始时间
        }
        
        # 帧处理状态
        self.frame_state = {
            "in_frame": False,     # 是否在处理RTCM帧中
            "frame_start": 0,      # 当前帧起始位置
            "frame_length": 0,     # 当前帧期望长度
            "frame_type": 0,       # 当前帧类型
            "last_frame_time": 0   # 上一帧处理时间
        }
        
        self.logger.info("基站初始化完成")
    
    def setup_logging(self):
        """设置日志系统"""
        # 确保日志目录存在
        os.makedirs(BASE_LOG_DIR, exist_ok=True)
        
        # 创建日志文件名
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(BASE_LOG_DIR, f'base_station_{timestamp}.log')
        
        # 配置根日志记录器
        self.logger = logging.getLogger('BaseStation')
        self.logger.setLevel(LOG_CONFIG["level"])
        
        # 清除现有处理器
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        
        # 添加文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(LOG_CONFIG["level"])
        
        # 添加控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(LOG_CONFIG["level"])
        
        # 设置格式
        formatter = logging.Formatter(
            LOG_CONFIG["format"], 
            LOG_CONFIG["date_format"]
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # 添加处理器
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        self.logger.info("日志系统初始化完成")
        self.logger.info(f"日志文件: {log_file}")
    
    def setup_mqtt(self):
        """设置MQTT客户端"""
        try:
            self.logger.info(f"连接到MQTT服务器: {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
            
            # 使用配置文件中的客户端ID，不添加时间戳后缀
            client_id = BASE_MQTT_AUTH['client_id']
            self.logger.info(f"使用MQTT客户端ID: {client_id}")
            self.mqtt_client = mqtt.Client(
                client_id=client_id,
                clean_session=MQTT_CONFIG.get("clean_session", True),
                userdata=None,
                protocol=mqtt.MQTTv311,  # 使用MQTT 3.1.1协议
                transport="tcp"
            )
            
            # 设置认证
            if "username" in BASE_MQTT_AUTH and BASE_MQTT_AUTH["username"]:
                self.logger.info(f"使用MQTT认证: 用户名={BASE_MQTT_AUTH['username']}")
                self.mqtt_client.username_pw_set(
                    BASE_MQTT_AUTH["username"],
                    BASE_MQTT_AUTH["password"]
                )
            
            # 设置回调
            self.mqtt_client.on_connect = self.on_mqtt_connect
            self.mqtt_client.on_disconnect = self.on_mqtt_disconnect
            self.mqtt_client.on_publish = self.on_mqtt_publish
            
            # 设置网络参数
            self.mqtt_client.max_inflight_messages_set(MQTT_CONFIG.get("max_inflight", 20))
            self.mqtt_client.reconnect_delay_set(min_delay=2, max_delay=30)  # 减小最大重连延迟
            
            # 设置遗嘱消息，便于监控基站状态
            will_topic = f"{MQTT_CONFIG['base_topic']}/status"
            will_payload = json.dumps({"status": "offline", "client_id": client_id})
            self.mqtt_client.will_set(will_topic, will_payload, qos=0, retain=True)
            
            # 连接到服务器
            self.mqtt_client.connect(
                MQTT_CONFIG["broker"],
                MQTT_CONFIG["port"],
                MQTT_CONFIG["keepalive"],
                bind_address=""  # 使用默认网络接口
            )
            
            # 连接后发送在线状态
            status_payload = json.dumps({"status": "online", "client_id": client_id})
            self.mqtt_client.publish(will_topic, status_payload, qos=0, retain=True)
            
            # 启动MQTT循环
            self.mqtt_client.loop_start()
            
            self.logger.info("MQTT客户端设置完成")
            return True
            
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {e}")
            return False
    
    def on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.logger.info("MQTT连接成功")
        else:
            self.logger.error(f"MQTT连接失败，返回码: {rc}")
    
    def on_mqtt_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        if rc == 0:
            self.logger.info("MQTT正常断开连接")
        else:
            self.logger.warning(f"MQTT意外断开连接，返回码: {rc}")
            self.stats["reconnects"] += 1
            
            # 记录断开原因
            disconnect_reasons = {
                1: "协议版本不支持",
                2: "客户端标识符无效",
                3: "服务器不可用",
                4: "用户名或密码错误",
                5: "未授权",
                6: "消息代理不可用"
            }
            reason = disconnect_reasons.get(rc, f"未知原因 (代码: {rc})")
            self.logger.warning(f"MQTT断开原因: {reason}")
            
            # 如果是认证错误，尝试使用固定的客户端ID重新连接
            if rc == 4 or rc == 5:
                self.logger.warning("检测到认证错误，尝试使用固定客户端ID重连")
                try:
                    # 重新创建客户端
                    client_id = BASE_MQTT_AUTH['client_id']
                    self.mqtt_client = mqtt.Client(
                        client_id=client_id,
                        clean_session=True,  # 强制使用clean_session=True
                        userdata=None,
                        protocol=mqtt.MQTTv311,
                        transport="tcp"
                    )
                    
                    # 重新设置认证和回调
                    if "username" in BASE_MQTT_AUTH and BASE_MQTT_AUTH["username"]:
                        self.mqtt_client.username_pw_set(
                            BASE_MQTT_AUTH["username"],
                            BASE_MQTT_AUTH["password"]
                        )
                    
                    self.mqtt_client.on_connect = self.on_mqtt_connect
                    self.mqtt_client.on_disconnect = self.on_mqtt_disconnect
                    self.mqtt_client.on_publish = self.on_mqtt_publish
                    
                    # 设置网络参数
                    self.mqtt_client.reconnect_delay_set(min_delay=2, max_delay=30)
                    
                    # 尝试连接
                    self.mqtt_client.connect(
                        MQTT_CONFIG["broker"],
                        MQTT_CONFIG["port"],
                        MQTT_CONFIG["keepalive"],
                        bind_address=""
                    )
                    
                    # 重新启动MQTT循环
                    self.mqtt_client.loop_start()
                    self.logger.info("已重新创建MQTT客户端并尝试连接")
                    return
                except Exception as e:
                    self.logger.error(f"重新创建MQTT客户端失败: {e}")
            
            # 让paho-mqtt的自动重连机制处理其他类型的断开
            self.logger.info("等待MQTT客户端自动重连...")
    
    def on_mqtt_publish(self, client, userdata, mid):
        """MQTT发布消息回调"""
        self.logger.debug(f"MQTT消息已发布，ID: {mid}")
    
    def setup_serial(self):
        """设置串口连接"""
        try:
            # 确保波特率正确为115200
            if BASE_SERIAL_CONFIG["baudrate"] != 115200:
                self.logger.warning(f"波特率配置错误: {BASE_SERIAL_CONFIG['baudrate']}，更正为115200")
                serial_params = BASE_SERIAL_CONFIG.copy()
                serial_params["baudrate"] = 115200
            else:
                serial_params = BASE_SERIAL_CONFIG.copy()
            
            # 添加流控制参数
            if "dsrdtr" not in serial_params:
                serial_params["dsrdtr"] = False
            if "rtscts" not in serial_params:
                serial_params["rtscts"] = False
            
            self.logger.info(f"开始连接串口，参数: {serial_params}")
            
            # 增强串口连接机制：多次尝试连接
            retry_count = 0
            max_retries = 5
            retry_delay = 2
            
            while retry_count < max_retries:
                try:
                    self.gps = serial.Serial(**serial_params)
                    
                    # 清除缓冲区
                    self.gps.reset_input_buffer()
                    self.gps.reset_output_buffer()
                    
                    self.logger.info(f"串口连接成功: {serial_params['port']}")
                    return True
                except Exception as e:
                    retry_count += 1
                    if retry_count >= max_retries:
                        self.logger.error(f"串口连接失败，已达到最大尝试次数: {e}")
                        return False
                    
                    self.logger.warning(f"串口连接尝试 {retry_count}/{max_retries} 失败: {e}，将在 {retry_delay} 秒后重试")
                    time.sleep(retry_delay)
            
            return False
            
        except Exception as e:
            self.logger.error(f"串口连接过程中发生未预期错误: {e}")
            return False
    
    def configure_gps(self):
        """配置GPS接收机设置"""
        self.logger.info("配置GPS接收机...")
        try:
            # 确保设备以10Hz频率输出数据
            # 注意：不同的GPS接收机有不同的配置命令
            # 这里使用u-blox的配置命令作为示例
            
            # 确保接收机是清醒的
            time.sleep(1)
            
            # 清空缓冲区
            self.gps.reset_input_buffer()
            
            # 设置NMEA输出频率为10Hz (u-blox示例)
            # 对于不同的GPS接收机，需要查阅相应手册
            cmd = b"\xB5\x62\x06\x08\x06\x00\x64\x00\x01\x00\x01\x00\x7A\x12"
            self.gps.write(cmd)
            time.sleep(0.1)
            
            # 也可以使用NMEA命令设置(MTK示例)
            self.gps.write(b"$PMTK220,100*2F\r\n")  # 设置10Hz更新率
            time.sleep(0.1)
            
            self.logger.info("GPS接收机已配置为10Hz输出")
            return True
            
        except Exception as e:
            self.logger.error(f"配置GPS接收机时出错: {e}")
            return False
    
    def publish_rtcm(self, rtcm_data):
        """发布RTCM数据到MQTT"""
        if not self.mqtt_client:
            self.logger.warning("MQTT客户端未初始化，无法发布RTCM数据")
            return False
        
        try:
            # 增加对RTCM数据的详细记录，方便调试
            def hex_dump(data, max_len=24):
                if not data:
                    return "空数据"
                
                # 截取前max_len个字节
                if len(data) > max_len:
                    hex_str = ' '.join([f"{b:02x}" for b in data[:max_len]])
                    return f"{hex_str}... (总长度 {len(data)} 字节)"
                else:
                    return ' '.join([f"{b:02x}" for b in data])

            # 检查数据是否为RTCM格式
            if not rtcm_data:
                self.logger.warning("尝试发布空的RTCM数据")
                return False
            
            # 记录数据的十六进制表示
            hex_data = hex_dump(rtcm_data)
            
            # 基本RTCM头部检查
            if len(rtcm_data) < 3:
                self.logger.warning(f"RTCM数据过短，长度: {len(rtcm_data)}，数据: {hex_data}")
                return False
                
            if rtcm_data[0] != 0xD3:
                self.logger.warning(f"无效RTCM头部: 0x{rtcm_data[0]:02x}，数据: {hex_data}")
                return False
                
            # 提取消息长度和类型
            msg_length = ((rtcm_data[1] & 0x03) << 8) | rtcm_data[2]
            total_length = 3 + msg_length + 3
            
            # 消息长度合理性检查
            max_allowed_length = 1023  # 使用固定的RTCM3标准最大长度
            if msg_length < 0 or msg_length > max_allowed_length:
                self.logger.warning(f"RTCM长度超出范围: {msg_length}，数据: {hex_data}")
                return False
                
            # 尝试获取消息类型
            if len(rtcm_data) >= 6:  # 至少需要6个字节才能获取类型
                msg_type = ((rtcm_data[3] & 0xFC) >> 2) | ((rtcm_data[4] & 0xF0) >> 4)
            else:
                msg_type = "未知"
                
            # 长度一致性检查
            padded = False
            truncated = False
            if len(rtcm_data) != total_length:
                self.logger.warning(f"RTCM长度不匹配: 预期 {total_length}，实际 {len(rtcm_data)}，类型: {msg_type}，数据: {hex_data}")
                
                # 如果数据超长，则截断到正确长度
                if len(rtcm_data) > total_length:
                    rtcm_data = rtcm_data[:total_length]
                    self.logger.info(f"已截断RTCM数据至正确长度: {total_length} 字节")
                    truncated = True
                else:
                    # 数据不完整，不再尝试补全
                    self.logger.warning(f"RTCM数据不完整，放弃发布: 预期 {total_length}，实际 {len(rtcm_data)}，类型: {msg_type}")
                    return False
            
            # 格式化MQTT消息并发布
            message = self.rtcm_processor.format_rtcm_for_mqtt(rtcm_data)
            result = self.mqtt_client.publish(
                MQTT_CONFIG["base_topic"],
                message,
                qos=MQTT_CONFIG["base_qos"]
            )
            
            # 记录发送结果
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                # 更新基本统计
                self.stats["mqtt_published"] += 1
                
                # 更新详细RTCM统计
                self.rtcm_stats["total"] += 1
                
                # 记录消息类型统计
                msg_type_str = str(msg_type)
                if msg_type_str not in self.rtcm_stats["by_type"]:
                    self.rtcm_stats["by_type"][msg_type_str] = 0
                self.rtcm_stats["by_type"][msg_type_str] += 1
                
                # 记录消息完整性统计
                if padded:
                    self.rtcm_stats["padded"] += 1
                elif truncated:
                    self.rtcm_stats["truncated"] += 1
                else:
                    self.rtcm_stats["complete"] += 1
                
                self.logger.info(f"RTCM数据已发布: 类型={msg_type}, 长度={len(rtcm_data)}字节, 数据={hex_data}")
                return True
            else:
                self.stats["mqtt_errors"] += 1
                self.rtcm_stats["discarded"] += 1  # 发布失败也计入丢弃统计
                self.logger.error(f"MQTT发布失败，错误码: {result.rc}，类型: {msg_type}，长度: {len(rtcm_data)}")
                return False
                
        except Exception as e:
            self.stats["mqtt_errors"] += 1
            self.logger.error(f"发布RTCM数据时出错: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return False
    
    def _process_mixed_data(self, data_bytes):
        """处理混合的GNSS数据，专注于提取RTCM数据"""
        if not data_bytes:
            return
        
        # 确保数据是字节形式
        if isinstance(data_bytes, str):
            data_bytes = data_bytes.encode('ascii', errors='replace')
        
        # 创建可修改的字节数组
        if not isinstance(data_bytes, bytearray):
            data_bytes = bytearray(data_bytes)
        
        # 将数据添加到RTCM缓冲区
        self.rtcm_buffer.extend(data_bytes)
        
        # 检查缓冲区大小，如果过大则清理
        if len(self.rtcm_buffer) > self.max_buffer_size:
            self.logger.warning(f"RTCM缓冲区过大 ({len(self.rtcm_buffer)} 字节)，清理")
            # 查找下一个RTCM头
            start_idx = self.rtcm_buffer.find(bytes([0xD3]))
            if start_idx > 0:
                self.rtcm_buffer = self.rtcm_buffer[start_idx:]
            else:
                self.rtcm_buffer.clear()  # 如果没有找到头，清空
        
        # 调试：打印原始数据的十六进制表示，最多显示前32个字节
        if len(data_bytes) > 0:
            hex_data = ' '.join([f"{b:02x}" for b in data_bytes[:min(32, len(data_bytes))]])
            if len(data_bytes) > 32:
                hex_data += f"... (总计 {len(data_bytes)} 字节)"
            self.logger.debug(f"接收数据: {hex_data}")
        
        # 处理缓冲区中的所有完整RTCM消息
        self._process_rtcm_buffer()
        
    def _process_rtcm_buffer(self):
        """处理RTCM缓冲区，提取所有完整的RTCM消息"""
        # 持续处理，直到没有更多完整的RTCM消息
        while True:
            # 查找RTCM头
            start_idx = self.rtcm_buffer.find(bytes([0xD3]))
            if start_idx == -1:
                # 没有找到RTCM头，清空缓冲区
                self.rtcm_buffer.clear()
                return
            
            # 如果头不在开始位置，移除头之前的数据
            if start_idx > 0:
                self.rtcm_buffer = self.rtcm_buffer[start_idx:]
                start_idx = 0
            
            # 确保有足够的字节来读取长度
            if len(self.rtcm_buffer) < 3:
                return  # 等待更多数据
            
            try:
                # 提取消息长度
                msg_length = ((self.rtcm_buffer[1] & 0x03) << 8) | self.rtcm_buffer[2]
                total_length = 3 + msg_length + 3  # 头(3) + 消息体(msg_length) + CRC(3)
                
                # 检查长度是否合理
                if msg_length < 0 or msg_length > 1023:
                    # 长度不合理，丢弃当前头部字节，继续查找
                    self.rtcm_buffer = self.rtcm_buffer[1:]
                    self.rtcm_stats["discarded"] += 1
                    self.logger.warning(f"无效的RTCM消息长度: {msg_length}")
                    continue
                
                # 检查是否有完整的消息
                if len(self.rtcm_buffer) >= total_length:
                    # 提取完整的RTCM消息
                    rtcm_data = bytes(self.rtcm_buffer[:total_length])
                    
                    # 从缓冲区移除已处理的消息
                    self.rtcm_buffer = self.rtcm_buffer[total_length:]
                    
                    # 提取消息类型
                    if len(rtcm_data) >= 6:
                        msg_type = ((rtcm_data[3] & 0xFC) >> 2) | ((rtcm_data[4] & 0xF0) >> 4)
                        self.logger.info(f"找到完整RTCM消息: 类型={msg_type}, 长度={len(rtcm_data)}字节")
                        
                        # 发布RTCM数据
                        self.stats["rtcm_messages"] += 1
                        self.publish_rtcm(rtcm_data)
                    else:
                        self.logger.warning(f"RTCM消息长度不足以提取类型: {len(rtcm_data)}")
                        self.rtcm_stats["discarded"] += 1
                else:
                    # 消息不完整，保留缓冲区中的数据，等待更多数据
                    if len(self.rtcm_buffer) >= 6:  # 至少要能提取类型
                        msg_type = ((self.rtcm_buffer[3] & 0xFC) >> 2) | ((self.rtcm_buffer[4] & 0xF0) >> 4)
                        self.logger.debug(f"RTCM消息不完整: 类型={msg_type}, 期望长度={total_length}, 当前长度={len(self.rtcm_buffer)}, 等待更多数据")
                    else:
                        self.logger.debug(f"RTCM消息头部不完整: 当前长度={len(self.rtcm_buffer)}, 等待更多数据")
                    return  # 等待更多数据
            except Exception as e:
                self.logger.error(f"处理RTCM缓冲区时出错: {e}")
                import traceback
                self.logger.debug(traceback.format_exc())
                
                # 发生错误，丢弃当前头部字节
                if len(self.rtcm_buffer) > 1:
                    self.rtcm_buffer = self.rtcm_buffer[1:]
                else:
                    self.rtcm_buffer.clear()
                
    def _verify_rtcm_integrity(self, rtcm_data):
        """验证RTCM消息完整性"""
        # 如果rtcm处理器在非严格模式下，直接通过
        if not self.rtcm_processor.strict_mode:
            return True
            
        # 如果设置了skip_crc_errors，也直接通过
        if RTCM_CONFIG.get("skip_crc_errors", False):
            return True
            
        try:
            # 基本长度检查
            if len(rtcm_data) < 6:  # 至少需要头部(3字节)和CRC(3字节)
                return False
            
            # 验证头部
            if rtcm_data[0] != 0xD3:
                return False
                
            # 提取消息长度
            msg_length = ((rtcm_data[1] & 0x03) << 8) | rtcm_data[2]
            
            # 验证长度合理性 - 使用更宽松的最大长度限制
            max_allowed_length = RTCM_CONFIG.get("max_message_size", 1023)
            if msg_length < 0 or msg_length > max_allowed_length:
                return False
                
            # 验证总长度
            total_length = 3 + msg_length + 3
            if len(rtcm_data) != total_length:
                return False
            
            # 如果CRC校验级别为0或1，只做长度检查，不做CRC校验
            if self.rtcm_processor.crc_check_level < 2:
                return True
                
            # 验证CRC
            return self.rtcm_processor._validate_crc(rtcm_data)
            
        except Exception as e:
            self.logger.error(f"验证RTCM完整性时出错: {e}")
            return False
    
    def _process_nmea_queue(self):
        """处理NMEA消息队列的线程函数"""
        self.logger.info("NMEA处理线程启动")
        
        while self.running:
            try:
                # 非阻塞方式获取NMEA数据
                try:
                    nmea_data = self.nmea_queue.get(timeout=1.0)
                except queue.Empty:
                    continue
                
                if not nmea_data:
                    self.nmea_queue.task_done()
                    continue
                
                # 使用NMEA解析器处理数据
                results = self.nmea_parser.add_data(nmea_data)
                for msg_type, msg_obj in results:
                    self.logger.debug(f"解析NMEA消息: {msg_type}")
                
                # 标记任务完成
                self.nmea_queue.task_done()
                
            except Exception as e:
                self.logger.error(f"处理NMEA消息时出错: {e}")
                import traceback
                self.logger.error(traceback.format_exc())
    
    def _process_data_queue(self):
        """处理数据队列的线程函数"""
        self.logger.info("数据处理线程启动")
        
        while self.running:
            try:
                # 非阻塞方式获取数据
                try:
                    data = self.data_queue.get(timeout=1.0)
                except queue.Empty:
                    continue
                
                if not data:
                    self.data_queue.task_done()
                    continue
                
                # 处理混合数据
                self._process_mixed_data(data)
                
                # 标记任务完成
                self.data_queue.task_done()
                
            except Exception as e:
                self.logger.error(f"处理数据时出错: {e}")
                import traceback
                self.logger.error(traceback.format_exc())
    
    def print_rtcm_stats(self):
        """打印RTCM消息统计信息"""
        total = self.rtcm_stats["total"]
        if total == 0:
            self.logger.info("尚无RTCM消息统计数据")
            return
            
        # 计算统计时间
        stats_duration = time.time() - self.rtcm_stats["start_time"]
        stats_hours = stats_duration / 3600
        
        self.logger.info("===== RTCM消息统计 =====")
        self.logger.info(f"总消息数: {total} (平均 {total/stats_hours:.1f} 条/小时)")
        
        # 计算百分比
        complete_pct = (self.rtcm_stats["complete"] / total * 100) if total > 0 else 0
        padded_pct = (self.rtcm_stats["padded"] / total * 100) if total > 0 else 0
        truncated_pct = (self.rtcm_stats["truncated"] / total * 100) if total > 0 else 0
        
        # 丢弃率计算包括丢弃的消息
        total_with_discarded = total + self.rtcm_stats["discarded"]
        discarded_pct = (self.rtcm_stats["discarded"] / total_with_discarded * 100) if total_with_discarded > 0 else 0
        
        self.logger.info(f"完整消息: {self.rtcm_stats['complete']} ({complete_pct:.1f}%)")
        self.logger.info(f"补全消息: {self.rtcm_stats['padded']} ({padded_pct:.1f}%)")
        self.logger.info(f"截断消息: {self.rtcm_stats['truncated']} ({truncated_pct:.1f}%)")
        self.logger.info(f"丢弃消息: {self.rtcm_stats['discarded']} ({discarded_pct:.1f}%)")
        
        # 输出类型统计
        if self.rtcm_stats["by_type"]:
            self.logger.info("--- 消息类型统计 ---")
            for msg_type, count in sorted(self.rtcm_stats["by_type"].items(), key=lambda x: int(x[0]) if x[0].isdigit() else 999):
                type_pct = (count / total * 100) if total > 0 else 0
                self.logger.info(f"类型 {msg_type}: {count} ({type_pct:.1f}%)")
        
        self.logger.info("======================")
    
    def _status_monitor(self):
        """状态监控线程函数"""
        self.logger.info("状态监控线程启动")
        
        while self.running:
            try:
                current_time = time.time()
                if current_time - self.last_status_time >= self.status_interval:
                    # 计算运行时间
                    uptime = timedelta(seconds=int(current_time - self.start_time))
                    
                    # 获取队列状态
                    data_queue_size = self.data_queue.qsize()
                    
                    # 记录系统状态
                    self.logger.info(f"=== 系统状态报告 ===")
                    self.logger.info(f"运行时间: {uptime}")
                    self.logger.info(f"接收数据: {self.stats['total_bytes']/1024:.1f} KB")
                    self.logger.info(f"RTCM消息: {self.stats['rtcm_messages']}条")
                    self.logger.info(f"MQTT发布: {self.stats['mqtt_published']}条 (错误: {self.stats['mqtt_errors']})")
                    self.logger.info(f"重连次数: {self.stats['reconnects']}次")
                    self.logger.info(f"数据队列: {data_queue_size}/{self.data_queue.maxsize}")
                    
                    # 打印RTCM详细统计
                    self.print_rtcm_stats()
                    
                    # 更新时间戳
                    self.last_status_time = current_time
                
                # 休眠避免CPU过载
                time.sleep(1)
                
            except Exception as e:
                self.logger.error(f"状态监控线程出错: {e}")
                time.sleep(5)
    
    def _create_threads(self):
        """创建工作线程"""
        # 只保留状态监控线程，其他处理在主循环中直接完成
        monitor_thread = threading.Thread(
            target=self._status_monitor,
            name="StatusMonitor",
            daemon=True
        )
        self.threads.append(monitor_thread)
        
        # 启动线程
        monitor_thread.start()
        self.logger.info(f"线程已启动: {monitor_thread.name}")
        
    def _create_network_monitor_thread(self):
        """创建网络监控线程"""
        network_thread = threading.Thread(
            target=self._network_monitor,
            name="NetworkMonitor",
            daemon=True
        )
        self.threads.append(network_thread)
        
        # 启动线程
        network_thread.start()
        self.logger.info(f"线程已启动: {network_thread.name}")
        
    def _network_monitor(self):
        """网络连接监控线程函数"""
        self.logger.info("网络监控线程启动")
        
        # 网络检查间隔（秒）
        check_interval = 30
        # MQTT服务器地址
        mqtt_server = MQTT_CONFIG["broker"]
        # 最大连续失败次数
        max_failures = 3
        # 当前连续失败次数
        failure_count = 0
        
        while self.running:
            try:
                # 检查网络连接
                import socket
                try:
                    # 尝试连接MQTT服务器
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(5)
                    s.connect((mqtt_server, MQTT_CONFIG["port"]))
                    s.close()
                    
                    # 连接成功，重置失败计数
                    if failure_count > 0:
                        self.logger.info(f"网络连接已恢复，之前连续失败 {failure_count} 次")
                    failure_count = 0
                except Exception as e:
                    # 连接失败
                    failure_count += 1
                    self.logger.warning(f"网络连接检查失败 ({failure_count}/{max_failures}): {e}")
                    
                    if failure_count >= max_failures:
                        self.logger.error(f"网络连接持续失败，尝试重新连接MQTT")
                        
                        # 尝试重新连接MQTT
                        try:
                            if self.mqtt_client:
                                self.mqtt_client.disconnect()
                                time.sleep(1)
                                self.mqtt_client.reconnect()
                                self.logger.info("MQTT重连成功")
                                failure_count = 0
                        except Exception as mqtt_e:
                            self.logger.error(f"MQTT重连失败: {mqtt_e}")
                
                # 等待下一次检查
                time.sleep(check_interval)
                
            except Exception as e:
                self.logger.error(f"网络监控线程出错: {e}")
                time.sleep(check_interval)
    
    def start(self):
        """启动基站处理"""
        try:
            self.logger.info("开始启动基站服务...")
            
            # 设置MQTT - 添加重试机制
            mqtt_retry_count = 0
            mqtt_max_retries = 5
            while mqtt_retry_count < mqtt_max_retries:
                if self.setup_mqtt():
                    break
                mqtt_retry_count += 1
                if mqtt_retry_count >= mqtt_max_retries:
                    self.logger.error(f"MQTT设置失败，已达到最大尝试次数 {mqtt_max_retries}")
                    return
                self.logger.warning(f"MQTT设置失败，将在5秒后进行第 {mqtt_retry_count + 1} 次尝试")
                time.sleep(5)
            
            # 设置串口 - 添加重试机制
            serial_retry_count = 0
            serial_max_retries = 5
            while serial_retry_count < serial_max_retries:
                if self.setup_serial():
                    break
                serial_retry_count += 1
                if serial_retry_count >= serial_max_retries:
                    self.logger.error(f"串口设置失败，已达到最大尝试次数 {serial_max_retries}")
                    return
                self.logger.warning(f"串口设置失败，将在5秒后进行第 {serial_retry_count + 1} 次尝试")
                time.sleep(5)
                
            # 配置GPS
            self.configure_gps()
            
            # 开始处理
            self.running = True
            
            # 创建工作线程
            self._create_threads()
            
            # 添加网络连接监控线程
            self._create_network_monitor_thread()
            
            # 主数据读取循环
            self.logger.info("基站服务启动成功，开始数据处理")
            
            # 创建锁文件，用于外部监控
            lock_file = "/tmp/base_station.lock"
            with open(lock_file, 'w') as f:
                f.write(str(os.getpid()))
            self.logger.info(f"已创建锁文件: {lock_file}")
            
            # 主循环 - 使用基于帧的读取策略
            connection_failure_count = 0
            max_connection_failures = 10
            
            while self.running:
                try:
                    # 检查串口是否仍然连接
                    if not self.gps or not self.gps.is_open:
                        self.logger.error("串口连接丢失，尝试重连...")
                        connection_failure_count += 1
                        
                        if connection_failure_count > max_connection_failures:
                            self.logger.critical(f"串口连接失败次数过多 ({connection_failure_count})，触发系统恢复流程")
                            # 这里可以触发外部监控脚本进行重启
                            # 例如删除锁文件，让监控脚本检测到异常
                            try:
                                os.remove(lock_file)
                            except:
                                pass
                            self.logger.info("已删除锁文件，等待外部监控脚本处理")
                            time.sleep(30)  # 给监控脚本一些时间来处理
                            self.running = False
                            break
                            
                        try:
                            if self.setup_serial():
                                connection_failure_count = 0  # 重置失败计数
                            else:
                                time.sleep(5)
                                continue
                        except Exception as e:
                            self.logger.error(f"重连失败: {e}")
                            time.sleep(5)
                            continue
                    
                    # 读取可用数据 - 使用优化的读取策略
                    if self.gps.in_waiting > 0:
                        # 等待短暂时间，让更多数据到达，避免RTCM消息被分割
                        if self.gps.in_waiting < 20:  # 如果数据很少，可能是分段的
                            time.sleep(0.01)  # 等待10ms让更多数据到达
                        
                        # 读取所有可用数据，避免分割RTCM消息
                        data = self.gps.read(self.gps.in_waiting)
                        
                        # 更新统计信息
                        self.stats["total_bytes"] += len(data)
                        
                        # 直接处理数据，不再使用队列
                        self._process_mixed_data(data)
                        
                        # 成功读取数据，重置连接失败计数
                        connection_failure_count = 0
                    
                    # 控制读取频率 - 使用更短的间隔以适应10Hz数据流
                    time.sleep(0.0005)  # 0.5ms，提高响应速度
                    
                except serial.SerialException as e:
                    # 对于"device reports readiness to read but returned no data"错误，采取更温和的处理
                    if "device reports readiness to read but returned no data" in str(e):
                        # 这是一个常见的暂时性错误，可能是由于数据流不稳定导致
                        self.logger.debug(f"串口数据流暂时中断: {e}")  # 降级为debug级别，减少日志干扰
                        # 短暂等待后继续，不增加失败计数
                        time.sleep(0.5)
                        # 清除缓冲区
                        if self.gps and self.gps.is_open:
                            try:
                                self.gps.reset_input_buffer()
                            except:
                                pass
                    else:
                        # 其他串口错误，按原来的方式处理
                        self.logger.error(f"串口错误: {e}")
                        connection_failure_count += 1
                        # 尝试重新连接
                        time.sleep(1)
                        try:
                            if self.setup_serial():
                                connection_failure_count = 0  # 重置失败计数
                        except Exception as e2:
                            self.logger.error(f"重连失败: {e2}")
                            time.sleep(5)
                        
                except KeyboardInterrupt:
                    self.logger.info("收到用户中断，正在退出...")
                    break
                    
                except Exception as e:
                    self.logger.error(f"主循环发生错误: {e}")
                    import traceback
                    self.logger.error(traceback.format_exc())
                    time.sleep(1)
            
        except KeyboardInterrupt:
            self.logger.info("收到用户中断，正在退出...")
            
        except Exception as e:
            self.logger.error(f"基站启动失败: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            
        finally:
            # 清理资源
            self.cleanup()
            # 删除锁文件
            try:
                if os.path.exists("/tmp/base_station.lock"):
                    os.remove("/tmp/base_station.lock")
                    self.logger.info("已删除锁文件")
            except:
                pass
    
    def cleanup(self):
        """清理资源"""
        self.logger.info("正在清理资源...")
        
        # 标记停止运行
        self.running = False
        
        # 等待线程结束
        for thread in self.threads:
            try:
                thread.join(timeout=2)
                self.logger.info(f"线程已退出: {thread.name}")
            except Exception:
                pass
        
        # 关闭MQTT
        if self.mqtt_client:
            try:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
                self.logger.info("MQTT客户端已断开连接")
            except Exception as e:
                self.logger.error(f"关闭MQTT客户端时出错: {e}")
        
        # 关闭串口
        if self.gps and self.gps.is_open:
            try:
                self.gps.close()
                self.logger.info("串口已关闭")
            except Exception as e:
                self.logger.error(f"关闭串口时出错: {e}")
        
        self.logger.info("资源清理完成，程序退出")


def check_dependencies():
    """检查程序依赖"""
    required_modules = {
        "serial": "pyserial",
        "paho.mqtt.client": "paho-mqtt"
    }
    
    missing = []
    for module, package in required_modules.items():
        try:
            importlib.import_module(module)
        except ImportError:
            missing.append(package)
    
    if missing:
        print(f"缺少必要的依赖包: {', '.join(missing)}")
        print(f"请运行以下命令安装: pip install {' '.join(missing)}")
        return False
        
    return True


if __name__ == "__main__":
    try:
        # 检查依赖
        if not check_dependencies():
            sys.exit(1)
            
        # 启动基站
        base_station = BaseStation()
        base_station.start()
        
    except KeyboardInterrupt:
        print("用户中断程序")
        
    except Exception as e:
        print(f"程序出现错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
