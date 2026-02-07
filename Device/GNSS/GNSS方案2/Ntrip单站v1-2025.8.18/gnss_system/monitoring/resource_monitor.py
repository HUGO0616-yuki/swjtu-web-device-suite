"""
资源监控模块 - 监控系统资源使用情况
负责监控CPU、内存、磁盘等资源使用情况
"""

import os
import time
import logging
import threading
import platform
import psutil
from typing import Dict, Any, List, Optional, Callable

class ResourceMonitor:
    """系统资源监控类"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化资源监控器
        
        Args:
            config: 配置参数
        """
        self.logger = logging.getLogger("ResourceMonitor")
        self.config = config or {}
        
        # 监控配置
        self.check_interval = self.config.get('check_interval', 60)  # 检查间隔（秒）
        self.cpu_threshold = self.config.get('cpu_threshold', 90)  # CPU使用率警告阈值（百分比）
        self.memory_threshold = self.config.get('memory_threshold', 85)  # 内存使用率警告阈值（百分比）
        self.disk_threshold = self.config.get('disk_threshold', 90)  # 磁盘使用率警告阈值（百分比）
        self.temp_threshold = self.config.get('temp_threshold', 70)  # 温度警告阈值（摄氏度）
        self.max_open_files = self.config.get('max_open_files', 1000)  # 最大打开文件数警告阈值
        
        # 历史记录
        self.history: List[Dict[str, Any]] = []
        self.max_history_size = self.config.get('max_history_size', 1440)  # 默认保留24小时（1分钟一次）
        
        # 回调函数
        self.on_high_usage: Optional[Callable[[str, float], None]] = None
        self.on_critical_usage: Optional[Callable[[str, float], None]] = None
        
        # 线程和状态
        self.monitoring_thread = None
        self.is_running = False
        self.stop_event = threading.Event()
        
        # 系统信息
        self.system_info = self._get_system_info()
        
        self.logger.info("资源监控器初始化完成")
        self.logger.debug(f"系统信息: {self.system_info}")
    
    def _get_system_info(self) -> Dict[str, Any]:
        """
        获取系统基本信息
        
        Returns:
            dict: 系统信息
        """
        info = {
            'platform': platform.platform(),
            'python_version': platform.python_version(),
            'processor': platform.processor(),
            'hostname': platform.node(),
            'cpu_count': psutil.cpu_count(logical=True),
            'physical_cpu_count': psutil.cpu_count(logical=False),
            'memory_total': psutil.virtual_memory().total,
            'start_time': time.time()
        }
        
        # 获取文件系统信息
        try:
            partitions = []
            for part in psutil.disk_partitions():
                if os.name == 'nt' and 'cdrom' in part.opts or part.fstype == '':
                    # 跳过CD-ROM和未挂载的分区
                    continue
                    
                usage = psutil.disk_usage(part.mountpoint)
                partitions.append({
                    'device': part.device,
                    'mountpoint': part.mountpoint,
                    'fstype': part.fstype,
                    'total': usage.total,
                    'percent': usage.percent
                })
            info['disk_partitions'] = partitions
        except Exception as e:
            self.logger.warning(f"获取磁盘信息失败: {str(e)}")
            
        return info
    
    def start(self):
        """启动资源监控"""
        if self.is_running:
            self.logger.warning("资源监控器已经在运行")
            return
            
        self.logger.info("启动资源监控器")
        self.is_running = True
        self.stop_event.clear()
        
        # 启动监控线程
        self.monitoring_thread = threading.Thread(target=self._monitoring_loop)
        self.monitoring_thread.daemon = True
        self.monitoring_thread.start()
    
    def stop(self):
        """停止资源监控"""
        if not self.is_running:
            return
            
        self.logger.info("停止资源监控器")
        self.is_running = False
        self.stop_event.set()
        
        # 等待线程结束
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.monitoring_thread.join(timeout=5)
    
    def _monitoring_loop(self):
        """监控循环"""
        self.logger.info("资源监控循环启动")
        
        while self.is_running:
            try:
                # 检查系统资源
                usage = self.check_resources()
                
                # 处理高使用率情况
                self._handle_high_usage(usage)
                
                # 添加到历史记录
                self._add_to_history(usage)
                
            except Exception as e:
                self.logger.error(f"资源监控循环出错: {str(e)}")
            
            # 等待下一个检查间隔，支持提前中断
            if self.stop_event.wait(self.check_interval):
                break
                
        self.logger.info("资源监控循环已停止")
    
    def check_resources(self) -> Dict[str, Any]:
        """
        检查系统资源使用情况
        
        Returns:
            dict: 资源使用情况
        """
        try:
            current_time = time.time()
            
            # CPU使用率
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # 内存使用情况
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            
            # 磁盘使用情况
            disk_usage = {}
            for part in self.system_info.get('disk_partitions', []):
                try:
                    usage = psutil.disk_usage(part['mountpoint'])
                    disk_usage[part['mountpoint']] = {
                        'total': usage.total,
                        'used': usage.used,
                        'free': usage.free,
                        'percent': usage.percent
                    }
                except Exception as e:
                    self.logger.warning(f"获取磁盘使用情况失败，挂载点: {part['mountpoint']}, 错误: {str(e)}")
            
            # 网络IO计数
            net = psutil.net_io_counters()
            
            # 系统启动时间
            boot_time = psutil.boot_time()
            uptime = current_time - boot_time
            
            # 当前进程信息
            process = psutil.Process()
            proc_info = {
                'pid': process.pid,
                'memory_percent': process.memory_percent(),
                'cpu_percent': process.cpu_percent(interval=0.1),
                'threads': len(process.threads()),
                'open_files': len(process.open_files()),
                'connections': len(process.connections()),
                'create_time': process.create_time(),
                'running_time': current_time - process.create_time()
            }
            
            # 系统负载
            load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)
            
            # 系统温度（如果支持）
            temperatures = {}
            if hasattr(psutil, 'sensors_temperatures'):
                temps = psutil.sensors_temperatures()
                if temps:
                    for name, entries in temps.items():
                        temperatures[name] = [{
                            'label': t.label or 'Unknown',
                            'current': t.current,
                            'high': t.high,
                            'critical': t.critical
                        } for t in entries]
            
            # 构建资源使用情况对象
            usage = {
                'timestamp': current_time,
                'cpu': {
                    'percent': cpu_percent,
                    'load_avg': load_avg
                },
                'memory': {
                    'total': mem.total,
                    'available': mem.available,
                    'used': mem.used,
                    'percent': mem.percent
                },
                'swap': {
                    'total': swap.total,
                    'used': swap.used,
                    'percent': swap.percent
                },
                'disk': disk_usage,
                'network': {
                    'bytes_sent': net.bytes_sent,
                    'bytes_recv': net.bytes_recv,
                    'packets_sent': net.packets_sent,
                    'packets_recv': net.packets_recv,
                    'errin': net.errin,
                    'errout': net.errout,
                    'dropin': net.dropin,
                    'dropout': net.dropout
                },
                'system': {
                    'uptime': uptime,
                    'boot_time': boot_time,
                    'temperatures': temperatures
                },
                'process': proc_info
            }
            
            return usage
            
        except Exception as e:
            self.logger.error(f"检查资源使用情况出错: {str(e)}")
            return {
                'timestamp': time.time(),
                'error': str(e)
            }
    
    def _handle_high_usage(self, usage: Dict[str, Any]):
        """
        处理高资源使用情况
        
        Args:
            usage: 资源使用情况
        """
        # 检查CPU使用率
        cpu_percent = usage.get('cpu', {}).get('percent', 0)
        if cpu_percent > self.cpu_threshold:
            self.logger.warning(f"CPU使用率过高: {cpu_percent}%")
            if self.on_high_usage:
                self.on_high_usage('cpu', cpu_percent)
                
            if cpu_percent > 95:
                self.logger.critical(f"CPU使用率严重过高: {cpu_percent}%")
                if self.on_critical_usage:
                    self.on_critical_usage('cpu', cpu_percent)
        
        # 检查内存使用率
        mem_percent = usage.get('memory', {}).get('percent', 0)
        if mem_percent > self.memory_threshold:
            self.logger.warning(f"内存使用率过高: {mem_percent}%")
            if self.on_high_usage:
                self.on_high_usage('memory', mem_percent)
                
            if mem_percent > 95:
                self.logger.critical(f"内存使用率严重过高: {mem_percent}%")
                if self.on_critical_usage:
                    self.on_critical_usage('memory', mem_percent)
        
        # 检查磁盘使用率
        for mount_point, disk in usage.get('disk', {}).items():
            disk_percent = disk.get('percent', 0)
            if disk_percent > self.disk_threshold:
                self.logger.warning(f"磁盘使用率过高 {mount_point}: {disk_percent}%")
                if self.on_high_usage:
                    self.on_high_usage(f'disk:{mount_point}', disk_percent)
                    
                if disk_percent > 98:
                    self.logger.critical(f"磁盘使用率严重过高 {mount_point}: {disk_percent}%")
                    if self.on_critical_usage:
                        self.on_critical_usage(f'disk:{mount_point}', disk_percent)
        
        # 检查温度
        for device, sensors in usage.get('system', {}).get('temperatures', {}).items():
            for sensor in sensors:
                temp = sensor.get('current', 0)
                if temp > self.temp_threshold:
                    self.logger.warning(f"温度过高 {device} ({sensor.get('label', 'Unknown')}): {temp}°C")
                    if self.on_high_usage:
                        self.on_high_usage(f'temperature:{device}', temp)
                        
                    if temp > sensor.get('critical', 100):
                        self.logger.critical(f"温度严重过高 {device} ({sensor.get('label', 'Unknown')}): {temp}°C")
                        if self.on_critical_usage:
                            self.on_critical_usage(f'temperature:{device}', temp)
        
        # 检查进程资源
        proc_info = usage.get('process', {})
        open_files = proc_info.get('open_files', 0)
        if open_files > self.max_open_files:
            self.logger.warning(f"打开文件数过多: {open_files}")
            if self.on_high_usage:
                self.on_high_usage('open_files', open_files)
    
    def _add_to_history(self, usage: Dict[str, Any]):
        """
        添加资源使用情况到历史记录
        
        Args:
            usage: 资源使用情况
        """
        self.history.append(usage)
        
        # 限制历史记录大小
        while len(self.history) > self.max_history_size:
            self.history.pop(0)
    
    def get_latest_usage(self) -> Dict[str, Any]:
        """
        获取最新的资源使用情况
        
        Returns:
            dict: 最新的资源使用情况，如果没有则获取当前情况
        """
        if self.history:
            return self.history[-1]
        return self.check_resources()
    
    def get_history_summary(self) -> Dict[str, Any]:
        """
        获取资源使用历史摘要
        
        Returns:
            dict: 历史摘要
        """
        if not self.history:
            return {}
            
        # 计算CPU使用率平均值和最大值
        cpu_values = [h.get('cpu', {}).get('percent', 0) for h in self.history]
        cpu_avg = sum(cpu_values) / len(cpu_values) if cpu_values else 0
        cpu_max = max(cpu_values) if cpu_values else 0
        
        # 计算内存使用率平均值和最大值
        mem_values = [h.get('memory', {}).get('percent', 0) for h in self.history]
        mem_avg = sum(mem_values) / len(mem_values) if mem_values else 0
        mem_max = max(mem_values) if mem_values else 0
        
        return {
            'start_time': self.history[0]['timestamp'],
            'end_time': self.history[-1]['timestamp'],
            'duration': self.history[-1]['timestamp'] - self.history[0]['timestamp'],
            'samples': len(self.history),
            'cpu': {
                'avg': cpu_avg,
                'max': cpu_max
            },
            'memory': {
                'avg': mem_avg,
                'max': mem_max
            }
        }
    
    def set_callbacks(self, on_high_usage=None, on_critical_usage=None):
        """
        设置回调函数
        
        Args:
            on_high_usage: 高使用率回调
            on_critical_usage: 严重使用率回调
        """
        if on_high_usage:
            self.on_high_usage = on_high_usage
        if on_critical_usage:
            self.on_critical_usage = on_critical_usage
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取监控器统计信息
        
        Returns:
            dict: 统计信息
        """
        usage = self.get_latest_usage()
        
        # 提取关键指标
        stats = {
            'cpu_percent': usage.get('cpu', {}).get('percent', 0),
            'memory_percent': usage.get('memory', {}).get('percent', 0),
            'swap_percent': usage.get('swap', {}).get('percent', 0),
            'process_memory': usage.get('process', {}).get('memory_percent', 0),
            'process_cpu': usage.get('process', {}).get('cpu_percent', 0),
            'open_files': usage.get('process', {}).get('open_files', 0),
            'threads': usage.get('process', {}).get('threads', 0),
            'uptime': usage.get('system', {}).get('uptime', 0),
            'process_uptime': usage.get('process', {}).get('running_time', 0)
        }
        
        # 添加磁盘使用率
        for mount_point, disk in usage.get('disk', {}).items():
            stats[f'disk_{mount_point.replace("/", "_")}_percent'] = disk.get('percent', 0)
        
        return stats