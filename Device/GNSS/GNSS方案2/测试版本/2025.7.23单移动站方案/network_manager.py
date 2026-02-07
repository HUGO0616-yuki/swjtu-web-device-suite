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
            self.logger.info("网络状态监控已启动")
            
    def stop(self):
        """停止网络监控"""
        with self._lock:
            if not self.running:
                return
                
            self.running = False
            if self.monitor_thread:
                self.monitor_thread.join(timeout=2.0)
            self.logger.info("网络状态监控已停止")
    
    def register_connection(self, connection_id: str, check_func: Callable[[], bool], 
                           reconnect_func: Optional[Callable[[], bool]] = None,
                           depends_on_network: bool = True) -> bool:
        """
        注册一个需要监控的连接
        
        Args:
            connection_id: 连接标识符
            check_func: 检查连接状态的函数，返回布尔值表示连接是否正常
            reconnect_func: 重新连接的函数，返回布尔值表示重连是否成功
            depends_on_network: 是否依赖基础网络连接
            
        Returns:
            bool: 注册是否成功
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
                "failures": 0,
                "reconnect_attempts": 0,
                "last_success": 0,
                "custom_interval": None,
                "next_check": time.time()
            }
            
            self.logger.info(f"已注册连接: {connection_id}")
            return True
    
    def unregister_connection(self, connection_id: str) -> bool:
        """
        注销一个连接监控
        
        Args:
            connection_id: 连接标识符
            
        Returns:
            bool: 注销是否成功
        """
        with self._lock:
            if connection_id not in self.connections:
                self.logger.warning(f"连接 {connection_id} 不存在，无法注销")
                return False
                
            del self.connections[connection_id]
            self.logger.info(f"已注销连接: {connection_id}")
            return True
    
    def add_event_listener(self, connection_id: str, event_type: ConnectionEvent, 
                          listener: Callable[[str, ConnectionEvent, Any], None]) -> bool:
        """
        添加事件监听器
        
        Args:
            connection_id: 连接标识符，如果为"*"则监听所有连接
            event_type: 事件类型
            listener: 监听器函数，接收连接ID、事件类型和事件数据
            
        Returns:
            bool: 添加是否成功
        """
        with self._lock:
            key = (connection_id, event_type)
            
            if key not in self.event_listeners:
                self.event_listeners[key] = []
                
            if listener in self.event_listeners[key]:
                return False
                
            self.event_listeners[key].append(listener)
            return True
    
    def remove_event_listener(self, connection_id: str, event_type: ConnectionEvent,
                             listener: Callable[[str, ConnectionEvent, Any], None]) -> bool:
        """
        移除事件监听器
        
        Args:
            connection_id: 连接标识符
            event_type: 事件类型
            listener: 监听器函数
            
        Returns:
            bool: 移除是否成功
        """
        with self._lock:
            key = (connection_id, event_type)
            
            if key not in self.event_listeners:
                return False
                
            if listener not in self.event_listeners[key]:
                return False
                
            self.event_listeners[key].remove(listener)
            return True
    
    def check_network(self, force: bool = False) -> bool:
        """
        检查基础网络连接
        
        Args:
            force: 是否强制检查，忽略退避时间
            
        Returns:
            bool: 网络是否可用
        """
        current_time = time.time()
        
        # 如果不是强制检查，且未达到检查间隔，则跳过
        if not force and current_time - self.stats["last_check_time"] < self.current_check_interval:
            return self.network_available
            
        self.stats["last_check_time"] = current_time
        self.stats["checks_performed"] += 1
        
        # 执行实际的网络检查
        network_ok = self._perform_network_check()
        
        with self._lock:
            if network_ok:
                # 网络正常
                self.network_available = True
                self.last_successful_check = current_time
                self.stats["successful_checks"] += 1
                
                # 重置失败计数和退避时间
                if self.consecutive_failures > 0:
                    self.logger.info(f"网络连接已恢复，之前连续失败 {self.consecutive_failures} 次")
                    
                self.consecutive_failures = 0
                self.current_check_interval = self.check_interval
                
                # 如果之前网络不可用，触发连接事件
                if not self.network_available:
                    self._trigger_event("*", ConnectionEvent.CONNECTED, {"time": current_time})
                
            else:
                # 网络异常
                was_available = self.network_available
                self.network_available = False
                self.consecutive_failures += 1
                self.stats["failed_checks"] += 1
                
                # 计算指数退避时间
                self.current_check_interval = min(
                    self.check_interval * (2 ** self.consecutive_failures),
                    self.max_backoff
                )
                
                self.logger.warning(f"网络检查失败 ({self.consecutive_failures}次)，下次检查将在 {self.current_check_interval} 秒后")
                
                # 如果之前网络可用，触发断开事件
                if was_available:
                    self._trigger_event("*", ConnectionEvent.DISCONNECTED, {
                        "time": current_time,
                        "failures": self.consecutive_failures
                    })
                    
            # 更新网络类型
            self._update_network_type()
            
            return self.network_available
    
    def _perform_network_check(self) -> bool:
        """
        执行实际的网络检查
        
        Returns:
            bool: 网络是否可用
        """
        try:
            # 方法1: 尝试解析DNS
            socket.gethostbyname("www.baidu.com")
            return True
        except:
            pass
            
        try:
            # 方法2: 尝试连接到常用服务器
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(3)
            s.connect(("114.114.114.114", 53))
            s.close()
            return True
        except:
            pass
            
        try:
            # 方法3: ping测试
            if self._ping_test("114.114.114.114"):
                return True
        except:
            pass
            
        return False
    
    def _ping_test(self, host: str) -> bool:
        """
        执行ping测试
        
        Args:
            host: 要ping的主机
            
        Returns:
            bool: ping是否成功
        """
        try:
            # 根据操作系统选择不同的ping参数
            import platform
            if platform.system().lower() == "windows":
                ping_cmd = ["ping", "-n", "1", "-w", "1000", host]
            else:
                ping_cmd = ["ping", "-c", "1", "-W", "1", host]
                
            result = subprocess.run(ping_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=2)
            return result.returncode == 0
        except:
            return False
    
    def _update_network_type(self):
        """更新网络类型"""
        # 这里可以添加更复杂的网络类型检测逻辑
        # 例如检查是否连接到以太网、WiFi或移动网络
        # 简单起见，这里只是一个示例
        self.network_type = NetworkType.UNKNOWN
        
        try:
            # 检查是否是EC20 4G连接
            if self._check_ec20_connected():
                self.network_type = NetworkType.MOBILE_4G
                return
                
            # 其他网络类型检测...
            # 这里可以添加更多检测逻辑
            
        except Exception as e:
            self.logger.debug(f"检测网络类型时出错: {str(e)}")
    
    def _check_ec20_connected(self) -> bool:
        """
        检查EC20 4G模块是否连接
        
        Returns:
            bool: 是否连接
        """
        try:
            # 检查ttyUSB设备
            import glob
            usb_devices = glob.glob('/dev/ttyUSB*')
            if not usb_devices:
                return False
                
            # 可以添加更多EC20特定的检测逻辑
            # 例如检查AT命令响应等
            
            return True
        except:
            return False
    
    def check_connection(self, connection_id: str, force: bool = False) -> bool:
        """
        检查特定连接的状态
        
        Args:
            connection_id: 连接标识符
            force: 是否强制检查，忽略退避时间
            
        Returns:
            bool: 连接是否正常
        """
        with self._lock:
            if connection_id not in self.connections:
                self.logger.warning(f"连接 {connection_id} 不存在")
                return False
                
            conn = self.connections[connection_id]
            
            # 如果依赖网络且网络不可用，则直接返回失败
            if conn["depends_on_network"] and not self.network_available:
                if conn["status"] != ConnectionStatus.DISCONNECTED:
                    conn["status"] = ConnectionStatus.DISCONNECTED
                    self._trigger_event(connection_id, ConnectionEvent.DISCONNECTED, {
                        "reason": "network_unavailable"
                    })
                return False
                
            current_time = time.time()
            
            # 如果不是强制检查，且未达到检查时间，则跳过
            if not force and current_time < conn["next_check"]:
                return conn["status"] == ConnectionStatus.CONNECTED
                
            # 执行连接检查
            try:
                is_connected = conn["check_func"]()
                
                if is_connected:
                    # 连接正常
                    was_disconnected = conn["status"] != ConnectionStatus.CONNECTED
                    conn["status"] = ConnectionStatus.CONNECTED
                    conn["last_success"] = current_time
                    conn["failures"] = 0
                    
                    # 计算下次检查时间（使用固定间隔）
                    interval = conn.get("custom_interval") or self.check_interval
                    conn["next_check"] = current_time + interval
                    
                    # 如果之前连接断开，触发连接事件
                    if was_disconnected:
                        self._trigger_event(connection_id, ConnectionEvent.CONNECTED, {
                            "time": current_time
                        })
                        
                    return True
                    
                else:
                    # 连接失败
                    was_connected = conn["status"] == ConnectionStatus.CONNECTED
                    conn["status"] = ConnectionStatus.DISCONNECTED
                    conn["failures"] += 1
                    
                    # 如果之前连接正常，触发断开事件
                    if was_connected:
                        self._trigger_event(connection_id, ConnectionEvent.DISCONNECTED, {
                            "time": current_time,
                            "failures": conn["failures"]
                        })
                    
                    # 尝试重连
                    if conn["reconnect_func"]:
                        self._try_reconnect(connection_id)
                    
                    # 计算下次检查时间（使用指数退避）
                    base_interval = conn.get("custom_interval") or self.check_interval
                    backoff = min(base_interval * (2 ** min(conn["failures"], 6)), self.max_backoff)
                    conn["next_check"] = current_time + backoff
                    
                    return False
                    
            except Exception as e:
                # 检查出错
                conn["status"] = ConnectionStatus.ERROR
                self.logger.error(f"检查连接 {connection_id} 时出错: {str(e)}")
                
                # 触发错误事件
                self._trigger_event(connection_id, ConnectionEvent.ERROR, {
                    "time": current_time,
                    "error": str(e)
                })
                
                # 计算下次检查时间（使用较短间隔）
                conn["next_check"] = current_time + min(self.check_interval, 30)
                
                return False
    
    def _try_reconnect(self, connection_id: str) -> bool:
        """
        尝试重新连接
        
        Args:
            connection_id: 连接标识符
            
        Returns:
            bool: 重连是否成功
        """
        conn = self.connections[connection_id]
        
        if not conn["reconnect_func"]:
            return False
            
        # 更新状态和统计
        conn["status"] = ConnectionStatus.CONNECTING
        conn["reconnect_attempts"] += 1
        self.stats["reconnection_attempts"] += 1
        
        # 触发重连事件
        self._trigger_event(connection_id, ConnectionEvent.RECONNECTING, {
            "time": time.time(),
            "attempt": conn["reconnect_attempts"]
        })
        
        try:
            # 执行重连
            success = conn["reconnect_func"]()
            
            if success:
                # 重连成功
                conn["status"] = ConnectionStatus.CONNECTED
                conn["last_success"] = time.time()
                conn["failures"] = 0
                
                # 触发连接事件
                self._trigger_event(connection_id, ConnectionEvent.CONNECTED, {
                    "time": time.time(),
                    "reconnected": True
                })
                
                self.logger.info(f"连接 {connection_id} 重连成功")
                return True
                
            else:
                # 重连失败
                conn["status"] = ConnectionStatus.DISCONNECTED
                
                self.logger.warning(f"连接 {connection_id} 重连失败")
                return False
                
        except Exception as e:
            # 重连出错
            conn["status"] = ConnectionStatus.ERROR
            
            self.logger.error(f"连接 {connection_id} 重连时出错: {str(e)}")
            
            # 触发错误事件
            self._trigger_event(connection_id, ConnectionEvent.ERROR, {
                "time": time.time(),
                "error": str(e),
                "during": "reconnect"
            })
            
            return False
    
    def _trigger_event(self, connection_id: str, event_type: ConnectionEvent, data: Any):
        """
        触发事件
        
        Args:
            connection_id: 连接标识符
            event_type: 事件类型
            data: 事件数据
        """
        # 查找特定连接的监听器
        specific_key = (connection_id, event_type)
        if specific_key in self.event_listeners:
            for listener in self.event_listeners[specific_key]:
                try:
                    listener(connection_id, event_type, data)
                except Exception as e:
                    self.logger.error(f"执行事件监听器时出错: {str(e)}")
        
        # 查找通配符监听器
        wildcard_key = ("*", event_type)
        if wildcard_key in self.event_listeners:
            for listener in self.event_listeners[wildcard_key]:
                try:
                    listener(connection_id, event_type, data)
                except Exception as e:
                    self.logger.error(f"执行通配符事件监听器时出错: {str(e)}")
    
    def _monitor_loop(self):
        """网络监控主循环"""
        self.logger.info("网络监控线程已启动")
        
        while self.running:
            try:
                # 检查基础网络连接
                self.check_network()
                
                # 检查所有注册的连接
                with self._lock:
                    for conn_id in list(self.connections.keys()):
                        self.check_connection(conn_id)
                
                # 更新统计信息
                self._update_stats()
                
                # 动态调整检查间隔
                self._adjust_check_intervals()
                
            except Exception as e:
                self.logger.error(f"网络监控循环出错: {str(e)}")
            
            # 休眠一段时间
            # 使用较短的间隔，以便能够及时响应停止请求
            for _ in range(10):
                if not self.running:
                    break
                time.sleep(0.1)
    
    def _update_stats(self):
        """更新统计信息"""
        current_time = time.time()
        
        # 计算连接稳定性
        if self.stats["checks_performed"] > 0:
            stability = (self.stats["successful_checks"] / self.stats["checks_performed"]) * 100
            self.stats["connection_stability"] = round(stability, 2)
        
        # 计算上线时间
        if self.network_available:
            self.stats["uptime"] += 1
        else:
            self.stats["downtime"] += 1
    
    def _adjust_check_intervals(self):
        """动态调整检查间隔"""
        # 根据网络稳定性调整基础检查间隔
        stability = self.stats["connection_stability"]
        
        if stability > 95:
            # 网络非常稳定，可以增加检查间隔
            target_interval = self.check_interval * 2
        elif stability > 80:
            # 网络稳定，使用标准间隔
            target_interval = self.check_interval
        elif stability > 50:
            # 网络不太稳定，减少检查间隔
            target_interval = max(self.check_interval / 2, 30)
        else:
            # 网络非常不稳定，使用最小间隔
            target_interval = max(self.check_interval / 4, 15)
        
        # 平滑过渡到目标间隔
        if self.current_check_interval != target_interval:
            self.current_check_interval = (self.current_check_interval * 0.7) + (target_interval * 0.3)
    
    def get_connection_status(self, connection_id: str = None) -> Dict:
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
                    return {}
                return {
                    "id": connection_id,
                    "status": self.connections[connection_id]["status"].name,
                    "last_check": self.connections[connection_id]["last_check"],
                    "failures": self.connections[connection_id]["failures"],
                    "reconnect_attempts": self.connections[connection_id]["reconnect_attempts"],
                    "next_check": self.connections[connection_id]["next_check"] - time.time()
                }
            else:
                result = {
                    "network_available": self.network_available,
                    "network_type": self.network_type.name,
                    "check_interval": self.current_check_interval,
                    "connections": {}
                }
                
                for conn_id, conn in self.connections.items():
                    result["connections"][conn_id] = {
                        "status": conn["status"].name,
                        "failures": conn["failures"],
                        "reconnect_attempts": conn["reconnect_attempts"],
                        "next_check": max(0, conn["next_check"] - time.time())
                    }
                
                return result
    
    def get_stats(self) -> Dict:
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息
        """
        with self._lock:
            stats = self.stats.copy()
            stats["current_check_interval"] = self.current_check_interval
            stats["network_available"] = self.network_available
            stats["network_type"] = self.network_type.name
            stats["consecutive_failures"] = self.consecutive_failures
            
            # 添加运行时间
            stats["running_time"] = time.time() - stats.get("last_check_time", time.time())
            
            return stats
    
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
                self.logger.warning(f"连接 {connection_id} 不存在，无法重连")
                return False
                
            # 强制重连
            return self._try_reconnect(connection_id)
    
    def set_connection_interval(self, connection_id: str, interval: Optional[int]) -> bool:
        """
        设置连接的自定义检查间隔
        
        Args:
            connection_id: 连接标识符
            interval: 检查间隔（秒），如果为None则使用默认间隔
            
        Returns:
            bool: 设置是否成功
        """
        with self._lock:
            if connection_id not in self.connections:
                self.logger.warning(f"连接 {connection_id} 不存在，无法设置间隔")
                return False
                
            self.connections[connection_id]["custom_interval"] = interval
            return True

# 全局网络管理器实例
network_manager = NetworkManager()

# 使用示例
if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO, 
                      format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # 启动网络管理器
    network_manager.start()
    
    # 定义一个简单的MQTT连接检查函数
    def check_mqtt():
        print("检查MQTT连接...")
        return True
    
    # 定义一个简单的MQTT重连函数
    def reconnect_mqtt():
        print("重连MQTT...")
        return True
    
    # 注册MQTT连接
    network_manager.register_connection(
        "mqtt",
        check_mqtt,
        reconnect_mqtt
    )
    
    # 添加事件监听器
    def on_connection_change(conn_id, event, data):
        print(f"连接 {conn_id} 事件: {event.name}, 数据: {data}")
    
    network_manager.add_event_listener("mqtt", ConnectionEvent.CONNECTED, on_connection_change)
    network_manager.add_event_listener("mqtt", ConnectionEvent.DISCONNECTED, on_connection_change)
    
    # 运行一段时间
    try:
        while True:
            time.sleep(5)
            status = network_manager.get_connection_status()
            print(f"网络状态: {status}")
    except KeyboardInterrupt:
        print("停止...")
    finally:
        network_manager.stop() 