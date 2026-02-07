"""
状态管理模块 - 保存和恢复系统状态
负责持久化系统关键状态，支持系统重启后的状态恢复
"""

import os
import json
import time
import logging
import threading
from typing import Dict, Any, Optional, Union

class StateManager:
    """状态管理器，负责系统状态的保存和恢复"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化状态管理器
        
        Args:
            config: 配置参数
        """
        self.logger = logging.getLogger("StateManager")
        self.config = config or {}
        
        # 文件配置
        self.state_dir = self.config.get('state_dir', 'data')
        self.state_file = self.config.get('state_file', 'system_state.json')
        self.state_path = os.path.join(self.state_dir, self.state_file)
        self.backup_file = self.state_path + '.bak'
        
        # 保存配置
        self.save_interval = self.config.get('save_interval', 300)  # 状态保存间隔（秒）
        self.max_state_history = self.config.get('max_state_history', 10)  # 历史状态最大数量
        
        # 状态数据
        self.state = {
            'last_update': time.time(),
            'uptime': 0,
            'restart_count': 0,
            'rtk_reset_count': 0,
            'last_rtk_reset': 0,
            'max_satellites': 0,
            'last_position': {
                'latitude': 0.0,
                'longitude': 0.0,
                'altitude': 0.0
            },
            'fix_quality': 0,
            'recovery_mode': False,
            'components': {},
            'history': []
        }
        
        # 线程安全
        self.state_lock = threading.RLock()
        self.save_thread = None
        self.is_running = False
        self.stop_event = threading.Event()
        
        # 确保状态目录存在
        self._ensure_state_dir()
        
        # 尝试加载上次状态
        self.load_last_state()
        
        self.logger.info("状态管理器初始化完成")
    
    def _ensure_state_dir(self):
        """确保状态目录存在"""
        try:
            os.makedirs(self.state_dir, exist_ok=True)
        except Exception as e:
            self.logger.error(f"创建状态目录失败: {str(e)}")
    
    def start(self):
        """启动状态管理器"""
        if self.is_running:
            self.logger.warning("状态管理器已经在运行")
            return
            
        self.logger.info("启动状态管理器")
        self.is_running = True
        self.stop_event.clear()
        
        # 启动自动保存线程
        self.save_thread = threading.Thread(target=self._auto_save_loop)
        self.save_thread.daemon = True
        self.save_thread.start()
    
    def stop(self):
        """停止状态管理器"""
        if not self.is_running:
            return
            
        self.logger.info("停止状态管理器")
        self.is_running = False
        self.stop_event.set()
        
        # 等待线程结束
        if self.save_thread and self.save_thread.is_alive():
            self.save_thread.join(timeout=5)
            
        # 保存最终状态
        self.save_state()
    
    def _auto_save_loop(self):
        """自动保存状态的循环"""
        self.logger.info("状态自动保存循环启动")
        
        while self.is_running:
            try:
                # 等待指定间隔或停止信号
                if self.stop_event.wait(self.save_interval):
                    break
                    
                # 保存当前状态
                self.save_state()
                
            except Exception as e:
                self.logger.error(f"自动保存状态时出错: {str(e)}")
                
        self.logger.info("状态自动保存循环已停止")
    
    def save_state(self) -> bool:
        """
        保存当前状态到文件
        
        Returns:
            bool: 是否成功保存
        """
        with self.state_lock:
            try:
                # 更新状态时间戳
                self.state['last_update'] = time.time()
                
                # 先将当前文件作为备份
                if os.path.exists(self.state_path):
                    try:
                        shutil.copy2(self.state_path, self.backup_file)
                    except:
                        pass
                
                # 确保状态目录存在
                os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
                
                # 写入状态文件
                with open(self.state_path, 'w') as f:
                    json.dump(self.state, f, indent=2)
                    
                self.logger.debug(f"状态已保存到: {self.state_path}")
                return True
                
            except Exception as e:
                self.logger.error(f"保存状态失败: {str(e)}")
                return False
    
    def load_last_state(self) -> bool:
        """
        加载上次保存的状态
        
        Returns:
            bool: 是否成功加载
        """
        with self.state_lock:
            try:
                # 检查状态文件是否存在
                if os.path.exists(self.state_path):
                    try:
                        # 尝试加载主状态文件
                        with open(self.state_path, 'r') as f:
                            loaded_state = json.load(f)
                        
                        # 合并加载的状态
                        self._merge_state(loaded_state)
                        
                        self.logger.info(f"已加载状态，上次更新时间: {time.ctime(self.state['last_update'])}")
                        return True
                    except Exception as e:
                        self.logger.error(f"加载主状态文件失败: {str(e)}")
                        
                        # 尝试从备份文件恢复
                        if os.path.exists(self.backup_file):
                            try:
                                with open(self.backup_file, 'r') as f:
                                    loaded_state = json.load(f)
                                
                                # 合并加载的状态
                                self._merge_state(loaded_state)
                                
                                self.logger.info(f"已从备份加载状态，上次更新时间: {time.ctime(self.state['last_update'])}")
                                return True
                            except Exception as e:
                                self.logger.error(f"加载备份状态文件失败: {str(e)}")
                
                self.logger.info("没有找到有效的状态文件，使用默认状态")
                
                # 增加重启计数
                self.state['restart_count'] += 1
                return False
                
            except Exception as e:
                self.logger.error(f"加载状态时出错: {str(e)}")
                return False
    
    def _merge_state(self, loaded_state: Dict[str, Any]):
        """
        合并加载的状态到当前状态
        
        Args:
            loaded_state: 加载的状态数据
        """
        # 备份当前状态作为历史记录
        current_state_copy = self.state.copy()
        del current_state_copy['history']  # 不复制历史记录
        
        # 更新状态
        for key, value in loaded_state.items():
            if key != 'history':  # 单独处理历史记录
                self.state[key] = value
                
        # 更新重启计数
        self.state['restart_count'] += 1
        
        # 处理历史记录
        if 'history' in loaded_state and isinstance(loaded_state['history'], list):
            self.state['history'] = loaded_state['history']
            
        # 添加上一个状态到历史记录
        self.state['history'].append({
            'timestamp': current_state_copy['last_update'],
            'restart_count': current_state_copy['restart_count'],
            'fix_quality': current_state_copy['fix_quality'],
            'position': current_state_copy['last_position']
        })
        
        # 限制历史记录大小
        while len(self.state['history']) > self.max_state_history:
            self.state['history'].pop(0)
    
    def update_value(self, key: str, value: Any) -> bool:
        """
        更新状态中的单个值
        
        Args:
            key: 要更新的键
            value: 新值
            
        Returns:
            bool: 是否成功更新
        """
        with self.state_lock:
            try:
                # 支持嵌套键，如 "last_position.latitude"
                if '.' in key:
                    parts = key.split('.')
                    parent = self.state
                    for i in range(len(parts) - 1):
                        if parts[i] not in parent:
                            parent[parts[i]] = {}
                        parent = parent[parts[i]]
                    parent[parts[-1]] = value
                else:
                    self.state[key] = value
                
                return True
                
            except Exception as e:
                self.logger.error(f"更新状态值失败 {key}: {str(e)}")
                return False
    
    def update_position(self, latitude: float, longitude: float, altitude: float, quality: int) -> bool:
        """
        更新位置信息
        
        Args:
            latitude: 纬度
            longitude: 经度
            altitude: 海拔
            quality: 定位质量
            
        Returns:
            bool: 是否成功更新
        """
        with self.state_lock:
            try:
                self.state['last_position'] = {
                    'latitude': latitude,
                    'longitude': longitude,
                    'altitude': altitude,
                    'timestamp': time.time()
                }
                self.state['fix_quality'] = quality
                return True
                
            except Exception as e:
                self.logger.error(f"更新位置信息失败: {str(e)}")
                return False
    
    def update_satellites(self, count: int) -> bool:
        """
        更新卫星数量
        
        Args:
            count: 卫星数量
            
        Returns:
            bool: 是否成功更新
        """
        with self.state_lock:
            try:
                if count > self.state['max_satellites']:
                    self.state['max_satellites'] = count
                    
                return True
                
            except Exception as e:
                self.logger.error(f"更新卫星数量失败: {str(e)}")
                return False
    
    def update_rtk_reset(self) -> bool:
        """
        更新RTK重置信息
        
        Returns:
            bool: 是否成功更新
        """
        with self.state_lock:
            try:
                self.state['rtk_reset_count'] += 1
                self.state['last_rtk_reset'] = time.time()
                return True
                
            except Exception as e:
                self.logger.error(f"更新RTK重置信息失败: {str(e)}")
                return False
    
    def get_value(self, key: str, default: Any = None) -> Any:
        """
        获取状态中的单个值
        
        Args:
            key: 要获取的键
            default: 默认值
            
        Returns:
            Any: 获取的值，如果不存在则返回默认值
        """
        with self.state_lock:
            try:
                # 支持嵌套键，如 "last_position.latitude"
                if '.' in key:
                    parts = key.split('.')
                    value = self.state
                    for part in parts:
                        if part not in value:
                            return default
                        value = value[part]
                    return value
                else:
                    return self.state.get(key, default)
                    
            except Exception as e:
                self.logger.error(f"获取状态值失败 {key}: {str(e)}")
                return default
    
    def get_state(self) -> Dict[str, Any]:
        """
        获取完整的状态数据
        
        Returns:
            dict: 状态数据的副本
        """
        with self.state_lock:
            return self.state.copy()
    
    def get_component_state(self, component_name: str) -> Dict[str, Any]:
        """
        获取组件状态
        
        Args:
            component_name: 组件名称
            
        Returns:
            dict: 组件状态
        """
        with self.state_lock:
            components = self.state.get('components', {})
            return components.get(component_name, {}).copy()
    
    def update_component_state(self, component_name: str, state_data: Dict[str, Any]) -> bool:
        """
        更新组件状态
        
        Args:
            component_name: 组件名称
            state_data: 状态数据
            
        Returns:
            bool: 是否成功更新
        """
        with self.state_lock:
            try:
                if 'components' not in self.state:
                    self.state['components'] = {}
                    
                if component_name not in self.state['components']:
                    self.state['components'][component_name] = {}
                    
                # 更新组件状态
                self.state['components'][component_name].update(state_data)
                return True
                
            except Exception as e:
                self.logger.error(f"更新组件状态失败 {component_name}: {str(e)}")
                return False
    
    def set_recovery_mode(self, enabled: bool) -> bool:
        """
        设置恢复模式
        
        Args:
            enabled: 是否启用恢复模式
            
        Returns:
            bool: 是否成功设置
        """
        with self.state_lock:
            try:
                self.state['recovery_mode'] = enabled
                
                # 立即保存状态
                self.save_state()
                
                self.logger.info(f"{'启用' if enabled else '禁用'}恢复模式")
                return True
                
            except Exception as e:
                self.logger.error(f"设置恢复模式失败: {str(e)}")
                return False
    
    def is_recovery_mode(self) -> bool:
        """
        检查是否处于恢复模式
        
        Returns:
            bool: 是否处于恢复模式
        """
        with self.state_lock:
            return self.state.get('recovery_mode', False)
    
    def get_restart_count(self) -> int:
        """
        获取重启次数
        
        Returns:
            int: 重启次数
        """
        with self.state_lock:
            return self.state.get('restart_count', 0)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取状态管理器统计信息
        
        Returns:
            dict: 统计信息
        """
        with self.state_lock:
            stats = {
                'last_update': self.state.get('last_update', 0),
                'last_update_time': time.ctime(self.state.get('last_update', 0)),
                'restart_count': self.state.get('restart_count', 0),
                'rtk_reset_count': self.state.get('rtk_reset_count', 0),
                'recovery_mode': self.state.get('recovery_mode', False),
                'history_count': len(self.state.get('history', [])),
                'components_count': len(self.state.get('components', {}))
            }
            
            # 添加最后位置信息
            last_position = self.state.get('last_position', {})
            if last_position:
                stats['has_position'] = (
                    last_position.get('latitude', 0) != 0 or 
                    last_position.get('longitude', 0) != 0
                )
            
            return stats