#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EC20网络初始化脚本
自动配置EC20模块并建立网络连接，用于GNSS差分系统
"""
import time
import logging
import sys
import argparse
import os
from ec20_setup import EC20Setup

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S')
logger = logging.getLogger("NetworkInit")

# APN预设值
APN_PRESETS = {
    "mobile": "CMIOT",       # 中国移动物联网卡
    "unicom": "UNIM2M.NJM2MAPN",  # 中国联通物联网卡
    "telecom": "CTLTE"       # 中国电信物联网卡
}

def setup_ec20_network(apn=None, username="", password="", port=None):
    """
    配置EC20网络连接
    
    Args:
        apn: APN名称或预设值('mobile', 'unicom', 'telecom')
        username: APN用户名(如果需要)
        password: APN密码(如果需要)
        port: 指定EC20设备的串口路径，如果为None则自动搜索
        
    Returns:
        bool: 是否成功建立网络连接
    """
    logger.info("初始化EC20网络连接...")
    
    # 处理APN预设
    if apn in APN_PRESETS:
        apn_name = APN_PRESETS[apn]
        logger.info(f"使用预设APN: {apn} -> {apn_name}")
    else:
        apn_name = apn if apn else "CMIOT"
    
    # 创建EC20设置实例
    ec20 = EC20Setup(port=port)
    
    # 连接EC20模块
    if not ec20.connect():
        logger.error("无法连接到EC20模块")
        return False
    
    # 设置网络
    if not ec20.setup_network(apn=apn_name, username=username, password=password):
        logger.error("网络设置失败")
        ec20.close()
        return False
    
    # 获取IP地址
    ip = ec20.get_ip_address()
    if not ip:
        logger.error("获取IP地址失败")
        ec20.close()
        return False
    
    # 测试网络连接
    logger.info("测试网络连接...")
    success, resp = ec20.send_at('AT+PING="8.8.8.8"')
    if success and "+PING:" in resp:
        logger.info("网络连接测试成功")
    else:
        logger.warning("PING测试失败，但网络可能仍然可用")
    
    # 关闭连接但保持网络活动
    ec20.close()
    logger.info("EC20网络初始化完成")
    
    # 创建网络状态标记文件
    try:
        with open("/tmp/ec20_network_ready", "w") as f:
            f.write(f"IP={ip}\nTIME={time.time()}\n")
    except:
        pass
        
    return True

def check_network_status():
    """
    检查网络状态
    
    Returns:
        bool: 网络是否已连接
    """
    try:
        # 检查标记文件是否存在
        if os.path.exists("/tmp/ec20_network_ready"):
            # 检查文件时间是否在10分钟内
            stat = os.stat("/tmp/ec20_network_ready")
            if (time.time() - stat.st_mtime) < 600:  # 10分钟
                logger.info("网络已连接（状态文件存在且较新）")
                return True
    except:
        pass
    
    # 如果没有状态文件或状态文件过旧，需要重新检测
    return False

if __name__ == "__main__":
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='EC20网络初始化工具')
    parser.add_argument('--apn', default='mobile', help='APN名称或预设(mobile, unicom, telecom)')
    parser.add_argument('--username', default='', help='APN用户名(如果需要)')
    parser.add_argument('--password', default='', help='APN密码(如果需要)')
    parser.add_argument('--port', help='EC20设备串口路径(可选)')
    parser.add_argument('--force', action='store_true', help='强制重新初始化网络，忽略当前状态')
    args = parser.parse_args()
    
    # 检查是否需要初始化网络
    if not args.force and check_network_status():
        logger.info("网络已连接，无需重新初始化")
        sys.exit(0)
    
    # 设置网络
    if setup_ec20_network(apn=args.apn, username=args.username, 
                          password=args.password, port=args.port):
        logger.info("EC20网络连接成功")
        sys.exit(0)
    else:
        logger.error("EC20网络连接失败")
        sys.exit(1) 