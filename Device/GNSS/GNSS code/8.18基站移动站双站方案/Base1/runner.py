#!/usr/bin/env python3
"""
基站启动脚本
自动检查环境、依赖并启动基站服务
"""
import os
import sys
import importlib
import time
import platform

def check_python_version():
    """检查Python版本"""
    required_version = (3, 6)
    current_version = sys.version_info[:2]
    
    if current_version < required_version:
        print(f"错误: Python版本不满足要求")
        print(f"当前版本: {'.'.join(map(str, current_version))}")
        print(f"要求版本: {'.'.join(map(str, required_version))}或更高")
        return False
    return True

def check_dependencies():
    """检查程序依赖"""
    required_modules = {
        "serial": "pyserial>=3.5",
        "paho.mqtt.client": "paho-mqtt>=1.5.0",
    }
    
    missing = []
    for module, package in required_modules.items():
        try:
            importlib.import_module(module)
            print(f"检测到依赖: {module} ✓")
        except ImportError:
            missing.append(package)
            print(f"缺少依赖: {package} ✗")
    
    if missing:
        print("\n缺少必要的依赖包:")
        for package in missing:
            print(f"  - {package}")
        print(f"\n请运行以下命令安装: pip install {' '.join(missing)}")
        return False
        
    return True

def check_serial_port():
    """检查串口配置"""
    try:
        from Config_Base import BASE_SERIAL_CONFIG
        
        port = BASE_SERIAL_CONFIG.get("port")
        if not port:
            print("错误: 未配置串口端口")
            return False
            
        # 检查波特率设置
        baudrate = BASE_SERIAL_CONFIG.get("baudrate")
        if baudrate != 115200:
            print(f"警告: 波特率设置为 {baudrate}，但推荐使用 115200")
        
        # 检查串口是否存在
        import serial.tools.list_ports
        ports = [p.device for p in serial.tools.list_ports.comports()]
        
        if port in ports:
            print(f"检测到串口: {port} ✓")
            return True
            
        # 对于Linux系统下的/dev/ttyS*设备，不一定会在list_ports中列出
        if platform.system() == "Linux" and port.startswith("/dev/tty"):
            if os.path.exists(port):
                print(f"检测到串口设备文件: {port} ✓")
                return True
            else:
                print(f"错误: 串口设备不存在: {port} ✗")
                return False
                
        print(f"警告: 未找到配置的串口: {port} !")
        print(f"可用串口: {', '.join(ports) if ports else '无'}")
        return True  # 仍然返回True，因为可能使用了虚拟串口或其他设备
        
    except ImportError as e:
        print(f"错误: 配置文件加载失败: {e}")
        return False
    except Exception as e:
        print(f"检查串口时出错: {e}")
        return False

def start_base_station():
    """启动基站服务"""
    try:
        print("\n正在启动基站服务...")
        from BaseStation import BaseStation
        
        base = BaseStation()
        base.start()
        return True
    except ImportError as e:
        print(f"错误: 无法导入基站模块: {e}")
        return False
    except Exception as e:
        print(f"启动基站服务失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("===== 基站启动脚本 =====")
    print(f"当前系统: {platform.system()} {platform.release()}")
    print(f"Python版本: {platform.python_version()}")
    print(f"当前目录: {os.getcwd()}")
    print("------------------------")
    
    # 检查Python版本
    if not check_python_version():
        sys.exit(1)
        
    # 检查依赖
    if not check_dependencies():
        sys.exit(1)
    
    # 检查串口
    if not check_serial_port():
        response = input("串口检查未通过，是否仍然继续? (y/n): ")
        if response.lower() != 'y':
            sys.exit(1)
    
    # 启动基站服务
    try:
        start_base_station()
    except KeyboardInterrupt:
        print("\n用户中断，程序退出")
    except Exception as e:
        print(f"\n程序异常退出: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
