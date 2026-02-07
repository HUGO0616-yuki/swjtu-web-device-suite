# 优化版基站代码，获取RTCM差分数据并上传
import logging
import serial
import paho.mqtt.client as mqtt
import json
import datetime
import time
import sys
import os
import threading
import queue
from datetime import timedelta
from Config_Base import *
from file_manager import FileManager
from nmea_parser import NMEAParser  # 导入优化的NMEA解析器


class BaseStation:
    def __init__(self):
        """初始化基站"""
        self.setup_logging()
        self.gps = None
        self.mqtt_client = None
        
        # 初始化NMEA解析器
        self.nmea_parser = NMEAParser(self.logger)
        
        # 数据处理队列
        self.data_queue = queue.Queue(maxsize=5000)
        self.nmea_queue = queue.Queue(maxsize=1000)
        self.rtcm_buffer = bytearray()
        
        # 添加线程控制变量
        self.running = False
        self.processing_threads = []
        
        # 资源检查间隔
        self.resource_check_interval = 300  # 每5分钟检查一次资源使用情况
        self.last_resource_check = time.time()
        
        # 串口状态监控
        self.buffer_check_interval = 60  # 每60秒检查一次缓冲区
        self.last_buffer_check = time.time()
        self.in_waiting_max = 0  # 记录最大输入等待字节数
        
        # 设备重置间隔
        self.rtk_reset_interval = 3600 * 8  # 每8小时重置一次RTK设备
        self.last_rtk_reset = time.time()
        
        # MQTT消息控制
        self.mqtt_inflight_messages = 0
        self.max_mqtt_inflight = 100
        
        # 设置文件管理器
        self.file_manager = FileManager("base_station")
        
        # 计算统计信息变量
        self.rtcm_stats = {
            "total_bytes": 0,
            "total_messages": 0,
            "message_types": {}
        }
        self.nmea_stats = {
            "total_messages": 0,
            "gga_count": 0,
            "rmc_count": 0,
            "repair_attempts": 0,
            "repair_success": 0
        }

    def setup_logging(self):
        """配置日志记录器"""
        # 确保目录存在
        os.makedirs(BASE_LOG_DIR, exist_ok=True)
        
        # 创建日志文件名
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(BASE_LOG_DIR, f'base_station_{timestamp}.log')
        
        # 设置根日志记录器
        self.logger = logging.getLogger('BaseStation')
        self.logger.setLevel(LOG_CONFIG["level"])
        
        # 文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(LOG_CONFIG["level"])
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(LOG_CONFIG["level"])
        
        # 设置格式
        formatter = logging.Formatter(LOG_CONFIG["format"], LOG_CONFIG["date_format"])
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
            # 创建MQTT客户端
            client_id = BASE_MQTT_AUTH["client_id"]
            self.mqtt_client = mqtt.Client(client_id=client_id)
            
            # 设置认证
            if "username" in BASE_MQTT_AUTH and BASE_MQTT_AUTH["username"]:
                self.mqtt_client.username_pw_set(
                    BASE_MQTT_AUTH["username"],
                    BASE_MQTT_AUTH["password"]
                )
                
            # 设置回调函数
            self.mqtt_client.on_connect = self.on_mqtt_connect
            self.mqtt_client.on_disconnect = self.on_mqtt_disconnect
            self.mqtt_client.on_publish = self.on_mqtt_publish
            
            # 连接到MQTT服务器
            self.mqtt_client.connect(
                MQTT_CONFIG["broker"],
                MQTT_CONFIG["port"],
                MQTT_CONFIG["keepalive"]
            )
            
            # 启动MQTT循环
            self.mqtt_client.loop_start()
            
            self.logger.info(f"MQTT客户端初始化完成，服务器: {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
            
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {str(e)}")
            raise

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
            self.logger.warning(f"MQTT意外断开连接，返回码: {rc}，尝试重连")
            try:
                self.mqtt_client.reconnect()
            except Exception as e:
                self.logger.error(f"MQTT重连失败: {e}")

    def on_mqtt_publish(self, client, userdata, mid):
        """MQTT发布消息回调"""
        self.mqtt_inflight_messages -= 1
        if self.mqtt_inflight_messages < 0:
            self.mqtt_inflight_messages = 0

    def setup_serial(self):
        """设置串口连接"""
        try:
            serial_params = {
                "port": BASE_SERIAL_CONFIG["port"],
                "baudrate": BASE_SERIAL_CONFIG["baudrate"],
                "timeout": BASE_SERIAL_CONFIG["timeout"],
            }
            
            # 添加流控制参数(如果配置中有)
            if "dsrdtr" in BASE_SERIAL_CONFIG:
                serial_params["dsrdtr"] = BASE_SERIAL_CONFIG["dsrdtr"]
            if "rtscts" in BASE_SERIAL_CONFIG:
                serial_params["rtscts"] = BASE_SERIAL_CONFIG["rtscts"]
                
            self.logger.info(f"使用参数打开串口: {serial_params}")
            self.gps = serial.Serial(**serial_params)
            self.logger.info(f"串口连接已建立: {BASE_SERIAL_CONFIG['port']}")
            self.configure_gps()
        except Exception as e:
            self.logger.error(f"串口连接失败: {str(e)}")
            raise

    def configure_gps(self):
        """配置GPS接收机"""
        self.logger.info("配置GPS接收机...")
        # 在这里可以添加配置命令，例如设置输出频率等
        # 例如: self.gps.write(b"$PMTK220,100*2F\r\n")  # 设置10Hz输出频率

    def check_serial_buffer(self):
        """检查串口缓冲区状态"""
        try:
            # 获取当前输入缓冲区等待字节数
            in_waiting = self.gps.in_waiting
            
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
                self.gps.reset_input_buffer()
                self.logger.info("串口输入缓冲区已清空")
                
        except Exception as e:
            self.logger.error(f"检查串口缓冲区时发生错误: {e}")

    def check_resources(self):
        """检查系统资源使用情况"""
        try:
            # 触发垃圾回收
            import gc
            collected = gc.collect()
            self.logger.info(f"=== 资源使用情况 ===")
            self.logger.info(f"垃圾回收: 释放了 {collected} 个对象")
            
            # 记录队列状态
            self.logger.info(f"数据队列大小: {self.data_queue.qsize()}/{self.data_queue.maxsize}")
            self.logger.info(f"NMEA队列大小: {self.nmea_queue.qsize()}/{self.nmea_queue.maxsize}")
            self.logger.info(f"RTCM缓冲区大小: {len(self.rtcm_buffer)} 字节")
            
            # 记录线程数量
            self.logger.info(f"处理线程数: {len(self.processing_threads)}")
            
            # 尝试记录更多系统信息
            try:
                import psutil
                process = psutil.Process()
                memory_info = process.memory_info()
                self.logger.info(f"内存使用: {memory_info.rss / 1024 / 1024:.2f} MB")
                self.logger.info(f"CPU使用率: {process.cpu_percent(interval=0.1):.1f}%")
            except ImportError:
                self.logger.info("psutil模块未安装，无法获取详细系统信息")
            
        except Exception as e:
            self.logger.error(f"检查资源使用情况时出错: {e}")

    def reset_rtk_device(self):
        """定期重置RTK设备"""
        try:
            self.logger.info("执行RTK设备定期重置")
            
            # 保存当前设置
            current_port = self.gps.port
            current_baudrate = self.gps.baudrate
            current_timeout = self.gps.timeout
            
            # 清空缓冲区
            self.gps.reset_input_buffer()
            self.gps.reset_output_buffer()
            
            # 关闭并重新打开串口
            try:
                self.gps.close()
            except:
                pass
                
            time.sleep(1)
            
            # 重新初始化串口
            try:
            self.gps = serial.Serial(
                current_port,
                current_baudrate,
                timeout=current_timeout
            )
                self.gps.reset_input_buffer()
                self.gps.reset_output_buffer()
                self.logger.info("RTK设备重置成功")
                
            except Exception as e:
                self.logger.error(f"重置RTK设备失败: {e}")
                
        except Exception as e:
            self.logger.error(f"重置RTK设备时出错: {e}")
            
    def publish_rtcm(self, rtcm_data):
        """将RTCM数据发布到MQTT"""
        if not self.mqtt_client:
            self.logger.warning("MQTT客户端未初始化，无法发布数据")
            return False
            
        try:
            # 检查是否超过最大未确认消息数
            if self.mqtt_inflight_messages >= self.max_mqtt_inflight:
                self.logger.warning(f"MQTT消息队列已满({self.mqtt_inflight_messages}/{self.max_mqtt_inflight})，丢弃消息")
                return False
                
            # 将RTCM数据编码为Base64
            encoded_data = base64.b64encode(rtcm_data).decode('utf-8')
            
            # 创建消息对象
            message = {
                "type": "rtcm",
                "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "data": encoded_data,
                "size": len(rtcm_data)
            }
            
            # 发布消息
            result = self.mqtt_client.publish(
                MQTT_CONFIG["base_topic"],
                json.dumps(message),
                qos=MQTT_CONFIG["base_qos"]
            )
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                self.mqtt_inflight_messages += 1
                self.logger.debug(f"已发布RTCM数据: {len(rtcm_data)} 字节")
                return True
            else:
                self.logger.error(f"MQTT消息发布失败，错误码: {result.rc}")
                return False
                
        except Exception as e:
            self.logger.error(f"发布RTCM数据时出错: {e}")
            return False
            
    def process_gps_data(self):
        """处理GPS数据线程函数"""
        self.logger.info("GPS数据处理线程启动")
        
        while self.running:
            try:
                # 非阻塞方式获取数据，超时1秒
                try:
                    data = self.data_queue.get(timeout=1.0)
                except queue.Empty:
                    continue
                    
                if not data:
                    self.data_queue.task_done()
                    continue
                    
                # 处理NMEA和RTCM数据
                self._process_mixed_data(data)
                
                # 标记任务完成
                self.data_queue.task_done()
                
            except Exception as e:
                self.logger.error(f"处理GPS数据时出错: {e}")
                import traceback
                self.logger.error(traceback.format_exc())
    
    def process_nmea_messages(self):
        """处理NMEA消息线程函数"""
        self.logger.info("NMEA消息处理线程启动")
        
        while self.running:
            try:
                # 非阻塞方式获取NMEA消息，超时1秒
                try:
                    nmea_data = self.nmea_queue.get(timeout=1.0)
                except queue.Empty:
                    continue
                
                if not nmea_data:
                    self.nmea_queue.task_done()
                    continue
                
                # 使用NMEA解析器处理数据
                try:
                    results = self.nmea_parser.add_data(nmea_data)
                    for msg_type, nmea_obj in results:
                        self._handle_nmea_message(msg_type, nmea_obj)
                except Exception as e:
                    self.logger.error(f"NMEA解析出错: {e}")
                
                # 标记任务完成
                self.nmea_queue.task_done()
                
            except Exception as e:
                self.logger.error(f"处理NMEA消息时出错: {e}")
    
    def _handle_nmea_message(self, msg_type, nmea_obj):
        """处理具体的NMEA消息"""
        try:
            # 更新统计信息
            self.nmea_stats["total_messages"] += 1
            
            # 根据消息类型处理
            if msg_type == "GGA":
                self.nmea_stats["gga_count"] += 1
                self.logger.debug(f"接收GGA消息: 纬度={nmea_obj.latitude}, 经度={nmea_obj.longitude}, 卫星数={nmea_obj.num_sats}")
                
            elif msg_type == "RMC":
                self.nmea_stats["rmc_count"] += 1
                if hasattr(nmea_obj, 'datetime') and nmea_obj.datetime:
                    self.logger.debug(f"接收RMC消息: 时间={nmea_obj.datetime}")
            
            # 可以添加其他类型的处理...
            
        except Exception as e:
            self.logger.error(f"处理{msg_type}消息时出错: {e}")
    
    def _process_mixed_data(self, data):
        """处理混合的GPS数据（包括NMEA和RTCM）"""
        try:
            if not data:
                return
                
            # 检查是否有NMEA数据（以$开头的ASCII文本）
            nmea_parts = []
            rtcm_parts = bytearray()
            
            # 获取数据的字节形式，确保安全处理
            data_bytes = None
            if isinstance(data, (bytes, bytearray)):
                data_bytes = data
            elif isinstance(data, str):
                data_bytes = data.encode('ascii', errors='replace')
            else:
                # 如果是其他类型，尝试转换为字节数组
                try:
                    data_bytes = bytearray(data)
                except Exception as e:
                    self.logger.error(f"无法将数据转换为字节格式: {e}")
                    return
            
            # 查找所有可能的NMEA语句（以$开头，ASCII值36）
            i = 0
            while i < len(data_bytes):
                current_byte = data_bytes[i]
                # 36是'$'的ASCII码
                if current_byte == 36:  # 找到NMEA开头
                    start_idx = i
                    # 寻找NMEA结束（\r\n，ASCII值13和10）
                    for j in range(start_idx, len(data_bytes)-1):
                        # 13是'\r'，10是'\n'的ASCII码
                        if j < len(data_bytes)-1 and data_bytes[j] == 13 and data_bytes[j+1] == 10:
                            # 找到完整的NMEA消息
                            nmea_parts.append(data_bytes[start_idx:j+2])
                            i = j + 2
                            break
                    else:
                        # 没找到结束，可能是不完整的NMEA
                        i += 1
                elif current_byte == 0xD3:  # 可能的RTCM消息头（211十进制）
                    rtcm_parts.extend(data_bytes[i:i+1])
                    i += 1
                else:
                    rtcm_parts.extend(data_bytes[i:i+1])
                    i += 1
            
            # 处理找到的NMEA数据
            if nmea_parts:
                for nmea_part in nmea_parts:
                    try:
                        self.nmea_queue.put_nowait(nmea_part)
                    except queue.Full:
                        self.logger.warning("NMEA队列已满，丢弃数据")
                self.logger.debug(f"已添加 {len(nmea_parts)} 条NMEA消息到处理队列")
                
            # 处理剩余的可能是RTCM的数据
            if rtcm_parts:
                self.process_rtcm_data(rtcm_parts)
                
        except Exception as e:
            self.logger.error(f"处理混合数据时出错: {e}")
    
    def process_rtcm_data(self, data):
        """处理RTCM数据"""
        try:
            if not data:
                return
                
            # 将新数据添加到RTCM缓冲区
            self.rtcm_buffer.extend(data)
            
            # 更新统计信息
            self.rtcm_stats["total_bytes"] += len(data)
            
            # 从缓冲区中提取完整的RTCM消息
            self._extract_rtcm_messages()
                
        except Exception as e:
            self.logger.error(f"处理RTCM数据时出错: {e}")
    
    def _extract_rtcm_messages(self):
        """从缓冲区提取完整的RTCM消息"""
        try:
            # 查找RTCM3标准格式（以0xD3开头）的消息
            start_indices = []
            for i in range(len(self.rtcm_buffer) - 2):
                if self.rtcm_buffer[i] == 0xD3:
                    start_indices.append(i)
            
            if not start_indices:
                # 如果没有找到RTCM消息头，且缓冲区过大，清空一部分
                if len(self.rtcm_buffer) > 8192:  # 8KB
                    self.logger.warning(f"RTCM缓冲区过大 ({len(self.rtcm_buffer)} 字节) 且无有效消息头，清空前半部分")
                    self.rtcm_buffer = self.rtcm_buffer[len(self.rtcm_buffer)//2:]
                return
            
            # 处理找到的每个可能的RTCM消息
            extracted_messages = []
            for start_idx in start_indices:
                if start_idx + 3 > len(self.rtcm_buffer):
                    continue
                    
                # 获取消息长度
                try:
                    # 确保数据是整数
                    byte1 = self.rtcm_buffer[start_idx + 1]
                    byte2 = self.rtcm_buffer[start_idx + 2]
                    
                    if not isinstance(byte1, int):
                        byte1 = ord(byte1) if isinstance(byte1, str) and len(byte1) == 1 else int.from_bytes([byte1], byteorder='big')
                    
                    if not isinstance(byte2, int):
                        byte2 = ord(byte2) if isinstance(byte2, str) and len(byte2) == 1 else int.from_bytes([byte2], byteorder='big')
                    
                    msg_length = (byte1 << 8) | byte2
                except (TypeError, ValueError) as e:
                    self.logger.error(f"消息长度计算错误: {e}")
                    continue
                
                # 检查长度是否合理
                if msg_length <= 0 or msg_length > 4096:
                    continue
                    
                # 检查是否有完整的消息
                total_length = start_idx + msg_length + 6  # 头部(3字节) + 消息体 + CRC(3字节)
                if total_length <= len(self.rtcm_buffer):
                    # 提取完整消息
                    rtcm_msg = self.rtcm_buffer[start_idx:total_length]
                    extracted_messages.append((start_idx, total_length, rtcm_msg))
            
            # 处理提取的消息
            if extracted_messages:
                # 找到最后一个完整消息的结束位置
                _, last_end, _ = extracted_messages[-1]
                
                # 发布每个消息
                for _, _, rtcm_msg in extracted_messages:
                    # 更新统计信息
                    self.rtcm_stats["total_messages"] += 1
                    
                    # 提取消息类型
                    if len(rtcm_msg) > 4:
                        msg_type = ((rtcm_msg[3] & 0xFC) >> 2) | ((rtcm_msg[4] & 0xF0) >> 4)
                        if msg_type not in self.rtcm_stats["message_types"]:
                            self.rtcm_stats["message_types"][msg_type] = 0
                        self.rtcm_stats["message_types"][msg_type] += 1
                    
                    # 发布RTCM消息
                    self.publish_rtcm(rtcm_msg)
                
                # 从缓冲区中移除已处理的数据
                self.rtcm_buffer = self.rtcm_buffer[last_end:]
                self.logger.debug(f"处理了 {len(extracted_messages)} 条RTCM消息，移除 {last_end} 字节数据")
                
            # 如果缓冲区依然很大，但没有完整的消息，清空一部分
            elif len(self.rtcm_buffer) > 16384:  # 16KB
                self.logger.warning(f"RTCM缓冲区过大 ({len(self.rtcm_buffer)} 字节) 且无完整消息，清空前半部分")
                self.rtcm_buffer = self.rtcm_buffer[len(self.rtcm_buffer)//2:]
                
        except Exception as e:
            self.logger.error(f"提取RTCM消息时出错: {e}")
            # 出错时清空缓冲区
            if len(self.rtcm_buffer) > 4096:
                self.rtcm_buffer = bytearray()

    def start(self):
        """启动基站处理"""
        try:
            # 设置MQTT客户端
            self.setup_mqtt()
            
            # 设置串口
            self.setup_serial()
            
            # 初始化处理线程
            self.running = True
            
            # 创建数据处理线程
            self._create_processing_threads()

            # 创建资源监控定时任务
            def resource_monitor_task():
                while self.running:
                    try:
                current_time = time.time()
                
                # 定期检查串口缓冲区状态
                if current_time - self.last_buffer_check > self.buffer_check_interval:
                    self.check_serial_buffer()
                    self.last_buffer_check = current_time
                
                # 定期检查资源使用情况
                if current_time - self.last_resource_check > self.resource_check_interval:
                    self.check_resources()
                    self.last_resource_check = current_time
                    
                        # 定期重置RTK设备
                if current_time - self.last_rtk_reset > self.rtk_reset_interval:
                    self.reset_rtk_device()
                    self.last_rtk_reset = current_time

                        # 记录数据处理统计
                        if current_time - self.last_resource_check > self.resource_check_interval:
                            self.logger.info(f"=== 数据处理统计 ===")
                            self.logger.info(f"已处理RTCM数据: {self.rtcm_stats['total_messages']}条 ({self.rtcm_stats['total_bytes'] / 1024:.1f} KB)")
                            self.logger.info(f"已处理NMEA数据: {self.nmea_stats['total_messages']}条 (GGA: {self.nmea_stats['gga_count']}, RMC: {self.nmea_stats['rmc_count']})")
                            
                            # 记录RTCM消息类型统计
                            if self.rtcm_stats["message_types"]:
                                msg_types = ", ".join([f"类型{k}: {v}条" for k, v in self.rtcm_stats["message_types"].items()])
                                self.logger.info(f"RTCM消息类型统计: {msg_types}")
                                
                            # 记录NMEA修复统计
                            repair_stats = self.nmea_parser.get_repair_stats()
                            self.logger.info(f"NMEA修复统计: 尝试次数: {repair_stats['attempts']}, 成功次数: {repair_stats['success']} ({repair_stats['success_rate']}%)")
                            
                        time.sleep(1)
                            
                    except Exception as e:
                        self.logger.error(f"资源监控任务出错: {e}")
                        time.sleep(5)
            
            # 启动监控线程
            threading.Thread(target=resource_monitor_task, daemon=True).start()
            
            # 主数据读取循环
            self.logger.info("开始主数据读取循环...")
            while self.running:
                try:
                    # 非阻塞方式读取数据
                    if self.gps.in_waiting > 0:
                        # 一次读取所有可用数据
                        data = self.gps.read(min(self.gps.in_waiting, 1024))
                    if data:
                            try:
                                # 将数据放入处理队列
                                self.data_queue.put_nowait(data)
                            except queue.Full:
                                self.logger.warning("数据处理队列已满，丢弃数据")
                    
                    # 控制读取频率
                    time.sleep(0.001)  # 1毫秒
                    
                except Exception as e:
                    self.logger.error(f"读取串口数据时出错: {e}")
                    # 尝试重新打开串口
                    try:
                        self.gps.close()
                    except:
                        pass
                    time.sleep(1)
                    try:
                        self.setup_serial()
                    except Exception as e2:
                        self.logger.error(f"重新连接串口失败: {e2}")
                        time.sleep(5)

        except KeyboardInterrupt:
            self.logger.info("用户中断，正在关闭...")
        except Exception as e:
            self.logger.error(f"发生错误: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
        finally:
            self.cleanup()
    
    def _create_processing_threads(self):
        """创建数据处理线程"""
        # 创建数据处理线程
        thread_count = 4  # 基站处理线程数
        
        # 创建主数据处理线程
        data_thread = threading.Thread(target=self.process_gps_data, daemon=True)
        data_thread.start()
        self.processing_threads.append(data_thread)
        
        # 创建NMEA消息处理线程
        for _ in range(thread_count - 1):
            nmea_thread = threading.Thread(target=self.process_nmea_messages, daemon=True)
            nmea_thread.start()
            self.processing_threads.append(nmea_thread)
            
        self.logger.info(f"已创建 {len(self.processing_threads)} 个处理线程")

    def cleanup(self):
        """清理资源"""
        self.logger.info("正在清理资源...")
        
        # 标记停止运行
        self.running = False
        
        # 等待处理线程结束
        for thread in self.processing_threads:
            try:
                thread.join(timeout=2)
            except:
                pass
        
        # 关闭MQTT连接
            if self.mqtt_client:
                try:
                    self.mqtt_client.loop_stop()
                    self.mqtt_client.disconnect()
            except:
                pass
        
        # 关闭串口连接
        if self.gps:
            try:
                self.gps.close()
            except:
                pass
                
            self.logger.info("资源清理完成")
            
if __name__ == "__main__":
    try:
        base_station = BaseStation()
        base_station.start()
    except KeyboardInterrupt:
        print("用户中断程序")
        except Exception as e:
        print(f"程序出现错误: {e}")
        import traceback
        traceback.print_exc()
