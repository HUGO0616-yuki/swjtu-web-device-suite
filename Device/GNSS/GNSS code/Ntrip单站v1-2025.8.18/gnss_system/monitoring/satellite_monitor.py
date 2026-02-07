"""
卫星监控模块 - 监控GNSS卫星状态和质量
负责分析卫星数量和信号质量的变化趋势
"""

import time
import logging
import threading
from typing import Dict, Any, List, Optional, Callable
from collections import deque

class SatelliteMonitor:
    """卫星监控类"""
    
    def __init__(self, config: Dict[str, Any] = None, callback: Callable = None):
        """
        初始化卫星监控器
        
        Args:
            config: 配置参数
            callback: 检测到问题时的回调函数
        """
        self.logger = logging.getLogger("SatelliteMonitor")
        self.config = config or {}
        
        # 监控配置
        self.satellite_threshold = self.config.get('satellite_threshold', 0.7)  # 卫星数量变化阈值（比例）
        self.max_satellites = self.config.get('max_satellites', 0)  # 最大卫星数（会动态更新）
        self.check_interval = self.config.get('check_interval', 30)  # 检查间隔（秒）
        
        # 历史记录
        self.history_size = self.config.get('history_size', 60)  # 历史记录大小
        self.history = deque(maxlen=self.history_size)
        
        # 回调函数
        self.callback = callback
        
        # 线程和状态
        self.monitoring_thread = None
        self.is_running = False
        self.stop_event = threading.Event()
        
        # 统计信息
        self.stats = {
            'total_updates': 0,
            'max_satellites_seen': 0,
            'current_satellites': 0,
            'drops_detected': 0,
            'last_update_time': 0
        }
        
        self.logger.info("卫星监控器初始化完成")
    
    def start(self):
        """启动卫星监控"""
        if self.is_running:
            self.logger.warning("卫星监控器已经在运行")
            return
            
        self.logger.info("启动卫星监控器")
        self.is_running = True
        self.stop_event.clear()
        
        # 启动监控线程
        self.monitoring_thread = threading.Thread(target=self._monitoring_loop)
        self.monitoring_thread.daemon = True
        self.monitoring_thread.start()
    
    def stop(self):
        """停止卫星监控"""
        if not self.is_running:
            return
            
        self.logger.info("停止卫星监控器")
        self.is_running = False
        self.stop_event.set()
        
        # 等待线程结束
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.monitoring_thread.join(timeout=5)
    
    def update_satellites(self, count: int, fix_quality: int = None, hdop: float = None):
        """
        更新卫星数量和质量信息
        
        Args:
            count: 卫星数量
            fix_quality: 定位质量，可选
            hdop: 水平精度因子，可选
        """
        current_time = time.time()
        
        # 更新统计信息
        self.stats['total_updates'] += 1
        self.stats['current_satellites'] = count
        self.stats['last_update_time'] = current_time
        
        # 更新最大卫星数
        if count > self.stats['max_satellites_seen']:
            self.stats['max_satellites_seen'] = count
            self.max_satellites = count
            
        # 构建历史记录项
        history_item = {
            'timestamp': current_time,
            'satellites': count
        }
        
        if fix_quality is not None:
            history_item['fix_quality'] = fix_quality
            
        if hdop is not None:
            history_item['hdop'] = hdop
        
        # 添加到历史记录
        self.history.append(history_item)
    
    def _monitoring_loop(self):
        """监控循环"""
        self.logger.info("卫星监控循环启动")
        
        while self.is_running:
            try:
                # 分析卫星数量趋势
                self._analyze_trend()
                
            except Exception as e:
                self.logger.error(f"卫星监控循环出错: {str(e)}")
            
            # 等待下一个检查间隔，支持提前中断
            if self.stop_event.wait(self.check_interval):
                break
                
        self.logger.info("卫星监控循环已停止")
    
    def _analyze_trend(self):
        """分析卫星数量变化趋势"""
        if len(self.history) < 5:  # 至少需要5个数据点才能分析趋势
            return
            
        # 计算卫星数量的平均值和趋势
        recent_points = list(self.history)[-10:]  # 最近10个数据点
        current_satellites = recent_points[-1]['satellites']
        
        # 检查是否有显著下降
        if self.max_satellites > 0:
            threshold = int(self.max_satellites * self.satellite_threshold)
            
            if current_satellites < threshold:
                drop_percent = 100 * (1 - current_satellites / self.max_satellites)
                self.logger.warning(f"卫星数量显著下降: 当前={current_satellites}, 最大={self.max_satellites}, 下降={drop_percent:.1f}%")
                
                self.stats['drops_detected'] += 1
                
                # 触发回调
                if self.callback:
                    issue = {
                        'type': 'satellite_drop',
                        'current': current_satellites,
                        'max': self.max_satellites,
                        'threshold': threshold,
                        'drop_percent': drop_percent,
                        'timestamp': time.time()
                    }
                    
                    try:
                        self.callback(issue)
                    except Exception as e:
                        self.logger.error(f"卫星监控回调出错: {str(e)}")
    
    def get_history(self) -> List[Dict[str, Any]]:
        """
        获取卫星历史记录
        
        Returns:
            list: 卫星数量历史记录
        """
        return list(self.history)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取监控器统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = self.stats.copy()
        
        # 添加当前阈值信息
        if self.max_satellites > 0:
            stats['threshold'] = int(self.max_satellites * self.satellite_threshold)
            stats['threshold_percent'] = self.satellite_threshold * 100
            
        # 添加趋势信息
        if len(self.history) >= 2:
            current = self.history[-1]['satellites']
            previous = self.history[0]['satellites']
            stats['trend'] = current - previous
            
        return stats