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
        
        class StatLogHandler(logging.Handler):
            def __init__(self, parent):
                super().__init__()
                self.parent = parent
            
            def emit(self, record):
                # 更新错误统计
                if record.levelno >= logging.ERROR:
                    self.parent.error_stats["total_errors"] += 1
                    
                    # 记录错误类型
                    error_type = record.getMessage().split(':')[0] if ':' in record.getMessage() else "未知错误"
                    if error_type not in self.parent.error_stats["error_types"]:
                        self.parent.error_stats["error_types"][error_type] = 0
                    self.parent.error_stats["error_types"][error_type] += 1
                    
                    # 记录错误时间
                    self.parent.error_stats["last_error_time"] = time.time()
                    
                    # 按小时统计错误
                    hour = datetime.now().strftime("%Y-%m-%d %H")
                    if hour not in self.parent.error_stats["error_count_by_hour"]:
                        self.parent.error_stats["error_count_by_hour"][hour] = 0
                    self.parent.error_stats["error_count_by_hour"][hour] += 1
                    
                    # 限制小时统计记录数
                    if len(self.parent.error_stats["error_count_by_hour"]) > 48:  # 保留48小时
                        keys = sorted(self.parent.error_stats["error_count_by_hour"].keys())
                        for k in keys[:-48]:
                            del self.parent.error_stats["error_count_by_hour"][k]
                    
                    # 更新最频繁错误
                    self.parent._update_frequent_errors()
                    
                elif record.levelno >= logging.CRITICAL:
                    self.parent.error_stats["total_criticals"] += 1
                elif record.levelno >= logging.WARNING:
                    self.parent.error_stats["total_warnings"] += 1
        
        return StatLogHandler(self)
    
    def _update_frequent_errors(self):
        """更新最频繁的错误"""
        # 按频率排序错误类型
        sorted_errors = sorted(
            self.error_stats["error_types"].items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        # 取前5个
        self.error_stats["most_frequent_errors"] = sorted_errors[:5]
    
    def handle_exception(self, exc_type, exc_value, exc_traceback):
        """
        处理未捕获的异常
        
        Args:
            exc_type: 异常类型
            exc_value: 异常值
            exc_traceback: 异常回溯
        """
        # 忽略键盘中断异常
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        
        # 获取异常详细信息
        exception_details = ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        
        # 记录异常
        self.logger.critical(f"未捕获的异常: {exc_value}\n{exception_details}")
        
        # 更新统计
        self.error_stats["total_errors"] += 1
        self.error_stats["total_criticals"] += 1
        
        # 检查是否需要自动重启
        if self.should_restart_on_error():
            self.logger.critical("由于严重错误，系统将自动重启")
            self.restart_app(reason="严重错误自动重启")
    
    def log_error(self, message: str, exc_info=None, critical=False):
        """
        记录错误
        
        Args:
            message: 错误消息
            exc_info: 异常信息
            critical: 是否为严重错误
        """
        if critical:
            self.logger.critical(message, exc_info=exc_info)
        else:
            self.logger.error(message, exc_info=exc_info)
    
    def log_warning(self, message: str):
        """
        记录警告
        
        Args:
            message: 警告消息
        """
        self.logger.warning(message)
    
    def should_restart_on_error(self) -> bool:
        """
        检查是否应该因错误而重启应用
        
        Returns:
            bool: 是否应该重启
        """
        # 检查错误频率
        current_time = time.time()
        hour = datetime.now().strftime("%Y-%m-%d %H")
        
        # 如果一小时内错误过多（超过20个）
        if hour in self.error_stats["error_count_by_hour"] and self.error_stats["error_count_by_hour"][hour] > 20:
            return True
        
        # 如果最近10分钟内有多个严重错误
        if (self.error_stats["total_criticals"] > 0 and 
            current_time - self.error_stats["last_error_time"] < 600 and 
            self.error_stats["total_criticals"] >= 3):
            return True
        
        return False
    
    def restart_app(self, reason: str = "手动重启") -> bool:
        """
        重启应用
        
        Args:
            reason: 重启原因
            
        Returns:
            bool: 是否成功发起重启
        """
        # 更新重启计数
        self.error_stats["restart_count"] += 1
        
        # 写入重启标记
        self._write_restart_mark(reason)
        
        # 记录重启信息
        self.logger.critical(f"正在重启应用 (第 {self.error_stats['restart_count']} 次): {reason}")
        
        try:
            # 不同系统的重启方式
            if sys.platform.startswith('win'):
                # Windows - 使用Python解释器重启
                python = sys.executable
                os.execl(python, python, *sys.argv)
            else:
                # Linux/Unix - 使用exec重启
                os.execv(sys.argv[0], sys.argv)
            
            return True
        except Exception as e:
            self.logger.error(f"重启应用失败: {str(e)}")
            return False
    
    def _write_restart_mark(self, reason: str):
        """
        写入重启标记
        
        Args:
            reason: 重启原因
        """
        try:
            # 读取现有的重启记录
            restart_records = []
            if os.path.exists(self.restart_mark_path):
                with open(self.restart_mark_path, 'r') as f:
                    restart_records = f.readlines()
            
            # 添加新的重启记录
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            restart_record = f"{current_time} - {self.app_name} - {reason} - 错误计数: {self.error_stats['total_errors']}\n"
            
            restart_records.append(restart_record)
            
            # 限制记录数量（保留最近20条）
            if len(restart_records) > 20:
                restart_records = restart_records[-20:]
            
            # 写入文件
            with open(self.restart_mark_path, 'w') as f:
                f.writelines(restart_records)
            
        except Exception as e:
            self.logger.error(f"写入重启标记失败: {str(e)}")
    
    def _load_restart_history(self):
        """加载重启历史"""
        try:
            if not os.path.exists(self.restart_mark_path):
                return
            
            # 读取重启记录
            with open(self.restart_mark_path, 'r') as f:
                restart_records = f.readlines()
            
            # 统计今天的重启次数
            today = datetime.now().strftime("%Y-%m-%d")
            today_count = 0
            
            for record in restart_records:
                if today in record and self.app_name in record:
                    today_count += 1
            
            # 更新重启计数
            self.error_stats["restart_count"] = today_count
            
            if today_count > 0:
                self.logger.warning(f"今天已重启 {today_count} 次")
            
        except Exception as e:
            self.logger.error(f"加载重启历史失败: {str(e)}")
    
    def set_recovery_point(self, point_name: str, data: Dict[str, Any] = None):
        """
        设置恢复点
        
        Args:
            point_name: 恢复点名称
            data: 恢复数据
        """
        self.recovery_points[point_name] = {
            "time": time.time(),
            "data": data or {}
        }
        self.logger.debug(f"已设置恢复点: {point_name}")
    
    def get_recovery_point(self, point_name: str) -> Optional[Dict[str, Any]]:
        """
        获取恢复点
        
        Args:
            point_name: 恢复点名称
            
        Returns:
            Dict or None: 恢复数据，如果不存在则返回None
        """
        if point_name in self.recovery_points:
            return self.recovery_points[point_name]
        return None
    
    def clear_recovery_point(self, point_name: str):
        """
        清除恢复点
        
        Args:
            point_name: 恢复点名称
        """
        if point_name in self.recovery_points:
            del self.recovery_points[point_name]
            self.logger.debug(f"已清除恢复点: {point_name}")
    
    def get_error_stats(self) -> Dict[str, Any]:
        """
        获取错误统计信息
        
        Returns:
            Dict: 错误统计信息
        """
        return self.error_stats
    
    def get_error_report(self) -> str:
        """
        获取错误报告
        
        Returns:
            str: 错误报告
        """
        # 计算运行时间
        current_time = time.time()
        runtime = current_time - self.error_stats["startup_time"]
        hours, remainder = divmod(runtime, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        # 格式化报告
        report = (
            f"错误处理报告 ({self.app_name})\n"
            f"运行时间: {int(hours)}小时{int(minutes)}分钟{int(seconds)}秒\n"
            f"总错误数: {self.error_stats['total_errors']}\n"
            f"警告数: {self.error_stats['total_warnings']}\n"
            f"严重错误数: {self.error_stats['total_criticals']}\n"
            f"重启次数: {self.error_stats['restart_count']}\n"
            f"最频繁的错误: "
        )
        
        # 添加最频繁的错误
        for error_type, count in self.error_stats["most_frequent_errors"]:
            report += f"\n  - {error_type}: {count}次"
        
        return report
    
    def analyze_log_file(self, file_path: str) -> Dict[str, Any]:
        """
        分析日志文件
        
        Args:
            file_path: 日志文件路径
            
        Returns:
            Dict: 分析结果
        """
        if not os.path.exists(file_path):
            return {"error": "文件不存在"}
        
        try:
            # 统计
            stats = {
                "total_lines": 0,
                "info_count": 0,
                "warning_count": 0,
                "error_count": 0,
                "critical_count": 0,
                "start_time": None,
                "end_time": None,
                "error_patterns": {},
                "most_active_hour": None,
                "hour_activity": {}
            }
            
            # 读取日志文件
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    stats["total_lines"] += 1
                    
                    # 提取时间和日志级别
                    parts = line.split(' - ', 3)
                    if len(parts) >= 3:
                        time_str, _, level = parts[:3]
                        
                        try:
                            log_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                            
                            # 记录起止时间
                            if stats["start_time"] is None or log_time < stats["start_time"]:
                                stats["start_time"] = log_time
                            if stats["end_time"] is None or log_time > stats["end_time"]:
                                stats["end_time"] = log_time
                            
                            # 按小时统计活动
                            hour = log_time.strftime("%Y-%m-%d %H")
                            if hour not in stats["hour_activity"]:
                                stats["hour_activity"][hour] = 0
                            stats["hour_activity"][hour] += 1
                        except:
                            pass
                        
                        # 统计日志级别
                        if level == "INFO":
                            stats["info_count"] += 1
                        elif level == "WARNING":
                            stats["warning_count"] += 1
                        elif level == "ERROR":
                            stats["error_count"] += 1
                            
                            # 提取错误模式
                            if len(parts) > 3:
                                error_msg = parts[3].strip()
                                error_pattern = error_msg.split(":")[0] if ":" in error_msg else error_msg
                                
                                if error_pattern not in stats["error_patterns"]:
                                    stats["error_patterns"][error_pattern] = 0
                                stats["error_patterns"][error_pattern] += 1
                                
                        elif level == "CRITICAL":
                            stats["critical_count"] += 1
            
            # 查找最活跃的小时
            if stats["hour_activity"]:
                stats["most_active_hour"] = max(
                    stats["hour_activity"].items(),
                    key=lambda x: x[1]
                )
            
            # 计算日志时长
            if stats["start_time"] and stats["end_time"]:
                duration = stats["end_time"] - stats["start_time"]
                stats["duration_seconds"] = duration.total_seconds()
                stats["duration_str"] = str(duration)
            
            return stats
            
        except Exception as e:
            return {"error": str(e)}
    
    def __del__(self):
        """清理资源"""
        # 记录关闭信息
        try:
            self.logger.info(f"{self.app_name} 已关闭")
        except:
            pass 