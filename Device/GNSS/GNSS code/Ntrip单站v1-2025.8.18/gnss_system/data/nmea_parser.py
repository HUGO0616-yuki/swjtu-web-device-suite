"""
NMEA解析器 - 处理NMEA格式数据
负责解析NMEA语句并验证其校验和
"""

import logging
import pynmea2
from typing import Optional, Dict, Any, Union, List, Tuple

class NMEAParser:
    """NMEA数据解析器类"""
    
    def __init__(self):
        """初始化NMEA解析器"""
        self.logger = logging.getLogger("NMEAParser")
        
        # 统计信息
        self.stats = {
            'sentences_processed': 0,
            'valid_sentences': 0,
            'invalid_sentences': 0,
            'checksum_errors': 0,
            'parse_errors': 0
        }
    
    def parse(self, nmea_str: Union[str, bytes]) -> Optional[pynmea2.NMEASentence]:
        """
        解析NMEA语句
        
        Args:
            nmea_str: NMEA语句字符串或二进制数据
            
        Returns:
            pynmea2.NMEASentence: 解析后的NMEA语句对象，如果解析失败则返回None
        """
        self.stats['sentences_processed'] += 1
        
        try:
            # 如果是二进制数据，转换为字符串
            if isinstance(nmea_str, bytes):
                nmea_str = nmea_str.decode('ascii', errors='replace')
                
            # 移除两端空白字符
            nmea_str = nmea_str.strip()
            
            # 检查是否为有效的NMEA语句
            if not nmea_str.startswith('$') and not nmea_str.startswith('!'):
                self.stats['invalid_sentences'] += 1
                return None
                
            # 验证校验和
            if not self.verify_checksum(nmea_str):
                self.stats['checksum_errors'] += 1
                return None
                
            # 解析语句
            sentence = pynmea2.parse(nmea_str)
            self.stats['valid_sentences'] += 1
            return sentence
            
        except pynmea2.ParseError as e:
            self.stats['parse_errors'] += 1
            self.logger.warning(f"NMEA解析错误: {str(e)}, 数据: {nmea_str}")
            return None
            
        except UnicodeDecodeError as e:
            self.stats['parse_errors'] += 1
            self.logger.warning(f"NMEA解码错误: {str(e)}")
            return None
            
        except Exception as e:
            self.stats['parse_errors'] += 1
            self.logger.error(f"NMEA解析未知错误: {str(e)}")
            return None
    
    def calculate_checksum(self, nmea_str: str) -> str:
        """
        计算NMEA语句的校验和
        
        Args:
            nmea_str: NMEA语句字符串（不含校验和部分）
            
        Returns:
            str: 两位十六进制校验和
        """
        # 去掉开头的$或!，以及末尾可能的校验和部分
        if nmea_str.startswith('$') or nmea_str.startswith('!'):
            nmea_str = nmea_str[1:]
            
        # 如果有校验和部分，去掉
        if '*' in nmea_str:
            nmea_str = nmea_str.split('*')[0]
            
        # 计算异或校验和
        checksum = 0
        for c in nmea_str:
            checksum ^= ord(c)
            
        # 转换为两位十六进制字符串
        return '{:02X}'.format(checksum)
    
    def verify_checksum(self, nmea_str: str) -> bool:
        """
        验证NMEA语句的校验和
        
        Args:
            nmea_str: 完整的NMEA语句字符串（包含校验和部分）
            
        Returns:
            bool: 校验和是否正确
        """
        # 检查是否包含校验和部分
        if '*' not in nmea_str:
            return False
            
        try:
            # 分离语句和校验和
            sentence, checksum = nmea_str.split('*')
            
            # 确保校验和是两位十六进制
            if len(checksum) < 2:
                return False
                
            checksum = checksum[:2].upper()  # 只取前两位
            
            # 计算校验和
            calculated = self.calculate_checksum(sentence)
            
            # 比较校验和
            return calculated == checksum
            
        except Exception as e:
            self.logger.error(f"校验和验证错误: {str(e)}")
            return False
    
    def add_checksum(self, nmea_str: str) -> str:
        """
        为NMEA语句添加校验和
        
        Args:
            nmea_str: NMEA语句字符串（不含校验和部分）
            
        Returns:
            str: 添加校验和后的完整NMEA语句
        """
        # 如果已经有校验和，先移除
        if '*' in nmea_str:
            nmea_str = nmea_str.split('*')[0]
            
        # 计算校验和
        checksum = self.calculate_checksum(nmea_str)
        
        # 添加校验和
        return f"{nmea_str}*{checksum}"
    
    def is_valid_sentence(self, nmea_str: str) -> bool:
        """
        检查是否为有效的NMEA语句
        
        Args:
            nmea_str: NMEA语句字符串
            
        Returns:
            bool: 是否为有效的NMEA语句
        """
        # 检查是否以$或!开头
        if not nmea_str.startswith('$') and not nmea_str.startswith('!'):
            return False
            
        # 检查是否包含校验和
        if '*' not in nmea_str:
            return False
            
        # 验证校验和
        return self.verify_checksum(nmea_str)
    
    def get_sentence_type(self, nmea_str: str) -> Optional[str]:
        """
        获取NMEA语句类型
        
        Args:
            nmea_str: NMEA语句字符串
            
        Returns:
            str: NMEA语句类型，如果解析失败则返回None
        """
        try:
            # 移除开头的$或!
            if nmea_str.startswith('$') or nmea_str.startswith('!'):
                nmea_str = nmea_str[1:]
                
            # 分离语句和校验和
            if '*' in nmea_str:
                nmea_str = nmea_str.split('*')[0]
                
            # 获取语句类型
            parts = nmea_str.split(',')
            if parts:
                return parts[0]
            
            return None
            
        except Exception:
            return None
    
    def get_stats(self) -> Dict[str, int]:
        """
        获取统计信息
        
        Returns:
            dict: 统计信息
        """
        return self.stats.copy()