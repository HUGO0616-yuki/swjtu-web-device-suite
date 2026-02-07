"""
健康监控模块 - 监控系统整体健康状态
负责收集各组件的健康状态信息并触发相应的处理
"""

import time
import logging
import threading
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field

@dataclass
class HealthStatus:
    """健康状态数据类"""
    is_healthy: bool = True  # 整体是否健康
    components: Dict[str, Dict[str, Any]] = field(default_factory=dict)  # 各组件的状态
    issues: List[Dict[str, Any]] = field(default_factory=list)  # 检测到的问题
    timestamp: float = field(default_factory=time.time)  # 状态时间戳

class HealthMonitor:
    """系统健康监控类"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化健康监控器
        
        Args:
            config: 配置参数
        """
        self.logger = logging.getLogger("HealthMonitor")
        self.config = config or {}
        
        # 健康检查配置
        self.check_interval = self.config.get('check_interval', 60)  # 检查间隔（秒）
        self.critical_threshold = self.config.get('critical_threshold', 3)  # 连续问题达到此数量视为严重问题
        self.recovery_check_count = self.config.get('recovery_check_count', 2)  # 连续正常次数视为恢复
        
        # 健康状态历史记录
        self.history: List[HealthStatus] = []
        self.max_history_size = self.config.get('max_history_size', 100)
        
        # 回调函数
        self.on_issue_detected: Optional[Callable[[str, Dict], None]] = None
        self.on_critical_issue: Optional[Callable[[str, Dict], None]] = None
        self.on_recovery: Optional[Callable[[str], None]] = None
        
        # 监控组件
        self.components = {}
        
        # 问题计数器 {component_name: {'count': int, 'recovered': bool}}
        self.issue_counters = {}
        
        # 线程和状态
        self.monitoring_thread = None
        self.is_running = False
        self.stop_event = threading.Event()
        
        self.logger.info("健康监控器初始化完成")
    
    def start(self):
        """启动健康监控"""
        if self.is_running:
            self.logger.warning("健康监控器已经在运行")
            return
            
        self.logger.info("启动健康监控器")
        self.is_running = True
        self.stop_event.clear()
        
        # 启动监控线程
        self.monitoring_thread = threading.Thread(target=self._monitoring_loop)
        self.monitoring_thread.daemon = True
        self.monitoring_thread.start()
    
    def stop(self):
        """停止健康监控"""
        if not self.is_running:
            return
            
        self.logger.info("停止健康监控器")
        self.is_running = False
        self.stop_event.set()
        
        # 等待线程结束
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.monitoring_thread.join(timeout=5)
    
    def register_component(self, name: str, component: Any):
        """
        注册被监控的组件
        
        Args:
            name: 组件名称
            component: 组件对象，必须有get_stats()方法
        """
        if hasattr(component, 'get_stats'):
            self.components[name] = component
            self.logger.info(f"注册组件到健康监控: {name}")
        else:
            self.logger.warning(f"组件 {name} 没有get_stats()方法，无法监控")
    
    def set_callbacks(self, on_issue=None, on_critical=None, on_recovery=None):
        """
        设置回调函数
        
        Args:
            on_issue: 检测到问题时的回调
            on_critical: 检测到严重问题时的回调
            on_recovery: 系统恢复时的回调
        """
        if on_issue:
            self.on_issue_detected = on_issue
        if on_critical:
            self.on_critical_issue = on_critical
        if on_recovery:
            self.on_recovery = on_recovery
    
    def _monitoring_loop(self):
        """监控循环"""
        self.logger.info("健康监控循环启动")
        
        while self.is_running:
            try:
                # 检查系统健康状态
                status = self.check_health()
                
                # 处理检测到的问题
                self._handle_issues(status)
                
                # 添加到历史记录
                self._add_to_history(status)
                
            except Exception as e:
                self.logger.error(f"健康监控循环出错: {str(e)}")
            
            # 等待下一个检查间隔，支持提前中断
            if self.stop_event.wait(self.check_interval):
                break
                
        self.logger.info("健康监控循环已停止")
    
    def check_health(self) -> HealthStatus:
        """
        检查系统健康状态
        
        Returns:
            HealthStatus: 系统健康状态对象
        """
        status = HealthStatus()
        
        # 检查每个组件
        for name, component in self.components.items():
            try:
                # 获取组件状态
                component_stats = component.get_stats()
                status.components[name] = component_stats
                
                # 检查组件特定问题
                issues = self._check_component(name, component_stats)
                if issues:
                    status.is_healthy = False
                    for issue in issues:
                        issue_info = {
                            'component': name,
                            'type': issue['type'],
                            'message': issue['message'],
                            'level': issue['level'],
                            'timestamp': time.time()
                        }
                        status.issues.append(issue_info)
                        
            except Exception as e:
                self.logger.error(f"检查组件 {name} 健康状态时出错: {str(e)}")
                status.is_healthy = False
                status.issues.append({
                    'component': name,
                    'type': 'exception',
                    'message': f"组件健康检查异常: {str(e)}",
                    'level': 'critical',
                    'timestamp': time.time()
                })
        
        return status
    
    def _check_component(self, name: str, stats: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        检查单个组件的健康状态
        
        Args:
            name: 组件名称
            stats: 组件状态数据
            
        Returns:
            list: 检测到的问题列表
        """
        issues = []
        
        # 根据不同组件类型进行不同的检查
        if name == 'mqtt_client':
            # 检查MQTT连接状态
            if 'is_connected' in stats and not stats['is_connected']:
                issues.append({
                    'type': 'connection',
                    'message': 'MQTT客户端未连接',
                    'level': 'warning'
                })
                
            # 检查消息队列
            if 'queue_size' in stats and stats.get('queue_size', 0) > stats.get('queue_capacity', 5000) * 0.9:
                issues.append({
                    'type': 'queue_full',
                    'message': f"MQTT消息队列接近满载: {stats['queue_size']}",
                    'level': 'warning'
                })
                
        elif name == 'ntrip_client':
            # 检查NTRIP连接状态
            if 'is_connected' in stats and not stats['is_connected']:
                issues.append({
                    'type': 'connection',
                    'message': 'NTRIP客户端未连接',
                    'level': 'warning'
                })
                
            # 检查最后接收RTCM数据的时间
            if 'data_age' in stats and stats['data_age'] > 60:
                issues.append({
                    'type': 'data_timeout',
                    'message': f"超过60秒未收到RTCM数据",
                    'level': 'warning'
                })
                
        elif name == 'serial_manager':
            # 检查串口连接状态
            if 'is_connected' in stats and not stats['is_connected']:
                issues.append({
                    'type': 'connection',
                    'message': '串口未连接',
                    'level': 'warning'
                })
                
            # 检查缓冲区大小
            if 'in_waiting' in stats and stats['in_waiting'] > 4096:
                issues.append({
                    'type': 'buffer_full',
                    'message': f"串口输入缓冲区过大: {stats['in_waiting']}字节",
                    'level': 'warning'
                })
                
        elif name == 'data_processor':
            # 检查数据质量
            if 'last_fix_quality' in stats and stats['last_fix_quality'] == 0:
                issues.append({
                    'type': 'low_quality',
                    'message': '无效的定位修正',
                    'level': 'info'
                })
                
            # 检查卫星数量
            if 'last_satellites' in stats and stats['last_satellites'] < self.config.get('min_satellites', 4):
                issues.append({
                    'type': 'low_satellites',
                    'message': f"卫星数量过低: {stats['last_satellites']}",
                    'level': 'info'
                })
                
            # 检查GGA数据年龄
            if 'gga_age' in stats and stats['gga_age'] > 30:
                issues.append({
                    'type': 'data_timeout',
                    'message': f"超过30秒未收到GGA数据",
                    'level': 'warning'
                })
                
        elif name == 'resource_monitor':
            # 检查内存使用
            if 'memory_percent' in stats and stats['memory_percent'] > 90:
                issues.append({
                    'type': 'high_memory',
                    'message': f"内存使用率过高: {stats['memory_percent']}%",
                    'level': 'warning'
                })
                
            # 检查CPU使用
            if 'cpu_percent' in stats and stats['cpu_percent'] > 95:
                issues.append({
                    'type': 'high_cpu',
                    'message': f"CPU使用率过高: {stats['cpu_percent']}%",
                    'level': 'warning'
                })
        
        return issues
    
    def _handle_issues(self, status: HealthStatus):
        """
        处理检测到的问题
        
        Args:
            status: 健康状态对象
        """
        # 记录组件问题
        component_issues = {}
        for issue in status.issues:
            component = issue['component']
            if component not in component_issues:
                component_issues[component] = []
            component_issues[component].append(issue)
        
        # 处理各组件问题
        for component, issues in component_issues.items():
            # 初始化计数器
            if component not in self.issue_counters:
                self.issue_counters[component] = {'count': 0, 'recovered': True}
                
            # 有问题，增加计数
            if issues:
                counter = self.issue_counters[component]
                counter['count'] += 1
                counter['recovered'] = False
                
                # 记录日志
                for issue in issues:
                    level = issue['level']
                    message = issue['message']
                    if level == 'critical':
                        self.logger.critical(f"{component}: {message}")
                    elif level == 'warning':
                        self.logger.warning(f"{component}: {message}")
                    else:
                        self.logger.info(f"{component}: {message}")
                
                # 触发问题回调
                if counter['count'] == 1 and self.on_issue_detected:
                    for issue in issues:
                        try:
                            self.on_issue_detected(component, issue)
                        except Exception as e:
                            self.logger.error(f"问题回调出错: {str(e)}")
                
                # 触发严重问题回调
                if counter['count'] >= self.critical_threshold and self.on_critical_issue:
                    critical_issues = [i for i in issues if i['level'] in ('warning', 'critical')]
                    if critical_issues:
                        try:
                            self.on_critical_issue(component, critical_issues[0])
                        except Exception as e:
                            self.logger.error(f"严重问题回调出错: {str(e)}")
            else:
                # 无问题，处理恢复逻辑
                counter = self.issue_counters[component]
                if not counter['recovered']:
                    counter['count'] -= 1
                    
                    # 如果连续正常次数达到阈值，视为恢复
                    if counter['count'] <= 0:
                        counter['count'] = 0
                        counter['recovered'] = True
                        
                        # 触发恢复回调
                        if self.on_recovery:
                            try:
                                self.on_recovery(component)
                            except Exception as e:
                                self.logger.error(f"恢复回调出错: {str(e)}")
                                
                        self.logger.info(f"组件 {component} 已恢复正常状态")
    
    def _add_to_history(self, status: HealthStatus):
        """
        添加状态到历史记录
        
        Args:
            status: 健康状态对象
        """
        self.history.append(status)
        
        # 限制历史记录大小
        while len(self.history) > self.max_history_size:
            self.history.pop(0)
    
    def get_status(self) -> HealthStatus:
        """
        获取最新的健康状态
        
        Returns:
            HealthStatus: 最新的健康状态对象，如果没有则创建新的
        """
        if self.history:
            return self.history[-1]
        return self.check_health()
    
    def get_component_status(self, component_name: str) -> Dict[str, Any]:
        """
        获取指定组件的状态
        
        Args:
            component_name: 组件名称
            
        Returns:
            dict: 组件状态数据
        """
        status = self.get_status()
        return status.components.get(component_name, {})
    
    def has_critical_issues(self) -> bool:
        """
        检查是否有严重问题
        
        Returns:
            bool: 是否有严重问题
        """
        for counter in self.issue_counters.values():
            if counter['count'] >= self.critical_threshold and not counter['recovered']:
                return True
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取监控器统计信息
        
        Returns:
            dict: 统计信息
        """
        status = self.get_status()
        
        stats = {
            'is_healthy': status.is_healthy,
            'components_count': len(self.components),
            'issues_count': len(status.issues),
            'critical_issues_count': len([i for i in status.issues if i.get('level') == 'critical']),
            'history_size': len(self.history),
            'issue_counters': {k: v['count'] for k, v in self.issue_counters.items() if v['count'] > 0}
        }
        
        return stats