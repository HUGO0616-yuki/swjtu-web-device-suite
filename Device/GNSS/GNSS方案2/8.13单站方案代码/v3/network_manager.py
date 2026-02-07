#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络连接状态管理器
负责统一管理所有网络连接的监控和状态共享
"""
import time
import logging
import threading
import socket
import subprocess
from enum import Enum
from typing import Dict, List, Callable, Any, Optional
from datetime import datetime

class NetworkType(Enum):
    """网络类型枚举"""
    UNKNOWN = 0
    ETHERNET = 1
    WIFI = 2
    MOBILE_4G = 3
    MOBILE_5G = 4

class ConnectionStatus(Enum):
    """连接状态枚举"""
    DISCONNECTED = 0
    CONNECTING = 1
    CONNECTED = 2
    ERROR = 3
    UNSTABLE = 4

class ConnectionEvent(Enum):
    """连接事件枚举"""
    CONNECTED = 0
    DISCONNECTED = 1
    RECONNECTING = 2
    UNSTABLE = 3
    STABLE = 4
    ERROR = 5

class NetworkManager:
    """
    网络状态管理器
    负责监控网络连接状态并通知相关组件
    """
    
    def __init__(self, check_interval: int = 60, logger=None):
        """
        初始化网络状态管理器
        
        Args:
            check_interval: 基础检查间隔（秒）
            logger: 日志记录器
        """
        # 基本配置
        self.check_interval = check_interval
        self.logger = logger or logging.getLogger()  # 使用根日志记录器
        
        # 网络状态
        self.network_available = False
        self.network_type = NetworkType.UNKNOWN
        self.last_successful_check = 0
        self.consecutive_failures = 0
        self.max_backoff = 900  # 最大退避时间15分钟
        self.current_check_interval = check_interval
        
        # 连接管理
        self.connections = {}  # 存储所有注册的连接
        self.event_listeners = {}  # 事件监听器
        
        # 统计信息
        self.stats = {
            "checks_performed": 0,
            "successful_checks": 0,
            "failed_checks": 0,
            "reconnection_attempts": 0,
            "last_check_time": 0,
            "last_error": None,
            "uptime": 0,
            "downtime": 0,
            "connection_stability": 100.0  # 稳定性百分比
        }
        
        # 线程控制
        self.running = False
        self.monitor_thread = None
        self._lock = threading.RLock()
        
    def is_running(self):
        """
        检查网络管理器是否正在运行
        
        Returns:
            bool: 是否正在运行
        """
        return self.running

    def start(self):
        """启动网络监控"""
        with self._lock:
            if self.running:
                return
                
            self.running = True
            self.monitor_thread = threading.Thread(
                target=self._monitor_loop,
                daemon=True,
                name="NetworkMonitor"
            )
            self.monitor_thread.start()
            self.logger.info("网络监控已启动")
    
    def stop(self):
        """停止网络监控"""
        with self._lock:
            if not self.running:
                return
                
            self.running = False
            if self.monitor_thread and self.monitor_thread.is_alive():
                self.monitor_thread.join(timeout=5)
            self.logger.info("网络监控已停止")
    
    def register_connection(self, connection_id: str, 
                           check_function: Callable[[], bool],
                           reconnect_function: Callable[[], bool],
                           depends_on_network: bool = True):
        """
        注册需要监控的连接
        
        Args:
            connection_id: 连接标识符
            check_function: 检查连接状态的函数，返回布尔值
            reconnect_function: 重新连接的函数，返回布尔值
            depends_on_network: 是否依赖基础网络连接
        """
        with self._lock:
            self.connections[connection_id] = {
                "id": connection_id,
                "check_function": check_function,
                "reconnect_function": reconnect_function,
                "depends_on_network": depends_on_network,
                "status": ConnectionStatus.DISCONNECTED,
                "last_check": 0,
                "last_success": 0,
                "failure_count": 0,
                "reconnect_count": 0,
                "last_error": None,
                "check_interval": self.check_interval,
                "backoff_factor": 1.0
            }
            self.logger.info(f"已注册连接: {connection_id}")
            
            # 初始化事件监听器
            if connection_id not in self.event_listeners:
                self.event_listeners[connection_id] = {}
    
    def add_event_listener(self, connection_id: str, 
                         event: ConnectionEvent, 
                         callback: Callable[[str, ConnectionEvent, Dict[str, Any]], None]):
        """
        添加事件监听器
        
        Args:
            connection_id: 连接标识符，使用"*"表示监听所有连接
            event: 要监听的事件类型
            callback: 回调函数，接收连接ID、事件类型和状态信息
        """
        with self._lock:
            key = (connection_id, event)
            if key not in self.event_listeners:
                self.event_listeners[key] = []
            self.event_listeners[key].append(callback)
    
    def check_network(self, force: bool = False) -> bool:
        """
        检查基础网络连接
        
        Args:
            force: 是否强制检查，忽略时间间隔限制
            
        Returns:
            bool: 网络是否可用
        """
        with self._lock:
            current_time = time.time()
            
            # 如果不是强制检查且上次检查时间未超过间隔，直接返回缓存的状态
            if not force and (current_time - self.last_successful_check) < self.current_check_interval:
                return self.network_available
                
            # 更新统计信息
            self.stats["checks_performed"] += 1
            self.stats["last_check_time"] = current_time
            
            # 尝试检查网络连接
            try:
                # 首先尝试连接到DNS服务器
                socket.create_connection(("8.8.8.8", 53), timeout=3)
                
                # 如果成功，更新状态
                self.network_available = True
                self.consecutive_failures = 0
                self.last_successful_check = current_time
                self.current_check_interval = self.check_interval  # 重置检查间隔
                
                # 更新统计信息
                self.stats["successful_checks"] += 1
                
                # 如果之前是断开状态，触发连接事件
                if not self.network_available:
                    self._trigger_event("network", ConnectionEvent.CONNECTED, {
                        "time": current_time,
                        "type": self.network_type
                    })
                
                self.logger.debug("网络连接正常")
                return True
                
            except Exception as e:
                # 连接失败
                self.consecutive_failures += 1
                
                # 更新统计信息
                self.stats["failed_checks"] += 1
                self.stats["last_error"] = str(e)
                
                # 应用指数退避
                self.current_check_interval = min(
                    self.check_interval * (2 ** self.consecutive_failures),
                    self.max_backoff
                )
                
                # 如果之前是连接状态，触发断开事件
                if self.network_available:
                    self._trigger_event("network", ConnectionEvent.DISCONNECTED, {
                        "time": current_time,
                        "error": str(e)
                    })
                    
                self.network_available = False
                self.logger.warning(f"网络连接失败: {e}")
                return False
    
    def check_connection(self, connection_id: str, force: bool = False) -> bool:
        """
        检查特定连接
        
        Args:
            connection_id: 连接标识符
            force: 是否强制检查，忽略时间间隔限制
            
        Returns:
            bool: 连接是否正常
        """
        with self._lock:
            if connection_id not in self.connections:
                self.logger.error(f"未注册的连接: {connection_id}")
                return False
                
            connection = self.connections[connection_id]
            current_time = time.time()
            
            # 如果依赖网络且网络不可用，直接返回False
            if connection["depends_on_network"] and not self.network_available:
                return False
                
            # 如果不是强制检查且未超过检查间隔，返回缓存状态
            if not force and (current_time - connection["last_check"]) < connection["check_interval"]:
                return connection["status"] == ConnectionStatus.CONNECTED
                
            # 更新检查时间
            connection["last_check"] = current_time
            
            # 调用检查函数
            try:
                is_connected = connection["check_function"]()
                
                if is_connected:
                    # 连接正常
                    if connection["status"] != ConnectionStatus.CONNECTED:
                        # 状态变化，触发事件
                        self._trigger_event(connection_id, ConnectionEvent.CONNECTED, {
                            "time": current_time,
                            "previous_status": connection["status"]
                        })
                        
                    # 更新状态
                    connection["status"] = ConnectionStatus.CONNECTED
                    connection["last_success"] = current_time
                    connection["failure_count"] = 0
                    connection["backoff_factor"] = 1.0
                    connection["check_interval"] = self.check_interval  # 重置检查间隔
                    
                    return True
                else:
                    # 连接失败
                    connection["failure_count"] += 1
                    
                    # 应用指数退避
                    connection["backoff_factor"] = min(
                        connection["backoff_factor"] * 2,
                        10.0  # 最大退避因子
                    )
                    connection["check_interval"] = min(
                        self.check_interval * connection["backoff_factor"],
                        self.max_backoff
                    )
                    
                    # 如果之前是连接状态，触发断开事件
                    if connection["status"] == ConnectionStatus.CONNECTED:
                        self._trigger_event(connection_id, ConnectionEvent.DISCONNECTED, {
                            "time": current_time,
                            "failure_count": connection["failure_count"]
                        })
                        
                    connection["status"] = ConnectionStatus.DISCONNECTED
                    
                    # 尝试重连
                    self._attempt_reconnect(connection_id)
                    
                    return False
                    
            except Exception as e:
                # 检查过程出错
                connection["failure_count"] += 1
                connection["last_error"] = str(e)
                
                # 如果之前是连接状态，触发错误事件
                if connection["status"] == ConnectionStatus.CONNECTED:
                    self._trigger_event(connection_id, ConnectionEvent.ERROR, {
                        "time": current_time,
                        "error": str(e)
                    })
                    
                connection["status"] = ConnectionStatus.ERROR
                
                self.logger.error(f"检查连接 {connection_id} 时出错: {e}")
                return False
    
    def force_reconnect(self, connection_id: str) -> bool:
        """
        强制重新连接
        
        Args:
            connection_id: 连接标识符
            
        Returns:
            bool: 重连是否成功
        """
        with self._lock:
            if connection_id not in self.connections:
                self.logger.error(f"未注册的连接: {connection_id}")
                return False
                
            connection = self.connections[connection_id]
            
            # 如果依赖网络且网络不可用，先检查网络
            if connection["depends_on_network"]:
                self.check_network(force=True)
                if not self.network_available:
                    self.logger.warning(f"无法重连 {connection_id}: 网络不可用")
                    return False
                    
            # 触发重连事件
            self._trigger_event(connection_id, ConnectionEvent.RECONNECTING, {
                "time": time.time(),
                "forced": True
            })
            
            # 尝试重连
            return self._attempt_reconnect(connection_id)
    
    def _attempt_reconnect(self, connection_id: str) -> bool:
        """
        尝试重新连接
        
        Args:
            connection_id: 连接标识符
            
        Returns:
            bool: 重连是否成功
        """
        connection = self.connections[connection_id]
        
        # 更新统计信息
        self.stats["reconnection_attempts"] += 1
        connection["reconnect_count"] += 1
        
        try:
            # 调用重连函数
            success = connection["reconnect_function"]()
            
            if success:
                # 重连成功
                connection["status"] = ConnectionStatus.CONNECTED
                connection["last_success"] = time.time()
                connection["failure_count"] = 0
                
                # 触发连接事件
                self._trigger_event(connection_id, ConnectionEvent.CONNECTED, {
                    "time": time.time(),
                    "reconnected": True
                })
                
                self.logger.info(f"重连 {connection_id} 成功")
                return True
            else:
                # 重连失败
                self.logger.warning(f"重连 {connection_id} 失败")
                return False
                
        except Exception as e:
            # 重连过程出错
            connection["last_error"] = str(e)
            
            # 触发错误事件
            self._trigger_event(connection_id, ConnectionEvent.ERROR, {
                "time": time.time(),
                "error": str(e),
                "during_reconnect": True
            })
            
            self.logger.error(f"重连 {connection_id} 时出错: {e}")
            return False
    
    def _trigger_event(self, connection_id: str, event: ConnectionEvent, data: Dict[str, Any]):
        """
        触发事件
        
        Args:
            connection_id: 连接标识符
            event: 事件类型
            data: 事件数据
        """
        # 查找匹配的监听器
        listeners = []
        
        # 特定连接的监听器
        key = (connection_id, event)
        if key in self.event_listeners:
            listeners.extend(self.event_listeners[key])
            
        # 通配符监听器
        key = ("*", event)
        if key in self.event_listeners:
            listeners.extend(self.event_listeners[key])
            
        # 调用监听器
        for listener in listeners:
            try:
                listener(connection_id, event, data)
            except Exception as e:
                self.logger.error(f"调用事件监听器时出错: {e}")
    
    def _monitor_loop(self):
        """监控循环，定期检查网络和连接状态"""
        self.logger.info("网络监控循环已启动")
        
        while self.running:
            try:
                # 检查基础网络连接
                self.check_network()
                
                # 检查所有连接
                for connection_id in list(self.connections.keys()):
                    self.check_connection(connection_id)
                    
                # 更新统计信息
                self._update_stats()
                
            except Exception as e:
                self.logger.error(f"网络监控循环出错: {e}")
                
            # 等待下一次检查
            time.sleep(5)  # 每5秒检查一次监控需求
    
    def _update_stats(self):
        """更新统计信息"""
        current_time = time.time()
        
        # 计算连接稳定性
        total_connections = len(self.connections)
        if total_connections > 0:
            connected_count = sum(1 for conn in self.connections.values() 
                                if conn["status"] == ConnectionStatus.CONNECTED)
            self.stats["connection_stability"] = (connected_count / total_connections) * 100
            
        # 计算运行时间
        if self.network_available:
            self.stats["uptime"] += 5  # 假设每5秒检查一次
        else:
            self.stats["downtime"] += 5
    
    def get_connection_status(self, connection_id: str = None) -> Dict[str, Any]:
        """
        获取连接状态
        
        Args:
            connection_id: 连接标识符，如果为None则返回所有连接状态
            
        Returns:
            Dict: 连接状态信息
        """
        with self._lock:
            if connection_id:
                if connection_id not in self.connections:
                    return {"error": f"未注册的连接: {connection_id}"}
                
                conn = self.connections[connection_id]
                return {
                    "id": conn["id"],
                    "status": conn["status"].name,
                    "last_check": conn["last_check"],
                    "last_success": conn["last_success"],
                    "failure_count": conn["failure_count"],
                    "reconnect_count": conn["reconnect_count"],
                    "last_error": conn["last_error"],
                    "check_interval": conn["check_interval"]
                }
            else:
                # 返回所有连接状态
                result = {
                    "network": {
                        "available": self.network_available,
                        "type": self.network_type.name,
                        "last_check": self.stats["last_check_time"]
                    },
                    "connections": {}
                }
                
                for conn_id, conn in self.connections.items():
                    result["connections"][conn_id] = {
                        "status": conn["status"].name,
                        "last_check": conn["last_check"],
                        "last_success": conn["last_success"],
                        "failure_count": conn["failure_count"]
                    }
                
                return result
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息
        """
        with self._lock:
            return self.stats.copy()

# 创建全局网络管理器实例
network_manager = NetworkManager()

# 如果直接运行此文件，则启动网络管理器并进行测试
if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 启动网络管理器
    network_manager.start()
    
    # 添加事件监听器
    def on_network_event(connection_id, event, data):
        print(f"网络事件: {connection_id} - {event.name} - {data}")
    
    network_manager.add_event_listener("*", ConnectionEvent.CONNECTED, on_network_event)
    network_manager.add_event_listener("*", ConnectionEvent.DISCONNECTED, on_network_event)
    
    # 检查网络连接
    print(f"网络状态: {'可用' if network_manager.check_network(force=True) else '不可用'}")
    
    # 保持运行一段时间
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        network_manager.stop()
        print("网络管理器已停止") 