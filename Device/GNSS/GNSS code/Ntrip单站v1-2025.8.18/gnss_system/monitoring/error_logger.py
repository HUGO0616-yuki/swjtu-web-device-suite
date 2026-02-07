"""
错误日志模块 - 集中处理系统错误日志
提供统一的日志记录功能和文件轮转
"""

import os
import logging
import logging.handlers
import time
import datetime
from typing import Dict, Any, Optional

class ErrorLogger:
    """错误日志记录器类"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化错误日志记录器
        
        Args:
            config: 配置参数
        """
        self.config = config or {}
        
        # 日志配置
        self.log_level = self._get_log_level(self.config.get('level', 'INFO'))
        self.log_format = self.config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        self.date_format = self.config.get('date_format', '%Y-%m-%d %H:%M:%S')
        
        # 文件配置
        self.base_dir = self.config.get('base_dir', '.')
        self.log_dir = os.path.join(self.base_dir, self.config.get('log_dir', 'logs'))
        self.error_log_file = os.path.join(self.log_dir, self.config.get('error_file', 'error.log'))
        self.all_log_file = os.path.join(self.log_dir, self.config.get('all_file', 'all.log'))
        
        # 轮转配置
        self.max_size = self.config.get('max_size', 10 * 1024 * 1024)  # 10MB
        self.backup_count = self.config.get('backup_count', 5)
        
        # 确保日志目录存在
        self._ensure_log_dir()
        
        # 创建主日志记录器
        self.logger = self._setup_logger()
        
        # 组件错误计数
        self.error_counts = {}
        
        # 记录初始化完成
        self.logger.info("错误日志记录器初始化完成")
    
    def _get_log_level(self, level_str: str) -> int:
        """
        将日志级别字符串转换为日志级别常量
        
        Args:
            level_str: 日志级别字符串
            
        Returns:
            int: 日志级别常量
        """
        level_map = {
            'DEBUG': logging.DEBUG,
            'INFO': logging.INFO,
            'WARNING': logging.WARNING,
            'ERROR': logging.ERROR,
            'CRITICAL': logging.CRITICAL
        }
        
        return level_map.get(level_str.upper(), logging.INFO)
    
    def _ensure_log_dir(self):
        """确保日志目录存在"""
        try:
            # 创建基本日志目录
            os.makedirs(self.log_dir, exist_ok=True)
            
            # 创建按日期分组的子目录
            today = datetime.datetime.now().strftime('%Y%m%d')
            date_log_dir = os.path.join(self.log_dir, today)
            os.makedirs(date_log_dir, exist_ok=True)
            
        except Exception as e:
            print(f"创建日志目录失败: {str(e)}")
    
    def _setup_logger(self) -> logging.Logger:
        """
        设置日志记录器
        
        Returns:
            logging.Logger: 配置好的日志记录器
        """
        # 创建日志格式化器
        formatter = logging.Formatter(self.log_format, self.date_format)
        
        # 创建主日志记录器
        logger = logging.getLogger('ErrorLogger')
        logger.setLevel(self.log_level)
        
        # 清除现有处理器
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        
        # 添加控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(self.log_level)
        logger.addHandler(console_handler)
        
        # 添加错误日志文件处理器
        try:
            error_handler = logging.handlers.RotatingFileHandler(
                self.error_log_file,
                maxBytes=self.max_size,
                backupCount=self.backup_count
            )
            error_handler.setLevel(logging.ERROR)
            error_handler.setFormatter(formatter)
            logger.addHandler(error_handler)
        except Exception as e:
            logger.error(f"创建错误日志文件处理器失败: {str(e)}")
        
        # 添加全部日志文件处理器
        try:
            all_handler = logging.handlers.RotatingFileHandler(
                self.all_log_file,
                maxBytes=self.max_size,
                backupCount=self.backup_count
            )
            all_handler.setLevel(self.log_level)
            all_handler.setFormatter(formatter)
            logger.addHandler(all_handler)
        except Exception as e:
            logger.error(f"创建全部日志文件处理器失败: {str(e)}")
        
        return logger
    
    def setup_component_logger(self, component_name: str) -> logging.Logger:
        """
        为组件设置专用日志记录器
        
        Args:
            component_name: 组件名称
            
        Returns:
            logging.Logger: 组件专用日志记录器
        """
        # 创建日志格式化器
        formatter = logging.Formatter(self.log_format, self.date_format)
        
        # 创建组件日志记录器
        logger = logging.getLogger(component_name)
        logger.setLevel(self.log_level)
        
        # 清除现有处理器
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        
        # 添加控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(self.log_level)
        logger.addHandler(console_handler)
        
        # 添加组件日志文件处理器
        try:
            # 为组件创建单独的日志文件
            component_log_file = os.path.join(self.log_dir, f"{component_name}.log")
            
            component_handler = logging.handlers.RotatingFileHandler(
                component_log_file,
                maxBytes=self.max_size,
                backupCount=self.backup_count
            )
            component_handler.setFormatter(formatter)
            component_handler.setLevel(self.log_level)
            logger.addHandler(component_handler)
        except Exception as e:
            self.logger.error(f"为组件 {component_name} 创建日志文件处理器失败: {str(e)}")
        
        return logger
    
    def log_error(self, component_name: str, message: str, exception: Optional[Exception] = None):
        """
        记录组件错误
        
        Args:
            component_name: 组件名称
            message: 错误消息
            exception: 异常对象，可选
        """
        # 更新错误计数
        if component_name not in self.error_counts:
            self.error_counts[component_name] = 0
        self.error_counts[component_name] += 1
        
        # 记录错误
        if exception:
            self.logger.error(f"[{component_name}] {message}: {str(exception)}", exc_info=exception)
        else:
            self.logger.error(f"[{component_name}] {message}")
    
    def log_critical(self, component_name: str, message: str, exception: Optional[Exception] = None):
        """
        记录严重错误
        
        Args:
            component_name: 组件名称
            message: 错误消息
            exception: 异常对象，可选
        """
        # 更新错误计数
        if component_name not in self.error_counts:
            self.error_counts[component_name] = 0
        self.error_counts[component_name] += 1
        
        # 记录严重错误
        if exception:
            self.logger.critical(f"[{component_name}] {message}: {str(exception)}", exc_info=exception)
        else:
            self.logger.critical(f"[{component_name}] {message}")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取日志记录器统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = {
            'error_counts': self.error_counts.copy(),
            'total_errors': sum(self.error_counts.values()),
            'log_level': logging.getLevelName(self.log_level),
            'log_dir': self.log_dir,
            'error_log_file': self.error_log_file,
            'all_log_file': self.all_log_file
        }
        
        return stats

# 创建单例实例
_error_logger = None

def setup_logger(config: Dict[str, Any] = None) -> ErrorLogger:
    """
    设置全局错误日志记录器
    
    Args:
        config: 配置参数
        
    Returns:
        ErrorLogger: 错误日志记录器实例
    """
    global _error_logger
    
    if _error_logger is None:
        _error_logger = ErrorLogger(config)
        
    return _error_logger

def get_logger() -> ErrorLogger:
    """
    获取全局错误日志记录器
    
    Returns:
        ErrorLogger: 错误日志记录器实例
    """
    global _error_logger
    
    if _error_logger is None:
        _error_logger = setup_logger()
        
    return _error_logger