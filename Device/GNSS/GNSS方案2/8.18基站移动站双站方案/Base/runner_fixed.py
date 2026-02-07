#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
基站安全启动脚本 (修复版)
提供稳定的基站启动和错误处理功能
解决了ord()函数和数据类型问题
"""

import time
import sys
import logging
import traceback
import os

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("BaseStationRunner")

def main():
    """主启动函数"""
    restart_count = 0
    max_restarts = 10
    
    # 确保我们在正确的工作目录
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        os.chdir(script_dir)
        logger.info(f"工作目录设置为: {script_dir}")
    except Exception as e:
        logger.warning(f"无法设置工作目录: {e}")
    
    # 检查所需文件
    required_files = ["BaseStation.py", "nmea_parser.py", "Config_Base.py"]
    missing_files = []
    for file in required_files:
        if not os.path.exists(file):
            missing_files.append(file)
    
    if missing_files:
        logger.error(f"缺少必要文件: {', '.join(missing_files)}")
        logger.error("程序无法启动。请确保所有文件都在同一目录中。")
        return
        
    # 导入设置
    try:
        from Config_Base import LOG_CONFIG
        log_level = LOG_CONFIG.get("level", logging.INFO)
        # 更新日志级别
        logger.setLevel(log_level)
        for handler in logger.handlers:
            handler.setLevel(log_level)
        logger.info(f"日志级别设置为: {logging.getLevelName(log_level)}")
    except ImportError:
        logger.warning("无法导入日志配置，使用默认设置")
    
    logger.info("=" * 60)
    logger.info("基站程序启动 (修复版)")
    logger.info("=" * 60)
    
    while restart_count < max_restarts:
        try:
            logger.info(f"启动基站程序 (尝试 {restart_count + 1}/{max_restarts})")
            
            # 动态导入，避免缓存问题
            import importlib
            import BaseStation as bs_module
            importlib.reload(bs_module)
            
            # 创建并启动基站
            base_station = bs_module.BaseStation()
            base_station.start()
            
            # 如果正常退出，跳出循环
            logger.info("基站程序正常退出")
            break
            
        except KeyboardInterrupt:
            logger.info("收到用户中断信号，程序退出")
            break
            
        except Exception as e:
            restart_count += 1
            logger.error(f"基站程序出现错误: {e}")
            logger.error(traceback.format_exc())
            
            # 指数退避重启
            wait_time = min(60, 2 ** restart_count)
            logger.info(f"将在 {wait_time} 秒后重新启动...")
            time.sleep(wait_time)
    
    if restart_count >= max_restarts:
        logger.error(f"已达到最大重启次数 ({max_restarts})，程序终止")
        
    logger.info("=" * 60)
    logger.info("基站程序已退出")
    logger.info("=" * 60)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.critical(f"启动脚本出现严重错误: {e}")
        logger.critical(traceback.format_exc())
        sys.exit(1)
