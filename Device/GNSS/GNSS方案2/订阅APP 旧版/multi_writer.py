"""
多线程文件写入管理器 - 用于管理多个数据流的并发写入
"""
import os
import csv
import logging
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional
from simple_file_writer import SimpleFileWriter

class MultiWriter:
    """多线程文件写入管理器类"""
    
    def __init__(self):
        """初始化多线程文件写入管理器"""
        # 设置日志
        self.logger = logging.getLogger("multi_writer")
        
        # 写入器字典，键为订阅者ID，值为SimpleFileWriter实例
        self.writers = {}
        self.writers_lock = threading.Lock()
        
        # 写入统计
        self.write_counts = {}
        self.error_counts = {}
        
        # 数据根目录
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_root_dir = os.path.join(self.base_dir, 'data')
        os.makedirs(self.data_root_dir, exist_ok=True)
        self.logger.info(f"默认数据根目录: {self.data_root_dir}")
        
    def set_data_root_dir(self, data_root_dir: str) -> bool:
        """
        设置数据根目录
        
        Args:
            data_root_dir: 数据根目录路径
            
        Returns:
            bool: 成功返回True，失败返回False
        """
        try:
            # 检查目录是否存在，不存在则创建
            if not os.path.exists(data_root_dir):
                os.makedirs(data_root_dir, exist_ok=True)
                
            # 检查目录是否可写
            test_file = os.path.join(data_root_dir, "test_write.tmp")
            try:
                with open(test_file, 'w') as f:
                    f.write("test")
                os.remove(test_file)
            except Exception as e:
                self.logger.error(f"数据根目录写入测试失败: {str(e)}")
                return False
                
            # 更新数据根目录
            self.data_root_dir = data_root_dir
            self.logger.info(f"数据根目录已更新: {self.data_root_dir}")
            
            # 重置所有写入器，使它们使用新的数据根目录
            with self.writers_lock:
                subscriber_ids = list(self.writers.keys())
                for subscriber_id in subscriber_ids:
                    # 保存旧写入器的状态
                    old_writer = self.writers[subscriber_id]
                    old_count = self.write_counts.get(subscriber_id, 0)
                    old_error = self.error_counts.get(subscriber_id, 0)
                    
                    # 创建新写入器
                    self.writers[subscriber_id] = self._create_writer(subscriber_id)
                    self.write_counts[subscriber_id] = old_count
                    self.error_counts[subscriber_id] = old_error
                    
                    self.logger.info(f"为订阅者 {subscriber_id} 重新创建写入器，使用新的数据根目录")
            
            return True
        except Exception as e:
            self.logger.error(f"设置数据根目录失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False
    
    def get_data_root_dir(self) -> str:
        """
        获取数据根目录
        
        Returns:
            str: 数据根目录路径
        """
        return self.data_root_dir
    
    def _create_writer(self, subscriber_id: str) -> SimpleFileWriter:
        """
        创建写入器
        
        Args:
            subscriber_id: 订阅者ID
            
        Returns:
            SimpleFileWriter: 写入器实例
        """
        # 创建自定义的SimpleFileWriter，使用指定的数据根目录
        writer = SimpleFileWriter(subscriber_id)
        
        # 修改writer的数据目录，使用我们的数据根目录
        writer.base_dir = os.path.dirname(os.path.abspath(__file__))
        writer.project_root = os.path.dirname(writer.base_dir)
        writer.data_dir = os.path.join(self.data_root_dir, subscriber_id)
        
        # 确保目录存在
        os.makedirs(writer.data_dir, exist_ok=True)
        
        return writer
    
    def get_writer(self, subscriber_id: str) -> SimpleFileWriter:
        """
        获取指定订阅者的写入器，如果不存在则创建
        
        Args:
            subscriber_id: 订阅者ID
            
        Returns:
            SimpleFileWriter: 写入器实例
        """
        with self.writers_lock:
            if subscriber_id not in self.writers:
                self.logger.info(f"为订阅者 {subscriber_id} 创建新的写入器")
                self.writers[subscriber_id] = self._create_writer(subscriber_id)
                self.write_counts[subscriber_id] = 0
                self.error_counts[subscriber_id] = 0
            return self.writers[subscriber_id]
    
    def write_data(self, subscriber_id: str, data: Dict[str, Any], fieldnames: List[str]) -> bool:
        """
        写入数据到指定订阅者的CSV文件
        
        Args:
            subscriber_id: 订阅者ID
            data: 要写入的数据字典
            fieldnames: 字段名列表
            
        Returns:
            bool: 成功返回True，失败返回False
        """
        try:
            # 获取写入器
            writer = self.get_writer(subscriber_id)
            
            # 写入数据
            result = writer.write_data(data, fieldnames)
            
            # 更新统计
            if result:
                with self.writers_lock:
                    self.write_counts[subscriber_id] = self.write_counts.get(subscriber_id, 0) + 1
            else:
                with self.writers_lock:
                    self.error_counts[subscriber_id] = self.error_counts.get(subscriber_id, 0) + 1
            
            return result
        except Exception as e:
            self.logger.error(f"写入数据到订阅者 {subscriber_id} 失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            with self.writers_lock:
                self.error_counts[subscriber_id] = self.error_counts.get(subscriber_id, 0) + 1
            return False
    
    def get_stats(self) -> Dict[str, Dict[str, Any]]:
        """
        获取写入统计信息
        
        Returns:
            Dict: 统计信息字典，键为订阅者ID，值为包含写入计数和错误计数的字典
        """
        with self.writers_lock:
            stats = {}
            for subscriber_id in self.writers:
                writer = self.writers[subscriber_id]
                current_file = writer.get_current_file()
                
                # 提取时间段信息
                time_segment = "未知"
                if current_file:
                    try:
                        # 文件名格式: subscriber_id_date_time-segment_timestamp.csv
                        # 例如: NTRIP1_20250820_06-12_162107.csv
                        filename = os.path.basename(current_file)
                        parts = filename.split('_')
                        if len(parts) >= 3:
                            time_segment = parts[2]  # 获取时间段部分
                    except Exception as e:
                        self.logger.error(f"解析文件名失败: {str(e)}")
                
                stats[subscriber_id] = {
                    'write_count': self.write_counts.get(subscriber_id, 0),
                    'error_count': self.error_counts.get(subscriber_id, 0),
                    'current_file': current_file,
                    'time_segment': time_segment,
                    'data_dir': writer.data_dir
                }
            return stats
    
    def get_current_file(self, subscriber_id: str) -> Optional[str]:
        """
        获取指定订阅者的当前文件路径
        
        Args:
            subscriber_id: 订阅者ID
            
        Returns:
            str: 文件路径，如果不存在则返回None
        """
        with self.writers_lock:
            if subscriber_id in self.writers:
                return self.writers[subscriber_id].get_current_file()
            return None
    
    def get_data_dir(self, subscriber_id: str) -> Optional[str]:
        """
        获取指定订阅者的数据目录
        
        Args:
            subscriber_id: 订阅者ID
            
        Returns:
            str: 目录路径，如果不存在则返回None
        """
        with self.writers_lock:
            if subscriber_id in self.writers:
                return self.writers[subscriber_id].data_dir
            return None
            
    def check_and_compress_all_files(self):
        """检查并压缩所有订阅者的旧文件"""
        with self.writers_lock:
            for subscriber_id, writer in self.writers.items():
                try:
                    self.logger.info(f"检查订阅者 {subscriber_id} 的旧文件")
                    writer._check_and_compress_old_files()
                except Exception as e:
                    self.logger.error(f"检查并压缩订阅者 {subscriber_id} 的旧文件失败: {str(e)}")
                    import traceback
                    self.logger.error(traceback.format_exc())

# 创建全局实例，用于在不同模块间共享
multi_writer = MultiWriter()
