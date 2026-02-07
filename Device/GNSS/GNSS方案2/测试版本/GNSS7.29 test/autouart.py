import serial.tools.list_ports
import serial
import time
import sys
import platform

def find_and_connect_device():
    current_os = platform.system()
    print(f"Current operating system: {current_os}")
    
    all_ports = serial.tools.list_ports.comports()
    if not all_ports:
        print("Error: No serial device detected")
        return
    
    target_device = None
    
    for port in all_ports:
        vid = f"{port.vid:04X}" if port.vid else "N/A"
        pid = f"{port.pid:04X}" if port.pid else "N/A"
        
        # 精确筛选条件
        if (port.vid == 0x19D1 and 
            port.pid == 0x0001 and 
            port.location and 
            ".6" in port.location ):
            target_device = port
            print(f" Matched target device: {port.device}")
    
    if not target_device:
        print("\nError: No target device found matching criteria:")
        return
    
    # 连接目标设备
    try:
        
        # 正式连接设备
        with serial.Serial(target_device.device, 115200, timeout=1) as ser:
            print(f"Successfully connected to {target_device.device}")
            print("Press Ctrl+C to exit")
            
            try:
                while True:
                    # 读取数据
                    if ser.in_waiting:
                        data = ser.read(ser.in_waiting)
                        print(data)
                    
                    # 保持连接活跃
                    time.sleep(0.1)
                        
            except KeyboardInterrupt:
                print("\nDisconnecting...")
    except serial.SerialException as e:
        print(f"Connection failed: {e}")

if __name__ == "__main__":
    find_and_connect_device()