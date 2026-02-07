#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
串口数据速率检查工具 - 简化版
用于测试串口数据是否达到指定的采样率（如10Hz）
"""
import serial
import time
import logging
import os
import datetime
from collections import deque
import statistics

# 导入配置
try:
    from Config_Ntrip import SERIAL_CONFIG, SAMPLING_RATE, LOG_DIR
except ImportError:
    # 默认配置
    SERIAL_CONFIG = {
        "port": "/dev/ttyS4",
        "baudrate": 115200,
        "timeout": 0.05
    }
    SAMPLING_RATE = 10.0
    LOG_DIR = "logs"

# 确保日志目录存在
os.makedirs(LOG_DIR, exist_ok=True)
TODAY = datetime.datetime.now().strftime("%Y%m%d")
LOG_DATE_DIR = os.path.join(LOG_DIR, TODAY)
os.makedirs(LOG_DATE_DIR, exist_ok=True)

# 设置日志
def setup_logger():
    logger = logging.getLogger("serial_rate_checker")
    logger.setLevel(logging.DEBUG)
    
    # 日志文件路径
    timestamp = datetime.datetime.now().strftime('%H%M%S')
    log_file = os.path.join(LOG_DATE_DIR, f'serial_rate_check_{timestamp}.log')
    
    # 文件处理器
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # 格式化器
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # 添加处理器
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    logger.info(f"日志文件路径: {log_file}")
    return logger

logger = setup_logger()

class SerialRateChecker:
    def __init__(self):
        """初始化串口速率检查器"""
        self.serial_port = None
        self.expected_rate = SAMPLING_RATE  # 期望的采样率
        self.running = True
        self.data_count = 0
        self.start_time = None
        self.last_data_time = None
        
        # 存储最近100个数据包的时间间隔
        self.intervals = deque(maxlen=100)
        
        # 统计信息
        self.stats = {
            "total_packets": 0,
            "current_rate": 0.0,
            "average_rate": 0.0,
            "min_interval": float('inf'),
            "max_interval": 0.0,
            "std_dev": 0.0,
            "running_time": 0.0,
            "last_update_time": 0.0
        }
    
    def connect_serial(self):
        """连接串口"""
        try:
            logger.info(f"正在连接串口 {SERIAL_CONFIG['port']} @ {SERIAL_CONFIG['baudrate']} bps")
            self.serial_port = serial.Serial(
                SERIAL_CONFIG["port"],
                SERIAL_CONFIG["baudrate"],
                timeout=SERIAL_CONFIG.get("timeout", 0.05)
            )
            
            # 清空缓冲区
            self.serial_port.reset_input_buffer()
            self.serial_port.reset_output_buffer()
            logger.info("串口连接成功，缓冲区已清空")
            return True
        except Exception as e:
            logger.error(f"串口连接失败: {str(e)}")
            return False
    
    def start_monitoring(self, duration=30):
        """开始监控数据速率
        
        Args:
            duration: 监控持续时间（秒）
        """
        if not self.serial_port or not self.serial_port.is_open:
            logger.error("串口未连接，无法开始监控")
            return False
        
        self.start_time = time.time()
        self.last_data_time = self.start_time
        self.data_count = 0
        self.stats["last_update_time"] = self.start_time
        
        logger.info(f"开始监控串口数据速率，期望速率: {self.expected_rate} Hz，持续时间: {duration} 秒")
        end_time = self.start_time + duration
        
        try:
            while self.running and time.time() < end_time:
                # 非阻塞方式读取数据
                if self.serial_port.in_waiting > 0:
                    # 读取一行数据
                    data = self.serial_port.readline()
                    if data:
                        current_time = time.time()
                        
                        # 计算时间间隔
                        if self.last_data_time and self.last_data_time != self.start_time:
                            interval = current_time - self.last_data_time
                            self.intervals.append(interval)
                            
                            # 更新最小/最大间隔
                            if interval > 0:  # 避免异常值
                                self.stats["min_interval"] = min(self.stats["min_interval"], interval)
                                self.stats["max_interval"] = max(self.stats["max_interval"], interval)
                        
                        self.last_data_time = current_time
                        self.data_count += 1
                        self.stats["total_packets"] += 1
                        
                        # 每秒更新一次统计信息
                        if current_time - self.stats["last_update_time"] >= 1.0:
                            self.update_stats()
                            self.stats["last_update_time"] = current_time
                else:
                    # 短暂休眠，避免CPU使用率过高
                    time.sleep(0.001)
                    
                    # 检查是否长时间没有收到数据
                    current_time = time.time()
                    if self.last_data_time and current_time - self.last_data_time > 1.0:
                        if current_time - self.stats["last_update_time"] >= 1.0:
                            logger.warning(f"已经 {current_time - self.last_data_time:.2f} 秒未收到数据")
                            self.update_stats()
                            self.stats["last_update_time"] = current_time
            
            # 测试结束，显示最终统计信息
            self.update_stats(final=True)
            
        except KeyboardInterrupt:
            logger.info("用户中断监控")
            self.update_stats(final=True)
        except Exception as e:
            logger.error(f"监控过程中出错: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
        finally:
            self.running = False
            self.cleanup()
            
        return True
    
    def update_stats(self, final=False):
        """更新统计信息
        
        Args:
            final: 是否为最终统计
        """
        current_time = time.time()
        elapsed = current_time - self.start_time
        
        # 计算当前速率（最近100个包的平均速率）
        if self.intervals:
            avg_interval = sum(self.intervals) / len(self.intervals)
            current_rate = 1.0 / avg_interval if avg_interval > 0 else 0
            self.stats["current_rate"] = current_rate
            
            # 计算标准差
            if len(self.intervals) > 1:
                try:
                    self.stats["std_dev"] = statistics.stdev(self.intervals)
                except:
                    self.stats["std_dev"] = 0
        
        # 计算总体平均速率
        self.stats["average_rate"] = self.data_count / elapsed if elapsed > 0 else 0
        self.stats["running_time"] = elapsed
        
        # 判断是否达到期望速率
        rate_achieved = self.stats["current_rate"] >= self.expected_rate * 0.95
        
        # 输出统计信息
        if final:
            logger.info(f"===== 最终数据速率统计 =====")
        else:
            logger.info(f"===== 数据速率统计 =====")
            
        logger.info(f"运行时间: {elapsed:.2f} 秒")
        logger.info(f"总数据包: {self.stats['total_packets']}")
        logger.info(f"当前速率: {self.stats['current_rate']:.2f} Hz {'✓' if rate_achieved else '✗'}")
        logger.info(f"平均速率: {self.stats['average_rate']:.2f} Hz")
        logger.info(f"最小间隔: {self.stats['min_interval']*1000:.2f} ms")
        logger.info(f"最大间隔: {self.stats['max_interval']*1000:.2f} ms")
        logger.info(f"标准差: {self.stats['std_dev']*1000:.2f} ms")
        logger.info(f"期望速率: {self.expected_rate} Hz")
        logger.info(f"速率达标: {'是' if rate_achieved else '否'}")
        logger.info("========================")
    
    def cleanup(self):
        """清理资源"""
        logger.info("正在清理资源...")
        
        if self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.close()
                logger.info("串口已关闭")
            except Exception as e:
                logger.error(f"关闭串口时出错: {str(e)}")
        
        # 保存最终统计结果
        self.save_results()
        
        logger.info("资源清理完成")
    
    def save_results(self):
        """保存测试结果"""
        try:
            # 创建结果目录
            results_dir = os.path.join(LOG_DATE_DIR, "results")
            os.makedirs(results_dir, exist_ok=True)
            
            # 保存统计数据
            timestamp = datetime.datetime.now().strftime('%H%M%S')
            result_file = os.path.join(results_dir, f'rate_check_result_{timestamp}.txt')
            
            with open(result_file, 'w') as f:
                f.write("串口数据速率测试结果\n")
                f.write("====================\n\n")
                f.write(f"测试时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"串口配置: {SERIAL_CONFIG['port']} @ {SERIAL_CONFIG['baudrate']} bps\n")
                f.write(f"期望速率: {self.expected_rate} Hz\n\n")
                f.write(f"运行时间: {self.stats['running_time']:.2f} 秒\n")
                f.write(f"总数据包: {self.stats['total_packets']}\n")
                f.write(f"最终速率: {self.stats['current_rate']:.2f} Hz\n")
                f.write(f"平均速率: {self.stats['average_rate']:.2f} Hz\n")
                f.write(f"最小间隔: {self.stats['min_interval']*1000:.2f} ms\n")
                f.write(f"最大间隔: {self.stats['max_interval']*1000:.2f} ms\n")
                f.write(f"标准差: {self.stats['std_dev']*1000:.2f} ms\n")
                
                # 判断是否达到期望速率
                rate_achieved = self.stats["average_rate"] >= self.expected_rate * 0.95
                f.write(f"\n结论: 数据速率{'达到' if rate_achieved else '未达到'}期望值 {self.expected_rate} Hz\n")
            
            logger.info(f"测试结果已保存到: {result_file}")
                
        except Exception as e:
            logger.error(f"保存测试结果时出错: {str(e)}")

def main():
    """主函数"""
    logger.info("串口数据速率检查工具启动")
    logger.info(f"串口配置: {SERIAL_CONFIG}")
    logger.info(f"期望采样率: {SAMPLING_RATE} Hz")
    
    checker = SerialRateChecker()
    
    if checker.connect_serial():
        logger.info("串口连接成功，开始监控数据速率")
        logger.info("按Ctrl+C可随时终止测试")
        
        # 默认监控30秒
        checker.start_monitoring(duration=30)
    else:
        logger.error("串口连接失败，无法进行测试")
    
    logger.info("测试结束")

if __name__ == "__main__":
    main()
