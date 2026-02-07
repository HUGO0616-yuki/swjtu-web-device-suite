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
        if ntrip_client.ntrip_client:
            try:
                ntrip_client.ntrip_client.close()
            except:
                pass
            ntrip_client.ntrip_client = None
        
        # 重新设置NTRIP连接
        return ntrip_client.setup_ntrip()
    except Exception as e:
        logger.error(f"重连NTRIP服务器时出错: {str(e)}")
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
        # 检查mqtt_client是否存在
        if not ntrip_client or not hasattr(ntrip_client, 'mqtt_client') or not ntrip_client.mqtt_client:
            return False
            
        # 获取MQTT客户端状态
        if hasattr(ntrip_client.mqtt_client, 'get_stats'):
            stats = ntrip_client.mqtt_client.get_stats()
            return stats.get('connected', False)
        else:
            # 如果没有get_stats方法，尝试直接访问connected属性
            return getattr(ntrip_client.mqtt_client, 'connected', False)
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
        
        # 断开现有连接
        if ntrip_client.mqtt_client:
            try:
                ntrip_client.mqtt_client.disconnect()
            except:
                pass
        
        # 重新连接
        if hasattr(ntrip_client, 'setup_mqtt'):
            return ntrip_client.setup_mqtt()
        elif hasattr(ntrip_client.mqtt_client, 'connect'):
            return ntrip_client.mqtt_client.connect()
        else:
            logger.error("无法找到MQTT重连方法")
            return False
    except Exception as e:
        logger.error(f"重连MQTT服务器时出错: {str(e)}")
        return False

def on_connection_event(connection_id, event_type, data):
    """
    连接事件处理函数
    
    Args:
        connection_id: 连接ID
        event_type: 事件类型
        data: 事件数据
    """
    if event_type == ConnectionEvent.CONNECTED:
        logger.info(f"连接已恢复: {connection_id}")
        
        # 可以在这里添加特定连接恢复后的处理逻辑
        if connection_id == "ntrip":
            logger.info("NTRIP连接已恢复，可以继续接收差分数据")
        elif connection_id == "mqtt":
            logger.info("MQTT连接已恢复，可以继续发送位置数据")
            
    elif event_type == ConnectionEvent.DISCONNECTED:
        logger.warning(f"连接已断开: {connection_id}")
        
        # 可以在这里添加特定连接断开后的处理逻辑
        if connection_id == "ntrip":
            logger.warning("NTRIP连接已断开，无法接收差分数据")
        elif connection_id == "mqtt":
            logger.warning("MQTT连接已断开，无法发送位置数据")
            
    elif event_type == ConnectionEvent.ERROR:
        logger.error(f"连接错误: {connection_id}, 错误: {data.get('error', '未知错误')}")

def modify_ntrip_client(ntrip_client):
    """
    修改NTRIP客户端，替换原有的网络检查方法
    
    Args:
        ntrip_client: NTRIP客户端实例
    """
    # 保存原始方法的引用
    original_check_ntrip = getattr(ntrip_client, 'check_ntrip_connection', None)
    original_check_mqtt = getattr(ntrip_client, 'check_mqtt_connection', None)
    
    # 替换为使用网络管理器的方法
    def new_check_ntrip_connection(self, nmea=None):
        # 使用网络管理器检查NTRIP连接
        is_connected = network_manager.check_connection("ntrip")
        
        # 如果需要发送NMEA数据，且连接正常，则发送
        if is_connected and nmea and self.ntrip_client:
            try:
                self.ntrip_client.send(nmea.encode())
            except:
                pass
                
        return is_connected
    
    def new_check_mqtt_connection(self):
        # 使用网络管理器检查MQTT连接
        return network_manager.check_connection("mqtt")
    
    # 替换方法
    if original_check_ntrip:
        setattr(ntrip_client.__class__, 'check_ntrip_connection', new_check_ntrip_connection)
        
    if original_check_mqtt:
        setattr(ntrip_client.__class__, 'check_mqtt_connection', new_check_mqtt_connection)
    
    # 添加网络管理器引用
    ntrip_client.network_manager = network_manager
    
    logger.info("已修改NTRIP客户端，使用网络管理器进行连接检查")

def setup_network_monitoring(ntrip_client):
    """
    设置网络监控
    
    Args:
        ntrip_client: NTRIP客户端实例
        
    Returns:
        network_manager: 网络管理器实例
    """
    # 集成网络管理器
    net_manager = integrate_network_manager(ntrip_client)
    
    # 修改NTRIP客户端
    modify_ntrip_client(ntrip_client)
    
    # 初始检查
    net_manager.check_network(force=True)
    
    logger.info("网络监控设置完成")
    
    return net_manager

# 使用示例
if __name__ == "__main__":
    # 模拟NTRIP客户端
    class MockNtripClient:
        def __init__(self):
            self.ntrip_client = None
            self.mqtt_client = None
            
        def setup_ntrip(self):
            print("设置NTRIP连接")
            return True
            
        def setup_mqtt(self):
            print("设置MQTT连接")
            return True
    
    # 创建模拟客户端
    mock_client = MockNtripClient()
    
    # 设置网络监控
    net_mgr = setup_network_monitoring(mock_client)
    
    # 运行一段时间
    try:
        for i in range(10):
            time.sleep(2)
            status = net_mgr.get_connection_status()
            print(f"网络状态: {status}")
    finally:
        net_mgr.stop() 