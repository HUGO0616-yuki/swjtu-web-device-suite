#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动重连和错误恢复管理器
处理MQTT、串口等连接的自动重连和错误恢复
"""

import time
import logging
import threading
import random
from typing import Dict, Callable, Optional, Any


class RecoveryManager:
    def __init__(self, logger=None):
        """初始化恢复管理器"""
        self.logger = logger or logging.getLogger("recovery_manager")
        
        # 重连配置
        self.reconnect_config = {
            "mqtt": {
                "max_attempts": 10,
                "base_delay": 2,
                "max_delay": 300,
                "jitter": 0.5
            },
            "serial": {
                "max_attempts": 5,
                "base_delay": 1,
                "max_delay": 30,
                "jitter": 0.2
            },
            "ntrip": {
                "max_attempts": 10,
                "base_delay": 5,
                "max_delay": 600,
                "jitter": 0.5
            }
        }
        
        # 重连状态
        self.reconnect_status = {
            "mqtt": {
                "attempts": 0,
                "last_attempt": 0,
                "in_progress": False,
                "success_callback": None,
                "failure_callback": None
            },
            "serial": {
                "attempts": 0,
                "last_attempt": 0,
                "in_progress": False,
                "success_callback": None,
                "failure_callback": None
            },
            "ntrip": {
                "attempts": 0,
                "last_attempt": 0,
                "in_progress": False,
                "success_callback": None,
                "failure_callback": None
            }
        }
        
        # 恢复动作
        self.recovery_actions = {
            "mqtt": [],
            "serial": [],
            "ntrip": [],
            "system": []
        }
        
        # 恢复线程
        self.running = True
        self.recovery_thread = threading.Thread(target=self._recovery_task, daemon=True)
        self.recovery_thread.start()
        
        self.logger.info("恢复管理器已初始化")
    
    def register_reconnect_callbacks(self, connection_type: str, 
                                   reconnect_func: Callable[[], bool],
                                   success_callback: Optional[Callable[[], None]] = None,
                                   failure_callback: Optional[Callable[[], None]] = None):
        """
        注册重连回调函数
        
        参数:
            connection_type: 连接类型 ('mqtt', 'serial', 'ntrip')
            reconnect_func: 重连函数，返回布尔值表示是否成功
            success_callback: 重连成功回调
            failure_callback: 重连失败回调
        """
        if connection_type not in self.reconnect_status:
            self.logger.error(f"未知的连接类型: {connection_type}")
            return
        
        # 添加到恢复动作列表
        self.recovery_actions[connection_type].append(reconnect_func)
        
        # 设置回调
        if success_callback:
            self.reconnect_status[connection_type]["success_callback"] = success_callback
        if failure_callback:
            self.reconnect_status[connection_type]["failure_callback"] = failure_callback
        
        self.logger.info(f"已注册 {connection_type} 重连回调")
    
    def trigger_reconnect(self, connection_type: str) -> bool:
        """
        触发重连过程
        
        参数:
            connection_type: 连接类型 ('mqtt', 'serial', 'ntrip')
            
        返回:
            bool: 是否已触发重连
        """
        if connection_type not in self.reconnect_status:
            self.logger.error(f"未知的连接类型: {connection_type}")
            return False
        
        # 如果已经在重连中，不再触发
        if self.reconnect_status[connection_type]["in_progress"]:
            self.logger.debug(f"{connection_type} 重连已在进行中")
            return False
        
        # 更新状态
        self.reconnect_status[connection_type]["in_progress"] = True
        self.reconnect_status[connection_type]["last_attempt"] = time.time()
        
        self.logger.info(f"触发 {connection_type} 重连")
        return True
    
    def reset_reconnect_attempts(self, connection_type: str):
        """重置重连尝试计数"""
        if connection_type in self.reconnect_status:
            self.reconnect_status[connection_type]["attempts"] = 0
            self.logger.debug(f"重置 {connection_type} 重连尝试计数")
    
    def _recovery_task(self):
        """恢复任务，处理重连和错误恢复"""
        self.logger.info("恢复线程已启动")
        
        while self.running:
            try:
                # 检查各连接类型是否需要重连
                for conn_type in self.reconnect_status:
                    self._check_reconnect(conn_type)
                
                # 休眠一段时间
                time.sleep(1)
                
            except Exception as e:
                self.logger.error(f"恢复任务异常: {str(e)}")
                time.sleep(10)  # 出错后等待10秒再继续
    
    def _check_reconnect(self, connection_type: str):
        """检查是否需要执行重连"""
        status = self.reconnect_status[connection_type]
        config = self.reconnect_config[connection_type]
        
        # 如果不在重连过程中，直接返回
        if not status["in_progress"]:
            return
        
        # 检查是否达到最大尝试次数
        if status["attempts"] >= config["max_attempts"]:
            self.logger.warning(f"{connection_type} 重连失败，已达到最大尝试次数 {config['max_attempts']}")
            status["in_progress"] = False
            
            # 调用失败回调
            if status["failure_callback"]:
                try:
                    status["failure_callback"]()
                except Exception as e:
                    self.logger.error(f"调用 {connection_type} 失败回调时出错: {str(e)}")
            
            return
        
        # 计算下一次重连延迟
        current_time = time.time()
        elapsed = current_time - status["last_attempt"]
        
        # 使用指数退避策略
        delay = min(config["base_delay"] * (2 ** status["attempts"]), config["max_delay"])
        
        # 添加随机抖动
        jitter = random.uniform(-config["jitter"], config["jitter"]) * delay
        delay += jitter
        
        # 检查是否达到延迟时间
        if elapsed < delay:
            return
        
        # 执行重连
        self.logger.info(f"尝试 {connection_type} 重连 (尝试 {status['attempts'] + 1}/{config['max_attempts']})")
        
        success = False
        for action in self.recovery_actions[connection_type]:
            try:
                if action():
                    success = True
                    break
            except Exception as e:
                self.logger.error(f"{connection_type} 重连动作执行出错: {str(e)}")
        
        # 更新状态
        status["attempts"] += 1
        status["last_attempt"] = current_time
        
        if success:
            self.logger.info(f"{connection_type} 重连成功")
            status["in_progress"] = False
            status["attempts"] = 0
            
            # 调用成功回调
            if status["success_callback"]:
                try:
                    status["success_callback"]()
                except Exception as e:
                    self.logger.error(f"调用 {connection_type} 成功回调时出错: {str(e)}")
    
    def stop(self):
        """停止恢复管理器"""
        self.running = False
        
        # 等待恢复线程结束
        if self.recovery_thread and self.recovery_thread.is_alive():
            self.recovery_thread.join(timeout=2)
        
        self.logger.info("恢复管理器已停止")
