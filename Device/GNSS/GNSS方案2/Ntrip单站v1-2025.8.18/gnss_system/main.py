#!/usr/bin/env python3
"""
GNSS系统主入口程序
提供模块化的GNSS数据处理、NTRIP差分服务和MQTT数据发布
"""

import os
import sys
import time
import logging
import argparse
from datetime import datetime

# 导入核心系统管理器
from core.system_manager import SystemManager

def setup_logging(log_level="INFO", log_dir=None):
    """设置日志系统"""
    if not log_dir:
        # 使用当前日期创建日志目录
        today = datetime.now().strftime("%Y%m%d")
        log_dir = os.path.join("logs", today)
    
    # 确保日志目录存在
    os.makedirs(log_dir, exist_ok=True)
    
    # 创建带时间戳的日志文件
    timestamp = datetime.now().strftime('%H%M%S')
    log_file = os.path.join(log_dir, f'gnss_system_{timestamp}.log')
    
    # 设置日志格式和级别
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    logging.basicConfig(
        level=getattr(logging, log_level),
        format=log_format,
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    
    logger = logging.getLogger("Main")
    logger.info(f"日志文件路径: {log_file}")
    return logger

def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description="GNSS系统")
    parser.add_argument("--config", help="配置文件路径", default="config/user_config.py")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default="INFO", 
                        help="日志级别")
    parser.add_argument("--log-dir", help="日志目录", default=None)
    return parser.parse_args()

def main():
    """主函数"""
    args = parse_args()
    logger = setup_logging(args.log_level, args.log_dir)
    
    try:
        logger.info("启动GNSS系统...")
        logger.info(f"使用配置文件: {args.config}")
        
        # 创建并启动系统管理器
        system = SystemManager(args.config)
        system.start()
        
        # 主程序逻辑由SystemManager接管
        logger.info("GNSS系统启动完成")
        
    except Exception as e:
        logger.critical(f"系统运行时出现错误: {str(e)}", exc_info=True)
        return 1
    
    logger.info("GNSS系统已停止")
    return 0

if __name__ == "__main__":
    sys.exit(main())
