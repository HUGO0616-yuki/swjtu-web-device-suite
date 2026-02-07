#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
基站运行启动脚本（安全版）
提供基站的启动和自动重启功能，增加了额外的安全检查
"""

import time
import sys
import os
import logging
import traceback
import serial
from serial.tools import list_ports
from BaseStation import BaseStation

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("BaseRunner")

def list_serial_ports():
    """列出所有可用的串口"""
    ports = list_ports.comports()
    logger.info("可用串口列表:")
    for port in ports:
        logger.info(f"  {port.device} - {port.description}")
    
    return [port.device for port in ports]

def check_serial_port(port):
    """检查串口是否可用"""
    available_ports = list_serial_ports()
    
    if port in available_ports:
        logger.info(f"串口 {port} 可用")
        return True
    
    # 在Windows上可能需要检查COM端口
    if sys.platform == 'win32' and not port.startswith('COM'):
        com_port = f"COM{port}"
        if com_port in available_ports:
            logger.info(f"串口 {com_port} 可用")
            return True
    
    logger.error(f"串口 {port} 不可用！")
    return False

def check_dependencies():
    """检查所需的依赖库"""
    try:
        import pynmea2
        import paho.mqtt.client
        logger.info("所有依赖库已安装")
        return True
    except ImportError as e:
        logger.error(f"依赖库缺失: {e}")
        logger.info("请执行: pip install pynmea2 paho-mqtt")
        return False

def check_file_exists(file_path):
    """检查文件是否存在"""
    exists = os.path.exists(file_path)
    if not exists:
        logger.error(f"找不到文件: {file_path}")
    return exists

def main():
    """主运行函数"""
    logger.info("=== 基站程序启动检查 ===")
    
    # 检查依赖库
    if not check_dependencies():
        logger.error("缺少必要的依赖库，程序无法启动")
        return
    
    # 检查关键文件
    files_to_check = ["BaseStation.py", "Config_Base.py", "nmea_parser.py"]
    for file in files_to_check:
        if not check_file_exists(file):
            logger.error(f"缺少关键文件 {file}，程序无法启动")
            return
    
    # 获取配置
    try:
        from Config_Base import BASE_SERIAL_CONFIG
        port = BASE_SERIAL_CONFIG.get("port")
        
        # 检查串口配置
        if not port:
            logger.error("串口未配置，请在Config_Base.py中设置正确的端口")
            return
            
        # 检查串口可用性
        if not check_serial_port(port):
            logger.warning(f"配置的串口 {port} 不可用，请检查连接或配置")
            # 继续执行，因为可能是路径或权限问题
        
    except ImportError:
        logger.error("无法导入配置，请确保Config_Base.py文件存在并且配置正确")
        return
    
    # 开始运行
    logger.info("基础检查完成，开始启动基站程序")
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
