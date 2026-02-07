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
        
        # 调用客户端的连接方法
        if hasattr(ntrip_client, 'connect_ntrip_server'):
            success = ntrip_client.connect_ntrip_server()
        elif hasattr(ntrip_client, 'setup_ntrip'):
            success = ntrip_client.setup_ntrip()
        else:
            # 如果没有专门的方法，尝试手动重连
            try:
                host = ntrip_client.ntrip_host or NTRIP_CONFIG.get('host')
                port = ntrip_client.ntrip_port or NTRIP_CONFIG.get('port')
                user = ntrip_client.ntrip_user or NTRIP_CONFIG.get('username')
                password = ntrip_client.ntrip_password or NTRIP_CONFIG.get('password')
                mountpoint = ntrip_client.ntrip_mountpoint or NTRIP_CONFIG.get('mountpoint')
                
                # 创建新的socket连接
                ntrip_client.ntrip_client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                ntrip_client.ntrip_client.connect((host, port))
                
                # 构建请求
                auth = base64.b64encode(f"{user}:{password}".encode()).decode()
                request = (
                    f"GET /{mountpoint} HTTP/1.0\r\n"
                    f"User-Agent: NTRIP Client/1.0\r\n"
                    f"Authorization: Basic {auth}\r\n"
                    "\r\n"
                )
                
                # 发送请求
                ntrip_client.ntrip_client.send(request.encode())
                
                # 检查响应
                response = ntrip_client.ntrip_client.recv(1024)
                success = b"ICY 200 OK" in response
            except:
                success = False
        
        if success:
            logger.info("NTRIP重连成功")
        else:
            logger.warning("NTRIP重连失败")
            
        return success
    except Exception as e:
        logger.error(f"NTRIP重连过程中出错: {str(e)}")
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
        if not ntrip_client or not hasattr(ntrip_client, 'mqtt_client'):
            return False
            
        # 检查mqtt客户端是否存在
        if not ntrip_client.mqtt_client:
            return False
            
        # 检查连接状态
        if hasattr(ntrip_client.mqtt_client, 'is_connected'):
            return ntrip_client.mqtt_client.is_connected()
        else:
            return ntrip_client.mqtt_client._client.is_connected()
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
        
        # 调用客户端的连接方法
        if hasattr(ntrip_client, 'connect_mqtt'):
            success = ntrip_client.connect_mqtt()
        elif hasattr(ntrip_client, 'setup_mqtt'):
            success = ntrip_client.setup_mqtt()
        else:
            # 如果没有专门的方法，尝试手动重连
            try:
                if ntrip_client.mqtt_client:
                    ntrip_client.mqtt_client.reconnect()
                    success = ntrip_client.mqtt_client.is_connected()
                else:
                    success = False
            except:
                success = False
        
        if success:
            logger.info("MQTT重连成功")
        else:
            logger.warning("MQTT重连失败")
            
        return success
    except Exception as e:
        logger.error(f"MQTT重连过程中出错: {str(e)}")
        return False

def on_connection_event(connection_id, event, data):
    """
    连接事件处理函数
    
    Args:
        connection_id: 连接标识符
        event: 事件类型
        data: 事件数据
    """
    event_name = event.name if hasattr(event, 'name') else str(event)
    logger.info(f"连接事件: {connection_id} - {event_name}")
    
    # 根据事件类型处理
    if event == ConnectionEvent.CONNECTED:
        logger.info(f"{connection_id} 连接已建立")
    elif event == ConnectionEvent.DISCONNECTED:
        logger.warning(f"{connection_id} 连接已断开")
    elif event == ConnectionEvent.ERROR:
        error = data.get('error', '未知错误')
        logger.error(f"{connection_id} 连接错误: {error}")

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

def modify_ntrip_client(ntrip_client):
    """
    修改NTRIP客户端，使其使用网络管理器
    
    Args:
        ntrip_client: NTRIP客户端实例
    """
    # 添加网络管理器属性
    ntrip_client.network_manager = network_manager
    
    # 添加使用网络管理器的标志
    if not hasattr(ntrip_client, 'use_network_manager'):
        ntrip_client.use_network_manager = True
        
    logger.info("NTRIP客户端已修改为使用网络管理器")

# 如果直接运行此文件，则进行测试
if __name__ == "__main__":
    from network_manager import network_manager
    
    # 启动网络管理器
    network_manager.start()
    
    # 添加事件监听器
    network_manager.add_event_listener("*", ConnectionEvent.CONNECTED, on_connection_event)
    network_manager.add_event_listener("*", ConnectionEvent.DISCONNECTED, on_connection_event)
    
    # 检查网络连接
    print(f"网络状态: {'可用' if network_manager.check_network(force=True) else '不可用'}")
    
    # 保持运行一段时间
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        network_manager.stop()
        print("网络管理器已停止") 