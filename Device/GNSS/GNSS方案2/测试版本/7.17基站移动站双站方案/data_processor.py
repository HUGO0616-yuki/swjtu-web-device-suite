"""
数据处理器模块
用于处理GNSS数据，包括RTCM差分数据和NMEA数据
"""
import logging
import time
import binascii
from collections import deque, defaultdict
from typing import Dict, List, Any, Optional, Tuple
import struct
from buffer_manager import BufferManager


class DataProcessor:
    def __init__(self, max_cache_size=100):
        """
        初始化数据处理器
        
        Args:
            max_cache_size: 最大缓存消息数量
        """
        self.logger = logging.getLogger("DataProcessor")
        
        # 数据缓存
        self.rtcm_cache = deque(maxlen=max_cache_size)
        self.nmea_cache = deque(maxlen=max_cache_size)
        
        # 数据统计
        self.data_stats = {
            "rtcm": {
                "total_bytes": 0,
                "total_messages": 0,
                "valid_messages": 0,
                "invalid_messages": 0,
                "incomplete_messages": 0,
                "message_types": defaultdict(int),
                "last_message_time": 0,
                "last_summary_time": time.time(),
                "summary_interval": 60  # 60秒统计一次
            },
            "nmea": {
                "total_messages": 0,
                "gpgga_count": 0,
                "gprmc_count": 0,
                "last_message_time": 0
            }
        }
        
        # 不完整消息缓冲区
        self.incomplete_buffer = bytearray()
        self.max_incomplete_buffer = 32768  # 增加到32KB，应对大量数据
        
        # 消息回调
        self._message_callbacks = {}
        
        # CRC校验表（RTCM CRC-24Q）
        self._crc_table = self._generate_crc_table()
        
        # 初始化缓冲区管理器（添加默认配置）
        buffer_config = {
            'max_buffer_size': 1000,
            'flush_interval': 5,
            'batch_size': 100,
            'queue_size': 5000
        }
        self.buffer_manager = BufferManager(buffer_config)
        
        # RTCM3消息类型描述
        self.rtcm3_message_types = {
            # 基站坐标相关消息
            1005: "基站坐标 - 不含天线高度",
            1006: "基站坐标 - 含天线高度",
            
            # MSM7高精度消息
            1077: "GPS MSM7 - 完整载波相位和伪距",
            1087: "GLONASS MSM7 - 完整载波相位和伪距",
            1097: "Galileo MSM7 - 完整载波相位和伪距",
            1127: "BeiDou MSM7 - 完整载波相位和伪距",
            1137: "QZSS MSM7 - 完整载波相位和伪距",
            
            # MSM4消息
            1074: "GPS MSM4 - 完整伪距和相位",
            1084: "GLONASS MSM4 - 完整伪距和相位",
            1094: "Galileo MSM4 - 完整伪距和相位",
            1124: "BeiDou MSM4 - 完整伪距和相位",
            
            # 辅助信息
            1019: "GPS卫星星历",
            1020: "GLONASS卫星星历",
            1033: "接收机和天线描述",
            1230: "GLONASS码相位偏差"
        }
        
        # RTCM消息统计
        self.rtcm_stats = {
            "total_processed": 0,
            "valid_messages": 0,
            "invalid_messages": 0,
            "message_types": {}
        }
    
    def _generate_crc_table(self):
        """
        生成CRC-24Q校验表
        
        Returns:
            List[int]: CRC校验表
        """
        crc_table = []
        rtcm_crc_poly = 0x1864CFB  # RTCM CRC-24Q多项式
        
        for i in range(256):
            crc = i << 16
            for j in range(8):
                if crc & 0x800000:
                    crc = ((crc << 1) ^ rtcm_crc_poly) & 0xFFFFFF
                else:
                    crc = (crc << 1) & 0xFFFFFF
            crc_table.append(crc)
        
        return crc_table
    
    def _calculate_crc(self, data: bytes) -> int:
        """
        计算RTCM CRC-24Q校验值
        
        Args:
            data: 数据
            
        Returns:
            int: CRC校验值
        """
        crc = 0
        for byte in data:
            crc = ((crc << 8) ^ self._crc_table[((crc >> 16) ^ byte) & 0xFF]) & 0xFFFFFF
        
        return crc
    
    def process_rtcm_data_batch(self, rtcm_blocks):
        """批量处理多个RTCM数据块
        
        Args:
            rtcm_blocks: RTCM数据块列表
            
        Returns:
            list: 处理后的RTCM消息列表
        """
        if not rtcm_blocks:
            return []
        
        start_time = time.time()
        processed_messages = []
        
        # 批量处理所有RTCM数据块
        for rtcm_block in rtcm_blocks:
            messages = self.process_rtcm_data(rtcm_block)
            if messages:
                processed_messages.extend(messages)
        
        # 记录批处理性能
        if processed_messages:
            process_time = time.time() - start_time
            avg_time = process_time / len(processed_messages) if processed_messages else 0
            self.logger.debug(
                f"RTCM批处理: 处理{len(rtcm_blocks)}个数据块, "
                f"产生{len(processed_messages)}个消息, "
                f"总用时{process_time:.3f}秒, 平均{avg_time*1000:.1f}毫秒/消息"
            )
        
        return processed_messages
        
    def process_rtcm_data(self, data):
        """处理RTCM数据
        
        Args:
            data: RTCM原始数据
            
        Returns:
            list: RTCM消息列表，每个消息包含消息类型、长度等信息
        """
        if not data or len(data) < 3:
            return []
            
        messages = []
        
        # 更新统计
        self.rtcm_stats["total_processed"] += 1
        
        try:
            # 检查RTCM3格式
            if data[0] == 0xD3:  # RTCM3前导码
                # 解析RTCM3消息头
                length = (data[1] << 8) | data[2]
                
                # 验证长度
                if 3 + length + 3 <= len(data):  # 前导码(1) + 长度(2) + 消息(length) + CRC(3)
                    # 提取消息类型 (RTCM3中，消息类型在内容的前12位，即1.5个字节)
                    msg_type = ((data[3] << 4) + (data[4] >> 4)) & 0xFFF
                    
                    # 更新统计
                    self.rtcm_stats["valid_messages"] += 1
                    if msg_type in self.rtcm_stats["message_types"]:
                        self.rtcm_stats["message_types"][msg_type] += 1
                    else:
                        self.rtcm_stats["message_types"][msg_type] = 1
                    
                    # 确定卫星系统
                    satellite_system = None
                    if 1070 <= msg_type < 1080:
                        satellite_system = "GPS"
                    elif 1080 <= msg_type < 1090:
                        satellite_system = "GLONASS" 
                    elif 1090 <= msg_type < 1100:
                        satellite_system = "Galileo"
                    elif 1120 <= msg_type < 1130:
                        satellite_system = "BeiDou"
                    elif 1130 <= msg_type < 1140:
                        satellite_system = "QZSS"
                    
                    # 创建消息对象
                    msg = {
                        "message_type": msg_type,
                        "length": length,
                        "raw_data": data[:3+length+3],  # 完整消息包括CRC
                        "description": self.rtcm3_message_types.get(msg_type, "未知RTCM消息类型"),
                        "timestamp": time.time()
                    }
                    
                    if satellite_system:
                        msg["satellite_system"] = satellite_system
                    
                    messages.append(msg)
                else:
                    # 长度字段与实际数据不符
                    self.logger.warning(f"RTCM3消息长度不匹配: 声明={length}, 实际={len(data)-6}")
                    self.rtcm_stats["invalid_messages"] += 1
            
        except Exception as e:
            self.logger.error(f"处理RTCM数据时出错: {str(e)}")
            self.rtcm_stats["invalid_messages"] += 1
            
        return messages
    
    def _parse_rtcm_message(self, data):
        """
        解析RTCM消息
        
        Args:
            data: RTCM消息数据
            
        Returns:
            Dict or None: 解析后的消息，如果无效则返回None
        """
        try:
            # 检查数据长度
            if len(data) < 6:  # 帧头(1) + 长度(2) + CRC(3)
                self.logger.debug(f"消息长度不足: {len(data)}字节")
                return None
            
            # 检查帧头
            if data[0] != 0xD3:
                self.logger.debug(f"无效的帧头: 0x{data[0]:02X}")
                return None
            
            # 解析消息长度
            frame_len = (data[1] << 8) + data[2]
            
            # 检查总长度
            if len(data) != frame_len + 6:  # 帧头(1) + 长度(2) + 消息内容(frame_len) + CRC(3)
                self.logger.debug(f"数据长度不匹配: 期望 {frame_len + 6}，实际 {len(data)}")
                return None
            
            # 提取消息内容和CRC
            msg_content = data[3:3 + frame_len]
            received_crc = (data[-3] << 16) | (data[-2] << 8) | data[-1]
            
            # 计算CRC
            calculated_crc = self._calculate_crc(data[0:3 + frame_len])
            
            # 验证CRC
            if received_crc != calculated_crc:
                self.logger.debug(f"CRC校验失败: 接收 0x{received_crc:06X}，计算 0x{calculated_crc:06X}")
                return None
            
            # 提取消息类型 (12位)
            msg_type = ((data[3] << 4) + (data[4] >> 4)) & 0xFFF
            
            # 创建消息对象
            message = {
                "message_type": msg_type,
                "length": frame_len,
                "raw_data": data,
                "content": msg_content,
                "crc": received_crc,
                "timestamp": time.time()
            }
            
            return message
            
        except Exception as e:
            self.logger.error(f"解析RTCM消息时出错: {str(e)}")
            return None
    
    def _parse_rtcm1005(self, content):
        """解析RTCM1005消息(基站坐标)"""
        if len(content) < 12:
            return None
            
        try:
            # 提取基站ID
            station_id = ((content[1] & 0x0F) << 8) | content[2]
            
            # 提取ECEF坐标（单位：厘米）
            # X坐标（38位）
            x_val = 0
            for i in range(5):  # 读取5个字节
                byte_index = 3 + i
                if i == 0:
                    x_val |= (content[byte_index] & 0x3F) << (32 - i * 8)
                else:
                    x_val |= content[byte_index] << (32 - i * 8)
            
            # 处理符号位
            if (content[3] & 0x20):  # 检查符号位
                x_val = -(~x_val & 0x3FFFFFFFFF) - 1  # 二进制补码转换
            
            # Y坐标（38位）
            y_val = 0
            for i in range(5):  # 读取5个字节
                byte_index = 8 + i
                if i == 0:
                    y_val |= (content[byte_index] & 0x3F) << (32 - i * 8)
                else:
                    y_val |= content[byte_index] << (32 - i * 8)
                    
            # 处理符号位
            if (content[8] & 0x20):  # 检查符号位
                y_val = -(~y_val & 0x3FFFFFFFFF) - 1  # 二进制补码转换
            
            # Z坐标（38位）
            z_val = 0
            for i in range(5):  # 读取5个字节
                byte_index = 13 + i
                if i == 0:
                    z_val |= (content[byte_index] & 0x3F) << (32 - i * 8)
                else:
                    z_val |= content[byte_index] << (32 - i * 8)
                    
            # 处理符号位
            if (content[13] & 0x20):  # 检查符号位
                z_val = -(~z_val & 0x3FFFFFFFFF) - 1  # 二进制补码转换
            
            # 将厘米转换为米
            x = x_val / 100.0
            y = y_val / 100.0
            z = z_val / 100.0
            
            return {
                "station_id": station_id,
                "x": x,
                "y": y,
                "z": z
            }
            
        except Exception as e:
            self.logger.error(f"解析RTCM1005消息出错: {str(e)}")
            return None
            
    def _parse_rtcm1006(self, content):
        """解析RTCM1006消息(基站坐标和天线高度)"""
        # 首先解析与RTCM1005相同的部分
        base_position = self._parse_rtcm1005(content)
        if not base_position or len(content) < 18:
            return base_position
            
        try:
            # 提取天线高度 (以毫米为单位)
            antenna_height_mm = ((content[18] & 0x7F) << 9) | (content[19] << 1) | ((content[20] & 0x80) >> 7)
            
            # 转换为米
            base_position["antenna_height"] = antenna_height_mm / 1000.0
            
            return base_position
            
        except Exception as e:
            self.logger.error(f"解析RTCM1006消息出错: {str(e)}")
            return base_position
    
    def _parse_rtcm1033(self, content):
        """解析RTCM1033消息(接收机和天线描述)"""
        if len(content) < 10:
            return None
            
        try:
            # 提取基站ID
            station_id = ((content[1] & 0x0F) << 8) | content[2]
            
            # 消息的ASCII部分解析
            info = {
                "station_id": station_id,
                "antenna_descriptor": "",
                "antenna_serial": "",
                "receiver_descriptor": "",
                "receiver_serial": ""
            }
            
            # 这里我们只解析基本的描述符，完整解析需要更复杂的代码
            # 由于字段长度是动态的，我们暂时只记录有这个消息
            
            return info
            
        except Exception as e:
            self.logger.error(f"解析RTCM1033消息出错: {str(e)}")
            return None
    
    def _add_to_incomplete_buffer(self, data):
        """
        添加数据到不完整消息缓冲区
        
        Args:
            data: 数据
        """
        # 如果缓冲区即将溢出，则采取保留策略
        if len(self.incomplete_buffer) + len(data) > self.max_incomplete_buffer:
            self.logger.warning(
                f"不完整消息缓冲区即将溢出 ({len(self.incomplete_buffer)}+{len(data)}>"
                f"{self.max_incomplete_buffer})，清空缓冲区")
            
            # 优化溢出处理：保留新数据，丢弃旧数据
            # 找到数据中的第一个可能的RTCM帧头(0xD3)
            start_index = -1
            for i in range(len(data)):
                if data[i] == 0xD3:
                    start_index = i
                    break
                    
            if start_index != -1:
                # 如果找到帧头，只保留从帧头开始的数据
                self.incomplete_buffer = bytearray(data[start_index:])
                self.logger.info(f"保留了从帧头开始的 {len(self.incomplete_buffer)} 字节数据")
            else:
                # 如果没有找到帧头，保留新数据的一小部分（最后1024字节）
                buffer_size = min(len(data), 1024)
                self.incomplete_buffer = bytearray(data[-buffer_size:])
                self.logger.info(f"无帧头，保留了数据的最后 {buffer_size} 字节")
        else:
            # 添加数据到缓冲区
            self.incomplete_buffer.extend(data)
            
        # 限制缓冲区最大大小
        if len(self.incomplete_buffer) > self.max_incomplete_buffer:
            self.incomplete_buffer = self.incomplete_buffer[-self.max_incomplete_buffer:]
            self.logger.warning(f"缓冲区超过最大限制，截断至 {self.max_incomplete_buffer} 字节")
    
    def _output_rtcm_summary(self):
        """输出RTCM消息统计信息"""
        if self.data_stats["rtcm"]["total_messages"] == 0:
            return
        
        # 按消息数量排序的消息类型
        sorted_types = sorted(
            self.data_stats["rtcm"]["message_types"].items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        # 限制显示的消息类型数量
        top_types = sorted_types[:5]
        
        # 构建统计信息
        summary = (
            f"RTCM统计 - 总消息: {self.data_stats['rtcm']['total_messages']}, "
            f"有效: {self.data_stats['rtcm']['valid_messages']}, "
            f"无效: {self.data_stats['rtcm']['invalid_messages']}, "
            f"不完整: {self.data_stats['rtcm']['incomplete_messages']}, "
            f"总字节: {self.data_stats['rtcm']['total_bytes']}\n"
            f"常见消息类型: " + ", ".join([
                f"类型 {msg_type} - {count}次"
                for msg_type, count in top_types
            ])
        )
        
        self.logger.info(summary)
    
    def process_nmea_data(self, data):
        """
        处理NMEA数据
        
        Args:
            data: NMEA数据
            
        Returns:
            List[Dict]: 解析后的NMEA消息列表
        """
        try:
            # 解码数据
            if isinstance(data, bytes):
                data_str = data.decode('ascii', errors='ignore')
            else:
                data_str = data
            
            # 分割成行 (支持多种换行符)
            lines = []
            for line in data_str.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
                if line.strip():
                    lines.append(line.strip())
            
            # 处理每一行
            messages = []
            for line in lines:
                if not line:
                    continue
                
                # 检查是否是NMEA格式 (支持$和!开头)
                if line.startswith('$') or line.startswith('!'):
                    # 检查是否有校验和
                    checksum_valid = True
                    if '*' in line:
                        msg_parts = line.split('*')
                        if len(msg_parts) >= 2:
                            msg = msg_parts[0][1:]  # 去掉$或!前缀
                            checksum = msg_parts[1][:2]  # 取校验和的前两位
                            
                            # 计算校验和
                            calc_checksum = 0
                            for c in msg:
                                calc_checksum ^= ord(c)
                            
                            # 验证校验和
                            if format(calc_checksum, '02X') != checksum.upper():
                                checksum_valid = False
                    
                    if not checksum_valid:
                        continue
                    
                    # 提取消息类型
                    parts = line.split(',')
                    if len(parts) > 0:
                        msg_type = parts[0][1:]  # 去掉$或!前缀
                        
                        # 更新统计
                        self.data_stats["nmea"]["total_messages"] += 1
                        self.data_stats["nmea"]["last_message_time"] = time.time()
                        
                        # 处理WTRTK 960特定的GPGGA消息格式
                        if msg_type == "GPGGA" or msg_type == "GNGGA":
                            self.data_stats["nmea"]["gpgga_count"] += 1
                            # 解析GPGGA消息
                            message = self._parse_gpgga(line, parts)
                            if message:
                                messages.append(message)
                                # 添加到缓存
                                self.nmea_cache.append(message)
                        elif msg_type == "GPRMC" or msg_type == "GNRMC":
                            self.data_stats["nmea"]["gprmc_count"] += 1
                            # 可以添加GPRMC解析
                        else:
                            # 处理其他NMEA消息
                            message = {
                                "message_type": msg_type,
                                "raw_data": line,
                                "timestamp": time.time(),
                                "parsed": {}
                            }
                            messages.append(message)
                            self.nmea_cache.append(message)
            
            # 限制缓存大小
            while len(self.nmea_cache) > self.nmea_cache.maxlen:
                self.nmea_cache.popleft()
            
            return messages
            
        except Exception as e:
            self.logger.error(f"处理NMEA数据时出错: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return []
            
    def _parse_gpgga(self, line, parts):
        """
        解析GPGGA消息
        
        Args:
            line: 原始NMEA行
            parts: 分割后的消息部分
            
        Returns:
            Dict: 解析后的消息
        """
        # 检查最小字段数量
        if len(parts) < 10:
            return None
        
        try:
            # 创建消息结构
            message = {
                "message_type": "GPGGA",
                "raw_data": line,
                "timestamp": time.time(),
                "parsed": {}
            }
            
            # 提取字段
            time_str = parts[1] if len(parts) > 1 else ""
            lat = parts[2] if len(parts) > 2 else ""
            lat_dir = parts[3] if len(parts) > 3 else ""
            lon = parts[4] if len(parts) > 4 else ""
            lon_dir = parts[5] if len(parts) > 5 else ""
            quality = parts[6] if len(parts) > 6 else "0"
            satellites = parts[7] if len(parts) > 7 else "0"
            hdop = parts[8] if len(parts) > 8 else "0"
            altitude = parts[9] if len(parts) > 9 else "0"
            altitude_unit = parts[10] if len(parts) > 10 else "M"
            geoid = parts[11] if len(parts) > 11 else "0"
            geoid_unit = parts[12] if len(parts) > 12 else "M"
            
            # 转换格式
            parsed = {}
            
            # 解析时间
            if time_str:
                try:
                    hour = int(time_str[0:2])
                    minute = int(time_str[2:4])
                    second = float(time_str[4:])
                    parsed["time"] = time_str  # 保留原始时间字符串
                except Exception:
                    parsed["time"] = time_str
            
            # 解析坐标
            if lat and lon:
                try:
                    # 纬度格式：ddmm.mmmm
                    if len(lat) >= 4:  # 确保有足够的字符
                        lat_deg = int(lat[0:2])
                        lat_min = float(lat[2:])
                        lat_val = lat_deg + lat_min / 60.0
                        if lat_dir == 'S':
                            lat_val = -lat_val
                        parsed["latitude"] = lat_val
                    else:
                        parsed["latitude"] = 0.0
                    
                    # 经度格式：dddmm.mmmm
                    if len(lon) >= 5:  # 确保有足够的字符
                        lon_deg = int(lon[0:3])
                        lon_min = float(lon[3:])
                        lon_val = lon_deg + lon_min / 60.0
                        if lon_dir == 'W':
                            lon_val = -lon_val
                        parsed["longitude"] = lon_val
                    else:
                        parsed["longitude"] = 0.0
                except Exception:
                    parsed["latitude"] = 0.0
                    parsed["longitude"] = 0.0
            else:
                parsed["latitude"] = 0.0
                parsed["longitude"] = 0.0
            
            # 解析其他字段
            try:
                parsed["quality"] = int(quality) if quality else 0
            except ValueError:
                parsed["quality"] = 0
                
            try:
                parsed["satellites"] = int(satellites) if satellites else 0
            except ValueError:
                parsed["satellites"] = 0
                
            try:
                parsed["hdop"] = float(hdop) if hdop else 0.0
            except ValueError:
                parsed["hdop"] = 0.0
                
            try:
                parsed["altitude"] = float(altitude) if altitude else 0.0
            except ValueError:
                parsed["altitude"] = 0.0
                
            parsed["altitude_unit"] = altitude_unit
            
            try:
                parsed["geoid"] = float(geoid) if geoid else 0.0
            except ValueError:
                parsed["geoid"] = 0.0
                
            parsed["geoid_unit"] = geoid_unit
            
            # 添加定位状态描述
            parsed["status"] = self._get_quality_description(parsed["quality"])
            
            # 添加到消息
            message["parsed"] = parsed
            
            return message
        
        except Exception as e:
            self.logger.error(f"解析GPGGA消息时出错: {str(e)}")
            return None
    
    def _get_quality_description(self, quality):
        """
        获取定位质量描述
        
        Args:
            quality: 质量值
            
        Returns:
            str: 质量描述
        """
        quality_map = {
            0: "无定位",
            1: "单点定位",
            2: "差分定位",
            4: "RTK固定解",
            5: "RTK浮点解"
        }
        
        return quality_map.get(quality, f"未知质量({quality})")
    
    def extract_base_position(self, data):
        """
        从RTCM消息中提取基站位置
        
        Args:
            data: RTCM消息数据
            
        Returns:
            Dict or None: 基站位置，如果解析失败则返回None
        """
        try:
            parsed = self._parse_rtcm_message(data)
            if not parsed or parsed["message_type"] not in [1005, 1006]:
                return None
            
            content = parsed["content"]
            if len(content) < 12:
                return None
            
            # 提取基站ID
            station_id = ((content[1] & 0x0F) << 8) | content[2]
            
            # 提取ECEF坐标（单位：厘米）
            # X坐标（38位）
            x_val = 0
            for i in range(0, 5):  # 5个字节，最后2位不使用
                shift = 32 - i * 8
                if i == 0:
                    # 第一个字节只用低6位
                    x_val |= (content[3] & 0x3F) << shift
                else:
                    x_val |= content[3 + i] << shift
            
            # Y坐标（38位）
            y_val = 0
            for i in range(0, 5):
                shift = 32 - i * 8
                if i == 0:
                    # 第一个字节只用低6位
                    y_val |= (content[8] & 0x3F) << shift
                else:
                    y_val |= content[8 + i] << shift
            
            # Z坐标（38位）
            z_val = 0
            for i in range(0, 5):
                shift = 32 - i * 8
                if i == 0:
                    # 第一个字节只用低6位
                    z_val |= (content[13] & 0x3F) << shift
                else:
                    z_val |= content[13 + i] << shift
            
            # 将厘米转换为米
            x = x_val / 100.0
            y = y_val / 100.0
            z = z_val / 100.0
            
            return {
                "station_id": station_id,
                "x": x,
                "y": y,
                "z": z
            }
            
        except Exception as e:
            self.logger.error(f"解析基站位置时出错: {str(e)}")
            return None
    
    def register_message_callback(self, message_type, callback):
        """
        注册消息回调函数
        
        Args:
            message_type: 消息类型
            callback: 回调函数
        """
        self._message_callbacks[message_type] = callback
        self.logger.debug(f"已注册消息回调: {message_type}")
    
    def get_data_stats(self):
        """
        获取数据统计信息
        
        Returns:
            Dict: 统计信息
        """
        return self.data_stats
    
    def get_recent_messages(self, type="rtcm", count=10, message_type=None):
        """
        获取最近的消息
        
        Args:
            type: 消息类型，'rtcm'或'nmea'
            count: 返回的消息数量
            message_type: 特定的消息类型编号
            
        Returns:
            List: 消息列表
        """
        if type == "rtcm":
            cache = self.rtcm_cache
        else:
            cache = self.nmea_cache
        
        if message_type is None:
            return list(cache)[-count:]
        
        # 过滤特定类型的消息
        filtered = [msg for msg in cache if msg.get("message_type") == message_type]
        return filtered[-count:]
    
    def clear_cache(self):
        """清空缓存"""
        self.rtcm_cache.clear()
        self.nmea_cache.clear()
        self.incomplete_buffer = bytearray()
        self.logger.info("已清空数据缓存") 

    def get_stats(self):
        """获取处理器统计信息
        
        Returns:
            dict: 统计数据
        """
        return self.rtcm_stats 