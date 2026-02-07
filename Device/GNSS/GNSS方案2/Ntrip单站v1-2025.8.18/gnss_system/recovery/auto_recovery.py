"""
自动恢复模块 - 处理系统和组件故障的恢复
负责在各种故障情况下执行自动恢复流程
"""

import os
import sys
import time
import logging
import threading
import subprocess
import signal
from typing import Dict, Any, Optional, List, Callable

class RecoveryManager:
    """自动恢复管理器，处理系统故障恢复"""
    
    def __init__(self, system_manager):
        """
        初始化恢复管理器
        
        Args:
            system_manager: 系统管理器实例
        """
        self.logger = logging.getLogger("RecoveryManager")
        self.system_manager = system_manager
        
        # 获取恢复配置
        self.config = self.system_manager.config.get('recovery', {})
        
        # 自动重启配置
        self.auto_restart = self.config.get('auto_restart', True)
        self.max_restart_attempts = self.config.get('max_restart_attempts', 3)
        self.restart_delay = self.config.get('restart_delay', 5)  # 重启延迟（秒）
        
        # 组件恢复配置
        self.max_component_attempts = self.config.get('max_component_attempts', 3)
        self.reconnect_delay = self.config.get('reconnect_delay', 5)  # 初始重连延迟（秒）
        self.max_reconnect_delay = self.config.get('max_reconnect_delay', 300)  # 最大重连延迟（秒）
        
        # RTK设备重置配置
        self.rtk_reset_interval = self.config.get('reset_interval', 3600 * 8)  # RTK设备重置间隔（秒）
        
        # 恢复状态
        self.recovery_in_progress = False
        self.recovery_lock = threading.RLock()
        self.restart_count = 0
        self.component_restart_counts = {}  # {component_name: count}
        self.last_recovery_time = {}  # {component_name: timestamp}
        self.last_rtk_reset_time = 0
        
        self.logger.info("恢复管理器初始化完成")
    
    def handle_component_failure(self, component_name: str, error: Any) -> bool:
        """
        处理组件故障
        
        Args:
            component_name: 组件名称
            error: 错误信息或异常
            
        Returns:
            bool: 是否成功恢复
        """
        with self.recovery_lock:
            if self.recovery_in_progress:
                self.logger.warning(f"恢复操作已在进行中，暂不处理组件 {component_name} 的故障")
                return False
                
            self.recovery_in_progress = True
            
        try:
            self.logger.info(f"开始处理组件 {component_name} 故障: {error}")
            
            # 初始化组件重启计数
            if component_name not in self.component_restart_counts:
                self.component_restart_counts[component_name] = 0
                
            # 检查重启次数是否达到上限
            if self.component_restart_counts[component_name] >= self.max_component_attempts:
                self.logger.error(f"组件 {component_name} 故障恢复尝试次数已达上限 ({self.max_component_attempts})")
                return False
                
            # 增加重启计数
            self.component_restart_counts[component_name] += 1
            
            # 记录恢复时间
            current_time = time.time()
            self.last_recovery_time[component_name] = current_time
            
            # 根据组件类型执行不同的恢复策略
            if component_name == 'mqtt_client':
                return self._recover_mqtt()
                
            elif component_name == 'ntrip_client':
                return self._recover_ntrip()
                
            elif component_name == 'serial_manager':
                return self._recover_serial()
                
            else:
                self.logger.warning(f"未知组件类型 {component_name}，无法恢复")
                return False
                
        except Exception as e:
            self.logger.error(f"恢复组件 {component_name} 时出错: {str(e)}")
            return False
            
        finally:
            self.recovery_in_progress = False
    
    def handle_health_issue(self, issue_type: str, details: Dict[str, Any]) -> bool:
        """
        处理健康问题
        
        Args:
            issue_type: 问题类型
            details: 问题详情
            
        Returns:
            bool: 是否成功处理
        """
        with self.recovery_lock:
            if self.recovery_in_progress:
                self.logger.warning(f"恢复操作已在进行中，暂不处理健康问题: {issue_type}")
                return False
                
            self.recovery_in_progress = True
            
        try:
            self.logger.info(f"开始处理健康问题 {issue_type}: {details}")
            
            # 根据问题类型执行不同的处理
            if issue_type in ('high_memory', 'high_cpu'):
                # 资源使用过高，可能需要重启系统
                if self.auto_restart and self.restart_count < self.max_restart_attempts:
                    self.logger.warning(f"资源使用过高，准备重启程序: {details}")
                    return self._restart_program()
                else:
                    self.logger.error(f"资源使用过高，但已达到最大重启次数: {self.restart_count}")
                    return False
                    
            elif issue_type == 'buffer_full':
                # 缓冲区过满，尝试清空
                component = details.get('component')
                if component == 'serial_manager':
                    serial_manager = self.system_manager.components.get('serial_manager')
                    if serial_manager:
                        self.logger.info("清空串口缓冲区")
                        return serial_manager.reset_buffer()
                return False
                
            elif issue_type == 'data_timeout':
                # 数据超时，可能需要重连
                component = details.get('component')
                if component == 'ntrip_client':
                    self.logger.info("RTCM数据超时，尝试重连NTRIP")
                    return self._recover_ntrip()
                elif component == 'serial_manager':
                    self.logger.info("串口数据超时，尝试重置RTK设备")
                    return self._reset_rtk_device()
                return False
                
            else:
                self.logger.warning(f"未知健康问题类型: {issue_type}，无法处理")
                return False
                
        except Exception as e:
            self.logger.error(f"处理健康问题 {issue_type} 时出错: {str(e)}")
            return False
            
        finally:
            self.recovery_in_progress = False
    
    def handle_satellite_issue(self, issue: Dict[str, Any]) -> bool:
        """
        处理卫星问题
        
        Args:
            issue: 问题详情
            
        Returns:
            bool: 是否成功处理
        """
        with self.recovery_lock:
            if self.recovery_in_progress:
                self.logger.warning(f"恢复操作已在进行中，暂不处理卫星问题: {issue}")
                return False
                
            self.recovery_in_progress = True
            
        try:
            issue_type = issue.get('type')
            drop_percent = issue.get('drop_percent', 0)
            
            self.logger.info(f"开始处理卫星问题: {issue_type}, 下降百分比: {drop_percent}%")
            
            # 如果卫星数量下降严重，尝试重置RTK设备
            if issue_type == 'satellite_drop' and drop_percent > 50:
                self.logger.warning(f"卫星数量显著下降 ({drop_percent}%)，尝试重置RTK设备")
                return self._reset_rtk_device()
                
            return False
            
        except Exception as e:
            self.logger.error(f"处理卫星问题时出错: {str(e)}")
            return False
            
        finally:
            self.recovery_in_progress = False
    
    def handle_mqtt_disconnect(self) -> bool:
        """
        处理MQTT断开连接
        
        Returns:
            bool: 是否成功恢复
        """
        return self.handle_component_failure('mqtt_client', "MQTT断开连接")
    
    def _recover_mqtt(self) -> bool:
        """
        恢复MQTT连接
        
        Returns:
            bool: 是否成功恢复
        """
        self.logger.info("尝试恢复MQTT连接")
        
        mqtt_client = self.system_manager.components.get('mqtt_client')
        if not mqtt_client:
            self.logger.error("MQTT客户端组件不存在")
            return False
            
        try:
            # 计算重连延迟
            component_count = self.component_restart_counts.get('mqtt_client', 1)
            delay = min(self.reconnect_delay * (2 ** (component_count - 1)), self.max_reconnect_delay)
            
            self.logger.info(f"等待 {delay} 秒后重连MQTT...")
            time.sleep(delay)
            
            # 尝试重连
            success = mqtt_client.reconnect() if hasattr(mqtt_client, 'reconnect') else False
            
            if success:
                self.logger.info("MQTT连接恢复成功")
                return True
            else:
                self.logger.error("MQTT连接恢复失败")
                return False
                
        except Exception as e:
            self.logger.error(f"恢复MQTT连接时出错: {str(e)}")
            return False
    
    def _recover_ntrip(self) -> bool:
        """
        恢复NTRIP连接
        
        Returns:
            bool: 是否成功恢复
        """
        self.logger.info("尝试恢复NTRIP连接")
        
        ntrip_client = self.system_manager.components.get('ntrip_client')
        if not ntrip_client:
            self.logger.error("NTRIP客户端组件不存在")
            return False
            
        try:
            # 计算重连延迟
            component_count = self.component_restart_counts.get('ntrip_client', 1)
            delay = min(self.reconnect_delay * (2 ** (component_count - 1)), self.max_reconnect_delay)
            
            self.logger.info(f"等待 {delay} 秒后重连NTRIP...")
            time.sleep(delay)
            
            # 尝试重连
            success = ntrip_client.reconnect() if hasattr(ntrip_client, 'reconnect') else False
            
            if success:
                self.logger.info("NTRIP连接恢复成功")
                return True
            else:
                self.logger.error("NTRIP连接恢复失败")
                
                # 如果NTRIP重连失败多次，尝试重置RTK设备
                if component_count >= 2:
                    self.logger.warning("NTRIP重连失败多次，尝试重置RTK设备")
                    return self._reset_rtk_device()
                    
                return False
                
        except Exception as e:
            self.logger.error(f"恢复NTRIP连接时出错: {str(e)}")
            return False
    
    def _recover_serial(self) -> bool:
        """
        恢复串口连接
        
        Returns:
            bool: 是否成功恢复
        """
        self.logger.info("尝试恢复串口连接")
        
        serial_manager = self.system_manager.components.get('serial_manager')
        if not serial_manager:
            self.logger.error("串口管理器组件不存在")
            return False
            
        try:
            # 计算重连延迟
            component_count = self.component_restart_counts.get('serial_manager', 1)
            delay = min(self.reconnect_delay * (2 ** (component_count - 1)), self.max_reconnect_delay)
            
            self.logger.info(f"等待 {delay} 秒后重连串口...")
            time.sleep(delay)
            
            # 尝试重连
            success = serial_manager.reconnect() if hasattr(serial_manager, 'reconnect') else False
            
            if success:
                self.logger.info("串口连接恢复成功")
                return True
            else:
                self.logger.error("串口连接恢复失败")
                
                # 如果串口重连失败多次，可能需要重启系统
                if component_count >= 3 and self.auto_restart:
                    self.logger.warning("串口重连失败多次，准备重启程序")
                    return self._restart_program()
                    
                return False
                
        except Exception as e:
            self.logger.error(f"恢复串口连接时出错: {str(e)}")
            return False
    
    def _reset_rtk_device(self, reset_type: str = 'hot') -> bool:
        """
        重置RTK设备
        
        Args:
            reset_type: 重置类型，可选值：'hot', 'warm', 'cold'
            
        Returns:
            bool: 是否成功重置
        """
        self.logger.info(f"尝试{reset_type}重置RTK设备")
        
        serial_manager = self.system_manager.components.get('serial_manager')
        if not serial_manager:
            self.logger.error("串口管理器组件不存在，无法重置RTK设备")
            return False
            
        try:
            # 检查是否需要执行冷启动
            current_time = time.time()
            time_since_last_reset = current_time - self.last_rtk_reset_time
            
            if time_since_last_reset > self.rtk_reset_interval:
                # 超过重置间隔，执行冷启动
                reset_type = 'cold'
                self.logger.info(f"距离上次重置已经 {time_since_last_reset/3600:.1f} 小时，执行冷启动")
            
            # 执行重置
            success = serial_manager.reset_rtk(reset_type) if hasattr(serial_manager, 'reset_rtk') else False
            
            if success:
                self.logger.info(f"RTK设备{reset_type}重置成功")
                
                # 更新最后重置时间
                if reset_type == 'cold':
                    self.last_rtk_reset_time = current_time
                    
                return True
            else:
                self.logger.error(f"RTK设备{reset_type}重置失败")
                return False
                
        except Exception as e:
            self.logger.error(f"重置RTK设备时出错: {str(e)}")
            return False
    
    def _restart_program(self) -> bool:
        """
        重启程序
        
        Returns:
            bool: 是否成功发起重启
        """
        with self.recovery_lock:
            # 检查重启次数
            if self.restart_count >= self.max_restart_attempts:
                self.logger.error(f"已达到最大重启次数 ({self.max_restart_attempts})，不再重启")
                return False
                
            self.restart_count += 1
            
        self.logger.warning(f"准备重启程序 (尝试 {self.restart_count}/{self.max_restart_attempts})")
        
        try:
            # 停止系统
            self.system_manager.stop()
            
            # 延迟一段时间
            self.logger.info(f"等待 {self.restart_delay} 秒后重启...")
            time.sleep(self.restart_delay)
            
            # 重启程序
            python = sys.executable
            os.execl(python, python, *sys.argv)
            
            # 这一行不会执行，因为上一行会替换当前进程
            return True
            
        except Exception as e:
            self.logger.error(f"重启程序时出错: {str(e)}")
            return False
    
    def schedule_rtk_reset(self, delay: int = 300):
        """
        调度RTK设备重置
        
        Args:
            delay: 延迟时间（秒）
        """
        def delayed_reset():
            time.sleep(delay)
            self._reset_rtk_device('cold')
            
        thread = threading.Thread(target=delayed_reset)
        thread.daemon = True
        thread.start()
        
        self.logger.info(f"已调度RTK设备重置，将在 {delay} 秒后执行")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取恢复管理器统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = {
            'restart_count': self.restart_count,
            'max_restart_attempts': self.max_restart_attempts,
            'recovery_in_progress': self.recovery_in_progress,
            'component_restart_counts': self.component_restart_counts.copy()
        }
        
        # 添加最后恢复时间信息
        last_recovery_times = {}
        current_time = time.time()
        for component, timestamp in self.last_recovery_time.items():
            last_recovery_times[component] = {
                'timestamp': timestamp,
                'age': current_time - timestamp
            }
        stats['last_recovery_times'] = last_recovery_times
        
        # 添加RTK重置信息
        if self.last_rtk_reset_time > 0:
            stats['last_rtk_reset'] = {
                'timestamp': self.last_rtk_reset_time,
                'age': current_time - self.last_rtk_reset_time
            }
        
        return stats