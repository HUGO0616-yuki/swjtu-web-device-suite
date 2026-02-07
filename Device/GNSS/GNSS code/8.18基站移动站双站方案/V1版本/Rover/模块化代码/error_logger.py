"""
错误处理和日志模块
提供错误处理、日志记录和重启功能
"""
import os
import sys
import traceback
import logging
import time
from datetime import datetime
from typing import Dict, Any, Callable, Optional


class ErrorLogger:
    def __init__(self, app_name: str, log_dir: str = "./logs"):
        """
        初始化错误处理器
        
        Args:
            app_name: 应用名称
            log_dir: 日志目录
        """
        self.app_name = app_name
        self.log_dir = log_dir
        
        # 确保日志目录存在
        os.makedirs(log_dir, exist_ok=True)
        
        # 错误统计
        self.error_stats = {
            "total_errors": 0,
            "total_warnings": 0,
            "total_criticals": 0,
            "error_types": {},
            "last_error_time": 0,
            "error_count_by_hour": {},
            "most_frequent_errors": [],
            "startup_time": time.time(),
            "restart_count": 0
        }
        
        # 设置日志
        self._setup_logging()
        
        # 恢复点
        self.recovery_points = {}
        
        # 重启标记文件
        self.restart_mark_path = os.path.join(log_dir, ".restart_mark")
        
        # 加载重启历史
        self._load_restart_history()
        
        # 安装全局异常处理器
        sys.excepthook = self.handle_exception
        
        # 记录启动信息
        self.logger.info(f"{app_name} 已启动")
    
    def _setup_logging(self):
        """设置日志配置"""
        # 创建日志文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = os.path.join(self.log_dir, f"{self.app_name}_{timestamp}.log")
        
        # 配置根日志记录器
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        
        # 创建文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # 创建控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        # 创建格式化器
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # 添加处理器到根日志记录器
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
        
        # 创建自定义处理器（用于统计错误）
        stat_handler = self._create_stat_handler()
        stat_handler.setLevel(logging.WARNING)
        root_logger.addHandler(stat_handler)
        
        # 创建应用日志记录器
        self.logger = logging.getLogger(self.app_name)
    
    def _create_stat_handler(self):
        """创建统计错误的日志处理器"""
        
        class StatHandler(logging.Handler):
            def __init__(self, error_stats):
                super().__init__()
                self.error_stats = error_stats
                
            def emit(self, record):
                # 更新错误统计
                if record.levelno >= logging.ERROR:
                    self.error_stats["total_errors"] += 1
                    
                    # 记录错误类型
                    error_type = record.getMessage().split(':', 1)[0] if ':' in record.getMessage() else "Unknown"
                    if error_type not in self.error_stats["error_types"]:
                        self.error_stats["error_types"][error_type] = 0
                    self.error_stats["error_types"][error_type] += 1
                    
                    # 记录最后错误时间
                    self.error_stats["last_error_time"] = time.time()
                    
                    # 记录按小时统计的错误数
                    hour = datetime.now().strftime("%Y-%m-%d %H")
                    if hour not in self.error_stats["error_count_by_hour"]:
                        self.error_stats["error_count_by_hour"][hour] = 0
                    self.error_stats["error_count_by_hour"][hour] += 1
                    
                elif record.levelno >= logging.WARNING:
                    self.error_stats["total_warnings"] += 1
                    
                # 更新最常见错误列表
                if record.levelno >= logging.ERROR:
                    error_msg = record.getMessage()
                    
                    # 查找是否已存在类似错误
                    found = False
                    for i, (count, msg) in enumerate(self.error_stats["most_frequent_errors"]):
                        if error_msg.startswith(msg[:20]):  # 简单比较前20个字符
                            self.error_stats["most_frequent_errors"][i] = (count + 1, msg)
                            found = True
                            break
                            
                    if not found:
                        self.error_stats["most_frequent_errors"].append((1, error_msg))
                        
                    # 按出现频率排序
                    self.error_stats["most_frequent_errors"].sort(reverse=True)
                    
                    # 保留前10个
                    self.error_stats["most_frequent_errors"] = self.error_stats["most_frequent_errors"][:10]
                    
        return StatHandler(self.error_stats)
    
    def _load_restart_history(self):
        """加载重启历史"""
        try:
            if os.path.exists(self.restart_mark_path):
                with open(self.restart_mark_path, 'r') as f:
                    self.error_stats["restart_count"] = int(f.read().strip() or "0")
        except Exception as e:
            self.logger.error(f"加载重启历史失败: {e}")
            
    def _save_restart_mark(self):
        """保存重启标记"""
        try:
            with open(self.restart_mark_path, 'w') as f:
                f.write(str(self.error_stats["restart_count"] + 1))
        except Exception as e:
            self.logger.error(f"保存重启标记失败: {e}")
            
    def handle_exception(self, exc_type, exc_value, exc_traceback):
        """处理未捕获的异常"""
        # 忽略KeyboardInterrupt异常
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
            
        # 记录异常信息
        self.logger.critical(
            "未捕获的异常",
            exc_info=(exc_type, exc_value, exc_traceback)
        )
        
        # 尝试恢复
        self.try_recover()
        
    def register_recovery_point(self, name: str, recovery_func: Callable):
        """
        注册恢复点
        
        Args:
            name: 恢复点名称
            recovery_func: 恢复函数
        """
        self.recovery_points[name] = recovery_func
        self.logger.debug(f"已注册恢复点: {name}")
        
    def try_recover(self, specific_point: Optional[str] = None):
        """
        尝试恢复
        
        Args:
            specific_point: 指定恢复点，如果为None则尝试所有恢复点
        """
        if specific_point:
            if specific_point in self.recovery_points:
                try:
                    self.logger.info(f"尝试恢复点: {specific_point}")
                    self.recovery_points[specific_point]()
                    self.logger.info(f"恢复成功: {specific_point}")
                except Exception as e:
                    self.logger.error(f"恢复失败: {specific_point}, 错误: {e}")
            else:
                self.logger.warning(f"未找到恢复点: {specific_point}")
        else:
            # 尝试所有恢复点
            for name, func in self.recovery_points.items():
                try:
                    self.logger.info(f"尝试恢复点: {name}")
                    func()
                    self.logger.info(f"恢复成功: {name}")
                except Exception as e:
                    self.logger.error(f"恢复失败: {name}, 错误: {e}")
                    
    def restart_application(self):
        """重启应用程序"""
        self.logger.warning("准备重启应用程序...")
        
        # 保存重启标记
        self._save_restart_mark()
        
        # 在Linux系统上，可以使用systemd重启服务
        if os.name == 'posix':
            try:
                # 尝试获取服务名称
                service_name = os.environ.get('SERVICE_NAME', f"{self.app_name}.service")
                
                self.logger.info(f"尝试重启服务: {service_name}")
                os.system(f"systemctl restart {service_name}")
                
                # 如果重启命令执行成功但脚本仍在运行，则退出
                self.logger.info("重启命令已执行，程序将退出")
                sys.exit(0)
                
            except Exception as e:
                self.logger.error(f"通过systemd重启失败: {e}")
                
        # 如果不是Linux或systemd重启失败，尝试直接重启Python进程
        try:
            self.logger.info("尝试直接重启Python进程")
            os.execv(sys.executable, ['python'] + sys.argv)
        except Exception as e:
            self.logger.error(f"直接重启Python进程失败: {e}")
            
        # 如果所有重启方法都失败，则退出
        self.logger.critical("所有重启方法都失败，程序将退出")
        sys.exit(1)
        
    def get_stats(self) -> Dict[str, Any]:
        """
        获取错误统计信息
        
        Returns:
            Dict: 错误统计信息
        """
        # 计算运行时间
        uptime = time.time() - self.error_stats["startup_time"]
        
        # 添加运行时间到统计信息
        stats = self.error_stats.copy()
        stats["uptime"] = uptime
        stats["uptime_formatted"] = self._format_duration(uptime)
        
        # 计算错误率
        if uptime > 0:
            stats["errors_per_hour"] = (stats["total_errors"] / uptime) * 3600
        else:
            stats["errors_per_hour"] = 0
            
        return stats
        
    def _format_duration(self, seconds: float) -> str:
        """
        格式化时间间隔
        
        Args:
            seconds: 秒数
            
        Returns:
            str: 格式化后的时间间隔
        """
        days, remainder = divmod(int(seconds), 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        parts = []
        if days > 0:
            parts.append(f"{days}天")
        if hours > 0 or days > 0:
            parts.append(f"{hours}小时")
        if minutes > 0 or hours > 0 or days > 0:
            parts.append(f"{minutes}分")
        parts.append(f"{seconds}秒")
        
        return "".join(parts)
        
    def log_error(self, message: str, exc_info=None):
        """
        记录错误
        
        Args:
            message: 错误信息
            exc_info: 异常信息
        """
        self.logger.error(message, exc_info=exc_info)
        
    def log_warning(self, message: str):
        """
        记录警告
        
        Args:
            message: 警告信息
        """
        self.logger.warning(message)
        
    def log_info(self, message: str):
        """
        记录信息
        
        Args:
            message: 信息
        """
        self.logger.info(message)
        
    def log_debug(self, message: str):
        """
        记录调试信息
        
        Args:
            message: 调试信息
        """
        self.logger.debug(message)
        
    def should_restart_on_error(self, error_count_threshold: int = 10, time_window: int = 3600) -> bool:
        """
        根据错误频率判断是否应该重启
        
        Args:
            error_count_threshold: 错误数阈值
            time_window: 时间窗口（秒）
            
        Returns:
            bool: 是否应该重启
        """
        # 获取当前时间
        current_time = time.time()
        
        # 计算时间窗口内的错误数
        recent_errors = 0
        for hour, count in self.error_stats["error_count_by_hour"].items():
            hour_time = datetime.strptime(hour, "%Y-%m-%d %H").timestamp()
            if current_time - hour_time <= time_window:
                recent_errors += count
                
        # 判断是否超过阈值
        return recent_errors >= error_count_threshold


# 创建全局实例
error_logger = None

def init_error_logger(app_name: str, log_dir: str = "./logs") -> ErrorLogger:
    """
    初始化错误处理器
    
    Args:
        app_name: 应用名称
        log_dir: 日志目录
        
    Returns:
        ErrorLogger: 错误处理器实例
    """
    global error_logger
    if error_logger is None:
        error_logger = ErrorLogger(app_name, log_dir)
    return error_logger

def get_error_logger() -> ErrorLogger:
    """
    获取错误处理器实例
    
    Returns:
        ErrorLogger: 错误处理器实例
    """
    global error_logger
    if error_logger is None:
        raise RuntimeError("错误处理器未初始化，请先调用init_error_logger")
    return error_logger 