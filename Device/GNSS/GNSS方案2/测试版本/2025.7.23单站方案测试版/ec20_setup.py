#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EC20模块配置工具
用于通过AT命令配置EC20模块并建立网络连接
"""
import serial
import time
import logging
import os
import glob

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S')
logger = logging.getLogger("EC20Setup")

class EC20Setup:
    def __init__(self, port=None, baudrate=115200):
        """
        初始化EC20设置类
        
        Args:
            port: 串口设备路径，如果为None则自动搜索
            baudrate: 波特率
        """
        self.port = port
        self.baudrate = baudrate
        self.serial = None
        self.connected = False
        
    def auto_find_port(self):
        """自动查找EC20设备串口"""
        logger.info("正在自动搜索EC20设备...")
        
        # 常见的EC20设备路径
        potential_ports = []
        
        # 检查ttyUSB设备
        potential_ports.extend(glob.glob('/dev/ttyUSB*'))
        
        # 检查ttyACM设备
        potential_ports.extend(glob.glob('/dev/ttyACM*'))
        
        # 检查Windows设备
        for i in range(10):
            port = f'COM{i}'
            if os.path.exists(port):
                potential_ports.append(port)
        
        # 尝试连接每个端口并发送AT命令
        for port in potential_ports:
            try:
                logger.info(f"尝试连接端口: {port}")
                ser = serial.Serial(
                    port=port,
                    baudrate=self.baudrate,
                    bytesize=8,
                    parity='N',
                    stopbits=1,
                    timeout=1
                )
                
                # 清空缓冲区
                ser.flushInput()
                
                # 发送AT命令测试
                ser.write(b'AT\r\n')
                time.sleep(0.5)
                
                # 读取响应
                response = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
                
                # 检查是否是EC20设备
                if 'OK' in response:
                    logger.info(f"在端口 {port} 找到EC20设备")
                    ser.close()
                    self.port = port
                    return True
                
                ser.close()
            except Exception as e:
                logger.debug(f"端口 {port} 连接失败: {str(e)}")
        
        logger.error("未找到EC20设备")
        return False
        
    def connect(self):
        """连接到EC20模块"""
        # 如果端口未指定，尝试自动查找
        if self.port is None:
            if not self.auto_find_port():
                return False
        
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=8,
                parity='N',
                stopbits=1,
                timeout=1
            )
            
            # 测试连接
            success, resp = self.send_at("AT")
            if success:
                logger.info(f"成功连接到EC20模块: {self.port}")
                self.connected = True
                
                # 获取设备信息
                self.send_at("ATI", check_response=False)
                return True
            else:
                if self.serial:
                    self.serial.close()
                logger.error("EC20模块无响应")
                return False
                
        except Exception as e:
            logger.error(f"连接EC20模块失败: {str(e)}")
            if self.serial:
                self.serial.close()
            return False
    
    def send_at(self, command, wait_time=1, check_response=True):
        """
        发送AT命令并获取响应
        
        Args:
            command: AT命令字符串
            wait_time: 等待响应的时间(秒)
            check_response: 是否检查响应中的OK/ERROR
            
        Returns:
            (bool, str): 成功标志和响应内容
        """
        if not self.serial:
            logger.error("未连接到EC20模块")
            return False, "未连接"
            
        try:
            # 清空接收缓冲区
            self.serial.flushInput()
            
            # 发送AT命令
            cmd = command + "\r\n"
            self.serial.write(cmd.encode())
            logger.debug(f"发送AT命令: {command}")
            
            # 等待响应
            time.sleep(wait_time)
            
            # 读取响应
            response = ""
            while self.serial.in_waiting:
                line = self.serial.read(self.serial.in_waiting).decode('utf-8', errors='ignore')
                response += line
                time.sleep(0.1)
                
            logger.debug(f"收到响应: {response}")
            
            # 检查响应是否成功
            if check_response:
                if "OK" in response:
                    return True, response
                elif "ERROR" in response:
                    logger.error(f"AT命令错误: {command}, 响应: {response}")
                    return False, response
            
            return True, response
            
        except Exception as e:
            logger.error(f"发送AT命令出错: {str(e)}")
            return False, str(e)
    
    def setup_network(self, apn="CMIOT", username="", password=""):
        """
        设置网络参数并连接网络
        
        Args:
            apn: APN名称，不同运营商物联网卡APN不同
                - 移动: CMIOT
                - 联通: UNIM2M.NJM2MAPN
                - 电信: CTLTE
            username: APN用户名(如果需要)
            password: APN密码(如果需要)
            
        Returns:
            bool: 是否成功建立网络连接
        """
        logger.info("开始配置EC20网络连接...")
        
        # 确保模块已连接
        if not self.connected:
            if not self.connect():
                return False
                
        # 检查SIM卡状态
        logger.info("检查SIM卡状态...")
        success, resp = self.send_at("AT+CPIN?")
        if not success or "READY" not in resp:
            logger.error(f"SIM卡未就绪，响应: {resp}")
            return False
        
        logger.info("SIM卡状态正常")
        
        # 设置APN
        logger.info(f"设置APN: {apn}")
        if username and password:
            self.send_at(f'AT+CGDCONT=1,"IP","{apn}","",0,0')
            # 设置APN认证
            self.send_at(f'AT+CGAUTH=1,1,"{username}","{password}"')
        else:
            self.send_at(f'AT+CGDCONT=1,"IP","{apn}"')
        
        # 激活网络连接
        logger.info("激活网络连接...")
        self.send_at("AT+CGACT=1,1")
        
        # 等待网络连接
        logger.info("等待网络连接...")
        connected = False
        for i in range(30):  # 最多等待30秒
            success, resp = self.send_at("AT+CGATT?")
            if success and "+CGATT: 1" in resp:
                connected = True
                logger.info(f"网络已连接 ({i+1}秒)")
                break
            time.sleep(1)
        
        if not connected:
            logger.error("网络连接超时")
            return False
        
        # 检查信号质量
        success, resp = self.send_at("AT+CSQ")
        if success and "+CSQ:" in resp:
            # 提取信号质量值
            try:
                csq_parts = resp.split("+CSQ: ")[1].split(",")[0]
                csq_value = int(csq_parts.strip())
                
                if csq_value == 99:
                    logger.warning("无法检测到信号")
                elif csq_value < 10:
                    logger.warning(f"信号较弱: {csq_value}/31")
                elif csq_value < 15:
                    logger.info(f"信号一般: {csq_value}/31")
                elif csq_value < 20:
                    logger.info(f"信号良好: {csq_value}/31")
                else:
                    logger.info(f"信号优良: {csq_value}/31")
            except:
                logger.info(f"信号质量: {resp}")
        
        # 检查网络注册状态
        success, resp = self.send_at("AT+CREG?")
        if "+CREG: 0,1" in resp or "+CREG: 0,5" in resp:
            logger.info("已注册到网络")
            reg_status = True
        else:
            logger.error(f"未注册到网络，响应: {resp}")
            reg_status = False
            
        # 检查运营商信息
        success, resp = self.send_at("AT+COPS?")
        if success and "+COPS:" in resp:
            logger.info(f"运营商信息: {resp}")
            
        return connected and reg_status
            
    def get_ip_address(self):
        """
        获取IP地址
        
        Returns:
            str or None: IP地址字符串或None(获取失败)
        """
        success, resp = self.send_at("AT+CGPADDR=1")
        if success and "+CGPADDR:" in resp:
            try:
                ip = resp.split("+CGPADDR: 1,")[1].split("\r\n")[0].strip('"')
                logger.info(f"获取到IP地址: {ip}")
                return ip
            except:
                logger.error(f"解析IP地址失败，响应: {resp}")
        return None
    
    def close(self):
        """关闭连接"""
        if self.serial and self.serial.is_open:
            self.serial.close()
            self.connected = False
            logger.info("EC20连接已关闭")

if __name__ == "__main__":
    # 测试EC20设置
    ec20 = EC20Setup()  # 自动查找EC20设备
    
    # 连接到EC20
    if not ec20.connect():
        logger.error("连接EC20失败")
        exit(1)
    
    # 设置网络
    if ec20.setup_network(apn="CMIOT"):  # 根据物联网卡的APN修改
        ip = ec20.get_ip_address()
        if ip:
            logger.info(f"配置成功，IP地址: {ip}")
        else:
            logger.error("获取IP地址失败")
    else:
        logger.error("网络设置失败")
        
    # 关闭连接
    ec20.close() 