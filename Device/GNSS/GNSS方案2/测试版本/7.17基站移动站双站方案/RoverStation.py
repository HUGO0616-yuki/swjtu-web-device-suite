"""
移动站代码
接收基站的RTCM数据，并输出差分解算的GPGGA数据
"""
import logging
import serial
import json
from datetime import datetime, timedelta
import time
import sys
import os
import csv
from Config_RTK import *
from file_manager import FileManager

# 导入模块
from gnss_manager import GNSSManager
from data_processor import DataProcessor
from error_logger import ErrorLogger
from mqtt_manager import MQTTManager
from Millimeter_level_smoothing import MillimeterPrecisionSmoother  # 导入毫米级平滑处理器
import numpy as np # 导入numpy用于平滑处理
import math # 导入math用于计算经纬度差


class RoverStation:
    def __init__(self):
        # 初始化错误日志器
        self.error_logger = ErrorLogger("RoverStation")
        
        # 初始化文件管理器 - 分别为原始数据和平滑数据创建文件管理器
        self.raw_file_manager = FileManager('rover_raw')
        self.smoothed_file_manager = FileManager('rover_smoothed')
        
        # 初始化GNSS管理器（RTK设备状态、卫星监控、资源管理）
        self.gnss_manager = GNSSManager(device_type="rover")
        
        # 初始化数据处理器（RTCM数据处理、缓冲区管理）
        self.data_processor = DataProcessor()
        
        # 初始化毫米级平滑处理器
        self.smoother = MillimeterPrecisionSmoother(
            k_neighbors=20,  # 减少邻居数量，更适合差分定位数据
            h_factor=3.0,    # 增大带宽因子，提高平滑效果
            polynomial_order=2
        )
        
        # 初始化MQTT管理器
        self.mqtt_manager = MQTTManager({
            "broker": MQTT_CONFIG["broker"],
            "port": MQTT_CONFIG["port"],
            "keepalive": MQTT_CONFIG["keepalive"],
            "client_id": ROVER_MQTT_AUTH["client_id"],
            "username": ROVER_MQTT_AUTH["username"],
            "password": ROVER_MQTT_AUTH["password"]
        }, device_type="rover")
        
        # 启用消息持久化
        self.mqtt_manager.enable_message_persistence(True)
        
        # 设置MQTT回调
        self.mqtt_manager.set_on_connect_callback(self.on_connect)
        # 直接设置mqtt_client的on_message回调，而不是使用不存在的set_on_message_callback方法
        self.mqtt_manager.mqtt_client.on_message = self.on_message
        
        # 连接MQTT
        self.mqtt_manager.connect()
        
        # 初始化串口
        self.gps = None
        
        # CSV字段定义
        self.csv_fields = [
            "Time (Beijing)",
            "Raw Data",
            "Latitude",
            "Longitude",
            "Altitude (m)",
            "Quality",
            "Satellites",
            "HDOP",
            "Status",
            "Fix Type",
            "Speed (km/h)",
            "Course"
        ]

        # CSV文件句柄
        self.raw_csv_file = None
        self.raw_csv_writer = None
        self.smoothed_csv_file = None
        self.smoothed_csv_writer = None
        
        # 收集的点数据，用于平滑处理
        self.collected_points = []
        self.max_points_to_collect = 50  # 减少收集点数量，更快生成平滑数据
        self.last_smoothing_time = 0     # 上次平滑处理的时间
        self.smoothing_interval = 5      # 定期平滑处理的间隔（秒）
        self.min_points_for_smoothing = 10  # 进行平滑处理的最小点数
        
        # RTCM数据统计
        self.rtcm_stats = {
            "last_rtcm_time": 0,
            "total_rtcm_packets": 0,
            "last_rtcm_size": 0
        }
        
        # 记录启动信息
        self.error_logger.logger.info("移动站初始化完成")

    def on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.error_logger.logger.info("成功连接到MQTT代理")
            # 订阅基站的RTCM数据主题，直接使用mqtt_client属性调用subscribe方法
            self.mqtt_manager.mqtt_client.subscribe(MQTT_CONFIG["base_topic"], qos=MQTT_CONFIG.get("base_qos", 2))
            self.error_logger.logger.info(f"已订阅基站RTCM数据主题: {MQTT_CONFIG['base_topic']}")
        else:
            self.error_logger.log_error(f"连接MQTT代理失败，返回码: {rc}")
    
    def on_message(self, client, userdata, message):
        """处理MQTT接收到的消息"""
        try:
            topic = message.topic
            payload = message.payload
            
            # 处理来自基站的RTCM数据
            if topic == MQTT_CONFIG["base_topic"]:
                # 更新RTCM统计信息
                self.rtcm_stats["last_rtcm_time"] = time.time()
                self.rtcm_stats["total_rtcm_packets"] += 1
                self.rtcm_stats["last_rtcm_size"] = len(payload)
                
                # 分析接收到的数据
                has_rtcm3_header = False
                for i in range(min(100, len(payload))):
                    if payload[i] == 0xD3:
                        has_rtcm3_header = True
                        break
                        
                hex_sample = " ".join([f"{b:02X}" for b in payload[:20]])
                
                # 增强的日志输出
                self.error_logger.logger.info(
                    f"接收MQTT数据: 主题={topic}, 大小={len(payload)}字节, "
                    f"RTCM3前导码={has_rtcm3_header}, 样本={hex_sample}"
                )
                
                # 将RTCM数据发送到GNSS接收机
                if self.gps and self.gps.is_open:
                    self.gps.write(payload)
                    self.error_logger.logger.info(f"已将RTCM数据({len(payload)}字节)转发到GNSS接收机")
                else:
                    self.error_logger.logger.warning("GNSS接收机未连接，无法转发RTCM数据")
                    
                # 尝试将接收到的数据通过RTCM解析器处理
                try:
                    rtcm_messages = self.data_processor.process_rtcm_data(payload)
                    if rtcm_messages:
                        msg_types = [msg["message_type"] for msg in rtcm_messages]
                        self.error_logger.logger.info(f"解析RTCM消息: {len(rtcm_messages)}条, 类型={msg_types}")
                except Exception as rtcm_error:
                    self.error_logger.logger.error(f"解析RTCM数据失败: {str(rtcm_error)}")
        except Exception as e:
            self.error_logger.log_error(f"处理MQTT消息时出错: {str(e)}")

    def process_gps_data(self, data, position_stats=None):
        """处理从GPS接收的数据"""
        try:
            if not data:
                return
                
            # 添加NMEA数据分析
            if len(data) > 0:
                try:
                    # 尝试解码为ASCII，检查是否包含NMEA数据
                    ascii_data = data.decode('ascii', errors='ignore')
                    if "$GP" in ascii_data or "$GN" in ascii_data:
                        # 提取NMEA消息
                        nmea_lines = []
                        for line in ascii_data.splitlines():
                            line = line.strip()
                            if line.startswith('$') and ('GP' in line[:5] or 'GN' in line[:5]):
                                nmea_lines.append(line)
                                
                        if nmea_lines:
                            self.error_logger.logger.info(f"接收到{len(nmea_lines)}条NMEA消息: {nmea_lines[0]}")
                except Exception as e:
                    pass  # 解码失败，可能不是ASCII数据
            
            # 处理NMEA数据
            nmea_messages = self.data_processor.process_nmea_data(data)
            if not nmea_messages:
                return
            
            # 初始化位置统计字典
            if position_stats is None:
                position_stats = {
                    "last_position_time": 0,
                    "total_positions": 0,
                    "last_latitude": 0.0,
                    "last_longitude": 0.0,
                    "last_altitude": 0.0,
                    "last_quality": 0,
                    "last_satellites": 0,
                    "last_status": "无定位"
                }

            current_time = time.time()
            should_process_smoothing = False
            last_msg = None

            # 处理解析后的消息
            for msg in nmea_messages:
                # 只处理GPGGA消息
                if msg["message_type"] != "GPGGA" or "parsed" not in msg:
                    continue
                    
                parsed = msg["parsed"]
                last_msg = msg  # 保存最后一条消息用于定期平滑处理
                
                # 记录详细的GPGGA解析结果，特别关注质量字段
                self.error_logger.logger.info(
                    f"GPGGA解析: 质量={parsed.get('quality', 0)}, "
                    f"卫星={parsed.get('satellites', 0)}, "
                    f"状态={parsed.get('status', '无定位')}, "
                    f"坐标=[{parsed.get('latitude', 0.0):.7f}, {parsed.get('longitude', 0.0):.7f}]"
                )
                    
                # 更新卫星信息
                if "satellites" in parsed and "quality" in parsed:
                    self.gnss_manager.update_satellite_info(
                        parsed["satellites"], parsed["quality"])
                    
                # 更新位置信息并记录到CSV
                if "latitude" in parsed and "longitude" in parsed:
                    # 更新位置统计信息
                    position_stats.update({
                        "last_position_time": time.time(),
                        "total_positions": position_stats["total_positions"] + 1,
                        "last_latitude": parsed.get("latitude", 0.0),
                        "last_longitude": parsed.get("longitude", 0.0),
                        "last_altitude": parsed.get("altitude", 0.0),
                        "last_quality": parsed.get("quality", 0),
                        "last_satellites": parsed.get("satellites", 0),
                        "last_status": parsed.get("status", "无定位")
                    })
                    
                    # 收集点数据用于平滑处理
                    if parsed.get("quality", 0) >= 0:  # 修改：测试阶段降低要求，收集所有类型的点
                        point = [parsed.get("longitude", 0.0), 
                                parsed.get("latitude", 0.0), 
                                parsed.get("altitude", 0.0)]
                        self.collected_points.append(point)
                        self.error_logger.logger.debug(f"收集点数据: 当前已收集 {len(self.collected_points)} 个点, quality={parsed.get('quality', 0)}")
                        
                        # 如果收集的点足够多，进行平滑处理
                        if len(self.collected_points) >= self.max_points_to_collect:
                            should_process_smoothing = True
                            self.error_logger.logger.info(f"点数量触发平滑处理: {len(self.collected_points)} >= {self.max_points_to_collect}")
                    
                    # 写入原始数据到CSV
                    self.write_to_csv(msg, is_smoothed=False)
            
            # 检查是否需要定期进行平滑处理
            time_since_last_smoothing = current_time - self.last_smoothing_time
            if (time_since_last_smoothing >= self.smoothing_interval and 
                len(self.collected_points) >= self.min_points_for_smoothing and
                last_msg is not None):
                should_process_smoothing = True
                self.error_logger.logger.info(f"时间间隔触发平滑处理: {time_since_last_smoothing:.1f}秒 >= {self.smoothing_interval}秒, 点数: {len(self.collected_points)}")
                
            # 执行平滑处理
            if should_process_smoothing:
                self.error_logger.logger.info(f"开始执行平滑处理, 点数: {len(self.collected_points)}")
                self._perform_smoothing(last_msg)
                self.last_smoothing_time = current_time
                    
            # 记录RTK定位信息（仅调试模式）
            if last_msg and "parsed" in last_msg:
                parsed = last_msg["parsed"]
                if parsed.get("quality", 0) >= 4 and self.error_logger.logger.level <= logging.DEBUG:
                    self.error_logger.logger.debug(
                        f"RTK定位: 质量={parsed.get('quality')}, "
                        f"卫星={parsed.get('satellites')}, "
                        f"坐标: {parsed.get('latitude'):.7f}, {parsed.get('longitude'):.7f}"
                    )

        except Exception as e:
            self.error_logger.log_error(f"处理GPS数据时出错: {str(e)}", exc_info=True)
            
    def _perform_smoothing(self, msg):
        """执行平滑处理并输出结果"""
        try:
            if not msg or "parsed" not in msg or len(self.collected_points) < self.min_points_for_smoothing:
                self.error_logger.logger.warning(f"平滑处理条件不满足: 消息有效={msg is not None and 'parsed' in msg}, 点数={len(self.collected_points)}/{self.min_points_for_smoothing}")
                return
                
            parsed = msg["parsed"]
            self.error_logger.logger.info(f"执行平滑处理: 点数={len(self.collected_points)}, 质量={parsed.get('quality', 0)}, 卫星={parsed.get('satellites', 0)}")
            
            # 进行平滑处理
            points_array = np.array(self.collected_points)
            
            try:
                self.error_logger.logger.debug(f"平滑处理输入: 形状={points_array.shape}, 首点=[{points_array[0][0]:.7f}, {points_array[0][1]:.7f}, {points_array[0][2]:.3f}]")
                smoothed_points = self.smoother.process(points_array)
                self.error_logger.logger.debug(f"平滑处理输出: 形状={smoothed_points.shape if smoothed_points is not None else 'None'}")
                
                # 检查平滑结果是否有效
                if len(smoothed_points) == 0 or np.isnan(smoothed_points).any():
                    self.error_logger.log_warning("平滑处理结果无效，跳过此次处理")
                    return
                    
                # 更新最后一个点的平滑结果
                if len(smoothed_points) > 0:
                    last_smoothed = smoothed_points[-1]
                    
                    # 创建平滑后的消息副本
                    smoothed_msg = msg.copy()
                    smoothed_parsed = parsed.copy()
                    
                    # 更新平滑后的坐标
                    smoothed_parsed["longitude"] = last_smoothed[0]
                    smoothed_parsed["latitude"] = last_smoothed[1]
                    smoothed_parsed["altitude"] = last_smoothed[2]
                    smoothed_msg["parsed"] = smoothed_parsed
                    
                    # 计算原始坐标和平滑坐标的差异
                    orig_lon = parsed.get("longitude", 0.0)
                    orig_lat = parsed.get("latitude", 0.0)
                    orig_alt = parsed.get("altitude", 0.0)
                    
                    diff_lon = abs(last_smoothed[0] - orig_lon) * 111320 * math.cos(math.radians(orig_lat))  # 经度差(米)
                    diff_lat = abs(last_smoothed[1] - orig_lat) * 111320  # 纬度差(米)
                    diff_alt = abs(last_smoothed[2] - orig_alt)  # 高度差(米)
                    
                    self.error_logger.logger.info(
                        f"平滑结果: 原始=[{orig_lon:.7f}, {orig_lat:.7f}, {orig_alt:.3f}], "
                        f"平滑后=[{last_smoothed[0]:.7f}, {last_smoothed[1]:.7f}, {last_smoothed[2]:.3f}], "
                        f"差异(米)=[经度:{diff_lon:.3f}, 纬度:{diff_lat:.3f}, 高度:{diff_alt:.3f}]"
                    )
                    
                    # 写入平滑后的数据到CSV
                    self.error_logger.logger.info(f"写入平滑数据到CSV: is_smoothed=True")
                    self.write_to_csv(smoothed_msg, is_smoothed=True)
                    
                    # 发布平滑后的数据到MQTT
                    mqtt_data = smoothed_msg["raw_data"]
                    if isinstance(mqtt_data, str):
                        mqtt_data = mqtt_data.encode('ascii')
                    
                    self.mqtt_manager.add_message(
                        MQTT_CONFIG["rover_topic"], 
                        mqtt_data,
                        qos=MQTT_CONFIG["rover_qos"]
                    )
                    
                    # 记录平滑处理信息
                    self.error_logger.logger.info(
                        f"平滑处理完成: 处理了 {len(self.collected_points)} 个点, "
                        f"平滑后坐标: {last_smoothed[1]:.7f}, {last_smoothed[0]:.7f}, {last_smoothed[2]:.3f}m"
                    )
            except Exception as e:
                self.error_logger.log_error(f"平滑算法处理失败: {str(e)}", exc_info=True)
                # 如果平滑处理失败，使用原始数据作为备选方案
                smoothed_msg = msg.copy()
                self.error_logger.logger.warning(f"使用原始数据作为平滑数据的备选方案: {parsed.get('latitude', 0.0):.7f}, {parsed.get('longitude', 0.0):.7f}")
                self.write_to_csv(smoothed_msg, is_smoothed=True)
                self.error_logger.logger.warning("使用原始数据作为平滑数据的备选方案")
            
            # 保留最新的一部分点，丢弃旧点
            self.collected_points = self.collected_points[-50:]
                
        except Exception as e:
            self.error_logger.log_error(f"执行平滑处理时出错: {str(e)}", exc_info=True)

    def _create_serial_connection(self, port):
        """创建串口连接
        
        Args:
            port: 串口设备路径
            
        Returns:
            tuple: (成功标志, 串口对象或错误信息)
        """
        try:
            serial_obj = serial.Serial(
                port=port,
                baudrate=115200,  # 固定波特率为115200
                bytesize=ROVER_SERIAL_CONFIG.get("bytesize", 8),
                parity=ROVER_SERIAL_CONFIG.get("parity", 'N'),
                stopbits=ROVER_SERIAL_CONFIG.get("stopbits", 1),
                timeout=ROVER_SERIAL_CONFIG["timeout"],
                xonxoff=ROVER_SERIAL_CONFIG.get("xonxoff", False),
                rtscts=ROVER_SERIAL_CONFIG.get("rtscts", False),
                dsrdtr=ROVER_SERIAL_CONFIG.get("dsrdtr", False)
            )
            return True, serial_obj
        except Exception as e:
            return False, str(e)

    def setup_serial(self):
        """设置串口连接"""
        try:
            self.error_logger.logger.info(f"尝试连接串口: {ROVER_SERIAL_CONFIG['port']} @ 115200 bps")
            
            # 尝试主串口
            port_connected = False
            
            # 检查主串口设备是否存在
            import os
            if os.path.exists(ROVER_SERIAL_CONFIG["port"]):
                self.error_logger.logger.info(f"主串口设备存在: {ROVER_SERIAL_CONFIG['port']}")
                success, result = self._create_serial_connection(ROVER_SERIAL_CONFIG["port"])
                if success:
                    self.gps = result
                    port_connected = True
                    self.error_logger.logger.info(f"成功连接主串口: {ROVER_SERIAL_CONFIG['port']} @ 115200 bps")
                else:
                    self.error_logger.logger.warning(f"连接主串口失败: {result}")
            else:
                self.error_logger.logger.warning(f"主串口设备不存在: {ROVER_SERIAL_CONFIG['port']}")
            
            # 如果主串口连接失败，尝试备用串口
            if not port_connected and "alternate_ports" in ROVER_SERIAL_CONFIG:
                # 尝试列出可用的串口设备
                import glob
                available_ports = glob.glob('/dev/tty*')
                self.error_logger.logger.info(f"可用串口设备: {available_ports}")
                
                for alt_port in ROVER_SERIAL_CONFIG["alternate_ports"]:
                    if not os.path.exists(alt_port):
                        self.error_logger.logger.debug(f"备用串口设备不存在: {alt_port}")
                        continue
                    
                    self.error_logger.logger.info(f"尝试连接备用串口: {alt_port} @ 115200 bps")
                    success, result = self._create_serial_connection(alt_port)
                    if success:
                        self.gps = result
                        port_connected = True
                        self.error_logger.logger.info(f"成功连接备用串口: {alt_port} @ 115200 bps")
                        break
                    else:
                        self.error_logger.logger.warning(f"连接备用串口 {alt_port} 失败: {result}")
            
            # 如果仍然无法连接，抛出异常
            if not port_connected:
                raise Exception("无法连接任何串口设备")
            
            # 检查串口是否成功打开
            if not self.gps.is_open:
                self.gps.open()
                
            self.error_logger.logger.info(f"串口连接已建立: {self.gps.port} @ 115200 bps")
            
            # 设置GNSS管理器的串口
            self.gnss_manager.set_serial(self.gps)
            
            # 检查串口状态
            self.error_logger.logger.info(f"串口状态: 打开={self.gps.is_open}, 缓冲区={self.gps.in_waiting}")
            
            # 测试串口通信
            self._test_serial_communication()
            
            # 配置GPS
            self.configure_gps()
        except Exception as e:
            self.error_logger.log_error(f"建立串口连接失败: {str(e)}", exc_info=True)
            raise
            
    def _test_serial_communication(self):
        """测试串口通信"""
        try:
            self.error_logger.logger.info("测试串口通信...")
            
            # 先清空缓冲区
            if self.gps.in_waiting > 0:
                data = self.gps.read(self.gps.in_waiting)
                self.error_logger.logger.debug(f"清空缓冲区: {len(data)}字节")
            
            # 发送测试命令
            test_cmd = b"$PMTK000*32\r\n"  # 系统重置命令
            self.gps.write(test_cmd)
            
            # 等待响应
            time.sleep(1)
            
            # 检查是否有响应
            if self.gps.in_waiting > 0:
                data = self.gps.read(self.gps.in_waiting)
                self.error_logger.logger.info(f"收到响应: {len(data)}字节")
                return True
            else:
                self.error_logger.logger.warning("未收到响应，可能需要检查硬件连接")
                                # 确保波特率为115200
                self.gps.close()
                self.gps.baudrate = 115200
                self.gps.open()
                    
                # 再次发送测试命令
                self.gps.write(test_cmd)
                time.sleep(1)
                    
                # 再次检查响应
                if self.gps.in_waiting > 0:
                    data = self.gps.read(self.gps.in_waiting)
                    self.error_logger.logger.info(f"在波特率115200下收到响应: {len(data)}字节")
                    return True
                else:
                    self.error_logger.logger.warning("在波特率115200下仍未收到响应，请检查硬件连接")
                return False
                
        except Exception as e:
            self.error_logger.log_error(f"测试串口通信失败: {str(e)}")
            return False

    def configure_gps(self):
        """配置GPS模块为移动站模式"""
        try:
            self.error_logger.logger.info("开始配置移动站GNSS接收机...")
            
            # WTRTK 960芯片基本配置命令
            basic_commands = [
                # 基本配置命令 - 使用WTRTK 960标准命令
                b"$WTRTK,CFG,RESET*FF\r\n",                  # 重置模块
                b"$WTRTK,CFG,BAUDRATE,115200*FF\r\n",        # 设置波特率为115200
                b"$WTRTK,CFG,NMEA,1,1,1,1,1,0,0*FF\r\n",     # 启用NMEA输出
            ]
            
            # 移动站RTK配置命令
            rtk_commands = [
                # 设置为移动站模式
                b"$WTRTK,CFG,MODE,ROVER*FF\r\n",             # 设置为移动站模式
                b"$WTRTK,CFG,RTCM,ON*FF\r\n",                # 启用RTCM差分
                
                # 配置RTK参数
                b"$WTRTK,CFG,RTK,AUTO*FF\r\n",               # 自动RTK模式
                b"$WTRTK,CFG,RTK,FIXED*FF\r\n",              # 固定解优先
                
                # 启用所有NMEA输出
                b"$PMTK314,1,1,1,1,1,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0*30\r\n",  # 启用GGA、RMC等
                
                # 设置输出频率
                b"$WTRTK,CFG,RATE,5*FF\r\n",                # 设置5Hz输出率
            ]
            
            # 查询命令
            query_commands = [
                # 查询命令
                b"$WTRTK,QRY,VERSION*FF\r\n",                # 查询固件版本
                b"$WTRTK,QRY,STATUS*FF\r\n",                 # 查询当前状态
            ]
            
            self.error_logger.logger.info("发送基础配置命令...")
            # 发送基本配置命令
            for cmd in basic_commands:
                self._send_gps_command(cmd)
                time.sleep(0.5)
                
            self.error_logger.logger.info("发送RTK配置命令...")
            # 发送RTK配置命令
            for cmd in rtk_commands:
                self._send_gps_command(cmd)
                time.sleep(0.5)
                
            self.error_logger.logger.info("发送查询命令...")
            # 发送查询命令
            for cmd in query_commands:
                self._send_gps_command(cmd)
                time.sleep(0.3)
                
            # 设置恢复点，记录已配置成功
            self.error_logger.set_recovery_point("gps_configured", {"time": time.time()})
            self.error_logger.logger.info("移动站GNSS接收机配置完成")
            
        except Exception as e:
            self.error_logger.log_error(f"配置GPS模块失败: {str(e)}", exc_info=True)
            raise

    def _send_gps_command(self, cmd):
        """发送命令到GPS模块"""
        if not self.gps or not self.gps.is_open:
            self.error_logger.log_warning("GPS未连接，无法发送命令")
            return False
        
        try:
            self.gps.write(cmd)
            self.error_logger.logger.debug(f"发送命令: {cmd}")
            
            # 等待响应
            time.sleep(0.2)
            
            # 读取响应
            responses = []
            while self.gps.in_waiting:
                line = self.gps.readline()
                if line:
                    responses.append(line.decode('ascii', errors='ignore').strip())
            
            if responses:
                self.error_logger.logger.debug(f"命令响应: {responses}")
            
            return True
        except Exception as e:
            self.error_logger.log_error(f"发送GPS命令时出错: {str(e)}")
            return False

    def setup_csv(self):
        """设置CSV文件"""
        try:
            # 设置原始数据CSV文件
            raw_csv_file_path = self.raw_file_manager._get_new_filename()
            self.raw_csv_file = open(raw_csv_file_path, 'w', newline='')
            self.raw_csv_writer = csv.DictWriter(self.raw_csv_file, fieldnames=self.csv_fields)
            self.raw_csv_writer.writeheader()
            self.error_logger.logger.info(f"原始数据CSV文件已创建: {raw_csv_file_path}")
            
            # 设置平滑数据CSV文件
            smoothed_csv_file_path = self.smoothed_file_manager._get_new_filename()
            self.smoothed_csv_file = open(smoothed_csv_file_path, 'w', newline='')
            self.smoothed_csv_writer = csv.DictWriter(self.smoothed_csv_file, fieldnames=self.csv_fields)
            self.smoothed_csv_writer.writeheader()
            self.error_logger.logger.info(f"平滑数据CSV文件已创建: {smoothed_csv_file_path}")
        except Exception as e:
            self.error_logger.log_error(f"创建CSV文件失败: {str(e)}", exc_info=True)

    def convert_to_beijing_time(self, gps_time):
        """将GPS时间转换为北京时间"""
        try:
            if not gps_time:
                return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            # 解析GPS时间 (格式为HHMMSS.SSS)
            hour = int(gps_time[0:2])
            minute = int(gps_time[2:4])
            second = float(gps_time[4:])

            # 获取当前UTC日期并创建日期时间对象
            utc_now = datetime.utcnow()
            gps_datetime = datetime(
                utc_now.year, utc_now.month, utc_now.day,
                hour, minute, int(second),
                int((second - int(second)) * 1000000)
            )
            
            # 处理日期变更（如果GPS时间与当前UTC时间相差超过12小时）
            if abs((gps_datetime - utc_now).total_seconds()) > 12 * 3600:
                if gps_datetime > utc_now:
                    gps_datetime -= timedelta(days=1)
                else:
                    gps_datetime += timedelta(days=1)

            # 转换为北京时间 (UTC+8)
            beijing_time = gps_datetime + timedelta(hours=8)
            return beijing_time.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            
        except Exception as e:
            self.error_logger.log_error(f"转换GPS时间失败: {str(e)}")
            return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

    def write_to_csv(self, gpgga_msg, is_smoothed=False):
        """将GPGGA数据写入CSV文件"""
        try:
            # 确保CSV文件已创建
            if not self.raw_csv_file or not self.smoothed_csv_file:
                self.setup_csv()
            
            # 获取解析后的数据
            parsed = gpgga_msg["parsed"]
            if not parsed:
                return
                
            # 处理原始数据
            raw_data = gpgga_msg["raw_data"]
            if isinstance(raw_data, bytes):
                raw_data = raw_data.decode('ascii', errors='ignore').strip()

            # 准备CSV数据行
            csv_row = {
                "Time (Beijing)": self.convert_to_beijing_time(parsed.get("time", "")),
                "Raw Data": raw_data,
                "Latitude": parsed.get("latitude", 0.0),
                "Longitude": parsed.get("longitude", 0.0),
                "Altitude (m)": parsed.get("altitude", 0.0),
                "Quality": parsed.get("quality", 0),
                "Satellites": parsed.get("satellites", 0),
                "HDOP": parsed.get("hdop", 0.0),
                "Status": parsed.get("status", "无定位"),
                "Fix Type": self._get_fix_type(parsed.get("quality", 0)),
                "Speed (km/h)": 0.0,  # 从其他NMEA消息中获取
                "Course": 0.0  # 从其他NMEA消息中获取
            }

            # 写入相应的CSV文件
            if is_smoothed:
                self.smoothed_csv_writer.writerow(csv_row)
                self.smoothed_csv_file.flush()
            else:
                self.raw_csv_writer.writerow(csv_row)
                self.raw_csv_file.flush()
            
        except Exception as e:
            self.error_logger.log_error(f"写入CSV文件时出错: {str(e)}", exc_info=True)

    def _get_fix_type(self, quality: int) -> str:
        """获取定位类型描述"""
        fix_types = {
            0: "无定位",
            1: "单点定位",
            2: "差分定位",
            4: "RTK固定解",
            5: "RTK浮点解"
        }
        return fix_types.get(quality, f"未知类型({quality})")

    def run(self):
        """运行移动站"""
        try:
            # 初始化设置
            self.setup_serial()
            self.setup_csv()
            self.gnss_manager.start_monitoring()
            self.error_logger.set_recovery_point("rover_running", {"start_time": time.time()})
            self.error_logger.logger.info("移动站开始运行...")
            
            # 初始化计数器和状态
            data_read_count = 0
            last_data_read_time = time.time()
            last_mqtt_log_time = time.time()
            no_data_count = 0
            
            # 位置信息统计
            position_stats = {
                "last_position_time": 0,
                "total_positions": 0,
                "last_latitude": 0.0,
                "last_longitude": 0.0,
                "last_altitude": 0.0,
                "last_quality": 0,
                "last_satellites": 0,
                "last_status": "无定位"
            }
            
            # 主循环
            while True:
                try:
                    current_time = time.time()
                    
                    # 读取并处理串口数据
                    data_read_count, no_data_count, last_data_read_time = self._process_serial_data(
                        data_read_count, no_data_count, position_stats, current_time, last_data_read_time)
                    
                    # 检查MQTT状态并记录
                    last_mqtt_log_time = self._check_mqtt_status(current_time, last_mqtt_log_time)
                    
                    # 检查RTCM数据状态
                    if current_time - self.rtcm_stats["last_rtcm_time"] > 30:
                        self.error_logger.logger.info(
                            f"RTCM数据状态: 接收包数={self.rtcm_stats['total_rtcm_packets']}, "
                            f"上次包大小={self.rtcm_stats['last_rtcm_size']}字节, "
                            f"上次接收时间={(current_time - self.rtcm_stats['last_rtcm_time']):.1f}秒前"
                        )
                        
                        # 如果长时间未收到RTCM数据，发出警告
                        if self.rtcm_stats["total_rtcm_packets"] > 0 and current_time - self.rtcm_stats["last_rtcm_time"] > 60:
                            self.error_logger.logger.warning("超过60秒未收到RTCM数据，请检查基站连接状态")
                    
                    # 小延时，减少CPU使用
                    time.sleep(0.01)
                
                except Exception as e:
                    self.error_logger.log_error(f"主循环处理错误: {str(e)}")
                    time.sleep(1)  # 等待一段时间后继续

        except KeyboardInterrupt:
            self.error_logger.logger.info("程序被用户中断")
        except Exception as e:
            self.error_logger.log_error(f"程序运行时出错: {str(e)}", exc_info=True, critical=True)
            if self.error_logger.should_restart_on_error():
                self.error_logger.restart_app("严重错误自动重启")
        finally:
            self.cleanup()
            
    def _process_serial_data(self, data_read_count, no_data_count, position_stats, current_time, last_data_read_time):
        """处理串口数据"""
        # 如果串口未连接或未打开，直接返回
        if not self.gps or not self.gps.is_open:
            return data_read_count, no_data_count, last_data_read_time
            
        # 每30秒检查一次串口状态
        if current_time - last_data_read_time > 30:
            # 输出汇总信息
            self.error_logger.logger.info(
                f"串口状态汇总: 打开={self.gps.is_open}, "
                f"已读取数据次数={data_read_count}, "
                f"最近位置: 经度={position_stats['last_longitude']:.7f}, "
                f"纬度={position_stats['last_latitude']:.7f}, "
                f"高度={position_stats['last_altitude']:.2f}米, "
                f"定位状态={position_stats['last_status']}, "
                f"卫星数={position_stats['last_satellites']}, "
                f"接收位置数={position_stats['total_positions']}"
            )
            last_data_read_time = current_time
            
            # 如果长时间没有数据，尝试重新配置GPS
            if data_read_count == 0:
                no_data_count += 1
                if no_data_count >= 1:  # 30秒后尝试重新配置
                    self.error_logger.logger.warning("30秒未读取到数据，尝试重新配置GPS模块")
                    self.configure_gps()
                    no_data_count = 0
        
        # 检查是否有数据可读
        if self.gps.in_waiting:
            data = self.gps.read(self.gps.in_waiting)
            if data:
                data_read_count += 1
                no_data_count = 0
                
                # 处理来自GPS的数据
                self.process_gps_data(data, position_stats)
                
        return data_read_count, no_data_count, last_data_read_time
        
    def _check_mqtt_status(self, current_time, last_mqtt_log_time):
        """检查MQTT状态并记录"""
        # 计算时间差
        time_diff = current_time - last_mqtt_log_time
        
        # 每30秒输出一次汇总日志
        if time_diff >= 30:
            mqtt_stats = self.mqtt_manager.get_stats()
            self.error_logger.logger.info(
                f"MQTT状态汇总: 已连接={mqtt_stats['connected']}, "
                f"队列={mqtt_stats['queued_messages']}/{mqtt_stats['queue_max_size']}, "
                f"发送={mqtt_stats['sent_messages']}, 失败={mqtt_stats['failed_messages']}"
            )
            return current_time
        
        return last_mqtt_log_time

    def cleanup(self):
        """清理资源"""
        self.error_logger.logger.info("正在清理资源...")
        
        # 停止GNSS管理器监控
        if hasattr(self, 'gnss_manager'):
            self.gnss_manager.stop_monitoring()
        
        # 关闭CSV文件
        if self.raw_csv_file:
            self.raw_csv_file.close()
            self.error_logger.logger.info("原始数据CSV文件已关闭")
            
        if self.smoothed_csv_file:
            self.smoothed_csv_file.close()
            self.error_logger.logger.info("平滑数据CSV文件已关闭")
        
        # 关闭串口
        if self.gps and self.gps.is_open:
            self.gps.close()
            self.error_logger.logger.info("串口连接已关闭")
        
        # 断开MQTT连接
        if hasattr(self, 'mqtt_manager'):
            self.mqtt_manager.disconnect()
            self.error_logger.logger.info("MQTT连接已断开")
        
        self.error_logger.logger.info("资源清理完成")

    def set_log_level(self, level):
        """设置日志级别
        
        Args:
            level: 日志级别，可以是logging.DEBUG, logging.INFO, logging.WARNING, logging.ERROR, logging.CRITICAL
        """
        self.error_logger.logger.setLevel(level)
        logging.getLogger("DataProcessor").setLevel(level)
        logging.getLogger("GNSSManager").setLevel(level)
        logging.getLogger("MQTTManager").setLevel(level)
        self.error_logger.logger.info(f"日志级别已设置为: {logging.getLevelName(level)}")
        
    def get_log_level(self):
        """获取当前日志级别"""
        return self.error_logger.logger.level


if __name__ == "__main__":
    rover_station = RoverStation()
    # 设置日志级别为INFO，减少日志输出
    rover_station.set_log_level(logging.INFO)
    rover_station.run()
