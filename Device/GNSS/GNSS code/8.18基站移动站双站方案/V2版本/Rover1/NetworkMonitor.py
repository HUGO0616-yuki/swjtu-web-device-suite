#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络状态监控模块
监控MQTT连接、串口连接等网络状态，及时发现问题
"""

import time
import logging
import threading
import socket
import subprocess
from typing import Dict, List, Optional, Callable


class NetworkMonitor:
    def __init__(self, logger=None):
        """初始化网络监控器"""
        # 设置日志
        self.logger = logger or logging.getLogger("network_monitor")
        
        # 网络连接状态
        self.connections = {
            "mqtt": {
                "status": False,
                "last_connected": 0,
                "last_disconnected": 0,
                "reconnect_count": 0,
                "error_count": 0,
                "last_error": ""
            },
            "serial": {
                "status": False,
                "last_connected": 0,
                "last_disconnected": 0,
                "reconnect_count": 0,
                "error_count": 0,
                "last_error": ""
            },
            "internet": {
                "status": True,  # 默认假设互联网连接正常
                "last_check": time.time(),
                "error_count": 0
            }
        }
        
        # 监控参数
        self.check_interval = 60  # 每60秒检查一次互联网连接
        self.ping_targets = ["8.8.8.8", "114.114.114.114"]  # 用于检查互联网连接的目标
        
        # 回调函数
        self.status_callbacks = {
            "mqtt": [],
            "serial": [],
            "internet": []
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
            self.logger.info("网络监控线程已启动")
    
    def stop(self):
        """停止监控线程"""
        self.monitoring = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2)
            self.logger.info("网络监控线程已停止")
    
    def register_status_callback(self, connection_type: str, callback: Callable[[bool], None]):
        """
        注册状态变化回调函数
        
        参数:
            connection_type: 连接类型 ('mqtt', 'serial', 'internet')
            callback: 回调函数，接收一个布尔参数表示连接状态
        """
        if connection_type in self.status_callbacks:
            self.status_callbacks[connection_type].append(callback)
            self.logger.debug(f"已注册 {connection_type} 状态回调函数")
    
    def update_connection_status(self, connection_type: str, status: bool, error: str = ""):
        """
        更新连接状态
        
        参数:
            connection_type: 连接类型 ('mqtt', 'serial')
            status: 连接状态 (True=已连接, False=已断开)
            error: 错误信息 (如果有)
        """
        if connection_type not in self.connections:
            return
        
        # 获取当前时间
        current_time = time.time()
        
        # 获取旧状态
        old_status = self.connections[connection_type]["status"]
        
        # 更新状态
        self.connections[connection_type]["status"] = status
        
        # 无论状态是否变化，只要有数据交互就更新最后连接时间
        if status:
            # 更新最后连接时间
            self.connections[connection_type]["last_connected"] = current_time
            
        # 如果状态发生变化，记录时间和事件
        if status != old_status:
            if status:  # 从断开到连接
                self.logger.info(f"{connection_type} 连接已恢复")
            else:  # 从连接到断开
                self.connections[connection_type]["last_disconnected"] = current_time
                self.connections[connection_type]["reconnect_count"] += 1
                self.logger.warning(f"{connection_type} 连接已断开")
            
            # 调用回调函数
            for callback in self.status_callbacks[connection_type]:
                try:
                    callback(status)
                except Exception as e:
                    self.logger.error(f"调用 {connection_type} 状态回调函数时出错: {str(e)}")
        
        # 如果有错误，记录错误信息
        if not status and error:
            self.connections[connection_type]["error_count"] += 1
            self.connections[connection_type]["last_error"] = error
            self.logger.error(f"{connection_type} 连接错误: {error}")
    
    def _monitoring_task(self):
        """监控任务，定期检查互联网连接"""
        while self.monitoring:
            try:
                current_time = time.time()
                
                # 检查是否达到检查间隔
                if current_time - self.connections["internet"]["last_check"] >= self.check_interval:
                    self._check_internet_connection()
                    self.connections["internet"]["last_check"] = current_time
                
                # 检查MQTT和串口连接状态
                self._check_connection_timeouts()
                
                # 休眠一段时间
                time.sleep(10)
            except Exception as e:
                self.logger.error(f"监控任务异常: {str(e)}")
                time.sleep(30)  # 出错后等待30秒再继续
    
    def _check_internet_connection(self):
        """检查互联网连接"""
        connected = False
        
        # 尝试ping多个目标
        for target in self.ping_targets:
            try:
                # 使用socket连接检查，比ping更可靠
                socket.create_connection((target, 53), timeout=3)
                connected = True
                break
            except Exception:
                continue
        
        # 如果socket连接都失败，尝试使用ping命令
        if not connected:
            for target in self.ping_targets:
                try:
                    # 使用ping命令检查连接
                    result = subprocess.run(
                        ["ping", "-c", "1", "-W", "3", target],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=5
                    )
                    if result.returncode == 0:
                        connected = True
                        break
                except Exception:
                    continue
        
        # 更新互联网连接状态
        old_status = self.connections["internet"]["status"]
        self.connections["internet"]["status"] = connected
        
        # 如果状态发生变化，记录并调用回调
        if connected != old_status:
            if connected:
                self.logger.info("互联网连接已恢复")
            else:
                self.connections["internet"]["error_count"] += 1
                self.logger.warning("互联网连接已断开")
            
            # 调用回调函数
            for callback in self.status_callbacks["internet"]:
                try:
                    callback(connected)
                except Exception as e:
                    self.logger.error(f"调用互联网状态回调函数时出错: {str(e)}")
    
    def _check_connection_timeouts(self):
        """检查连接超时情况"""
        current_time = time.time()
        
        # 检查MQTT连接
        if self.connections["mqtt"]["status"]:
            # 如果MQTT已连接但超过2分钟没有更新状态，进行主动检测
            last_update = max(self.connections["mqtt"]["last_connected"], self.connections["mqtt"]["last_disconnected"])
            if current_time - last_update > 120:
                # 不再输出误导性的警告，而是记录为调试信息
                self.logger.debug("MQTT连接状态长时间未更新，进行主动检测")
                # 这里可以添加主动检测MQTT连接的代码
                # 例如：self._check_mqtt_connection()
        
        # 检查串口连接
        if self.connections["serial"]["status"]:
            # 如果串口已连接但超过1分钟没有更新状态，进行主动检测
            last_update = max(self.connections["serial"]["last_connected"], self.connections["serial"]["last_disconnected"])
            if current_time - last_update > 60:
                # 不再输出误导性的警告，而是记录为调试信息
                self.logger.debug("串口连接状态长时间未更新，进行主动检测")
                # 这里可以添加主动检测串口连接的代码
                # 例如：self._check_serial_connection()
    
    def get_statistics(self) -> Dict:
        """获取网络连接统计信息"""
        current_time = time.time()
        stats = {
            "mqtt": {
                "status": self.connections["mqtt"]["status"],
                "uptime": current_time - self.connections["mqtt"]["last_connected"] if self.connections["mqtt"]["status"] else 0,
                "downtime": current_time - self.connections["mqtt"]["last_disconnected"] if not self.connections["mqtt"]["status"] else 0,
                "reconnect_count": self.connections["mqtt"]["reconnect_count"],
                "error_count": self.connections["mqtt"]["error_count"]
            },
            "serial": {
                "status": self.connections["serial"]["status"],
                "uptime": current_time - self.connections["serial"]["last_connected"] if self.connections["serial"]["status"] else 0,
                "downtime": current_time - self.connections["serial"]["last_disconnected"] if not self.connections["serial"]["status"] else 0,
                "reconnect_count": self.connections["serial"]["reconnect_count"],
                "error_count": self.connections["serial"]["error_count"]
            },
            "internet": {
                "status": self.connections["internet"]["status"],
                "last_check": self.connections["internet"]["last_check"],
                "error_count": self.connections["internet"]["error_count"]
            }
        }
        return stats
