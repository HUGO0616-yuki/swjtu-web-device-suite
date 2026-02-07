#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
用于调试BaseStation接收数据类型的工具脚本
"""

import serial
import time
import logging
import sys
import os
import binascii
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("DataDebugger")

def analyze_data(data):
    """分析数据类型和内容"""
    logger.info(f"接收到数据: 类型={type(data)}, 长度={len(data)} 字节")
    
    # 如果是字节数组，查看前20个字节的十六进制值
    if isinstance(data, (bytes, bytearray)):
        hex_data = binascii.hexlify(data[:20]).decode('ascii')
        logger.info(f"前20个字节 (十六进制): {hex_data}")
        
        # 显示常见ASCII码
        dollar_pos = []
        for i, b in enumerate(data):
            if b == 36:  # '$' 字符的ASCII码
                dollar_pos.append(i)
                
        logger.info(f"找到 {len(dollar_pos)} 个$ (ASCII 36) 字符")
        
        # 检查RTCM头
        d3_count = sum(1 for b in data if b == 0xD3)
        logger.info(f"找到 {d3_count} 个可能的RTCM消息头 (0xD3)")
        
        # 尝试解码为ASCII
        try:
            ascii_text = data[:100].decode('ascii', errors='replace')
            logger.info(f"ASCII预览: {ascii_text}")
        except:
            logger.info("无法将数据解码为ASCII")
    else:
        logger.warning(f"数据不是字节类型，而是 {type(data)}")

def debug_serial(port, baudrate=460800, timeout=0.1, duration=10):
    """调试指定串口的数据"""
    logger.info(f"正在连接串口 {port} (波特率: {baudrate})")
    
    try:
        ser = serial.Serial(port, baudrate, timeout=timeout)
        logger.info("串口连接成功")
        
        # 创建输出目录
        output_dir = "debug_output"
        os.makedirs(output_dir, exist_ok=True)
        
        # 创建输出文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        raw_file = os.path.join(output_dir, f"raw_data_{timestamp}.bin")
        hex_file = os.path.join(output_dir, f"hex_dump_{timestamp}.txt")
        
        logger.info(f"原始数据将保存到: {raw_file}")
        logger.info(f"十六进制数据将保存到: {hex_file}")
        
        start_time = time.time()
        total_bytes = 0
        
        with open(raw_file, "wb") as raw_out, open(hex_file, "w") as hex_out:
            hex_out.write(f"# 串口调试输出: {port} @ {baudrate} bps\n")
            hex_out.write(f"# 开始时间: {datetime.now().isoformat()}\n")
            hex_out.write("# 格式: [时间戳] 字节偏移: 十六进制数据 | ASCII表示\n\n")
            
            while time.time() - start_time < duration:
                if ser.in_waiting > 0:
                    data = ser.read(min(ser.in_waiting, 1024))
                    if data:
                        # 分析数据
                        if total_bytes == 0:  # 只分析第一批数据
                            analyze_data(data)
                        
                        # 写入原始数据
                        raw_out.write(data)
                        
                        # 创建十六进制转储
                        hex_dump = binascii.hexlify(data).decode('ascii')
                        ascii_repr = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in data)
                        
                        # 格式化输出
                        timestamp = time.time() - start_time
                        line = f"[{timestamp:.6f}] {total_bytes:08x}: {hex_dump} | {ascii_repr}\n"
                        hex_out.write(line)
                        
                        total_bytes += len(data)
                        
                        # 定期显示进度
                        if total_bytes % 1024 == 0:
                            logger.info(f"已接收: {total_bytes} 字节")
                
                # 小睡避免CPU占用过高
                time.sleep(0.001)
            
            logger.info(f"捕获完成。总共接收: {total_bytes} 字节")
            hex_out.write(f"\n# 结束时间: {datetime.now().isoformat()}\n")
            hex_out.write(f"# 总接收字节: {total_bytes}\n")
            
        logger.info("原始数据和十六进制转储已保存")
        
    except Exception as e:
        logger.error(f"调试过程中出错: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        try:
            ser.close()
            logger.info("串口已关闭")
        except:
            pass

if __name__ == "__main__":
    if len(sys.argv) > 1:
        port = sys.argv[1]
        baudrate = int(sys.argv[2]) if len(sys.argv) > 2 else 460800
        duration = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        
        logger.info(f"开始调试 {port} (波特率: {baudrate}, 持续: {duration} 秒)")
        debug_serial(port, baudrate, duration=duration)
    else:
        print("用法: python debug_data.py <串口> [波特率] [持续秒数]")
        print("例如: python debug_data.py COM10 460800 30")
        print("      python debug_data.py /dev/ttyS4 115200 10")
