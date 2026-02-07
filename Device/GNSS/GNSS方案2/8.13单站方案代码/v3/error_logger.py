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
        
        # 清除所有现有处理器
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            
        root_logger.setLevel(logging.DEBUG)
        
        # 创建文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # 创建控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        # 创建格式化器
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)-8s %(message)s',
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
        
        # 禁用其他模块的日志传播，避免重复日志
        for name in logging.root.manager.loggerDict:
            logging.getLogger(name).propagate = False
        
        # 创建应用日志记录器
        self.logger = logging.getLogger()
    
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
                    self.error_stats["last_error_time"] = time.time()
                    
                    # 按小时统计
                    hour_key = datetime.now().strftime("%Y%m%d%H")
                    if hour_key not in self.error_stats["error_count_by_hour"]:
                        self.error_stats["error_count_by_hour"][hour_key] = 0
                    self.error_stats["error_count_by_hour"][hour_key] += 1
                    
                    # 按类型统计
                    error_type = record.getMessage().split(':')[0] if ':' in record.getMessage() else "未知错误"
                    if error_type not in self.error_stats["error_types"]:
                        self.error_stats["error_types"][error_type] = 0
                    self.error_stats["error_types"][error_type] += 1
                    
                    # 更新最常见错误
                    self._update_most_frequent_errors()
                    
                elif record.levelno >= logging.CRITICAL:
                    self.error_stats["total_criticals"] += 1
                    
                elif record.levelno >= logging.WARNING:
                    self.error_stats["total_warnings"] += 1
            
            def _update_most_frequent_errors(self):
                # 更新最常见错误列表
                sorted_errors = sorted(
                    self.error_stats["error_types"].items(),
                    key=lambda x: x[1],
                    reverse=True
                )
                self.error_stats["most_frequent_errors"] = sorted_errors[:5]  # 保留前5个
                
        return StatHandler(self.error_stats)
    
    def _load_restart_history(self):
        """加载重启历史"""
        try:
            if os.path.exists(self.restart_mark_path):
                with open(self.restart_mark_path, 'r') as f:
                    self.error_stats["restart_count"] = int(f.read().strip())
                    self.logger.info(f"加载重启历史: {self.error_stats['restart_count']} 次重启")
        except Exception as e:
            self.logger.warning(f"加载重启历史失败: {str(e)}")
    
    def _save_restart_mark(self):
        """保存重启标记"""
        try:
            with open(self.restart_mark_path, 'w') as f:
                f.write(str(self.error_stats["restart_count"]))
        except Exception as e:
            self.logger.warning(f"保存重启标记失败: {str(e)}")
    
    def handle_exception(self, exc_type, exc_value, exc_traceback):
        """
        处理未捕获的异常
        
        Args:
            exc_type: 异常类型
            exc_value: 异常值
            exc_traceback: 异常回溯
        """
        # 忽略KeyboardInterrupt异常
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
            
        # 记录异常
        self.logger.critical(
            "未捕获的异常:",
            exc_info=(exc_type, exc_value, exc_traceback)
        )
        
        # 尝试恢复
        if not self.try_recover():
            # 如果无法恢复，重启应用
            self.restart_application()
    
    def register_recovery_point(self, name: str, recovery_func: Callable):
        """
        注册恢复点
        
        Args:
            name: 恢复点名称
            recovery_func: 恢复函数
        """
        self.recovery_points[name] = recovery_func
        self.logger.debug(f"已注册恢复点: {name}")
    
    def try_recover(self) -> bool:
        """
        尝试恢复
        
        Returns:
            bool: 是否成功恢复
        """
        self.logger.info("尝试恢复...")
        
        # 按优先级尝试恢复点
        for name, recovery_func in self.recovery_points.items():
            try:
                self.logger.info(f"尝试恢复点: {name}")
                result = recovery_func()
                if result:
                    self.logger.info(f"恢复成功: {name}")
                    return True
            except Exception as e:
                self.logger.error(f"恢复失败: {name} - {str(e)}")
                
        self.logger.warning("所有恢复尝试失败")
        return False
    
    def restart_application(self):
        """重启应用"""
        self.logger.warning("准备重启应用...")
        
        # 更新重启计数
        self.error_stats["restart_count"] += 1
        self._save_restart_mark()
        
        # 关闭日志处理器
        logging.shutdown()
        
        # 使用os.execv重启进程
        try:
            self.logger.info("执行重启...")
            os.execv(sys.executable, ['python'] + sys.argv)
        except Exception as e:
            # 如果重启失败，记录错误并退出
            sys.stderr.write(f"重启失败: {str(e)}\n")
            sys.exit(1)
    
    def log_error(self, error_type: str, message: str, exception: Optional[Exception] = None):
        """
        记录错误
        
        Args:
            error_type: 错误类型
            message: 错误消息
            exception: 异常对象（可选）
        """
        if exception:
            self.logger.error(f"{error_type}: {message}", exc_info=exception)
        else:
            self.logger.error(f"{error_type}: {message}")
    
    def log_warning(self, warning_type: str, message: str):
        """
        记录警告
        
        Args:
            warning_type: 警告类型
            message: 警告消息
        """
        self.logger.warning(f"{warning_type}: {message}")
    
    def log_critical(self, error_type: str, message: str, exception: Optional[Exception] = None):
        """
        记录严重错误
        
        Args:
            error_type: 错误类型
            message: 错误消息
            exception: 异常对象（可选）
        """
        if exception:
            self.logger.critical(f"{error_type}: {message}", exc_info=exception)
        else:
            self.logger.critical(f"{error_type}: {message}")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取错误统计信息
        
        Returns:
            Dict: 错误统计信息
        """
        # 添加运行时间
        self.error_stats["uptime"] = time.time() - self.error_stats["startup_time"]
        
        # 清理过期的小时统计
        current_hour = datetime.now().strftime("%Y%m%d%H")
        for hour_key in list(self.error_stats["error_count_by_hour"].keys()):
            # 保留最近24小时的统计
            if hour_key < current_hour.replace(hour=str(int(current_hour[-2:]) - 24).zfill(2)):
                del self.error_stats["error_count_by_hour"][hour_key]
                
        return self.error_stats
    
    def create_error_report(self) -> str:
        """
        创建错误报告
        
        Returns:
            str: 错误报告文本
        """
        stats = self.get_stats()
        
        report = [
            "===== 错误报告 =====",
            f"应用名称: {self.app_name}",
            f"运行时间: {stats['uptime'] / 3600:.2f} 小时",
            f"重启次数: {stats['restart_count']}",
            f"总错误数: {stats['total_errors']}",
            f"总警告数: {stats['total_warnings']}",
            f"总严重错误数: {stats['total_criticals']}",
            "",
            "最常见错误:",
        ]
        
        for error_type, count in stats["most_frequent_errors"]:
            report.append(f"  - {error_type}: {count}次")
            
        report.append("")
        report.append("错误分布:")
        
        for hour, count in sorted(stats["error_count_by_hour"].items()):
            hour_str = f"{hour[0:4]}-{hour[4:6]}-{hour[6:8]} {hour[8:10]}:00"
            report.append(f"  - {hour_str}: {count}次")
            
        return "\n".join(report)
    
    def save_error_report(self, file_path: Optional[str] = None) -> str:
        """
        保存错误报告到文件
        
        Args:
            file_path: 文件路径，如果为None则自动生成
            
        Returns:
            str: 保存的文件路径
        """
        if file_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = os.path.join(self.log_dir, f"error_report_{timestamp}.txt")
            
        report = self.create_error_report()
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(report)
                
            self.logger.info(f"错误报告已保存到: {file_path}")
            return file_path
            
        except Exception as e:
            self.logger.error(f"保存错误报告失败: {str(e)}")
            return ""
            
    def __del__(self):
        """析构函数"""
        try:
            # 关闭日志处理器
            logging.shutdown()
        except:
            pass


# 创建全局错误日志实例
def create_error_logger(app_name: str, log_dir: str = "./logs") -> ErrorLogger:
    """
    创建全局错误日志实例
    
    Args:
        app_name: 应用名称
        log_dir: 日志目录
        
    Returns:
        ErrorLogger: 错误日志实例
    """
    return ErrorLogger(app_name, log_dir)


# 如果直接运行此文件，则进行测试
if __name__ == "__main__":
    # 创建错误日志实例
    error_logger = create_error_logger("TestApp")
    
    # 记录一些错误和警告
    error_logger.log_warning("配置", "配置文件不完整")
    error_logger.log_error("网络", "连接超时")
    
    try:
        # 故意引发异常
        1 / 0
    except Exception as e:
        error_logger.log_error("算术", "除零错误", e)
        
    # 打印错误统计
    print(error_logger.get_stats())
    
    # 创建并保存错误报告
    report_path = error_logger.save_error_report()
    print(f"错误报告已保存到: {report_path}")
    
    # 测试恢复点
    def test_recovery():
        print("执行恢复操作")
        return True
        
    error_logger.register_recovery_point("test", test_recovery)
    
    # 测试全局异常处理
    print("测试全局异常处理 (注释掉以避免程序退出)")
    # raise RuntimeError("测试未捕获异常") 