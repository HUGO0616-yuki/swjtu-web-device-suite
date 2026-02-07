#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
卫星数量和定位质量监控模块
监控卫星数量变化趋势和定位质量，及时发现问题
"""

import time
import logging
from typing import List, Dict, Optional
from collections import deque
import threading


class SatelliteMonitor:
    def __init__(self, logger=None):
        """初始化卫星监控器"""
        # 设置日志
        self.logger = logger or logging.getLogger("satellite_monitor")
        
        # 卫星数量历史记录
        self.satellites_history = deque(maxlen=100)  # 存储最近的卫星数量记录
        self.quality_history = deque(maxlen=100)     # 存储最近的定位质量记录
        
        # 监控参数
        self.max_satellites_seen = 0                 # 记录观察到的最大卫星数
        self.satellite_check_interval = 300          # 每5分钟检查一次卫星数量趋势
        self.last_satellite_check = time.time()
        self.satellite_threshold = 0.7               # 如果卫星数量下降到最大值的70%以下，触发警告
        self.start_time = time.time()                # 记录程序启动时间
        self.runtime_threshold = 1800                # 运行30分钟后才开始检测卫星数量下降
        
        # 定位质量统计
        self.quality_stats = {
            "no_fix": 0,           # 无定位
            "single_point": 0,     # 单点定位
            "dgps": 0,             # 差分定位
            "rtk_fixed": 0,        # RTK固定解
            "rtk_float": 0,        # RTK浮点解
            "total": 0             # 总计数
        }
        
        # 质量变化趋势
        self.quality_trend = {
            "improving": False,    # 质量是否在提高
            "degrading": False,    # 质量是否在下降
            "stable": True         # 质量是否稳定
        }
        
        # 监控线程
        self.monitoring = False
        self.monitor_thread = None
    
    def start(self):
        """启动监控线程"""
        if not self.monitoring:
            self.monitoring = True
            self.monitor_thread = threading.Thread(target=self._monitoring_task, daemon=True)
            self.monitor_thread.start()
            self.logger.info("卫星监控线程已启动")
    
    def stop(self):
        """停止监控线程"""
        self.monitoring = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2)
            self.logger.info("卫星监控线程已停止")
    
    def update_satellite_count(self, count: int, quality: int):
        """
        更新卫星数量和定位质量
        
        参数:
            count: 卫星数量
            quality: 定位质量 (0=无定位, 1=单点定位, 2=差分定位, 4=RTK固定解, 5=RTK浮点解)
        """
        # 记录时间戳和卫星数量
        timestamp = time.time()
        self.satellites_history.append((timestamp, count))
        self.quality_history.append((timestamp, quality))
        
        # 更新最大卫星数
        if count > self.max_satellites_seen:
            self.max_satellites_seen = count
        
        # 更新质量统计
        self.quality_stats["total"] += 1
        if quality == 0:
            self.quality_stats["no_fix"] += 1
        elif quality == 1:
            self.quality_stats["single_point"] += 1
        elif quality == 2:
            self.quality_stats["dgps"] += 1
        elif quality == 4:
            self.quality_stats["rtk_fixed"] += 1
        elif quality == 5:
            self.quality_stats["rtk_float"] += 1
    
    def _monitoring_task(self):
        """监控任务，定期检查卫星数量和定位质量趋势"""
        while self.monitoring:
            try:
                current_time = time.time()
                
                # 检查是否达到检查间隔
                if current_time - self.last_satellite_check >= self.satellite_check_interval:
                    self._check_satellite_trend()
                    self._check_quality_trend()
                    self.last_satellite_check = current_time
                
                # 休眠一段时间
                time.sleep(10)
            except Exception as e:
                self.logger.error(f"监控任务异常: {str(e)}")
                time.sleep(30)  # 出错后等待30秒再继续
    
    def _check_satellite_trend(self):
        """检查卫星数量趋势"""
        # 只有在运行足够长时间后才开始检查
        if time.time() - self.start_time < self.runtime_threshold or len(self.satellites_history) < 10:
            return
        
        try:
            # 获取最近10个记录的平均值
            recent_avg = sum([count for _, count in list(self.satellites_history)[-10:]]) / 10
            
            # 检查是否低于阈值
            if self.max_satellites_seen > 0 and recent_avg < self.max_satellites_seen * self.satellite_threshold:
                self.logger.warning(
                    f"卫星数量下降: 当前平均 {recent_avg:.1f}, "
                    f"最大值 {self.max_satellites_seen}, "
                    f"下降了 {(1 - recent_avg / self.max_satellites_seen) * 100:.1f}%"
                )
                
                # 如果下降超过50%，发出严重警告
                if recent_avg < self.max_satellites_seen * 0.5:
                    self.logger.error(
                        f"严重卫星信号损失! 当前平均 {recent_avg:.1f}, "
                        f"最大值 {self.max_satellites_seen}, "
                        f"下降了 {(1 - recent_avg / self.max_satellites_seen) * 100:.1f}%"
                    )
            
        except Exception as e:
            self.logger.error(f"检查卫星趋势时出错: {str(e)}")
    
    def _check_quality_trend(self):
        """检查定位质量趋势"""
        if len(self.quality_history) < 20:
            return
        
        try:
            # 获取最近10个和前10个记录的质量
            recent_qualities = [quality for _, quality in list(self.quality_history)[-10:]]
            previous_qualities = [quality for _, quality in list(self.quality_history)[-20:-10]]
            
            # 计算RTK固定解和浮点解的比例
            recent_rtk_ratio = len([q for q in recent_qualities if q >= 4]) / 10
            previous_rtk_ratio = len([q for q in previous_qualities if q >= 4]) / 10
            
            # 判断趋势
            if recent_rtk_ratio > previous_rtk_ratio + 0.2:
                self.quality_trend["improving"] = True
                self.quality_trend["degrading"] = False
                self.quality_trend["stable"] = False
                self.logger.info(f"定位质量改善: RTK比例从 {previous_rtk_ratio:.1%} 提高到 {recent_rtk_ratio:.1%}")
            elif recent_rtk_ratio < previous_rtk_ratio - 0.2:
                self.quality_trend["improving"] = False
                self.quality_trend["degrading"] = True
                self.quality_trend["stable"] = False
                self.logger.warning(f"定位质量下降: RTK比例从 {previous_rtk_ratio:.1%} 下降到 {recent_rtk_ratio:.1%}")
            else:
                self.quality_trend["improving"] = False
                self.quality_trend["degrading"] = False
                self.quality_trend["stable"] = True
            
        except Exception as e:
            self.logger.error(f"检查质量趋势时出错: {str(e)}")
    
    def get_statistics(self) -> Dict:
        """获取卫星和定位质量统计信息"""
        stats = {
            "satellite_count": {
                "current": self.satellites_history[-1][1] if self.satellites_history else 0,
                "max": self.max_satellites_seen,
                "avg_recent": sum([count for _, count in list(self.satellites_history)[-10:]]) / 10 if len(self.satellites_history) >= 10 else 0
            },
            "quality": {
                "current": self.quality_history[-1][1] if self.quality_history else 0,
                "stats": self.quality_stats,
                "rtk_ratio": self.quality_stats["rtk_fixed"] / self.quality_stats["total"] if self.quality_stats["total"] > 0 else 0
            },
            "trends": self.quality_trend
        }
        return stats
