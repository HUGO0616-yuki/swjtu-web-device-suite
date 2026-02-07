"""
RTCM数据处理模块
用于从混合数据流中提取和处理RTCM3格式的差分修正数据
"""
import logging
import struct
import base64
import datetime
import json

# 导入配置
try:
    from Config_Base import RTCM_CONFIG
except ImportError:
    # 如果无法导入配置，使用默认值
    RTCM_CONFIG = {
        "valid_types": [1006, 1033, 1074, 1084, 1094, 1124],  # 有效的RTCM消息类型列表
        "header_byte": 0xD3,      # RTCM3标准消息头
        "max_buffer_size": 8192,  # 增大最大缓冲区大小 (8KB)
        "min_message_size": 6,    # 最小消息大小 (头3字节+校验3字节)
        "max_message_size": 1023, # 单条消息最大长度
        "validate_crc": True,     # 启用CRC校验
        "strict_mode": True,      # 启用严格模式，确保每条消息完整
        "batch_size": 1,          # 每次发布的RTCM消息数量 (1=单独发布每条消息)
        "crc_check_level": 2      # CRC校验级别: 0=无校验，1=仅长度校验，2=完整CRC24Q校验
    }

# RTCM3常量定义
RTCM3_HEADER_BYTE = RTCM_CONFIG.get("header_byte", 0xD3)  # RTCM3消息头标识符
RTCM3_MIN_LENGTH = RTCM_CONFIG.get("min_message_size", 6)  # RTCM消息最小长度(头3字节 + 校验3字节)
RTCM3_MAX_LENGTH = RTCM_CONFIG.get("max_message_size", 1023)  # 标准RTCM3消息最大长度

# 有效的RTCM3消息类型列表
VALID_RTCM_TYPES = RTCM_CONFIG.get("valid_types", [
    1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009, 1010, 1011, 1012, 
    1019, 1020, 1033, 1042, 1044, 1045, 1046, 1230
])

class RTCMProcessor:
    """RTCM数据处理器"""
    
    def __init__(self, logger=None):
        """初始化RTCM处理器"""
        self.logger = logger or logging.getLogger("rtcm_processor")
        self.buffer = bytearray()
        self.max_buffer_size = RTCM_CONFIG.get("max_buffer_size", 16384)  # 从配置读取缓冲区大小
        
        # RTCM消息统计
        self.stats = {
            "total_bytes": 0,
            "total_messages": 0,
            "valid_messages": 0,
            "invalid_messages": 0,
            "message_types": {},
            "last_update": datetime.datetime.now()
        }
        
        # 配置项
        self.strict_mode = RTCM_CONFIG.get("strict_mode", True)
        self.validate_crc = RTCM_CONFIG.get("validate_crc", True)
        self.crc_check_level = RTCM_CONFIG.get("crc_check_level", 2)
        
        self.logger.info(f"RTCM处理器已初始化，缓冲区大小: {self.max_buffer_size}字节，CRC校验级别: {self.crc_check_level}，严格模式: {self.strict_mode}")
    
    def add_data(self, data):
        """
        添加数据到RTCM处理器
        返回提取的RTCM消息列表
        """
        if not data:
            return []
            
        # 确保数据是字节形式
        if isinstance(data, str):
            try:
                data = data.encode('ascii', errors='replace')
            except Exception as e:
                self.logger.error(f"数据编码错误: {e}")
                return []
                
        # 将数据添加到缓冲区
        self.buffer.extend(data)
        self.stats["total_bytes"] += len(data)
        
        # 提取RTCM消息
        return self._extract_rtcm_messages()
    
    def _extract_rtcm_messages(self):
        """从缓冲区提取完整的RTCM消息"""
        extracted = []
        
        # 检查缓冲区大小，如果过大则清理
        if len(self.buffer) > self.max_buffer_size:
            self.logger.warning(f"RTCM缓冲区过大 ({len(self.buffer)} 字节)，清理")
            # 查找下一个RTCM头
            start_idx = self.buffer.find(bytes([RTCM3_HEADER_BYTE]))
            if start_idx > 0:
                self.buffer = self.buffer[start_idx:]
            else:
                self.buffer = bytearray()  # 如果没有找到头，清空
            return []
        
        # 优先查找第一个RTCM头
        start_idx = self.buffer.find(bytes([RTCM3_HEADER_BYTE]))
        if start_idx == -1:
            # 如果没有找到RTCM头，清空缓冲区
            self.buffer.clear()
            return []
            
        # 如果RTCM头不在开始位置，清除头之前的数据
        if start_idx > 0:
            self.buffer = self.buffer[start_idx:]
            start_idx = 0
        
        # 确保有足够的字节用于长度解析
        if len(self.buffer) < 3:
            return []  # 数据不足，等待更多数据
            
        try:
            # RTCM3消息长度存储在第2和第3个字节
            msg_length = ((self.buffer[1] & 0x03) << 8) | self.buffer[2]
            
            # 检查长度是否合理 - 使用更宽松的最大长度限制
            max_allowed_length = RTCM_CONFIG.get("max_message_size", RTCM3_MAX_LENGTH)
            if msg_length < 0 or msg_length > max_allowed_length:
                # 长度不合理，丢弃当前头部字节，继续寻找下一个头
                if not self.strict_mode:
                    # 在非严格模式下，记录但继续尝试处理
                    self.logger.debug(f"RTCM消息长度异常 ({msg_length})，但在非严格模式下继续处理")
                    # 使用最大允许长度作为估计长度
                    msg_length = min(msg_length, max_allowed_length)
                else:
                    self.buffer = self.buffer[1:]
                    return self._extract_rtcm_messages()
                
            # 计算完整消息长度 = 头部(3字节) + 消息体(msg_length字节) + CRC(3字节)
            total_length = 3 + msg_length + 3
            
            # 检查是否有完整的消息
            if len(self.buffer) >= total_length:
                # 提取消息
                rtcm_msg = bytes(self.buffer[:total_length])
                
                # 验证CRC校验和
                crc_valid = self._validate_crc(rtcm_msg)
                # 提取消息类型
                msg_type = self._get_message_type(rtcm_msg)
                
                # 检查消息类型是否有效或是否允许所有类型通过
                pass_all_types = RTCM_CONFIG.get("pass_all_types", False)
                type_valid = msg_type in VALID_RTCM_TYPES or pass_all_types
                
                if crc_valid and (type_valid or not self.strict_mode):
                    # 添加到结果列表
                    extracted.append({
                        "data": rtcm_msg,
                        "type": msg_type,
                        "length": total_length
                    })
                    
                    # 更新统计信息
                    self.stats["total_messages"] += 1
                    self.stats["valid_messages"] += 1
                    if msg_type not in self.stats["message_types"]:
                        self.stats["message_types"][msg_type] = 0
                    self.stats["message_types"][msg_type] += 1
                    
                    # 从缓冲区移除已处理的消息
                    self.buffer = self.buffer[total_length:]
                    
                    # 记录处理情况
                    if not type_valid:
                        self.logger.debug(f"发现未知RTCM消息类型 {msg_type}，在非严格模式下仍处理")
                    
                    # 递归调用，继续提取下一条消息
                    more_messages = self._extract_rtcm_messages()
                    if more_messages:
                        extracted.extend(more_messages)
                else:
                    # CRC无效或消息类型无效
                    if not crc_valid:
                        self.stats["invalid_messages"] += 1
                        self.logger.debug(f"RTCM消息CRC校验失败，类型={msg_type}")
                    elif not type_valid:
                        self.stats["invalid_messages"] += 1
                        self.logger.debug(f"无效的RTCM消息类型: {msg_type}")
                    
                    # 在非严格模式下，如果设置了skip_crc_errors，仍然可以处理
                    if not self.strict_mode and RTCM_CONFIG.get("skip_crc_errors", False):
                        self.logger.debug(f"在非严格模式下继续处理无效RTCM消息，类型={msg_type}")
                        extracted.append({
                            "data": rtcm_msg,
                            "type": msg_type,
                            "length": total_length
                        })
                        self.buffer = self.buffer[total_length:]
                    else:
                        # 丢弃当前头部字节，继续寻找
                        self.buffer = self.buffer[1:]
                    
                    # 继续处理
                    more_messages = self._extract_rtcm_messages()
                    if more_messages:
                        extracted.extend(more_messages)
            # 如果消息不完整，等待更多数据
                
        except Exception as e:
            self.logger.error(f"提取RTCM消息时出错: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            # 发生错误，丢弃当前头部字节
            if len(self.buffer) > 1:
                self.buffer = self.buffer[1:]
            else:
                self.buffer.clear()
                
        return extracted
    
    def _validate_crc(self, rtcm_msg):
        """验证RTCM消息的CRC校验和"""
        if len(rtcm_msg) < RTCM3_MIN_LENGTH:
            return False
            
        # 如果设置了跳过CRC错误，直接返回True
        if RTCM_CONFIG.get("skip_crc_errors", False):
            return True
            
        # 如果CRC校验级别为0，直接返回True
        if self.crc_check_level == 0:
            return True
            
        # 如果CRC校验级别为1，只检查长度
        if self.crc_check_level == 1:
            # 检查消息长度字段
            try:
                msg_length = ((rtcm_msg[1] & 0x03) << 8) | rtcm_msg[2]
                total_length = 3 + msg_length + 3
                # 长度匹配即视为有效
                return len(rtcm_msg) == total_length
            except Exception:
                return False
                
        # CRC校验级别为2，执行完整的CRC24Q校验
        try:
            # 实现完整的CRC24Q校验，RTCM3使用CRC24Q
            crc = 0
            data = rtcm_msg[:-3]  # 除去最后3个CRC字节的数据
            expected_crc = (rtcm_msg[-3] << 16) | (rtcm_msg[-2] << 8) | rtcm_msg[-1]
            
            # CRC24Q多项式
            POLY = 0x1864CFB
            
            # 计算CRC
            for byte in data:
                crc ^= (byte << 16)
                for _ in range(8):
                    crc <<= 1
                    if crc & 0x1000000:
                        crc ^= POLY
                        
            crc &= 0xFFFFFF  # 保留24位
            
            # 比较计算的CRC和消息中的CRC
            if crc != expected_crc:
                self.logger.debug(f"CRC校验失败: 计算={crc:06x}, 期望={expected_crc:06x}")
                # 即使失败，如果设置了skip_crc_errors，也返回True
                return RTCM_CONFIG.get("skip_crc_errors", False)
                
            return True
            
        except Exception as e:
            self.logger.error(f"CRC校验计算出错: {e}")
            # 出错时，根据配置决定是否跳过CRC错误
            return RTCM_CONFIG.get("skip_crc_errors", False)
    
    def _get_message_type(self, rtcm_msg):
        """提取RTCM消息类型"""
        try:
            if len(rtcm_msg) >= 6:  # 至少需要6个字节才能获取类型
                # RTCM3消息类型在字节4-5中
                return ((rtcm_msg[3] & 0xFC) >> 2) | ((rtcm_msg[4] & 0xF0) >> 4)
            return 0
        except Exception as e:
            self.logger.error(f"提取消息类型错误: {e}")
            return 0
    
    def get_stats(self):
        """获取RTCM处理统计信息"""
        # 更新时间差
        now = datetime.datetime.now()
        time_diff = (now - self.stats["last_update"]).total_seconds()
        self.stats["last_update"] = now
        
        # 计算数据率
        if time_diff > 0:
            bytes_per_second = self.stats["total_bytes"] / time_diff
            self.stats["bytes_per_second"] = round(bytes_per_second, 1)
        else:
            self.stats["bytes_per_second"] = 0
            
        return self.stats
    
    def reset_stats(self):
        """重置统计信息"""
        self.stats = {
            "total_bytes": 0,
            "total_messages": 0,
            "message_types": {},
            "last_update": datetime.datetime.now(),
            "bytes_per_second": 0
        }
    
    def format_rtcm_for_mqtt(self, rtcm_data):
        """
        将RTCM消息格式化为MQTT发送格式
        直接返回原始RTCM数据，不做任何转换
        """
        # 确保返回的是字节类型而非bytearray
        if isinstance(rtcm_data, bytearray):
            return bytes(rtcm_data)
        elif isinstance(rtcm_data, bytes):
            return rtcm_data
        else:
            self.logger.warning(f"RTCM数据类型不是bytes或bytearray: {type(rtcm_data)}")
            # 尝试转换为字节
            try:
                return bytes(rtcm_data)
            except:
                return b''  # 返回空字节作为fallback
    
    def clear_buffer(self):
        """清空缓冲区"""
        self.buffer.clear()
