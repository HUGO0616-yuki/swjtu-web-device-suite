"""
数据缓冲管理器
用于管理GNSS数据的缓冲和批量处理
"""
import time
import logging
from typing import Dict, List, Any, Optional
from collections import defaultdict
import serial

class BufferManager:
    def __init__(self, config: Dict[str, Any]):
        """
        初始化缓冲管理器
        
        Args:
            config: 配置字典，包含以下键：
                - max_buffer_size: 每个rover的最大缓冲区大小
                - flush_interval: 刷新间隔（秒）
                - batch_size: 批处理大小
                - queue_size: 队列大小
        """
        self.max_buffer_size = config.get('max_buffer_size', 1000)
        self.flush_interval = config.get('flush_interval', 5)
        self.batch_size = config.get('batch_size', 100)
        self.queue_size = config.get('queue_size', 5000)
        
        # 为每个rover维护独立的缓冲区
        self.buffer = defaultdict(list)
        self.last_flush_time = defaultdict(float)
        
        # 设置日志
        self.logger = logging.getLogger(__name__)

    def add_data(self, rover_id: str, data: Dict[str, Any]) -> bool:
        """
        添加数据到缓冲区
        
        Args:
            rover_id: 移动站ID
            data: 要添加的数据
            
        Returns:
            bool: 如果缓冲区已满需要刷新则返回True
        """
        try:
            if len(self.buffer[rover_id]) >= self.max_buffer_size:
                self.logger.warning(f"Buffer full for rover {rover_id}")
                return True
                
            self.buffer[rover_id].append(data)
            return len(self.buffer[rover_id]) >= self.max_buffer_size
            
        except Exception as e:
            self.logger.error(f"Error adding data to buffer for rover {rover_id}: {e}")
            return False

    def _should_flush(self, rover_id: str) -> bool:
        """
        检查是否应该刷新缓冲区
        
        Args:
            rover_id: 移动站ID
            
        Returns:
            bool: 如果应该刷新则返回True
        """
        current_time = time.time()
        buffer_size = len(self.buffer[rover_id])
        
        # 检查缓冲区大小或时间间隔
        if buffer_size >= self.batch_size:
            return True
            
        if current_time - self.last_flush_time[rover_id] >= self.flush_interval:
            return True
            
        return False

    def get_buffer_data(self, rover_id: str) -> List[Dict[str, Any]]:
        """
        获取并清空指定rover的缓冲区数据
        
        Args:
            rover_id: 移动站ID
            
        Returns:
            List[Dict]: 缓冲区中的数据列表
        """
        try:
            data = self.buffer[rover_id].copy()
            self.buffer[rover_id].clear()
            self.last_flush_time[rover_id] = time.time()
            return data
        except Exception as e:
            self.logger.error(f"Error getting buffer data for rover {rover_id}: {e}")
            return []

    def clear_buffer(self, rover_id: str = None):
        """
        清空缓冲区
        
        Args:
            rover_id: 移动站ID，如果为None则清空所有缓冲区
        """
        try:
            if rover_id:
                self.buffer[rover_id].clear()
            else:
                self.buffer.clear()
        except Exception as e:
            self.logger.error(f"Error clearing buffer: {e}")

    def get_buffer_size(self, rover_id: str) -> int:
        """
        获取指定rover的缓冲区大小
        
        Args:
            rover_id: 移动站ID
            
        Returns:
            int: 缓冲区中的数据数量
        """
        return len(self.buffer[rover_id]) 

class SerialBufferManager:
    """串口缓冲区管理器，用于高效读取和处理串口数据"""
    
    def __init__(self, serial_port, buffer_size=4096, logger=None):
        """
        初始化串口缓冲区管理器
        
        Args:
            serial_port: 已打开的串口对象
            buffer_size: 缓冲区大小
            logger: 日志记录器
        """
        self.serial = serial_port
        self.buffer = bytearray()
        self.buffer_size = buffer_size
        self.logger = logger or logging.getLogger("SerialBuffer")
        
    def read_data(self) -> bytes:
        """
        从串口读取数据并返回
        
        Returns:
            bytes: 读取到的数据
        """
        try:
            # 检查串口是否打开
            if not self.serial.is_open:
                return b''
                
            # 检查是否有数据可读
            if self.serial.in_waiting > 0:
                # 读取所有可用数据
                data = self.serial.read(self.serial.in_waiting)
                
                # 将数据添加到缓冲区
                self.buffer.extend(data)
                
                # 如果缓冲区过大，截断
                if len(self.buffer) > self.buffer_size:
                    self.buffer = self.buffer[-self.buffer_size:]
                
                # 返回读取到的数据
                return data
            else:
                return b''
        except Exception as e:
            if self.logger:
                self.logger.error(f"读取串口数据时出错: {str(e)}")
            return b''
    
    def get_buffer(self) -> bytes:
        """
        获取当前缓冲区内容
        
        Returns:
            bytes: 缓冲区内容
        """
        return bytes(self.buffer)
    
    def clear_buffer(self):
        """清空缓冲区"""
        self.buffer.clear() 