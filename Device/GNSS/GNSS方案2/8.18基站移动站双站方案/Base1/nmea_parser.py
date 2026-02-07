"""
NMEA语句解析器
支持标准NMEA-0183语句的解析、校验和修复功能
"""
import logging
import re
from datetime import datetime, date

class NMEAParser:
    """NMEA解析器，用于解析和验证NMEA语句"""
    
    def __init__(self, logger=None):
        """初始化NMEA解析器"""
        self.logger = logger or logging.getLogger("nmea_parser")
        self.buffer = bytearray()
        self.nmea_pattern = re.compile(rb'\$(GP|GN|GL|GA|GB|BD)([A-Z]{3}).*\*[0-9A-F]{2}\r\n')
        
        # 修复统计
        self.repair_attempts = 0
        self.repair_success = 0
        
        # 存储最后一条完整的消息(按类型)
        self.last_complete_nmea = {}
    
    def get_repair_stats(self):
        """获取修复统计数据"""
        success_rate = 0
        if self.repair_attempts > 0:
            success_rate = (self.repair_success / self.repair_attempts) * 100
            
        return {
            "attempts": self.repair_attempts,
            "success": self.repair_success,
            "success_rate": round(success_rate, 1)
        }
    
    def add_data(self, data):
        """
        添加数据到解析器并解析
        返回解析结果列表 [(msg_type, msg_obj), ...]
        """
        results = []
        
        # 确保数据是字节格式
        if isinstance(data, str):
            data = data.encode('ascii', errors='replace')
        
        # 将数据添加到缓冲区
        self.buffer.extend(data)
        
        # 提取完整的NMEA消息
        nmea_messages = self._extract_nmea_messages()
        
        # 解析提取的消息
        for nmea in nmea_messages:
            try:
                msg_type, msg_obj = self._parse_nmea(nmea)
                if msg_obj:
                    results.append((msg_type, msg_obj))
            except Exception as e:
                self.logger.error(f"NMEA解析错误: {e}, 数据: {nmea}")
                
        return results
    
    def _extract_nmea_messages(self):
        """从缓冲区提取完整的NMEA消息"""
        messages = []
        
        # 查找所有匹配的NMEA消息
        matches = list(self.nmea_pattern.finditer(self.buffer))
        
        if not matches:
            # 如果没有找到匹配，但缓冲区过大，则清理
            if len(self.buffer) > 4096:
                self.logger.warning(f"NMEA缓冲区过大 ({len(self.buffer)} 字节) 且无匹配消息，清空")
                self.buffer.clear()
            return messages
        
        # 处理找到的每条消息
        last_end = 0
        for match in matches:
            start, end = match.span()
            nmea = self.buffer[start:end]
            
            # 验证消息校验和
            if self._validate_checksum(nmea):
                messages.append(nmea)
            else:
                # 尝试修复校验和
                fixed_nmea = self._try_fix_nmea(nmea)
                if fixed_nmea:
                    messages.append(fixed_nmea)
            
            last_end = end
        
        # 从缓冲区中删除已处理的数据
        self.buffer = self.buffer[last_end:]
        
        # 如果缓冲区仍然很大，但开头不是$，则清理前部
        if len(self.buffer) > 1024 and (len(self.buffer) == 0 or self.buffer[0] != ord(b'$'[0])):
            # 查找下一个$符号
            next_dollar = self.buffer.find(b'$')
            if next_dollar > 0:
                self.buffer = self.buffer[next_dollar:]
            elif len(self.buffer) > 4096:  # 如果太大且没有$，清空
                self.buffer.clear()
        
        return messages
    
    def _validate_checksum(self, nmea_bytes):
        """验证NMEA消息的校验和"""
        try:
            # 消息格式: $...*XX\r\n
            if not (nmea_bytes.startswith(b'$') and b'*' in nmea_bytes):
                return False
                
            # 提取校验和部分
            checksum_start = nmea_bytes.rfind(b'*')
            if checksum_start == -1 or checksum_start + 3 > len(nmea_bytes):
                return False
                
            # 获取消息内容和校验和
            message = nmea_bytes[1:checksum_start]
            checksum_hex = nmea_bytes[checksum_start+1:checksum_start+3]
            
            # 计算校验和
            calculated = 0
            for b in message:
                calculated ^= b
                
            # 比较校验和
            try:
                expected = int(checksum_hex, 16)
                return calculated == expected
            except ValueError:
                return False
                
        except Exception as e:
            self.logger.error(f"校验和验证错误: {e}")
            return False
    
    def _calculate_checksum(self, message):
        """计算NMEA消息的校验和"""
        checksum = 0
        for b in message:
            checksum ^= b
        return f"{checksum:02X}"
    
    def _try_fix_nmea(self, nmea_bytes):
        """尝试修复NMEA消息"""
        self.repair_attempts += 1
        
        try:
            # 检查基本格式
            if not (nmea_bytes.startswith(b'$') and b'\r\n' in nmea_bytes):
                return None
                
            # 分割消息
            checksum_start = nmea_bytes.rfind(b'*')
            if checksum_start == -1:
                # 如果没有校验和，添加计算出的校验和
                message_part = nmea_bytes.strip()
                if message_part.endswith(b'\r\n'):
                    message_part = message_part[:-2]
                    
                # 计算校验和
                calculated_checksum = self._calculate_checksum(message_part[1:])
                fixed_message = message_part + f"*{calculated_checksum}\r\n".encode('ascii')
                self.repair_success += 1
                return fixed_message
            else:
                # 校验和存在但不正确，重新计算
                message_part = nmea_bytes[1:checksum_start]
                calculated_checksum = self._calculate_checksum(message_part)
                fixed_message = b'$' + message_part + f"*{calculated_checksum}\r\n".encode('ascii')
                
                # 验证修复后的校验和
                if self._validate_checksum(fixed_message):
                    self.repair_success += 1
                    return fixed_message
                    
            return None
            
        except Exception as e:
            self.logger.error(f"NMEA修复错误: {e}")
            return None
    
    def _parse_nmea(self, nmea_bytes):
        """解析NMEA消息"""
        try:
            # 解码为ASCII字符串
            nmea_str = nmea_bytes.decode('ascii', errors='replace')
            
            # 去除开头的$和结尾的\r\n及校验和
            parts = nmea_str.strip()[1:].split('*')[0].split(',')
            if not parts:
                return None, None
                
            # 获取消息类型
            msg_type = parts[0][2:5]  # 如GNGGA中的GGA
            
            # 创建消息对象
            if msg_type == "GGA":
                return msg_type, self._parse_gga(parts)
            elif msg_type == "RMC":
                return msg_type, self._parse_rmc(parts)
            elif msg_type == "GSA":
                return msg_type, self._parse_gsa(parts)
            elif msg_type == "GSV":
                return msg_type, self._parse_gsv(parts)
            else:
                # 未知消息类型，返回通用消息
                return msg_type, NMEAGenericMessage(parts)
                
        except Exception as e:
            self.logger.error(f"NMEA解析错误: {e}")
            return None, None
    
    def _parse_gga(self, parts):
        """解析GGA消息 - 位置信息"""
        # $GNGGA,064036.289,3722.5993,N,12206.9479,E,1,09,1.2,102.1,M,-25.6,M,,*47
        try:
            msg = NMEAGGAMessage()
            
            # 时间
            if len(parts) > 1 and parts[1]:
                msg.time = parts[1]
                
            # 纬度
            if len(parts) > 2 and parts[2] and len(parts) > 3 and parts[3]:
                if parts[2] and parts[3]:
                    lat = float(parts[2])
                    lat_deg = int(lat / 100)
                    lat_min = lat - (lat_deg * 100)
                    msg.latitude = lat_deg + lat_min / 60
                    if parts[3] == 'S':
                        msg.latitude = -msg.latitude
                        
            # 经度
            if len(parts) > 4 and parts[4] and len(parts) > 5 and parts[5]:
                if parts[4] and parts[5]:
                    lon = float(parts[4])
                    lon_deg = int(lon / 100)
                    lon_min = lon - (lon_deg * 100)
                    msg.longitude = lon_deg + lon_min / 60
                    if parts[5] == 'W':
                        msg.longitude = -msg.longitude
            
            # 定位质量
            if len(parts) > 6 and parts[6]:
                msg.quality = int(parts[6])
                
            # 卫星数
            if len(parts) > 7 and parts[7]:
                msg.num_sats = int(parts[7])
                
            # HDOP
            if len(parts) > 8 and parts[8]:
                msg.hdop = float(parts[8])
                
            # 高度
            if len(parts) > 9 and parts[9]:
                msg.altitude = float(parts[9])
                
            # 记录最后一条完整GGA消息
            self.last_complete_nmea['GGA'] = msg
            
            return msg
            
        except Exception as e:
            self.logger.error(f"GGA解析错误: {e}")
            # 尝试返回上一条完整消息
            return self.last_complete_nmea.get('GGA')
    
    def _parse_rmc(self, parts):
        """解析RMC消息 - 推荐最小定位信息"""
        # $GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A
        try:
            msg = NMEARMCMessage()
            
            # 时间
            if len(parts) > 1 and parts[1]:
                msg.time = parts[1]
                
            # 状态
            if len(parts) > 2:
                msg.status = parts[2]  # A=有效, V=无效
                
            # 纬度
            if len(parts) > 3 and parts[3] and len(parts) > 4 and parts[4]:
                lat = float(parts[3])
                lat_deg = int(lat / 100)
                lat_min = lat - (lat_deg * 100)
                msg.latitude = lat_deg + lat_min / 60
                if parts[4] == 'S':
                    msg.latitude = -msg.latitude
                    
            # 经度
            if len(parts) > 5 and parts[5] and len(parts) > 6 and parts[6]:
                lon = float(parts[5])
                lon_deg = int(lon / 100)
                lon_min = lon - (lon_deg * 100)
                msg.longitude = lon_deg + lon_min / 60
                if parts[6] == 'W':
                    msg.longitude = -msg.longitude
            
            # 速度
            if len(parts) > 7 and parts[7]:
                msg.speed = float(parts[7])
                
            # 方向
            if len(parts) > 8 and parts[8]:
                msg.course = float(parts[8])
                
            # 日期
            if len(parts) > 9 and parts[9]:
                msg.date = parts[9]
                
                # 组合日期和时间
                if hasattr(msg, 'time') and msg.time:
                    try:
                        day = int(msg.date[0:2])
                        month = int(msg.date[2:4])
                        year = 2000 + int(msg.date[4:6])  # 假设是21世纪
                        
                        hour = int(msg.time[0:2])
                        minute = int(msg.time[2:4])
                        second = int(msg.time[4:6])
                        
                        msg.datetime = datetime(year, month, day, hour, minute, second)
                    except ValueError as e:
                        self.logger.debug(f"日期时间解析错误: {e}")
            
            # 磁偏角
            if len(parts) > 10 and parts[10] and len(parts) > 11 and parts[11]:
                msg.mag_variation = float(parts[10])
                if parts[11] == 'W':
                    msg.mag_variation = -msg.mag_variation
            
            # 记录最后一条完整RMC消息
            self.last_complete_nmea['RMC'] = msg
            
            return msg
            
        except Exception as e:
            self.logger.error(f"RMC解析错误: {e}")
            # 尝试返回上一条完整消息
            return self.last_complete_nmea.get('RMC')
    
    def _parse_gsa(self, parts):
        """解析GSA消息 - 卫星活动"""
        # $GPGSA,A,3,04,05,,,,,,,,,,,2.5,1.3,2.1*39
        try:
            msg = NMEAGSAMessage()
            
            # 模式
            if len(parts) > 1:
                msg.mode = parts[1]  # A=自动, M=手动
                
            # 定位类型
            if len(parts) > 2:
                msg.fix_type = parts[2]  # 1=无定位, 2=2D, 3=3D
                
            # 卫星编号
            msg.satellites = []
            for i in range(3, 15):
                if i < len(parts) and parts[i]:
                    msg.satellites.append(parts[i])
                    
            # 精度因子
            if len(parts) > 15 and parts[15]:
                msg.pdop = float(parts[15])
                
            if len(parts) > 16 and parts[16]:
                msg.hdop = float(parts[16])
                
            if len(parts) > 17 and parts[17]:
                msg.vdop = float(parts[17])
            
            # 记录最后一条完整GSA消息
            self.last_complete_nmea['GSA'] = msg
            
            return msg
            
        except Exception as e:
            self.logger.error(f"GSA解析错误: {e}")
            # 尝试返回上一条完整消息
            return self.last_complete_nmea.get('GSA')
    
    def _parse_gsv(self, parts):
        """解析GSV消息 - 可见卫星"""
        # $GPGSV,3,1,11,03,03,111,00,04,15,270,00,06,01,010,00,13,06,292,00*74
        try:
            msg = NMEAGSVMessage()
            
            # 消息总数
            if len(parts) > 1 and parts[1]:
                msg.total_msgs = int(parts[1])
                
            # 消息编号
            if len(parts) > 2 and parts[2]:
                msg.msg_num = int(parts[2])
                
            # 可见卫星总数
            if len(parts) > 3 and parts[3]:
                msg.total_sats = int(parts[3])
            
            # 卫星详情
            msg.satellites = []
            for i in range(0, 4):
                base_idx = 4 + i * 4
                if base_idx + 3 < len(parts):
                    sat = {}
                    if parts[base_idx]:
                        sat['prn'] = parts[base_idx]
                    if parts[base_idx + 1]:
                        sat['elevation'] = parts[base_idx + 1]
                    if parts[base_idx + 2]:
                        sat['azimuth'] = parts[base_idx + 2]
                    if parts[base_idx + 3]:
                        sat['snr'] = parts[base_idx + 3]
                        
                    if sat:
                        msg.satellites.append(sat)
            
            # 记录最后一条完整GSV消息
            if msg.msg_num == 1:  # 如果是GSV消息序列的第一条
                self.last_complete_nmea['GSV'] = []
                
            if 'GSV' in self.last_complete_nmea:
                self.last_complete_nmea['GSV'].append(msg)
                
            return msg
            
        except Exception as e:
            self.logger.error(f"GSV解析错误: {e}")
            # 返回一个新的消息对象
            return NMEAGSVMessage()


class NMEAGenericMessage:
    """通用NMEA消息"""
    def __init__(self, parts=None):
        self.parts = parts or []
        

class NMEAGGAMessage:
    """GGA消息 - 全球定位系统固定数据"""
    def __init__(self):
        self.time = ""
        self.latitude = 0.0
        self.longitude = 0.0
        self.quality = 0  # 0=无效，1=GPS定位，2=差分GPS定位
        self.num_sats = 0
        self.hdop = 0.0
        self.altitude = 0.0
        self.geoid_height = 0.0
        self.age_dgps = ""
        self.dgps_id = ""


class NMEARMCMessage:
    """RMC消息 - 推荐最小定位信息"""
    def __init__(self):
        self.time = ""
        self.status = "V"  # A=有效，V=无效
        self.latitude = 0.0
        self.longitude = 0.0
        self.speed = 0.0
        self.course = 0.0
        self.date = ""
        self.datetime = None
        self.mag_variation = 0.0


class NMEAGSAMessage:
    """GSA消息 - 卫星活动"""
    def __init__(self):
        self.mode = ""  # A=自动选择2D/3D，M=手动强制2D/3D
        self.fix_type = "1"  # 1=无定位，2=2D定位，3=3D定位
        self.satellites = []
        self.pdop = 0.0  # 位置精度因子
        self.hdop = 0.0  # 水平精度因子
        self.vdop = 0.0  # 垂直精度因子


class NMEAGSVMessage:
    """GSV消息 - 可见卫星"""
    def __init__(self):
        self.total_msgs = 0
        self.msg_num = 0
        self.total_sats = 0
        self.satellites = []  # 列表，每个元素是一个卫星字典
