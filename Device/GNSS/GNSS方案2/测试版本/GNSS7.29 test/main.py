#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
GNSS RTK系统主程序
实现从MQTT接收RTCM差分数据，通过GPS模块进行RTK解算，输出高精度定位数据
"""

import os
import sys
import time
import logging
import argparse
import traceback
import signal
from datetime import datetime

# 导入自定义模块
from Config_RTK import *
from SAMPLING import SamplingRateCalculator
from file_manager import FileManager
from Rover import OptimizedRoverStation  # 修改这一行，从Rover.py导入OptimizedRoverStation

# 设置日志记录
def setup_logging():
    """设置日志记录"""
    logger = logging.getLogger("gnss_rtk_system")
    logger.setLevel(LOG_CONFIG["level"])
    
    # 创建格式化器
    formatter = logging.Formatter(
        LOG_CONFIG["format"],
        datefmt=LOG_CONFIG["date_format"]
    )
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 创建文件处理器
    log_dir = os.path.join(BASE_DIR, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"gnss_rtk_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger

# 信号处理函数
def signal_handler(sig, frame):
    """处理终止信号"""
    logger.info("收到终止信号，正在关闭...")
    if 'rover' in globals() and rover:
        rover.cleanup()
    sys.exit(0)

# 主函数
def main():
    """主函数"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='GNSS RTK系统')
    parser.add_argument('--debug', action='store_true', help='启用调试模式')
    args = parser.parse_args()
    
    # 设置调试模式
    if args.debug:
        logger.setLevel(logging.DEBUG)
        logger.debug("调试模式已启用")
    
    try:
        # 显示启动信息
        logger.info("=" * 50)
        logger.info("GNSS RTK系统启动")
        logger.info(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"工作目录: {BASE_DIR}")
        logger.info("=" * 50)
        
        # 创建并启动移动站
        logger.info("初始化移动站...")
        rover = OptimizedRoverStation()
        
        # 运行移动站
        logger.info("移动站启动完成，开始运行...")
        rover.run()
        
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {str(e)}")
        logger.error(traceback.format_exc())
    finally:
        # 清理资源
        if 'rover' in locals():
            rover.cleanup()
        logger.info("程序已退出")

# 程序入口
if __name__ == "__main__":
    # 设置日志
    logger = setup_logging()
    
    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 运行主程序
    main() 