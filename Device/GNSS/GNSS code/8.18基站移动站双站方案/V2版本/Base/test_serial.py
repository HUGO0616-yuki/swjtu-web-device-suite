#!/usr/bin/env python3
"""
串口测试工具
用于验证串口连接和数据接收
"""
import serial
import sys
import time
import argparse
import binascii

def test_serial(port, baudrate=115200, timeout=0.1, duration=10):
    """测试串口连接并显示接收到的数据"""
    print(f"正在打开串口 {port}，波特率 {baudrate}...")
    
    try:
        # 打开串口
        ser = serial.Serial(
            port=port,
            baudrate=baudrate,
            timeout=timeout,
            dsrdtr=False,
            rtscts=False
        )
        
        # 清空缓冲区
        ser.reset_input_buffer()
        ser.reset_output_buffer()
        
        print(f"串口已打开，开始接收数据 (测试时间: {duration} 秒)...")
        start_time = time.time()
        total_bytes = 0
        nmea_count = 0
        rtcm_count = 0
        
        # 开始接收数据
        while (time.time() - start_time) < duration:
            if ser.in_waiting > 0:
                # 读取数据
                data = ser.read(ser.in_waiting)
                if data:
                    total_bytes += len(data)
                    
                    # 分析数据类型
                    for i, byte in enumerate(data):
                        if byte == ord(b'$'):
                            nmea_count += 1
                        elif byte == 0xD3 and i + 2 < len(data):
                            rtcm_count += 1
                    
                    # 输出数据
                    try:
                        # 尝试解码为ASCII
                        text = data.decode('ascii', errors='replace')
                        print(f"ASCII数据: {text}")
                    except UnicodeDecodeError:
                        # 如果解码失败，显示十六进制
                        hex_str = binascii.hexlify(data).decode('ascii')
                        print(f"二进制数据 (HEX): {hex_str}")
            
            time.sleep(0.1)
        
        # 打印统计信息
        elapsed = time.time() - start_time
        print("\n===== 测试结果 =====")
        print(f"接收数据: {total_bytes} 字节")
        print(f"平均速率: {total_bytes / elapsed:.2f} 字节/秒")
        print(f"检测到的NMEA语句: 约 {nmea_count} 条")
        print(f"检测到的RTCM消息: 约 {rtcm_count} 条")
        
        # 关闭串口
        ser.close()
        print("串口已关闭，测试完成")
        
    except serial.SerialException as e:
        print(f"串口错误: {e}")
        return False
    except KeyboardInterrupt:
        print("\n用户中断测试")
        if 'ser' in locals() and ser.is_open:
            ser.close()
            print("串口已关闭")
        return False
    except Exception as e:
        print(f"测试出错: {e}")
        import traceback
        traceback.print_exc()
        if 'ser' in locals() and ser.is_open:
            ser.close()
        return False
        
    return True

if __name__ == "__main__":
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="串口测试工具")
    parser.add_argument("port", help="串口名称，如COM10或/dev/ttyS4")
    parser.add_argument("-b", "--baudrate", type=int, default=115200, help="波特率 (默认: 115200)")
    parser.add_argument("-t", "--timeout", type=float, default=0.1, help="超时时间 (默认: 0.1秒)")
    parser.add_argument("-d", "--duration", type=int, default=10, help="测试时长 (默认: 10秒)")
    
    args = parser.parse_args()
    
    # 运行测试
    test_serial(args.port, args.baudrate, args.timeout, args.duration)
