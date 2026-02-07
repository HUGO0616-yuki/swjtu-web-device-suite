"""
缓冲区管理模块 - 提供数据缓冲和批量处理功能
"""

import time
import logging
import threading
from typing import Dict, List, Any
from collections import defaultdict

class BufferManager:
    """缓冲区管理器类，用于管理GNSS数据的缓冲和批量处理"""
    
    def __init__(self, config=None):
        """
        初始化缓冲管理器
        
        Args:
            config: 配置字典，包含以下键：
                - max_buffer_size: 每个源的最大缓冲区大小
                - flush_interval: 刷新间隔（秒）
                - batch_size: 批处理大小
                - queue_size: 队列大小
        """
        config = config or {}
        self.max_buffer_size = config.get('max_buffer_size', 1000)
        self.flush_interval = config.get('flush_interval', 5)
        self.batch_size = config.get('batch_size', 100)
        self.queue_size = config.get('queue_size', 5000)
        
        # 为每个数据源维护独立的缓冲区
        self.buffer = defaultdict(list)
        self.last_flush_time = defaultdict(float)
        
        # 设置日志
        self.logger = logging.getLogger("BufferManager")
        
        # 锁，保证线程安全
        self.buffer_lock = threading.RLock()
        
        # 缓冲区状态
        self.stats = {
            "total_added": 0,
            "total_flushed": 0,
            "buffer_full_count": 0,
            "flush_count": {}
        }

    def add_data(self, source_id: str, data: Dict[str, Any]) -> bool:
        """
        添加数据到缓冲区
        
        Args:
            source_id: 数据源ID
            data: 要添加的数据
            
        Returns:
            bool: 如果缓冲区已满需要刷新则返回True
        """
        try:
            with self.buffer_lock:
                if len(self.buffer[source_id]) >= self.max_buffer_size:
                    self.logger.warning(f"缓冲区已满，数据源: {source_id}")
                    self.stats["buffer_full_count"] += 1
                    return True
                    
                self.buffer[source_id].append(data)
                self.stats["total_added"] += 1
                return len(self.buffer[source_id]) >= self.max_buffer_size
                
        except Exception as e:
            self.logger.error(f"向缓冲区添加数据时出错，数据源: {source_id}: {str(e)}")
            return False

    def should_flush(self, source_id: str) -> bool:
        """
        检查是否应该刷新缓冲区
        
        Args:
            source_id: 数据源ID
            
        Returns:
            bool: 如果应该刷新则返回True
        """
        with self.buffer_lock:
            current_time = time.time()
            buffer_size = len(self.buffer[source_id])
            
            # 检查缓冲区大小或时间间隔
            if buffer_size >= self.batch_size:
                return True
                
            if current_time - self.last_flush_time[source_id] >= self.flush_interval and buffer_size > 0:
                return True
                
            return False

    def get_buffer_data(self, source_id: str) -> List[Dict[str, Any]]:
        """
        获取并清空指定数据源的缓冲区数据
        
        Args:
            source_id: 数据源ID
            
        Returns:
            List[Dict]: 缓冲区中的数据列表
        """
        try:
            with self.buffer_lock:
                data = self.buffer[source_id].copy()
                data_count = len(data)
                self.buffer[source_id].clear()
                self.last_flush_time[source_id] = time.time()
                self.stats["total_flushed"] += data_count
                
                # 记录刷新计数
                if source_id not in self.stats["flush_count"]:
                    self.stats["flush_count"][source_id] = 0
                self.stats["flush_count"][source_id] += 1
                
                return data
        except Exception as e:
            self.logger.error(f"获取缓冲区数据时出错，数据源: {source_id}: {str(e)}")
            return []

    def clear_buffer(self, source_id: str = None):
        """
        清空缓冲区
        
        Args:
            source_id: 数据源ID，如果为None则清空所有缓冲区
        """
        try:
            with self.buffer_lock:
                if source_id:
                    self.buffer[source_id].clear()
                    self.last_flush_time[source_id] = time.time()
                else:
                    self.buffer.clear()
                    self.last_flush_time.clear()
                    
        except Exception as e:
            self.logger.error(f"清空缓冲区时出错: {str(e)}")

    def get_buffer_size(self, source_id: str) -> int:
        """
        获取指定数据源的缓冲区大小
        
        Args:
            source_id: 数据源ID
            
        Returns:
            int: 缓冲区中的数据数量
        """
        with self.buffer_lock:
            return len(self.buffer[source_id])
            
    def get_all_buffer_sizes(self) -> Dict[str, int]:
        """
        获取所有数据源的缓冲区大小
        
        Returns:
            Dict[str, int]: 数据源ID到缓冲区大小的映射
        """
        with self.buffer_lock:
            return {source_id: len(data) for source_id, data in self.buffer.items()}
            
    def get_stats(self) -> Dict[str, Any]:
        """
        获取缓冲区统计信息
        
        Returns:
            Dict: 统计信息
        """
        with self.buffer_lock:
            stats = self.stats.copy()
            stats["current_buffer_sizes"] = self.get_all_buffer_sizes()
            return stats
