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
import platform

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
        self.logger = logger or logging.getLogger("NetworkManager")
        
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
            
    def register_connection(self, 
                           connection_id: str, 
                           check_func: Callable[[], bool], 
                           reconnect_func: Callable[[], bool],
                           depends_on_network: bool = True,
                           check_interval: Optional[int] = None):
        """
        注册需要监控的网络连接
        
        Args:
            connection_id: 连接标识符
            check_func: 检查连接状态的函数，返回布尔值
            reconnect_func: 重新连接的函数，返回布尔值
            depends_on_network: 是否依赖基础网络连接
            check_interval: 自定义检查间隔（秒）
        """
        with self._lock:
            if connection_id in self.connections:
                self.logger.warning(f"连接 {connection_id} 已存在，将被覆盖")
                
            self.connections[connection_id] = {
                "id": connection_id,
                "check_func": check_func,
                "reconnect_func": reconnect_func,
                "depends_on_network": depends_on_network,
                "status": ConnectionStatus.DISCONNECTED,
                "last_check": 0,
                "last_success": 0,
                "last_failure": 0,
                "consecutive_failures": 0,
                "reconnect_attempts": 0,
                "check_interval": check_interval or self.check_interval,
                "backoff_time": 0,
                "error": None
            }
            
            self.logger.info(f"已注册连接: {connection_id}")
            
            # 初始化事件监听器
            if connection_id not in self.event_listeners:
                self.event_listeners[connection_id] = {}
                
            # 立即检查连接状态
            self._check_connection(connection_id)
            
    def unregister_connection(self, connection_id: str):
        """
        取消注册网络连接
        
        Args:
            connection_id: 连接标识符
        """
        with self._lock:
            if connection_id in self.connections:
                del self.connections[connection_id]
                self.logger.info(f"已取消注册连接: {connection_id}")
                
            # 清理事件监听器
            if connection_id in self.event_listeners:
                del self.event_listeners[connection_id]
                
    def add_event_listener(self, 
                          connection_id: str, 
                          event: ConnectionEvent, 
                          callback: Callable[[str, ConnectionEvent, Any], None]):
        """
        添加事件监听器
        
        Args:
            connection_id: 连接标识符，使用 "*" 表示监听所有连接
            event: 事件类型
            callback: 回调函数，参数为 (connection_id, event, data)
        """
        with self._lock:
            if connection_id not in self.event_listeners:
                self.event_listeners[connection_id] = {}
                
            if event not in self.event_listeners[connection_id]:
                self.event_listeners[connection_id][event] = []
                
            self.event_listeners[connection_id][event].append(callback)
            self.logger.debug(f"已添加事件监听器: {connection_id} - {event}")
            
    def remove_event_listener(self, 
                             connection_id: str, 
                             event: ConnectionEvent, 
                             callback: Callable[[str, ConnectionEvent, Any], None]):
        """
        移除事件监听器
        
        Args:
            connection_id: 连接标识符
            event: 事件类型
            callback: 回调函数
        """
        with self._lock:
            if (connection_id in self.event_listeners and 
                event in self.event_listeners[connection_id]):
                try:
                    self.event_listeners[connection_id][event].remove(callback)
                    self.logger.debug(f"已移除事件监听器: {connection_id} - {event}")
                except ValueError:
                    pass
                
    def check_network(self, force: bool = False) -> bool:
        """
        检查基础网络连接
        
        Args:
            force: 是否强制检查，忽略退避时间
            
        Returns:
            bool: 网络是否可用
        """
        with self._lock:
            current_time = time.time()
            
            # 如果不是强制检查，且距离上次检查时间不足，则跳过
            if not force and current_time - self.last_successful_check < self.current_check_interval:
                return self.network_available
                
            self.stats["checks_performed"] += 1
            self.stats["last_check_time"] = current_time
            
            # 执行网络检查
            try:
                # 首先尝试DNS解析
                socket.getaddrinfo("www.baidu.com", 80)
                
                # 然后尝试ping
                if self._ping_test():
                    self.network_available = True
                    self.consecutive_failures = 0
                    self.last_successful_check = current_time
                    self.current_check_interval = self.check_interval  # 重置检查间隔
                    self.stats["successful_checks"] += 1
                    
                    # 更新网络类型
                    self._update_network_type()
                    
                    # 更新统计信息
                    self._update_stats(True)
                    
                    # 如果之前网络不可用，触发网络恢复事件
                    if not self.network_available:
                        self._notify_event("network", ConnectionEvent.CONNECTED, None)
                        
                    return True
                else:
                    raise Exception("Ping test failed")
                    
            except Exception as e:
                self.network_available = False
                self.consecutive_failures += 1
                self.stats["failed_checks"] += 1
                self.stats["last_error"] = str(e)
                
                # 更新统计信息
                self._update_stats(False)
                
                # 使用指数退避算法增加检查间隔
                self.current_check_interval = min(
                    self.check_interval * (2 ** self.consecutive_failures),
                    self.max_backoff
                )
                
                self.logger.warning(f"网络检查失败: {str(e)}, 下次检查间隔: {self.current_check_interval}秒")
                
                # 触发网络断开事件
                self._notify_event("network", ConnectionEvent.DISCONNECTED, str(e))
                
                return False
                
    def check_connection(self, connection_id: str, force: bool = False) -> bool:
        """
        检查特定连接状态
        
        Args:
            connection_id: 连接标识符
            force: 是否强制检查，忽略退避时间
            
        Returns:
            bool: 连接是否正常
        """
        with self._lock:
            if connection_id not in self.connections:
                self.logger.warning(f"未注册的连接: {connection_id}")
                return False
                
            conn = self.connections[connection_id]
            
            # 如果依赖网络连接且网络不可用，直接返回False
            if conn["depends_on_network"] and not self.network_available:
                if conn["status"] != ConnectionStatus.DISCONNECTED:
                    conn["status"] = ConnectionStatus.DISCONNECTED
                    self._notify_event(connection_id, ConnectionEvent.DISCONNECTED, "网络不可用")
                return False
                
            # 如果不是强制检查，且距离上次检查时间不足，则跳过
            current_time = time.time()
            if not force and current_time - conn["last_check"] < conn["check_interval"]:
                return conn["status"] == ConnectionStatus.CONNECTED
                
            # 执行连接检查
            return self._check_connection(connection_id)
            
    def _check_connection(self, connection_id: str) -> bool:
        """
        内部方法：检查连接状态
        
        Args:
            connection_id: 连接标识符
            
        Returns:
            bool: 连接是否正常
        """
        conn = self.connections[connection_id]
        current_time = time.time()
        conn["last_check"] = current_time
        
        try:
            # 调用检查函数
            if conn["check_func"]():
                # 连接正常
                if conn["status"] != ConnectionStatus.CONNECTED:
                    old_status = conn["status"]
                    conn["status"] = ConnectionStatus.CONNECTED
                    conn["last_success"] = current_time
                    conn["consecutive_failures"] = 0
                    conn["backoff_time"] = 0
                    
                    # 触发连接恢复事件
                    if old_status != ConnectionStatus.CONNECTED:
                        self._notify_event(connection_id, ConnectionEvent.CONNECTED, None)
                        
                return True
            else:
                # 连接失败
                self._handle_connection_failure(connection_id, "检查失败")
                return False
                
        except Exception as e:
            # 检查过程出错
            self._handle_connection_failure(connection_id, str(e))
            return False
            
    def _handle_connection_failure(self, connection_id: str, error_msg: str):
        """
        处理连接失败
        
        Args:
            connection_id: 连接标识符
            error_msg: 错误信息
        """
        conn = self.connections[connection_id]
        current_time = time.time()
        
        # 更新状态
        old_status = conn["status"]
        conn["status"] = ConnectionStatus.DISCONNECTED
        conn["last_failure"] = current_time
        conn["consecutive_failures"] += 1
        conn["error"] = error_msg
        
        # 使用指数退避算法计算重连间隔
        backoff_time = min(
            conn["check_interval"] * (2 ** conn["consecutive_failures"]),
            self.max_backoff
        )
        conn["backoff_time"] = backoff_time
        
        # 记录日志
        self.logger.warning(
            f"连接 {connection_id} 检查失败: {error_msg}, "
            f"连续失败次数: {conn['consecutive_failures']}, "
            f"下次重试间隔: {backoff_time}秒"
        )
        
        # 触发断连事件
        if old_status != ConnectionStatus.DISCONNECTED:
            self._notify_event(connection_id, ConnectionEvent.DISCONNECTED, error_msg)
            
        # 尝试重连
        self._try_reconnect(connection_id)
        
    def _try_reconnect(self, connection_id: str):
        """
        尝试重新连接
        
        Args:
            connection_id: 连接标识符
        """
        conn = self.connections[connection_id]
        
        # 如果依赖网络连接且网络不可用，跳过重连
        if conn["depends_on_network"] and not self.network_available:
            self.logger.debug(f"跳过 {connection_id} 重连: 网络不可用")
            return
            
        # 触发重连事件
        self._notify_event(connection_id, ConnectionEvent.RECONNECTING, None)
        
        try:
            # 调用重连函数
            conn["reconnect_attempts"] += 1
            self.stats["reconnection_attempts"] += 1
            
            if conn["reconnect_func"]():
                # 重连成功
                conn["status"] = ConnectionStatus.CONNECTED
                conn["last_success"] = time.time()
                conn["consecutive_failures"] = 0
                conn["backoff_time"] = 0
                
                self.logger.info(f"连接 {connection_id} 重连成功")
                
                # 触发连接恢复事件
                self._notify_event(connection_id, ConnectionEvent.CONNECTED, None)
            else:
                # 重连失败
                self.logger.warning(f"连接 {connection_id} 重连失败")
                
        except Exception as e:
            # 重连过程出错
            conn["error"] = str(e)
            self.logger.error(f"连接 {connection_id} 重连出错: {str(e)}")
            
            # 触发错误事件
            self._notify_event(connection_id, ConnectionEvent.ERROR, str(e))
            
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
                self.logger.warning(f"未注册的连接: {connection_id}")
                return False
                
            conn = self.connections[connection_id]
            
            # 如果依赖网络连接且网络不可用，先检查网络
            if conn["depends_on_network"]:
                self.check_network(force=True)
                if not self.network_available:
                    self.logger.warning(f"强制重连 {connection_id} 失败: 网络不可用")
                    return False
                    
            # 触发重连事件
            self._notify_event(connection_id, ConnectionEvent.RECONNECTING, None)
            
            try:
                # 调用重连函数
                conn["reconnect_attempts"] += 1
                self.stats["reconnection_attempts"] += 1
                
                if conn["reconnect_func"]():
                    # 重连成功
                    conn["status"] = ConnectionStatus.CONNECTED
                    conn["last_success"] = time.time()
                    conn["consecutive_failures"] = 0
                    conn["backoff_time"] = 0
                    
                    self.logger.info(f"连接 {connection_id} 强制重连成功")
                    
                    # 触发连接恢复事件
                    self._notify_event(connection_id, ConnectionEvent.CONNECTED, None)
                    
                    return True
                else:
                    # 重连失败
                    self.logger.warning(f"连接 {connection_id} 强制重连失败")
                    return False
                    
            except Exception as e:
                # 重连过程出错
                conn["error"] = str(e)
                self.logger.error(f"连接 {connection_id} 强制重连出错: {str(e)}")
                
                # 触发错误事件
                self._notify_event(connection_id, ConnectionEvent.ERROR, str(e))
                
                return False
                
    def get_connection_status(self, connection_id: str = None) -> Dict:
        """
        获取连接状态
        
        Args:
            connection_id: 连接标识符，如果为None则返回所有连接状态
            
        Returns:
            Dict: 连接状态信息
        """
        with self._lock:
            if connection_id is not None:
                if connection_id not in self.connections:
                    return {"error": f"未注册的连接: {connection_id}"}
                    
                conn = self.connections[connection_id]
                return {
                    "id": conn["id"],
                    "status": conn["status"].name,
                    "last_check": conn["last_check"],
                    "last_success": conn["last_success"],
                    "last_failure": conn["last_failure"],
                    "consecutive_failures": conn["consecutive_failures"],
                    "reconnect_attempts": conn["reconnect_attempts"],
                    "error": conn["error"],
                    "depends_on_network": conn["depends_on_network"]
                }
            else:
                # 返回所有连接状态
                result = {
                    "network": {
                        "available": self.network_available,
                        "type": self.network_type.name,
                        "last_check": self.stats["last_check_time"],
                        "consecutive_failures": self.consecutive_failures,
                        "stability": self.stats["connection_stability"]
                    },
                    "connections": {}
                }
                
                for conn_id, conn in self.connections.items():
                    result["connections"][conn_id] = {
                        "status": conn["status"].name,
                        "last_check": conn["last_check"],
                        "consecutive_failures": conn["consecutive_failures"],
                        "reconnect_attempts": conn["reconnect_attempts"],
                        "error": conn["error"]
                    }
                    
                return result
                
    def get_stats(self) -> Dict:
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息
        """
        with self._lock:
            return self.stats.copy()
            
    def _monitor_loop(self):
        """监控循环"""
        self.logger.info("网络监控线程已启动")
        
        while self.running:
            try:
                # 检查基础网络连接
                self.check_network()
                
                # 检查所有注册的连接
                for connection_id in list(self.connections.keys()):
                    try:
                        self.check_connection(connection_id)
                    except Exception as e:
                        self.logger.error(f"检查连接 {connection_id} 时出错: {str(e)}")
                        
            except Exception as e:
                self.logger.error(f"网络监控循环出错: {str(e)}")
                
            # 等待下一次检查
            for _ in range(min(self.current_check_interval, 60)):
                if not self.running:
                    break
                time.sleep(1)
                
        self.logger.info("网络监控线程已停止")
        
    def _ping_test(self, host: str = "114.114.114.114", count: int = 1, timeout: int = 2) -> bool:
        """
        执行ping测试
        
        Args:
            host: 目标主机
            count: ping次数
            timeout: 超时时间（秒）
            
        Returns:
            bool: ping是否成功
        """
        try:
            # 根据操作系统选择ping命令
            if platform.system().lower() == "windows":
                cmd = f"ping -n {count} -w {timeout * 1000} {host}"
            else:
                cmd = f"ping -c {count} -W {timeout} {host}"
                
            # 执行ping命令
            result = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            return result.returncode == 0
            
        except Exception as e:
            self.logger.debug(f"Ping测试出错: {str(e)}")
            return False
            
    def _update_network_type(self):
        """更新网络类型"""
        try:
            # 这里可以根据实际情况实现网络类型检测
            # 例如，可以检查网络接口名称、IP地址段等
            # 简单起见，这里默认为UNKNOWN
            self.network_type = NetworkType.UNKNOWN
            
        except Exception as e:
            self.logger.debug(f"更新网络类型出错: {str(e)}")
            
    def _update_stats(self, success: bool):
        """
        更新统计信息
        
        Args:
            success: 是否成功
        """
        current_time = time.time()
        
        if success:
            # 更新正常时间
            if self.stats["last_check_time"] > 0:
                self.stats["uptime"] += (current_time - self.stats["last_check_time"])
        else:
            # 更新故障时间
            if self.stats["last_check_time"] > 0:
                self.stats["downtime"] += (current_time - self.stats["last_check_time"])
                
        # 计算稳定性
        total_time = self.stats["uptime"] + self.stats["downtime"]
        if total_time > 0:
            self.stats["connection_stability"] = (self.stats["uptime"] / total_time) * 100
            
    def _notify_event(self, connection_id: str, event: ConnectionEvent, data: Any):
        """
        通知事件
        
        Args:
            connection_id: 连接标识符
            event: 事件类型
            data: 事件数据
        """
        try:
            # 通知特定连接的监听器
            if connection_id in self.event_listeners and event in self.event_listeners[connection_id]:
                for callback in self.event_listeners[connection_id][event]:
                    try:
                        callback(connection_id, event, data)
                    except Exception as e:
                        self.logger.error(f"执行事件回调时出错: {str(e)}")
                        
            # 通知通配符监听器
            if "*" in self.event_listeners and event in self.event_listeners["*"]:
                for callback in self.event_listeners["*"][event]:
                    try:
                        callback(connection_id, event, data)
                    except Exception as e:
                        self.logger.error(f"执行通配符事件回调时出错: {str(e)}")
                        
        except Exception as e:
            self.logger.error(f"通知事件时出错: {str(e)}")

# 创建全局实例
network_manager = NetworkManager()

# 如果直接运行此模块，则启动网络监控
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    network_manager.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        network_manager.stop() 