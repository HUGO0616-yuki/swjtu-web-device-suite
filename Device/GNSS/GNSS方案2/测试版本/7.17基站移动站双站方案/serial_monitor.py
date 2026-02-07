#!/usr/bin/env python3
"""
串口监控工具
用于读取和显示串口数据，帮助诊断GNSS模块通信问题
"""
import serial
import argparse
import time
import os
import threading
import sys
from datetime import datetime
import binascii

class SerialMonitor:
    def __init__(self, port, baudrate=115200, timeout=1, bytesize=8, parity='N', stopbits=1):
        """初始化串口监控器"""
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.serial = None
        self.running = False
        self.log_file = None
        self.display_mode = "ascii"  # ascii, hex, both
        self.auto_detect_mode = True
        
    def open(self):
        """打开串口连接"""
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits
            )
            print(f"成功打开串口: {self.port} @ {self.baudrate}bps")
            return True
        except Exception as e:
            print(f"打开串口失败: {str(e)}")
            return False
            
    def close(self):
        """关闭串口连接"""
        if self.serial and self.serial.is_open:
            self.serial.close()
            print(f"关闭串口: {self.port}")
            
    def start_logging(self, filename=None):
        """开始记录日志"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"serial_log_{timestamp}.txt"
            
        try:
            self.log_file = open(filename, 'w', encoding='utf-8')
            print(f"日志记录到: {filename}")
        except Exception as e:
            print(f"无法创建日志文件: {str(e)}")
            
    def stop_logging(self):
        """停止记录日志"""
        if self.log_file:
            self.log_file.close()
            self.log_file = None
            print("日志记录已停止")
            
    def log_data(self, data, direction="接收"):
        """记录数据到日志文件"""
        if self.log_file:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            
            if direction == "接收":
                prefix = "[RX]"
            else:
                prefix = "[TX]"
                
            if isinstance(data, bytes):
                try:
                    ascii_data = data.decode('ascii', errors='replace')
                    hex_data = " ".join([f"{b:02X}" for b in data])
                    self.log_file.write(f"{timestamp} {prefix} ASCII: {ascii_data}\n")
                    self.log_file.write(f"{timestamp} {prefix} HEX: {hex_data}\n")
                except Exception as e:
                    self.log_file.write(f"{timestamp} {prefix} 解码错误: {str(e)}\n")
            else:
                self.log_file.write(f"{timestamp} {prefix} {data}\n")
                
            self.log_file.flush()
            
    def detect_data_type(self, data):
        """检测数据类型，自动选择显示模式"""
        if not data:
            return
            
        # 检查是否是ASCII文本
        try:
            text = data.decode('ascii', errors='strict')
            # 如果包含大量可打印字符，认为是ASCII
            printable_chars = sum(c.isprintable() for c in text)
            if printable_chars > len(data) * 0.8:
                self.display_mode = "ascii"
                return
        except:
            pass
            
        # 否则使用十六进制显示
        self.display_mode = "hex"
            
    def display_data(self, data, direction="接收"):
        """显示数据"""
        if not data:
            return
            
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        
        if direction == "接收":
            direction_str = "\033[92m接收\033[0m"  # 绿色
        else:
            direction_str = "\033[93m发送\033[0m"  # 黄色
            
        # 自动检测数据类型
        if self.auto_detect_mode:
            self.detect_data_type(data)
            
        if self.display_mode == "ascii" or self.display_mode == "both":
            try:
                text = data.decode('ascii', errors='replace')
                print(f"{timestamp} [{direction_str}] {text}")
            except Exception as e:
                print(f"{timestamp} [{direction_str}] 解码错误: {str(e)}")
                
        if self.display_mode == "hex" or self.display_mode == "both":
            hex_data = " ".join([f"{b:02X}" for b in data])
            print(f"{timestamp} [{direction_str}] HEX: {hex_data}")
            
    def send_data(self, data):
        """发送数据到串口"""
        if not self.serial or not self.serial.is_open:
            print("串口未打开，无法发送数据")
            return False
            
        try:
            # 如果是字符串，转换为bytes
            if isinstance(data, str):
                if data.startswith("0x"):
                    # 十六进制字符串
                    data = bytes.fromhex(data[2:])
                else:
                    # ASCII字符串
                    if not data.endswith('\r\n'):
                        data += '\r\n'
                    data = data.encode('ascii')
                    
            # 发送数据
            self.serial.write(data)
            self.display_data(data, "发送")
            self.log_data(data, "发送")
            return True
        except Exception as e:
            print(f"发送数据失败: {str(e)}")
            return False
            
    def read_loop(self):
        """读取数据循环"""
        self.running = True
        
        while self.running:
            try:
                if self.serial and self.serial.is_open and self.serial.in_waiting:
                    data = self.serial.read(self.serial.in_waiting)
                    if data:
                        self.display_data(data)
                        self.log_data(data)
            except Exception as e:
                print(f"读取数据错误: {str(e)}")
                
            time.sleep(0.01)  # 小延时，减少CPU使用
            
    def start_monitoring(self):
        """开始监控串口"""
        if not self.serial or not self.serial.is_open:
            if not self.open():
                return False
                
        # 创建读取线程
        self.read_thread = threading.Thread(target=self.read_loop)
        self.read_thread.daemon = True
        self.read_thread.start()
        
        print(f"开始监控串口 {self.port} @ {self.baudrate}bps")
        print("按 'q' 退出, 's' 发送数据, 'd' 切换显示模式, 'c' 清屏")
        
        return True
        
    def stop_monitoring(self):
        """停止监控"""
        self.running = False
        if self.read_thread:
            self.read_thread.join(timeout=1.0)
        self.close()
        self.stop_logging()
        
    def interactive_mode(self):
        """交互模式"""
        if not self.start_monitoring():
            return
            
        self.start_logging()
        
        try:
            while self.running:
                cmd = input()
                
                if cmd.lower() == 'q':
                    print("退出监控")
                    break
                elif cmd.lower() == 's':
                    data = input("输入要发送的数据 (以0x开头表示十六进制): ")
                    self.send_data(data)
                elif cmd.lower() == 'd':
                    modes = ["ascii", "hex", "both"]
                    self.display_mode = modes[(modes.index(self.display_mode) + 1) % len(modes)]
                    self.auto_detect_mode = False
                    print(f"显示模式切换为: {self.display_mode}")
                elif cmd.lower() == 'a':
                    self.auto_detect_mode = not self.auto_detect_mode
                    print(f"自动检测模式: {'开启' if self.auto_detect_mode else '关闭'}")
                elif cmd.lower() == 'c':
                    os.system('cls' if os.name == 'nt' else 'clear')
                elif cmd:
                    self.send_data(cmd)
                    
        except KeyboardInterrupt:
            print("\n用户中断，退出监控")
        finally:
            self.stop_monitoring()
            
def try_ports():
    """尝试列出可用串口"""
    try:
        from serial.tools import list_ports
        ports = list(list_ports.comports())
        if ports:
            print("可用串口:")
            for i, port in enumerate(ports):
                print(f"  {i+1}. {port.device} - {port.description}")
            return [port.device for port in ports]
        else:
            print("未找到可用串口")
            return []
    except Exception as e:
        print(f"列出串口失败: {str(e)}")
        return []
        
def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="串口监控工具")
    parser.add_argument('-p', '--port', help='串口设备, 例如 /dev/ttyUSB0 或 COM3')
    parser.add_argument('-b', '--baudrate', type=int, default=115200, help='波特率 (默认: 115200)')
    parser.add_argument('-t', '--timeout', type=float, default=1.0, help='超时时间 (默认: 1.0)')
    parser.add_argument('-l', '--log', help='日志文件名')
    parser.add_argument('-d', '--display', choices=['ascii', 'hex', 'both'], default='ascii', 
                        help='显示模式 (默认: ascii)')
    
    args = parser.parse_args()
    
    # 如果没有指定端口，尝试列出可用端口
    if not args.port:
        available_ports = try_ports()
        if available_ports:
            if len(available_ports) == 1:
                args.port = available_ports[0]
                print(f"自动选择唯一可用串口: {args.port}")
            else:
                try:
                    choice = int(input("请选择串口编号: "))
                    if 1 <= choice <= len(available_ports):
                        args.port = available_ports[choice-1]
                    else:
                        print("无效选择")
                        return
                except ValueError:
                    print("无效输入")
                    return
        else:
            print("请指定串口设备")
            return
    
    monitor = SerialMonitor(
        port=args.port,
        baudrate=args.baudrate,
        timeout=args.timeout
    )
    
    monitor.display_mode = args.display
    
    if args.log:
        monitor.start_logging(args.log)
    
    monitor.interactive_mode()
    
if __name__ == "__main__":
    main() 