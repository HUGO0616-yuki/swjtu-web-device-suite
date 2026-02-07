#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
GNSS高频率数据采集优化版主程序
用于启动带有数据处理线程池的Rover客户端
"""

import logging
import sys
import time
import traceback
import os
from Rover import RoverClient

def main():
    """程序入口"""
    print("=== GNSS移动站数据采集程序 (高频数据优化版) ===")
    print(f"当前工作目录: {os.getcwd()}")
    print("初始化中...")
    
    try:
        # 创建移动站客户端
        client = RoverClient()
        print("客户端初始化完成，开始运行...")
        
        # 启动客户端
        client.start()
        
    except KeyboardInterrupt:
        print("用户终止程序")
    except BrokenPipeError as e:
        print(f"串口连接错误 (BrokenPipeError): {e}")
        print("程序将继续运行，并尝试重新连接串口...")
        
        # 等待5秒后重新启动
        time.sleep(5)
        # 重新创建客户端并启动
        client = RoverClient()
        client.start()
    except Exception as e:
        print(f"程序出现错误: {e}")
        
        # 记录详细错误信息
        traceback.print_exc()
        
        # 尝试优雅地关闭资源
        try:
            if 'client' in locals() and hasattr(client, 'RTK') and client.RTK:
                client.RTK.close()
        except:
            pass
            
        try:
            if 'client' in locals() and hasattr(client, 'mqtt_client'):
                client.mqtt_client.disconnect()
                client.mqtt_client.loop_stop()
        except:
            pass
        
        # 尝试重启
        print("5秒后尝试重新启动...")
        time.sleep(5)
        print("重新启动程序")
        os.execv(sys.executable, ['python'] + sys.argv)

if __name__ == "__main__":
    main()
