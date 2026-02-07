"""
数据缓冲管理器
用于管理GNSS数据的缓冲和批量处理
"""
import time
import logging
from typing import Dict, List, Any
from collections import defaultdict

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
        self.max_buffer_size = config.get('max_buffer_size', 5000)  # 增加到5000
        self.flush_interval = config.get('flush_interval', 0.5)     # 减少到0.5秒
        self.batch_size = config.get('batch_size', 500)            # 增加到500
        self.queue_size = config.get('queue_size', 10000)          # 增加到10000
        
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