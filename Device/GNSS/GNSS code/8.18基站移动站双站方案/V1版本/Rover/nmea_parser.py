#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
改进版NMEA数据解析器
用于处理高频率采集的GNSS数据并提供更强大的容错能力
"""

import logging
import re
import pynmea2
from typing import Dict, Any, Tuple, Optional, List

class NMEAParser:
    """增强型NMEA解析器，提供更好的数据处理能力和错误恢复机制"""
    
    def __init__(self, logger=None):
        """初始化解析器
        
        Args:
            logger: 日志记录器，如果为None则创建新的
        """
        self.logger = logger or logging.getLogger("nmea_parser")
        
        # 缓存不完整的NMEA消息
        self.buffer = bytearray()
        
        # NMEA语句的正则表达式模式
        self.nmea_pattern = re.compile(rb'\$(GP|GN|GL|GA|GB|BD)([A-Z]{3}).*\*[0-9A-F]{2}\r\n')
        
        # 数据修复统计
        self.repair_attempts = 0
        self.repair_success = 0
        self.last_complete_nmea = {}  # 按消息类型存储最后一条完整的消息
        
        # NMEA消息长度字典
        self.nmea_fields = {
            'GGA': 15,  # $GPGGA 消息应有15个字段(含校验和)
            'RMC': 13,  # $GPRMC 消息应有13个字段
            'GSV': 0,   # 可变长度
            'GSA': 18,  # $GPGSA 消息应有18个字段
            'GLL': 8,   # $GPGLL 消息应有8个字段
            'VTG': 10   # $GPVTG 消息应有10个字段
        }
    
    def add_data(self, data: bytes) -> List[Tuple[str, Any]]:
        """添加新数据并解析完整的NMEA语句
        
        Args:
            data: 接收到的原始数据
            
        Returns:
            list: 解析后的NMEA消息列表，每项为(消息类型, 消息对象)元组
        """
        # 添加数据到缓冲区
        self.buffer.extend(data)
        
        # 提取并解析完整的NMEA语句
        results = []
        messages = self._extract_messages()
        
        for msg in messages:
            try:
                # 清理和修复NMEA数据
                cleaned_msg = self._clean_nmea_data(msg)
                
                # 验证校验和
                if not self._verify_checksum(cleaned_msg):
                    # 尝试修复校验和
                    cleaned_msg = self._fix_checksum(cleaned_msg)
                
                # 解析NMEA消息
                parsed = self._parse_nmea(cleaned_msg)
                if parsed:
                    msg_type, nmea_obj = parsed
                    results.append((msg_type, nmea_obj))
                    
                    # 保存最后一条完整的消息
                    if msg_type in ["GGA", "RMC", "GSA", "GSV", "GLL", "VTG"]:
                        self.last_complete_nmea[msg_type] = (cleaned_msg, nmea_obj)
                        
            except Exception as e:
                self.logger.debug(f"解析NMEA消息失败: {e}, raw={msg}")
        
        return results
    
    def _extract_messages(self) -> List[bytes]:
        """从缓冲区提取完整的NMEA消息
        
        Returns:
            list: 完整NMEA消息列表
        """
        messages = []
        
        # 查找所有'$'字符的位置
        dollar_positions = []
        for i, byte in enumerate(self.buffer):
            if byte == ord(b'$'[0]):
                dollar_positions.append(i)
        
        if not dollar_positions:
            return messages
        
        # 处理每个可能的NMEA消息
        for i in range(len(dollar_positions)):
            start = dollar_positions[i]
            
            # 确定消息结束位置
            end = None
            for j in range(start, len(self.buffer) - 1):
                if self.buffer[j] == ord(b'\r'[0]) and self.buffer[j + 1] == ord(b'\n'[0]):
                    end = j + 2
                    break
            
            if end is not None:
                # 提取完整消息
                message = bytes(self.buffer[start:end])
                messages.append(message)
                
                # 如果这是最后一个 $ 字符，移除所有处理过的数据
                if i == len(dollar_positions) - 1:
                    del self.buffer[:end]
                    break
        
        # 限制缓冲区大小，防止内存泄漏
        if len(self.buffer) > 8192:  # 8KB限制
            # 如果仍有dollar_positions且缓冲区太大，保留最后一个$之后的数据
            if dollar_positions:
                last_pos = dollar_positions[-1]
                self.buffer = self.buffer[last_pos:]
            else:
                # 没有找到 $，清空缓冲区
                self.buffer.clear()
        
        return messages
    
    def _clean_nmea_data(self, nmea: bytes) -> str:
        """清理和修复NMEA数据
        
        Args:
            nmea: 原始NMEA数据
            
        Returns:
            str: 清理后的NMEA字符串
        """
        try:
            # 转换为字符串
            nmea_str = nmea.decode('ascii', errors='replace')
            
            # 移除不可打印字符
            nmea_str = ''.join(c for c in nmea_str if c.isprintable() or c in '\r\n')
            
            # 修复多个逗号的问题
            nmea_str = re.sub(r',,+', ',', nmea_str)
            
            # 确保消息以$开头
            if not nmea_str.startswith('$'):
                return nmea_str
            
            # 分割消息成组件
            parts = nmea_str.strip().split('*')
            if len(parts) != 2:
                # 没有校验和，添加占位符
                nmea_str = f"{nmea_str.strip().split('*')[0]}*00\r\n"
                return nmea_str
            
            # 确保行尾正确
            if not nmea_str.endswith('\r\n'):
                nmea_str = f"{nmea_str.rstrip()}\r\n"
            
            # 特殊处理GGA消息
            if re.match(r'^\$(GP|GN|GL)GGA', nmea_str):
                nmea_str = self._fix_gga_message(nmea_str)
                
            return nmea_str
            
        except Exception as e:
            self.logger.error(f"清理NMEA数据时出错: {e}")
            # 转换为字符串并返回
            return nmea.decode('ascii', errors='ignore')
    
    def _verify_checksum(self, nmea: str) -> bool:
        """验证NMEA消息的校验和
        
        Args:
            nmea: NMEA消息字符串
            
        Returns:
            bool: 校验和是否正确
        """
        try:
            # 检查是否有校验和
            if '*' not in nmea:
                return False
                
            # 分离数据和校验和
            checksum_index = nmea.rfind('*')
            if checksum_index == -1 or checksum_index + 3 > len(nmea):
                return False
                
            data = nmea[1:checksum_index]  # 不包含开头的$和结尾的*
            checksum = nmea[checksum_index+1:checksum_index+3]
            
            # 计算校验和（异或所有字符）
            calculated_checksum = 0
            for char in data:
                calculated_checksum ^= ord(char)
                
            # 转换为十六进制并比较
            calculated_hex = format(calculated_checksum, '02X')
            return calculated_hex.upper() == checksum.upper()
            
        except Exception as e:
            self.logger.debug(f"校验和验证出错: {e}")
            return False
    
    def _fix_checksum(self, nmea: str) -> str:
        """修复NMEA消息的校验和
        
        Args:
            nmea: NMEA消息字符串
            
        Returns:
            str: 修复校验和后的NMEA字符串
        """
        try:
            # 查找消息体和校验和部分
            parts = nmea.strip().split('*')
            if len(parts) < 1:
                return nmea
                
            message_body = parts[0]
            
            # 确保消息体以$开头
            if not message_body.startswith('$'):
                return nmea
                
            # 计算正确的校验和
            data = message_body[1:]  # 移除$
            calculated_checksum = 0
            for char in data:
                calculated_checksum ^= ord(char)
                
            # 格式化校验和为两位十六进制
            checksum_hex = format(calculated_checksum, '02X').upper()
            
            # 构建修复后的消息
            fixed_nmea = f"{message_body}*{checksum_hex}\r\n"
            
            self.repair_attempts += 1
            self.repair_success += 1
            
            return fixed_nmea
            
        except Exception as e:
            self.logger.error(f"修复校验和时出错: {e}")
            return nmea
    
    def _fix_gga_message(self, nmea: str) -> str:
        """修复GGA消息格式
        
        Args:
            nmea: GGA消息字符串
            
        Returns:
            str: 修复后的GGA消息字符串
        """
        try:
            self.repair_attempts += 1
            
            # 提取消息类型
            match = re.match(r'^\$(GP|GN|GL|GA)GGA', nmea)
            if not match:
                return nmea
            
            prefix = match.group(0)  # 例如 $GPGGA 或 $GNGGA
            
            # 分离消息体和校验和
            parts = nmea.split('*')
            message_body = parts[0]
            
            # 分割字段
            fields = message_body.split(',')
            
            # 检查字段数量是否正确
            expected_fields = self.nmea_fields.get('GGA', 15)
            if len(fields) < expected_fields:
                # 字段不足，尝试补全
                self.logger.debug(f"GGA消息字段不足({len(fields)}/{expected_fields})，尝试修复")
                
                # 确保至少有基本的消息类型字段
                if len(fields) < 2:
                    return nmea
                
                # 使用之前成功解析的GGA消息作为模板
                if 'GGA' in self.last_complete_nmea:
                    template_msg, _ = self.last_complete_nmea['GGA']
                    template_fields = template_msg.split('*')[0].split(',')
                    
                    # 用当前消息的可用字段替换模板
                    for i in range(min(len(fields), len(template_fields))):
                        if fields[i]:  # 只替换非空字段
                            template_fields[i] = fields[i]
                    
                    # 创建修复的消息体
                    fixed_body = ','.join(template_fields)
                    
                    # 计算新校验和
                    fixed_nmea = self._fix_checksum(fixed_body)
                    
                    self.repair_success += 1
                    self.logger.debug("成功修复GGA消息")
                    return fixed_nmea
            
            # 如果只需要修复校验和
            return self._fix_checksum(nmea)
            
        except Exception as e:
            self.logger.error(f"修复GGA消息时出错: {e}")
            return nmea
    
    def _parse_nmea(self, nmea: str) -> Optional[Tuple[str, Any]]:
        """解析NMEA消息
        
        Args:
            nmea: NMEA消息字符串
            
        Returns:
            tuple: (消息类型, 解析后的消息对象) 或 None
        """
        try:
            # 提取消息类型
            match = re.match(r'^\$(GP|GN|GL|GA|GB|BD)([A-Z]{3})', nmea)
            if not match:
                return None
            
            msg_type = match.group(2)  # 例如 GGA, RMC, GSV 等
            
            # 使用pynmea2解析
            nmea_obj = pynmea2.parse(nmea, check=False)
            
            return msg_type, nmea_obj
            
        except Exception as e:
            self.logger.debug(f"解析NMEA消息时出错: {e}, raw={nmea}")
            return None
    
    def get_repair_stats(self) -> Dict[str, int]:
        """获取数据修复统计
        
        Returns:
            dict: 数据修复统计字典
        """
        return {
            "attempts": self.repair_attempts,
            "success": self.repair_success,
            "success_rate": round(self.repair_success / max(1, self.repair_attempts) * 100, 1)
        }
