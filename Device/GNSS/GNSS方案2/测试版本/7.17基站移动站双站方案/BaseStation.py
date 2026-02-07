"""
基站代码
获取RTCM差分数据并通过MQTT上传
"""
import logging
import serial
import json
import datetime
import time
import sys
import os
from datetime import timedelta
from Config_RTK import *
from file_manager import FileManager

# 导入模块
from gnss_manager import GNSSManager
from data_processor import DataProcessor
from error_logger import ErrorLogger
from mqtt_manager import MQTTManager


class BaseStation:
    def __init__(self):
        # 初始化错误日志器
        self.error_logger = ErrorLogger("BaseStation")
        
        # 初始化文件管理器
        self.file_manager = FileManager('base')
        
        # 初始化GNSS管理器（RTK设备状态、卫星监控、资源管理）
        self.gnss_manager = GNSSManager(device_type="base")
        
        # 初始化数据处理器（RTCM数据处理、缓冲区管理）
        self.data_processor = DataProcessor()
        
        # 初始化MQTT管理器
        self.mqtt_manager = MQTTManager({
            "broker": MQTT_CONFIG["broker"],
            "port": MQTT_CONFIG["port"],
            "keepalive": MQTT_CONFIG["keepalive"],
            "client_id": BASE_MQTT_AUTH["client_id"],
            "username": BASE_MQTT_AUTH["username"],
            "password": BASE_MQTT_AUTH["password"]
        }, device_type="base")
        
        # 启用消息持久化
        self.mqtt_manager.enable_message_persistence(True)
        
        # 设置MQTT回调
        self.mqtt_manager.set_on_connect_callback(self.on_connect)
        self.mqtt_manager.set_on_publish_callback(self.on_publish)
        
        # 连接MQTT
        self.mqtt_manager.connect()
        
        # 初始化串口
        self.gps = None
        
        # RTCM数据统计
        self.rtcm_stats = {
            "total_messages": 0,
            "message_types": {},
            "last_sent_time": 0,
            "bytes_sent": 0
        }
        
        # RTCM缓冲区设置
        self.rtcm_buffer_size = 16384  # 增加缓冲区大小，优化大数据量处理
        
        # 记录启动信息
        self.error_logger.logger.info("基站初始化完成")

    def on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.error_logger.logger.info("成功连接到MQTT代理")
            self.error_logger.logger.info(f"基站将发布RTCM数据到主题: {MQTT_CONFIG['base_topic']}")
        else:
            self.error_logger.log_error(f"连接MQTT代理失败，返回码: {rc}")

    def on_publish(self, client, userdata, mid):
        """MQTT发布回调"""
        self.error_logger.logger.debug(f"消息发布，ID: {mid}")
    
    def setup_serial(self):
        """设置串口连接"""
        try:
            # 尝试连接主串口
            try:
                self.error_logger.logger.info(f"尝试连接串口: {BASE_SERIAL_CONFIG['port']} @ {BASE_SERIAL_CONFIG['baudrate']} bps")
                self.gps = serial.Serial(
                    BASE_SERIAL_CONFIG["port"],
                    BASE_SERIAL_CONFIG["baudrate"],
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=BASE_SERIAL_CONFIG["timeout"]
                )
                # 增加读写缓冲区大小，提高数据处理效率
                if hasattr(self.gps, 'set_buffer_size'):
                    self.gps.set_buffer_size(rx_size=self.rtcm_buffer_size, tx_size=2048)
                
                self.error_logger.logger.info(f"成功连接串口: {BASE_SERIAL_CONFIG['port']}")
            except Exception as e:
                self.error_logger.logger.warning(f"连接主串口失败: {str(e)}")
                
                # 尝试列出可用的串口设备
                import glob
                available_ports = glob.glob('/dev/tty*')
                self.error_logger.logger.info(f"可用串口设备: {available_ports}")
                
                # 尝试备用串口
                if hasattr(BASE_SERIAL_CONFIG, "alternate_ports"):
                    for alt_port in BASE_SERIAL_CONFIG["alternate_ports"]:
                        try:
                            self.error_logger.logger.info(f"尝试连接备用串口: {alt_port}")
                            self.gps = serial.Serial(
                                alt_port,
                                BASE_SERIAL_CONFIG["baudrate"],
                                bytesize=serial.EIGHTBITS,
                                parity=serial.PARITY_NONE,
                                stopbits=serial.STOPBITS_ONE,
                                timeout=BASE_SERIAL_CONFIG["timeout"]
                            )
                            # 增加读写缓冲区大小
                            if hasattr(self.gps, 'set_buffer_size'):
                                self.gps.set_buffer_size(rx_size=self.rtcm_buffer_size, tx_size=2048)
                            
                            self.error_logger.logger.info(f"成功连接备用串口: {alt_port}")
                            break
                        except Exception as e2:
                            self.error_logger.logger.warning(f"连接备用串口 {alt_port} 失败: {str(e2)}")
                
                # 如果仍然无法连接，抛出异常
                if self.gps is None:
                    raise Exception("无法连接任何串口设备")
            
            # 设置GNSS管理器的串口
            self.gnss_manager.set_serial(self.gps)
            
            # 检查串口状态
            self.error_logger.logger.info(f"串口状态: 打开={self.gps.is_open}, 缓冲区={self.gps.in_waiting}")
            
            # 配置GPS
            self.configure_gps()
        except Exception as e:
            self.error_logger.log_error(f"建立串口连接失败: {str(e)}", exc_info=True)
            raise

    def configure_gps(self):
        """配置GPS模块为基站模式，优化RTCM输出 - 适配NMEA V4.10协议"""
        try:
            self.error_logger.logger.info("开始配置基站GNSS接收机...")
            
            # 清空串口缓冲区
            if self.gps and self.gps.is_open:
                self.gps.reset_input_buffer()
                self.gps.reset_output_buffer()
            
            # 等待接收机稳定
            time.sleep(1)
            
            # NMEA V4.10 适用的配置命令
            nmea_v410_reset_commands = [
                # 完全重置设备，恢复出厂设置
                b"$PCAS,RST,1*1E\r\n",             # 完全重置接收机
                b"$PCAS,FRS*47\r\n",               # 恢复出厂设置
            ]
            
            # 发送重置命令并等待设备重启
            for cmd in nmea_v410_reset_commands:
                self._send_gps_command(cmd)
                time.sleep(1.0)  # 给设备足够时间响应重置命令
                
            # 等待接收机重启完成
            time.sleep(3)
            
            # NMEA V4.10基础配置命令
            nmea_v410_basic_commands = [
                # 基本配置 - NMEA V4.10特定命令
                b"$PCAS,MWI,W,0,115200*5B\r\n",    # 设置波特率为115200
                
                # 禁用所有NMEA输出，减少无关数据干扰
                b"$PCAS,FDA,0*55\r\n",             # 停止所有NMEA输出
                
                # RTK960特定的高性能模式设置
                b"$PCAS,PEM,4*36\r\n",             # 设置为高精度定位模式
                b"$PCAS,TSM,1*2C\r\n",             # 启用时间同步
            ]
            
            # 配置接收机工作模式为基站
            base_mode_commands = [
                # 设置为基站模式
                b"$PCAS,RTK,1,1*2A\r\n",           # 设置为基站模式(1=基站)
                b"$PCAS,BPM,3*1C\r\n",             # 设置为自动基站定位模式
            ]
            
            # RTCM3消息配置 - 为V4.10优化
            rtcm_commands = [
                # 开启RTCM3输出
                b"$PCAS,RTC,1*3F\r\n",             # 启用RTCM3输出
                
                # 基站坐标消息 - 关键消息
                b"$PCAS,RTC,1005,0.2*4F\r\n",      # 基站坐标 - 每0.2秒
                b"$PCAS,RTC,1006,1*1A\r\n",        # 基站坐标(含天线) - 每1秒
                
                # 高精度MSM7消息 (载波相位和伪距) - V4.10支持的高频率更新
                b"$PCAS,RTC,1074,0.1*4A\r\n",      # GPS MSM4 - 每0.1秒
                b"$PCAS,RTC,1084,0.1*43\r\n",      # GLONASS MSM4 - 每0.1秒
                b"$PCAS,RTC,1094,0.1*49\r\n",      # Galileo MSM4 - 每0.1秒
                b"$PCAS,RTC,1124,0.1*45\r\n",      # BeiDou MSM4 - 每0.1秒
                
                # 更高精度的MSM7消息 - 如果需要更高精度
                b"$PCAS,RTC,1077,0.5*41\r\n",      # GPS MSM7 - 每0.5秒
                b"$PCAS,RTC,1087,0.5*48\r\n",      # GLONASS MSM7 - 每0.5秒
                b"$PCAS,RTC,1097,0.5*42\r\n",      # Galileo MSM7 - 每0.5秒
                b"$PCAS,RTC,1127,0.5*4E\r\n",      # BeiDou MSM7 - 每0.5秒
                
                # 辅助信息 - 较低频率更新
                b"$PCAS,RTC,1019,5*17\r\n",        # GPS星历 - 每5秒
                b"$PCAS,RTC,1020,5*1F\r\n",        # GLONASS星历 - 每5秒
                b"$PCAS,RTC,1033,10*1C\r\n",       # 天线描述 - 每10秒
                b"$PCAS,RTC,1230,5*1A\r\n",        # GLONASS码相位偏差 - 每5秒
            ]
            
            # 调整接收机通信参数 - V4.10特定优化
            comm_optimization_commands = [
                # 优化串口通信
                b"$PCAS,CBF,1,1024,2048*5A\r\n",   # 设置通信缓冲区大小
                b"$PCAS,UPS,4,0,0,0*3A\r\n",       # 优化数据更新策略
                b"$PCAS,RPU,100*50\r\n",           # 提高位置更新率到100Hz
                b"$PCAS,SPD,115200*5B\r\n",        # 确保波特率设置为115200
            ]
            
            # 查询命令 - 用于确认配置
            query_commands = [
                b"$PCAS,VER*54\r\n",               # 查询固件版本
                b"$PCAS,QPS*52\r\n",               # 查询定位状态
                b"$PCAS,QBM*40\r\n",               # 查询基站模式配置
                b"$PCAS,QRT*46\r\n",               # 查询RTCM配置
            ]
            
            # 逐步发送配置命令
            self.error_logger.logger.info("发送NMEA V4.10基础配置命令...")
            for cmd in nmea_v410_basic_commands:
                self._send_gps_command(cmd)
                time.sleep(0.3)  # 确保命令被处理
            
            self.error_logger.logger.info("配置为基站模式...")
            for cmd in base_mode_commands:
                self._send_gps_command(cmd)
                time.sleep(0.5)  # 基站模式切换需要更多时间
            
            self.error_logger.logger.info("配置RTCM3消息输出...")
            for cmd in rtcm_commands:
                self._send_gps_command(cmd)
                time.sleep(0.2)  # 减少等待时间以加快配置
                
            self.error_logger.logger.info("优化通信参数...")
            for cmd in comm_optimization_commands:
                self._send_gps_command(cmd)
                time.sleep(0.3)
                
            self.error_logger.logger.info("发送查询命令以验证配置...")
            for cmd in query_commands:
                self._send_gps_command(cmd)
                time.sleep(0.5)  # 给更多时间收集查询响应
                
            # 保存配置到非易失性存储器
            save_command = b"$PCAS,SAV*4B\r\n"     # 保存当前配置
            self._send_gps_command(save_command)
            time.sleep(1.0)  # 等待配置保存完成
                
            self.error_logger.logger.info("RTK960基站GNSS接收机(NMEA V4.10)配置完成")
            
        except Exception as e:
            self.error_logger.log_error(f"配置GPS模块失败: {str(e)}", exc_info=True)
            raise

    def _send_gps_command(self, cmd):
        """发送GPS命令并处理响应"""
        try:
            if not self.gps or not self.gps.is_open:
                self.error_logger.logger.error("串口未打开，无法发送命令")
                return False
                
            # 输出调试信息
            cmd_str = cmd.decode('ascii', errors='ignore').strip()
            self.error_logger.logger.info(f"发送命令: {cmd_str}")
            
            # 清空输入缓冲区，确保只读取此命令的响应
            self.gps.reset_input_buffer()
            
            # 发送命令
            self.gps.write(cmd)
            
            # 等待响应
            time.sleep(0.2)
            
            # 读取响应（如果有）
            if self.gps.in_waiting > 0:
                response = self.gps.read(self.gps.in_waiting)
                response_text = response.decode('ascii', errors='ignore').strip()
                self.error_logger.logger.info(f"命令响应: {response_text}")
                
                # 检查响应是否成功
                if "OK" in response_text or "ACK" in response_text:
                    return True
                elif "ERR" in response_text or "NAK" in response_text:
                    self.error_logger.logger.warning(f"命令 '{cmd_str}' 执行失败: {response_text}")
                    return False
            return True
                
        except Exception as e:
            self.error_logger.log_error(f"发送GPS命令失败: {str(e)}", exc_info=True)
            return False

    def get_beijing_time(self):
        """获取当前北京时间"""
        try:
            # 获取当前UTC时间
            utc_time = datetime.datetime.utcnow()
            # 转换为北京时间（UTC+8）
            beijing_time = utc_time + timedelta(hours=8)
            return beijing_time.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        except Exception as e:
            self.error_logger.log_error(f"时间转换错误: {str(e)}")
            # 发生错误时返回当前系统时间
            return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

    def preprocess_data(self, data):
        """增强的预处理串口数据，支持多种RTCM数据格式
        
        Args:
            data: 原始串口数据
            
        Returns:
            Dict: 包含分类后的数据 {"rtcm": [...], "ascii": [...]}
        """
        if not data:
            return {"rtcm": [], "ascii": []}
            
        rtcm_blocks = []
        ascii_blocks = []
        
        # 保存原始数据到文件 (调试模式)
        if hasattr(self, 'debug_mode') and self.debug_mode:
            debug_file = f"rtcm_raw_{int(time.time())}.bin"
            with open(debug_file, 'wb') as f:
                f.write(data)
        
        # 记录原始数据的十六进制表示 (用于调试)
        if len(data) > 0:
            hex_dump = ' '.join(f'{b:02X}' for b in data[:min(64, len(data))])
            self.error_logger.logger.info(f"原始数据前64字节: {hex_dump}")
            
            # 检查ASCII可打印内容
            printable = ''.join(chr(b) if 32 <= b < 127 else '.' for b in data[:64])
            self.error_logger.logger.info(f"ASCII内容: {printable}")
        
        # 第一轮：标准RTCM3检测 (0xD3帧头)
        i = 0
        data_len = len(data)
        
        while i < data_len - 6:  # 至少需要帧头(1)+长度(2)+最小内容(1)+CRC(3)
            if data[i] == 0xD3:  # 标准RTCM3帧头
                # 提取长度字段 (两个字节，大端序)
                if i + 2 < data_len:
                    length = (data[i+1] << 8) | data[i+2]
                    
                    # 放宽长度验证条件
                    if 0 < length <= 2048:  # 增加最大长度限制，适应更多情况
                        total_len = length + 6  # 帧头(1) + 长度(2) + 内容(length) + CRC(3)
                    
                        # 检查是否有完整的消息
                        if i + total_len <= data_len:
                            # 提取完整的RTCM消息块
                            rtcm_block = data[i:i+total_len]
                            rtcm_blocks.append(rtcm_block)
                            
                            # 日志记录每个RTCM消息块的详细信息
                            msg_type = ((data[i+3] << 4) + (data[i+4] >> 4)) & 0xFFF
                            self.error_logger.logger.debug(
                                f"找到标准RTCM3消息: 类型={msg_type}, 长度={length}字节, "
                                f"位置={i}, 总长={total_len}"
                            )
                            
                        i += total_len
                        continue
            
            # 检查是否是ASCII数据
            if 31 < data[i] < 127:
                start = i
                # 扫描ASCII字符
                while i < data_len and 31 < data[i] < 127:
                    i += 1
                    
                ascii_len = i - start
                # 处理ASCII数据块
                if ascii_len > 5:
                    ascii_data = data[start:i]
                    ascii_blocks.append(ascii_data)
                    
                    # 分析ASCII数据中的可能RTCM内容
                    self._analyze_ascii_for_rtcm(ascii_data, rtcm_blocks)
                    continue
            
            i += 1
        
        # 第二轮：尝试在数据中寻找其他可能的RTCM格式
        if len(rtcm_blocks) == 0 and len(data) > 20:
            # 尝试使用滑动窗口搜索可能的RTCM数据特征
            rtcm_blocks.extend(self._search_alternative_rtcm(data))
        
        # 记录预处理结果统计
        if rtcm_blocks or ascii_blocks:
            self.error_logger.logger.info(
                f"数据预处理: 共{len(data)}字节, "
                f"提取{len(rtcm_blocks)}个RTCM数据块, "
                f"{len(ascii_blocks)}个ASCII数据块"
            )
        
        # 如果RTCM数据块数量异常少，输出更多调试信息
        if data_len > 100 and len(rtcm_blocks) < 1:
            # 输出更多原始数据信息以帮助调试
            patterns = self._detect_data_patterns(data)
            self.error_logger.logger.warning(
                f"未找到RTCM数据块! 共{data_len}字节数据。"
                f"数据模式: {patterns}"
            )
            
        return {
            "rtcm": rtcm_blocks,
            "ascii": ascii_blocks
        }
        
    def _analyze_ascii_for_rtcm(self, ascii_data, rtcm_blocks):
        """分析ASCII数据中可能包含的RTCM内容
        
        Args:
            ascii_data: ASCII数据块
            rtcm_blocks: RTCM块列表，用于添加找到的RTCM数据
        """
        try:
            # 尝试解码ASCII数据
            ascii_str = ascii_data.decode('ascii', errors='ignore')
            
            # 检查是否包含Base64编码的RTCM内容
            if '$GPTXT,01,01,02,RTCM' in ascii_str:
                self.error_logger.logger.info(f"检测到可能的RTCM NMEA信息: {ascii_str[:40]}...")
                
            # 检查是否包含NTRIP格式的RTCM内容
            elif any(marker in ascii_str for marker in ['RTCM', 'DGPS', 'RTK']):
                self.error_logger.logger.info(f"检测到可能的RTCM相关信息: {ascii_str[:40]}...")
                
            # 检查特殊格式：有些接收机使用特定的ASCII包装格式
            # 例如检查 $PCAS 协议消息
            if '$PCAS' in ascii_str:
                parts = ascii_str.strip().split(',')
                if len(parts) > 2 and 'RTC' in parts[1]:
                    self.error_logger.logger.info(f"检测到PCAS RTCM配置消息: {ascii_str}")
                
            # 尝试直接在ASCII数据中查找二进制RTCM数据
            # 有时二进制数据会被当作ASCII字符串的一部分发送
            binary_scan = self._scan_for_binary_rtcm(ascii_data)
            if binary_scan:
                rtcm_blocks.append(binary_scan)
                self.error_logger.logger.info(f"从ASCII数据中提取了RTCM二进制数据，长度:{len(binary_scan)}字节")
                
        except Exception as e:
            self.error_logger.logger.error(f"分析ASCII数据时出错: {str(e)}")
    
    def _scan_for_binary_rtcm(self, data):
        """在数据中扫描可能的二进制RTCM内容
        
        Args:
            data: 要扫描的数据
            
        Returns:
            bytes: 找到的RTCM数据，如果没有则返回None
        """
        # RTCM3标准帧头是0xD3
        for i in range(len(data) - 6):
            if data[i] == 0xD3 and i + 2 < len(data):
                length = (data[i+1] << 8) | data[i+2]
                if 0 < length <= 1023 and i + length + 6 <= len(data):
                    return data[i:i+length+6]
                    
        # 尝试查找其他可能的RTCM特征
        return None
    
    def _search_alternative_rtcm(self, data):
        """尝试在数据中寻找其他可能的RTCM格式
        
        Args:
            data: 要扫描的数据
            
        Returns:
            list: 找到的RTCM数据块列表
        """
        found_blocks = []
        
        # 一些接收机可能使用不同的帧头或编码方式
        # 例如某些接收机可能使用0xD2或其他标识
        alt_headers = [0xD2, 0xE3]  # 可能的替代帧头
        
        for header in alt_headers:
            for i in range(len(data) - 6):
                if data[i] == header and i + 2 < len(data):
                    # 尝试解析长度字段
                    length = (data[i+1] << 8) | data[i+2]
                    if 10 < length <= 2048 and i + length + 6 <= len(data):
                        block = data[i:i+length+6]
                        found_blocks.append(block)
                self.error_logger.logger.info(
                            f"使用替代帧头0x{header:02X}找到可能的RTCM块，长度:{length}字节"
                        )
        
        # 尝试检测常见的RTCM消息模式
        # 某些接收机可能使用特定模式的数据
        self._detect_common_rtcm_patterns(data, found_blocks)
        
        return found_blocks
    
    def _detect_data_patterns(self, data):
        """检测数据中的模式，用于调试
        
        Args:
            data: 要分析的数据
            
        Returns:
            dict: 检测到的模式信息
        """
        patterns = {}
        
        # 计算字节频率
        byte_freq = {}
        for b in data:
            if b in byte_freq:
                byte_freq[b] += 1
            else:
                byte_freq[b] = 1
        
        # 找到最常见的字节
        common_bytes = sorted(byte_freq.items(), key=lambda x: x[1], reverse=True)[:5]
        patterns["common_bytes"] = [(f"0x{b:02X}", count) for b, count in common_bytes]
        
        # 检查是否主要是ASCII数据
        ascii_count = sum(1 for b in data if 32 <= b < 127)
        patterns["ascii_ratio"] = round(ascii_count / len(data) * 100) if data else 0
        
        # 检查常见的分隔符
        delimiters = {
            "comma": data.count(ord(',')),
            "space": data.count(ord(' ')),
            "colon": data.count(ord(':')),
            "dollar": data.count(ord('$')),
            "CR": data.count(13),
            "LF": data.count(10)
        }
        patterns["delimiters"] = delimiters
        
        # 检测重复模式
        repeat_size = self._detect_repeating_pattern(data)
        if repeat_size:
            patterns["repeating_pattern_size"] = repeat_size
            
        return patterns
    
    def _detect_repeating_pattern(self, data, max_pattern_size=32):
        """检测数据中是否有重复模式
        
        Args:
            data: 要分析的数据
            max_pattern_size: 最大模式大小
            
        Returns:
            int: 重复模式的大小，如果没有则返回None
        """
        if len(data) < max_pattern_size * 2:
            return None
            
        for pattern_size in range(2, min(max_pattern_size, len(data) // 2)):
            repeats = True
            for i in range(pattern_size, min(len(data), pattern_size * 5)):
                if data[i % pattern_size] != data[i]:
                    repeats = False
                    break
            if repeats:
                return pattern_size
        return None
    
    def _detect_common_rtcm_patterns(self, data, found_blocks):
        """检测常见的RTCM数据模式
        
        Args:
            data: 要分析的数据
            found_blocks: 用于添加找到的RTCM块
        """
        # RTCM经过某些设备可能会有特定的包装格式
        # 例如，某些设备可能在每个RTCM消息前添加长度前缀
        
        # 检查常见的两字节长度前缀格式
        i = 0
        while i < len(data) - 4:
            prefix_length = (data[i] << 8) | data[i+1]
            if 10 <= prefix_length <= 2048 and i + 2 + prefix_length <= len(data):
                # 提取可能的RTCM数据并检查
                possible_rtcm = data[i+2:i+2+prefix_length]
                if len(possible_rtcm) > 0 and possible_rtcm[0] == 0xD3:
                    # 看起来是有效的RTCM3消息
                    found_blocks.append(possible_rtcm)
                    self.error_logger.logger.info(
                        f"检测到带长度前缀的RTCM块，前缀长度:{prefix_length}，位置:{i}"
                    )
                    i += 2 + prefix_length
                    continue
            i += 1
        
    def process_gps_data(self, data):
        """处理GPS数据并通过MQTT发布，优化了处理流程"""
        try:
            if not data or len(data) == 0:
                return
            
            # 预处理数据 - 优化的数据提取算法
            processed_data = self.preprocess_data(data)
            
            # 批量处理RTCM块 - 提高效率
            rtcm_messages = []
            rtcm_blocks = processed_data["rtcm"]
            
            if rtcm_blocks:
                # 使用数据处理器批量处理RTCM块
                rtcm_messages = self.data_processor.process_rtcm_data_batch(rtcm_blocks)
                
            if rtcm_messages:
                current_time = time.time()
                batch_bytes = 0
                
                # 准备批量MQTT发布
                for msg in rtcm_messages:
                    # 更新RTCM统计信息
                    self.rtcm_stats["total_messages"] += 1
                    self.rtcm_stats["last_sent_time"] = current_time
                    self.rtcm_stats["bytes_sent"] += msg["length"]
                    batch_bytes += msg["length"]
                    
                    # 记录消息类型统计
                    msg_type = msg["message_type"]
                    if msg_type in self.rtcm_stats["message_types"]:
                        self.rtcm_stats["message_types"][msg_type] += 1
                    else:
                        self.rtcm_stats["message_types"][msg_type] = 1
                    
                    # 将消息添加到MQTT发送队列
                    self.mqtt_manager.add_message(
                        MQTT_CONFIG["base_topic"],
                        msg["raw_data"],
                        qos=MQTT_CONFIG["base_qos"]
                    )
                    
                # 记录批次处理信息
                self.error_logger.logger.info(
                    f"批量处理RTCM数据: {len(rtcm_messages)}条消息, "
                    f"总计{batch_bytes}字节"
                )
                
                # 更新卫星信息（如果有卫星系统消息）
                self.gnss_manager.update_satellite_info(
                    self.gnss_manager.satellite_stats["current_satellites"], 
                    self.gnss_manager.satellite_stats["quality"]
                )
                
            # 处理ASCII块 (调试和状态信息)
            for ascii_block in processed_data["ascii"]:
                try:
                    # 将二进制转为ASCII字符串
                    ascii_text = ascii_block.decode('ascii', errors='ignore').strip()
                    if len(ascii_text) > 10:  # 只处理有意义的消息
                        self.error_logger.logger.debug(f"处理ASCII数据: {ascii_text}")
                        # 可以添加对状态信息的处理
                except Exception as e:
                    pass  # 忽略ASCII解析错误，不影响主要功能
            
        except Exception as e:
            self.error_logger.log_error(f"处理GPS数据时出错: {str(e)}", exc_info=True)
    
    def _save_rtcm_data_locally(self, rtcm_messages):
        """保存RTCM数据到本地
        
        这个方法可以根据需要扩展，将数据保存到本地文件或数据库
        """
        # 示例实现：可以将数据写入本地二进制文件
        try:
            # 这里只是一个示例框架，实际实现可以按需扩展
            current_time = time.time()
            # 每小时创建一个新文件
            hour_timestamp = int(current_time // 3600) * 3600
            
            # 这里可以根据需要实现数据的本地存储逻辑
            # 例如：将数据保存为二进制文件、写入数据库等
            pass
            
        except Exception as e:
            self.error_logger.log_error(f"保存RTCM数据到本地时出错: {str(e)}")

    def run(self):
        """运行基站"""
        try:
            # 设置串口连接
            self.setup_serial()
            
            # 启动GNSS管理器监控
            self.gnss_manager.start_monitoring()
            
            # 设置启动恢复点
            self.error_logger.set_recovery_point("base_running", {"start_time": time.time()})
            
            self.error_logger.logger.info("基站开始运行...")
            
            # 初始化计数器和状态
            data_read_count = 0
            last_data_read_time = time.time()
            last_rtcm_log_time = time.time()
            no_data_count = 0
            
            # 添加调试模式标志
            self.debug_mode = True  # 开启调试模式以记录更多信息
            
            # 主循环
            while True:
                try:
                    current_time = time.time()
                    
                    # 优化的串口读取逻辑 - 更大缓冲区，更高效的处理
                    if self.gps and self.gps.is_open:
                        in_waiting = self.gps.in_waiting
                        if in_waiting:
                            # 使用一次性读取大块数据的方式提高效率
                            data = self.gps.read(min(in_waiting, self.rtcm_buffer_size))
                            if data:
                                data_read_count += 1
                                no_data_count = 0
                                # 处理获取的数据
                                self.process_gps_data(data)
                    
                    # 每15秒检查一次串口状态
                    if current_time - last_data_read_time > 15:
                        self.error_logger.logger.info(
                            f"串口状态汇总: 打开={self.gps.is_open if self.gps else False}, "
                            f"已读取数据次数={data_read_count}, "
                            f"当前缓冲区={self.gps.in_waiting if self.gps and self.gps.is_open else 0}字节"
                        )
                        last_data_read_time = current_time
                        
                        # 如果长时间没有数据，尝试重新配置GPS
                        if data_read_count == 0:
                            no_data_count += 1
                            if no_data_count >= 2:  # 连续30秒无数据后重新配置
                                self.error_logger.logger.warning("30秒未读取到数据，尝试重新配置GPS模块")
                                # 重置串口缓冲区
                                if self.gps and self.gps.is_open:
                                    self.gps.reset_input_buffer()
                                    self.gps.reset_output_buffer()
                                # 重新配置GPS
                                self.configure_gps()
                                no_data_count = 0
                    
                    # 检查MQTT状态并记录（每30秒汇总一次）
                    if not hasattr(self, 'last_mqtt_log_time'):
                        self.last_mqtt_log_time = current_time
                    
                    # 计算时间差
                    mqtt_time_diff = current_time - self.last_mqtt_log_time
                    
                    # 每30秒输出一次MQTT汇总日志
                    if mqtt_time_diff >= 30:
                        mqtt_stats = self.mqtt_manager.get_stats()
                        self.error_logger.logger.info(
                            f"MQTT状态汇总(过去{int(mqtt_time_diff)}秒): 已连接={mqtt_stats['connected']}, "
                            f"队列={mqtt_stats['queued_messages']}/{mqtt_stats['queue_max_size']}, "
                            f"发送={mqtt_stats['sent_messages']}, 失败={mqtt_stats['failed_messages']}"
                        )
                        # 重置计时器
                        self.last_mqtt_log_time = current_time
                    
                    # 每30秒输出一次RTCM数据统计
                    rtcm_time_diff = current_time - last_rtcm_log_time
                    if rtcm_time_diff >= 30:
                        # 计算发送速率
                        rtcm_rate = self.rtcm_stats["total_messages"] / rtcm_time_diff if rtcm_time_diff > 0 else 0
                        rtcm_bytes_rate = self.rtcm_stats["bytes_sent"] / rtcm_time_diff if rtcm_time_diff > 0 else 0
                        
                        # 输出RTCM统计信息
                        self.error_logger.logger.info(
                            f"RTCM数据统计: 总消息数={self.rtcm_stats['total_messages']}, "
                            f"发送速率={rtcm_rate:.1f}消息/秒, "
                            f"数据速率={rtcm_bytes_rate:.1f}字节/秒, "
                            f"总字节数={self.rtcm_stats['bytes_sent']}, "
                            f"消息类型统计={self.rtcm_stats['message_types']}"
                        )
                        
                        # 重置计数器
                        last_rtcm_log_time = current_time
                        # 保留消息类型统计，重置其他计数
                        message_types = self.rtcm_stats["message_types"]
                        self.rtcm_stats = {
                            "total_messages": 0,
                            "message_types": message_types,
                            "last_sent_time": self.rtcm_stats["last_sent_time"],
                            "bytes_sent": 0
                        }
                    
                    # 小延时，减少CPU使用但保证及时处理RTCM数据
                    time.sleep(0.002)  # 更短的睡眠时间，提高响应性
                
                except Exception as e:
                    self.error_logger.log_error(f"主循环处理错误: {str(e)}")
                    # 等待一段时间后继续
                    time.sleep(1)

        except KeyboardInterrupt:
            self.error_logger.logger.info("程序被用户中断")
        except Exception as e:
            self.error_logger.log_error(f"程序运行时出错: {str(e)}", exc_info=True, critical=True)
            # 对于严重错误，考虑重启
            if self.error_logger.should_restart_on_error():
                self.error_logger.restart_app("严重错误自动重启")
        finally:
            self.cleanup()

    def cleanup(self):
        """清理资源"""
        self.error_logger.logger.info("正在清理资源...")
        
        # 停止GNSS管理器监控
        if hasattr(self, 'gnss_manager'):
            self.gnss_manager.stop_monitoring()
        
        # 关闭串口
        if self.gps and self.gps.is_open:
            self.gps.close()
            self.error_logger.logger.info("串口连接已关闭")
        
        # 断开MQTT连接
        if hasattr(self, 'mqtt_manager'):
            self.mqtt_manager.disconnect()
            self.error_logger.logger.info("MQTT连接已断开")
        
        self.error_logger.logger.info("资源清理完成")


if __name__ == "__main__":
    base_station = BaseStation()
    base_station.run()
