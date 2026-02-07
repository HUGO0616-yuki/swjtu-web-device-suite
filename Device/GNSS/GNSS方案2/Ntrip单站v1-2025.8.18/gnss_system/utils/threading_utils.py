"""
线程工具 - 提供线程安全和增强的线程类
"""

import threading
import logging
import time
import traceback
from datetime import datetime

class SafeThread(threading.Thread):
    """
    安全线程类，提供异常捕获和日志记录功能
    
    继承自threading.Thread，但增加了异常处理和日志记录功能，
    以及状态跟踪和监控能力。
    """
    
    def __init__(self, *args, **kwargs):
        """
        初始化安全线程
        
        Args:
            *args: 传递给threading.Thread的参数
            **kwargs: 传递给threading.Thread的关键字参数
        """
        super().__init__(*args, **kwargs)
        self.logger = logging.getLogger(f"SafeThread-{self.name}")
        self.exception = None
        self.traceback = None
        self.start_time = None
        self.end_time = None
        self.run_count = 0
        self.max_errors = kwargs.get('max_errors', 3)
        self.error_count = 0
        self.last_error_time = None
        self.original_run = self.run
        self.run = self._safe_run
    
    def _safe_run(self):
        """
        安全运行线程的目标函数，捕获所有异常
        """
        self.start_time = datetime.now()
        try:
            self.logger.debug(f"线程 {self.name} 开始运行")
            self.original_run()
            self.logger.debug(f"线程 {self.name} 正常结束")
        except Exception as e:
            self.exception = e
            self.traceback = traceback.format_exc()
            self.error_count += 1
            self.last_error_time = datetime.now()
            self.logger.error(f"线程 {self.name} 发生异常: {str(e)}")
            self.logger.debug(self.traceback)
        finally:
            self.end_time = datetime.now()
            self.run_count += 1
    
    def get_status(self):
        """
        获取线程状态信息
        
        Returns:
            dict: 线程状态信息
        """
        status = {
            'name': self.name,
            'is_alive': self.is_alive(),
            'daemon': self.daemon,
            'run_count': self.run_count,
            'error_count': self.error_count
        }
        
        if self.start_time:
            status['start_time'] = self.start_time.strftime('%Y-%m-%d %H:%M:%S')
            
        if self.end_time:
            status['end_time'] = self.end_time.strftime('%Y-%m-%d %H:%M:%S')
            status['duration'] = (self.end_time - self.start_time).total_seconds()
            
        if self.exception:
            status['last_error'] = str(self.exception)
            
        if self.last_error_time:
            status['last_error_time'] = self.last_error_time.strftime('%Y-%m-%d %H:%M:%S')
            
        return status
    
    def should_restart(self):
        """
        判断线程是否应该重启
        
        Returns:
            bool: 是否应该重启线程
        """
        # 如果线程还活着，不需要重启
        if self.is_alive():
            return False
            
        # 如果没有异常，不需要重启
        if not self.exception:
            return False
            
        # 如果错误次数超过限制，不要重启
        if self.error_count >= self.max_errors:
            return False
            
        # 检查最后错误时间，如果是刚发生的错误，给一点冷却时间
        if self.last_error_time:
            cooling_period = 5  # 5秒冷却期
            if (datetime.now() - self.last_error_time).total_seconds() < cooling_period:
                return False
                
        return True


class ThreadManager:
    """
    线程管理器，用于管理和监控多个线程
    """
    
    def __init__(self, name="ThreadManager"):
        """
        初始化线程管理器
        
        Args:
            name: 管理器名称
        """
        self.name = name
        self.logger = logging.getLogger(f"ThreadManager-{name}")
        self.threads = {}
        self.lock = threading.RLock()
    
    def add_thread(self, thread_id, target, args=(), kwargs=None, daemon=True, **thread_kwargs):
        """
        添加线程到管理器
        
        Args:
            thread_id: 线程唯一标识
            target: 线程目标函数
            args: 传递给目标函数的参数
            kwargs: 传递给目标函数的关键字参数
            daemon: 是否为守护线程
            **thread_kwargs: 传递给SafeThread的额外参数
            
        Returns:
            SafeThread: 创建的线程对象
        """
        with self.lock:
            if thread_id in self.threads and self.threads[thread_id].is_alive():
                self.logger.warning(f"线程 {thread_id} 已存在且仍在运行")
                return self.threads[thread_id]
            
            # 创建安全线程
            thread_kwargs = thread_kwargs or {}
            thread = SafeThread(
                target=target,
                args=args,
                kwargs=kwargs or {},
                daemon=daemon,
                name=f"{self.name}-{thread_id}",
                **thread_kwargs
            )
            
            self.threads[thread_id] = thread
            self.logger.debug(f"添加线程: {thread_id}")
            return thread
    
    def start_thread(self, thread_id):
        """
        启动指定线程
        
        Args:
            thread_id: 线程唯一标识
            
        Returns:
            bool: 是否成功启动
        """
        with self.lock:
            if thread_id not in self.threads:
                self.logger.error(f"线程 {thread_id} 不存在")
                return False
                
            thread = self.threads[thread_id]
            if thread.is_alive():
                self.logger.warning(f"线程 {thread_id} 已在运行中")
                return True
                
            try:
                thread.start()
                self.logger.debug(f"启动线程: {thread_id}")
                return True
            except Exception as e:
                self.logger.error(f"启动线程 {thread_id} 失败: {str(e)}")
                return False
    
    def start_all(self):
        """
        启动所有未运行的线程
        
        Returns:
            int: 成功启动的线程数
        """
        with self.lock:
            started = 0
            for thread_id, thread in self.threads.items():
                if not thread.is_alive():
                    try:
                        thread.start()
                        started += 1
                    except Exception as e:
                        self.logger.error(f"启动线程 {thread_id} 失败: {str(e)}")
            
            self.logger.info(f"已启动 {started} 个线程")
            return started
    
    def stop_thread(self, thread_id, timeout=2):
        """
        等待指定线程结束
        
        Args:
            thread_id: 线程唯一标识
            timeout: 等待超时时间（秒）
            
        Returns:
            bool: 线程是否已结束
        """
        with self.lock:
            if thread_id not in self.threads:
                self.logger.error(f"线程 {thread_id} 不存在")
                return True
                
            thread = self.threads[thread_id]
            if not thread.is_alive():
                return True
                
            # 对于守护线程，我们无法直接停止，只能等待
            thread.join(timeout)
            result = not thread.is_alive()
            
            if result:
                self.logger.debug(f"线程 {thread_id} 已停止")
            else:
                self.logger.warning(f"线程 {thread_id} 等待超时，仍在运行")
                
            return result
    
    def stop_all(self, timeout=2):
        """
        停止所有线程
        
        Args:
            timeout: 每个线程的等待超时时间（秒）
            
        Returns:
            bool: 是否所有线程都已结束
        """
        with self.lock:
            all_stopped = True
            for thread_id, thread in self.threads.items():
                if thread.is_alive():
                    thread.join(timeout)
                    if thread.is_alive():
                        all_stopped = False
                        self.logger.warning(f"线程 {thread_id} 等待超时，仍在运行")
            
            if all_stopped:
                self.logger.info("所有线程已停止")
            else:
                self.logger.warning("部分线程仍在运行")
                
            return all_stopped
    
    def get_thread_status(self, thread_id):
        """
        获取指定线程的状态
        
        Args:
            thread_id: 线程唯一标识
            
        Returns:
            dict: 线程状态，如果线程不存在则返回None
        """
        with self.lock:
            if thread_id not in self.threads:
                return None
                
            return self.threads[thread_id].get_status()
    
    def get_all_status(self):
        """
        获取所有线程的状态
        
        Returns:
            dict: 线程ID到状态的映射
        """
        with self.lock:
            return {thread_id: thread.get_status() for thread_id, thread in self.threads.items()}
    
    def check_threads(self):
        """
        检查所有线程状态，尝试重启需要重启的线程
        
        Returns:
            int: 重启的线程数
        """
        with self.lock:
            restarted = 0
            for thread_id, thread in list(self.threads.items()):
                if not thread.is_alive() and thread.should_restart():
                    self.logger.warning(f"线程 {thread_id} 异常终止，尝试重启")
                    
                    # 创建新的线程对象
                    old_thread = self.threads[thread_id]
                    new_thread = SafeThread(
                        target=old_thread._target,
                        args=old_thread._args,
                        kwargs=old_thread._kwargs,
                        daemon=old_thread.daemon,
                        name=old_thread.name
                    )
                    
                    # 替换并启动新线程
                    self.threads[thread_id] = new_thread
                    new_thread.start()
                    restarted += 1
            
            if restarted > 0:
                self.logger.info(f"已重启 {restarted} 个线程")
                
            return restarted
