import time
from collections import deque
import statistics

class SamplingRateCalculator:
    def __init__(self, sample_size=30):
        """初始化采样率计算器
        
        Args:
            sample_size: 用于计算采样率的样本数量
        """
        self.sample_size = sample_size
        self.timestamps = deque(maxlen=sample_size)
        self.intervals = deque(maxlen=sample_size-1)
        self.sampling_rate = None
        self.samples_collected = 0
        
    def add_sample(self):
        """添加一个时间戳样本"""
        current_time = time.time()
        self.timestamps.append(current_time)
        self.samples_collected += 1
        
        # 当有至少两个样本时，计算时间间隔
        if len(self.timestamps) >= 2:
            interval = self.timestamps[-1] - self.timestamps[-2]
            self.intervals.append(interval)
        
        # 检查是否已收集足够样本
        return self.is_ready()
    
    def is_ready(self):
        """检查是否已收集足够样本来计算采样率"""
        return self.samples_collected >= self.sample_size
    
    def calculate_rate(self):
        """计算采样率（Hz）"""
        if not self.intervals:
            return None
            
        # 计算平均时间间隔（秒）
        avg_interval = statistics.mean(self.intervals)
        
        # 避免除以零
        if avg_interval <= 0:
            return None
            
        # 计算采样率（Hz）
        self.sampling_rate = 1.0 / avg_interval
        return self.sampling_rate
    
    def get_rate(self):
        """获取计算的采样率，如果尚未计算则返回None"""
        if self.is_ready() and self.sampling_rate is None:
            self.calculate_rate()
        return self.sampling_rate

