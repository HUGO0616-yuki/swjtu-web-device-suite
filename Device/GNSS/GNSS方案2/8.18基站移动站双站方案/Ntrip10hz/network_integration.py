#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络管理器集成示例
展示如何将统一网络管理器集成到现有NTRIP项目中
"""
import logging
import time
from typing import Optional
from network_manager import network_manager, ConnectionEvent

# 配置日志
logging.basicConfig(level=logging.INFO, 
                  format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("NetworkIntegration")

def integrate_network_manager(ntrip_client):
    """
    将网络管理器集成到NTRIP客户端
    
    Args:
        ntrip_client: NTRIP客户端实例
    """
    logger.info("开始集成网络管理器...")
    
    # 启动网络管理器
    network_manager.start()
    
    # 注册NTRIP连接
    network_manager.register_connection(
        "ntrip",
        lambda: check_ntrip_connection(ntrip_client),
        lambda: reconnect_ntrip(ntrip_client),
        depends_on_network=True
    )
    
    # 注册MQTT连接
    if hasattr(ntrip_client, 'mqtt_client') and ntrip_client.mqtt_client:
        network_manager.register_connection(
            "mqtt",
            lambda: check_mqtt_connection(ntrip_client),
            lambda: reconnect_mqtt(ntrip_client),
            depends_on_network=True
        )
    
    # 添加事件监听器
    network_manager.add_event_listener("*", ConnectionEvent.CONNECTED, on_connection_event)
    network_manager.add_event_listener("*", ConnectionEvent.DISCONNECTED, on_connection_event)
    network_manager.add_event_listener("*", ConnectionEvent.ERROR, on_connection_event)
    
    logger.info("网络管理器集成完成")
    
    return network_manager

def check_ntrip_connection(ntrip_client) -> bool:
    """
    检查NTRIP连接状态
    
    Args:
        ntrip_client: NTRIP客户端实例
        
    Returns:
        bool: 连接是否正常
    """
    try:
        # 检查ntrip_client是否存在
        if not ntrip_client or not hasattr(ntrip_client, 'ntrip_client'):
            return False
            
        # 检查socket是否存在
        if not ntrip_client.ntrip_client:
            return False
            
        # 尝试发送一个简单的GGA消息来测试连接
        test_gga = "$GPGGA,000000,0000.0000,N,00000.0000,E,1,00,0.0,0.0,M,0.0,M,,*67\r\n"
        
        # 根据对象类型选择不同的检查方法
        if hasattr(ntrip_client.ntrip_client, 'is_alive'):
            # 如果有is_alive方法，使用它
            return ntrip_client.ntrip_client.is_alive()
        else:
            # 如果是socket对象，尝试发送数据
            try:
                ntrip_client.ntrip_client.settimeout(2)
                ntrip_client.ntrip_client.send(test_gga.encode())
                
                # 尝试接收响应
                ntrip_client.ntrip_client.settimeout(0.5)
                response = ntrip_client.ntrip_client.recv(1024)
                
                # 如果收到任何数据，认为连接正常
                return len(response) > 0
            except:
                return False
    except Exception as e:
        logger.error(f"检查NTRIP连接时出错: {str(e)}")
        return False

def reconnect_ntrip(ntrip_client) -> bool:
    """
    重新连接NTRIP服务器
    
    Args:
        ntrip_client: NTRIP客户端实例
        
    Returns:
        bool: 重连是否成功
    """
    try:
        logger.info("尝试重新连接NTRIP服务器...")
        
        # 关闭现有连接
        if hasattr(ntrip_client, 'ntrip_client') and ntrip_client.ntrip_client:
            try:
                ntrip_client.ntrip_client.close()
            except:
                pass
                
        # 调用NTRIP客户端的连接方法
        if hasattr(ntrip_client, 'setup_ntrip'):
            # 如果有专门的设置方法，调用它
            ntrip_client.setup_ntrip()
            return True
        elif hasattr(ntrip_client, 'connect_ntrip'):
            # 如果有专门的连接方法，调用它
            return ntrip_client.connect_ntrip()
        else:
            # 否则尝试手动重连
            from Config_Ntrip import NTRIP_CONFIG
            import socket
            import base64
            
            # 创建新的socket连接
            ntrip_client.ntrip_client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            ntrip_client.ntrip_client.settimeout(5)
            ntrip_client.ntrip_client.connect((NTRIP_CONFIG["host"], NTRIP_CONFIG["port"]))
            
            # 构建认证请求
            auth_string = f"{NTRIP_CONFIG['username']}:{NTRIP_CONFIG['password']}"
            auth_header = base64.b64encode(auth_string.encode()).decode()
            
            # 发送NTRIP请求
            request = (
                f"GET /{NTRIP_CONFIG['mountpoint']} HTTP/1.0\r\n"
                f"User-Agent: NTRIP Python Client\r\n"
                f"Authorization: Basic {auth_header}\r\n"
                "\r\n"
            )
            ntrip_client.ntrip_client.send(request.encode())
            
            # 检查响应
            response = ntrip_client.ntrip_client.recv(1024)
            if b"ICY 200 OK" in response:
                logger.info("NTRIP重连成功")
                ntrip_client.ntrip_initialized = False  # 重置初始化标志
                return True
            else:
                logger.error(f"NTRIP重连失败，服务器响应: {response}")
                return False
                
    except Exception as e:
        logger.error(f"NTRIP重连出错: {str(e)}")
        return False

def check_mqtt_connection(ntrip_client) -> bool:
    """
    检查MQTT连接状态
    
    Args:
        ntrip_client: NTRIP客户端实例
        
    Returns:
        bool: 连接是否正常
    """
    try:
        if not ntrip_client or not hasattr(ntrip_client, 'mqtt_client'):
            return False
            
        mqtt_client = ntrip_client.mqtt_client
        if not mqtt_client:
            return False
            
        # 检查MQTT连接状态
        return mqtt_client.is_connected()
        
    except Exception as e:
        logger.error(f"检查MQTT连接时出错: {str(e)}")
        return False

def reconnect_mqtt(ntrip_client) -> bool:
    """
    重新连接MQTT服务器
    
    Args:
        ntrip_client: NTRIP客户端实例
        
    Returns:
        bool: 重连是否成功
    """
    try:
        logger.info("尝试重新连接MQTT服务器...")
        
        # 检查MQTT客户端是否存在
        if not hasattr(ntrip_client, 'mqtt_client') or not ntrip_client.mqtt_client:
            logger.error("MQTT客户端不存在")
            return False
            
        mqtt_client = ntrip_client.mqtt_client
        
        # 停止现有连接
        try:
            mqtt_client.loop_stop()
            mqtt_client.disconnect()
        except:
            pass
            
        # 调用NTRIP客户端的MQTT设置方法
        if hasattr(ntrip_client, 'setup_mqtt'):
            # 如果有专门的设置方法，调用它
            ntrip_client.setup_mqtt()
            return True
        else:
            # 否则尝试手动重连
            from Config_Ntrip import MQTT_CONFIG
            
            # 重新连接
            mqtt_client.reconnect()
            mqtt_client.loop_start()
            
            # 等待连接建立
            for _ in range(5):
                if mqtt_client.is_connected():
                    logger.info("MQTT重连成功")
                    return True
                time.sleep(1)
                
            logger.error("MQTT重连失败")
            return False
            
    except Exception as e:
        logger.error(f"MQTT重连出错: {str(e)}")
        return False

def on_connection_event(connection_id, event, data):
    """
    连接事件处理函数
    
    Args:
        connection_id: 连接标识符
        event: 事件类型
        data: 事件数据
    """
    if event == ConnectionEvent.CONNECTED:
        logger.info(f"连接 {connection_id} 已恢复")
    elif event == ConnectionEvent.DISCONNECTED:
        logger.warning(f"连接 {connection_id} 已断开: {data}")
    elif event == ConnectionEvent.ERROR:
        logger.error(f"连接 {connection_id} 发生错误: {data}")

def modify_ntrip_client(ntrip_client):
    """
    修改NTRIP客户端，将网络检查逻辑替换为使用网络管理器
    
    Args:
        ntrip_client: NTRIP客户端实例
    """
    # 保存原始方法
    if hasattr(ntrip_client, 'check_ntrip_connection'):
        ntrip_client._original_check_ntrip = ntrip_client.check_ntrip_connection
        
        # 替换为使用网络管理器的方法
        def new_check_ntrip_connection(self, *args, **kwargs):
            return network_manager.check_connection("ntrip")
            
        # 绑定新方法
        import types
        ntrip_client.check_ntrip_connection = types.MethodType(new_check_ntrip_connection, ntrip_client)
        
    logger.info("已修改NTRIP客户端，使用网络管理器进行连接检查")

def setup_network_monitoring(ntrip_client):
    """
    设置网络监控
    
    Args:
        ntrip_client: NTRIP客户端实例
        
    Returns:
        NetworkManager: 网络管理器实例
    """
    # 集成网络管理器
    net_manager = integrate_network_manager(ntrip_client)
    
    # 修改NTRIP客户端
    modify_ntrip_client(ntrip_client)
    
    # 初始检查
    net_manager.check_network(force=True)
    
    logger.info("网络监控设置完成")
    
    return net_manager

if __name__ == "__main__":
    # 测试代码
    class MockNtripClient:
        def __init__(self):
            self.ntrip_client = None
            self.mqtt_client = None
            self.ntrip_initialized = False
            
        def setup_ntrip(self):
            print("Mock: Setting up NTRIP")
            self.ntrip_client = True
            return True
            
        def setup_mqtt(self):
            print("Mock: Setting up MQTT")
            self.mqtt_client = True
            return True
            
    # 创建模拟客户端
    mock_client = MockNtripClient()
    
    # 设置网络监控
    net_mgr = setup_network_monitoring(mock_client)
    
    # 等待一段时间
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        net_mgr.stop() 