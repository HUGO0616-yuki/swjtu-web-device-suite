#!/usr/bin/env python3
"""
RTK设备电源状态测试脚本
"""

import serial
import time
import logging
import sys
from datetime import datetime

def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(f'power_test_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        ]
    )
    return logging.getLogger(__name__)

def test_rtk_power(port="/dev/ttyUSB0", baudrate=115200):
    """测试RTK设备电源状态"""
    logger = setup_logging()
    logger.info("=== RTK设备电源测试开始 ===")
    
    try:
        # 连接设备
        logger.info(f"连接设备: {port}")
        rtk = serial.Serial(port, baudrate, timeout=2.0)
        rtk.reset_input_buffer()
        rtk.reset_output_buffer()
        
        # 测试命令响应
        test_commands = [
            (b"$PMTK400*36\r\n", "设备版本"),
            (b"$PMTK401*37\r\n", "电源电压"),
        ]
        
        for cmd, desc in test_commands:
            logger.info(f"测试 {desc}...")
            rtk.write(cmd)
            time.sleep(1)
            
            if rtk.in_waiting > 0:
                response = rtk.read(rtk.in_waiting).decode('ascii', errors='ignore')
                logger.info(f"✓ {desc} 响应: {response.strip()}")
            else:
                logger.warning(f"✗ {desc} 无响应")
        
        # 监控卫星数据
        logger.info("监控卫星数据 (30秒)...")
        start_time = time.time()
        satellite_counts = []
        quality_counts = []
        
        while time.time() - start_time < 30:
            if rtk.in_waiting > 0:
                line = rtk.readline().decode('ascii', errors='ignore')
                
                if line.startswith('$GPGGA') or line.startswith('$GNGGA'):
                    parts = line.split(',')
                    if len(parts) >= 8:
                        try:
                            quality = int(parts[6]) if parts[6] else 0
                            satellites = int(parts[7]) if parts[7] else 0
                            
                            quality_counts.append(quality)
                            satellite_counts.append(satellites)
                            
                            logger.info(f"定位质量: {quality}, 卫星数: {satellites}")
                        except:
                            pass
            time.sleep(0.5)
        
        # 分析结果
        if satellite_counts:
            avg_sats = sum(satellite_counts) / len(satellite_counts)
            rtk_fixes = sum(1 for q in quality_counts if q in [4, 5])
            rtk_rate = rtk_fixes / len(quality_counts) * 100 if quality_counts else 0
            
            logger.info("=== 测试结果 ===")
            logger.info(f"平均卫星数: {avg_sats:.1f}")
            logger.info(f"RTK成功率: {rtk_rate:.1f}%")
            
            if avg_sats < 6:
                logger.warning("⚠️ 卫星数量偏低，检查电源和天线")
            if rtk_rate < 50:
                logger.warning("⚠️ RTK成功率低，可能电源不稳定")
        
        rtk.close()
        logger.info("测试完成")
        
    except Exception as e:
        logger.error(f"测试失败: {e}")

if __name__ == '__main__':
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
    if sys.platform.startswith('win'):
        port = "COM3"
    
    test_rtk_power(port) 