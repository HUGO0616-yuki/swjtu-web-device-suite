#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
基站运行启动脚本
提供基站的启动和自动重启功能
"""

import time
import sys
import logging
import traceback
from BaseStation import BaseStation

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("BaseRunner")

def main():
    """主运行函数"""
    restart_count = 0
    max_restarts = 10
    
    while restart_count < max_restarts:
        try:
            logger.info("启动基站程序...")
            base_station = BaseStation()
            base_station.start()
            # 如果正常退出，不会执行到这里
            break
            
        except KeyboardInterrupt:
            logger.info("用户中断程序")
            break
            
        except Exception as e:
            restart_count += 1
            logger.error(f"基站程序发生错误 ({restart_count}/{max_restarts}): {e}")
            logger.error(traceback.format_exc())
            
            # 指数退避重启
            wait_time = min(60, 2 ** restart_count)
            logger.info(f"等待 {wait_time} 秒后重启...")
            time.sleep(wait_time)
    
    if restart_count >= max_restarts:
        logger.error(f"达到最大重启次数 ({max_restarts})，程序终止")
    
    logger.info("基站程序已退出")

if __name__ == "__main__":
    main()
