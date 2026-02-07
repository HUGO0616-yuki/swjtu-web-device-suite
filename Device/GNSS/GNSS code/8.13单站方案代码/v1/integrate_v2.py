#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
集成脚本
将v2版本的改进功能集成到v1版本的Ntrip.py中
"""
import os
import sys
import importlib
import logging
import time
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO, 
                  format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("IntegrateV2")

def check_dependencies():
    """检查依赖库是否已安装"""
    required_packages = [
        'numpy', 'scipy', 'pyproj', 'pandas', 'paho-mqtt', 
        'requests', 'pyserial', 'pynmea2', 'typing-extensions',
        'crcmod', 'python-dateutil', 'psutil'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            importlib.import_module(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        logger.error(f"缺少以下依赖库: {', '.join(missing_packages)}")
        logger.info("请使用以下命令安装依赖库:")
        logger.info("pip install -r requirements.txt")
        return False
    
    logger.info("所有依赖库已安装")
    return True

def integrate_network_manager():
    """集成网络管理器"""
    try:
        from network_manager import network_manager
        from network_integration import setup_network_monitoring
        
        logger.info("网络管理器模块已加载")
        return True
    except ImportError:
        logger.error("无法加载网络管理器模块，请确保network_manager.py和network_integration.py已创建")
        return False

def integrate_error_logger():
    """集成错误处理和日志模块"""
    try:
        from error_logger import init_error_logger
        
        logger.info("错误处理和日志模块已加载")
        return True
    except ImportError:
        logger.error("无法加载错误处理和日志模块，请确保error_logger.py已创建")
        return False

def integrate_mqtt_manager():
    """集成MQTT管理器"""
    try:
        from mqtt_manager import MQTTManager
        
        logger.info("MQTT管理器模块已加载")
        return True
    except ImportError:
        logger.error("无法加载MQTT管理器模块，请确保mqtt_manager.py已创建")
        return False

def integrate_millimeter_smoother():
    """集成毫米级精度平滑处理器"""
    try:
        from Millimeter_level_smoothing import MillimeterPrecisionSmoother
        
        logger.info("毫米级精度平滑处理器模块已加载")
        return True
    except ImportError:
        logger.error("无法加载毫米级精度平滑处理器模块，请确保Millimeter_level_smoothing.py已创建")
        return False

def patch_ntrip_client():
    """修改Ntrip客户端，集成v2的改进功能"""
    try:
        # 导入Ntrip客户端
        from Ntrip import GNSSNetClient
        
        # 保存原始的__init__方法
        original_init = GNSSNetClient.__init__
        
        # 定义新的__init__方法
        def new_init(self, *args, **kwargs):
            # 调用原始的__init__方法
            original_init(self, *args, **kwargs)
            
            # 初始化错误处理器
            from error_logger import init_error_logger
            self.error_logger = init_error_logger("ntrip", "./logs")
            
            # 注册恢复点
            self.error_logger.register_recovery_point("ntrip_connection", self.reconnect_ntrip)
            self.error_logger.register_recovery_point("mqtt_connection", self.reconnect_mqtt)
            
            # 设置网络监控
            from network_integration import setup_network_monitoring
            self.network_manager = setup_network_monitoring(self)
            
            # 替换MQTT客户端
            self.setup_mqtt_manager()
            
            # 创建毫米级精度平滑处理器
            from Millimeter_level_smoothing import MillimeterPrecisionSmoother
            self.smoother = MillimeterPrecisionSmoother(logger=self.logger)
            
            self.logger.info("v2改进功能已集成")
        
        # 添加MQTT管理器设置方法
        def setup_mqtt_manager(self):
            """设置MQTT管理器"""
            try:
                from mqtt_manager import MQTTManager
                from Config_Ntrip import MQTT_CONFIG
                
                # 创建MQTT管理器
                self.mqtt_manager = MQTTManager(MQTT_CONFIG, self.module_name)
                
                # 设置回调函数
                self.mqtt_manager.set_on_connect_callback(self.on_mqtt_connect)
                self.mqtt_manager.set_on_disconnect_callback(self.on_mqtt_disconnect)
                
                # 启用消息持久化
                self.mqtt_manager.enable_message_persistence(True)
                
                # 设置发送速率限制
                self.mqtt_manager.set_rate_limit(100)
                
                self.logger.info("MQTT管理器已设置")
                
                # 替换原始的publish_mqtt_message方法
                self.original_publish_mqtt_message = self.publish_mqtt_message
                self.publish_mqtt_message = self.publish_mqtt_message_v2
                
            except Exception as e:
                self.logger.error(f"设置MQTT管理器失败: {str(e)}")
        
        # 添加新的MQTT消息发布方法
        def publish_mqtt_message_v2(self, topic, payload):
            """使用MQTT管理器发布消息"""
            if hasattr(self, 'mqtt_manager'):
                return self.mqtt_manager.publish(topic, payload)
            else:
                # 如果MQTT管理器不可用，使用原始方法
                return self.original_publish_mqtt_message(topic, payload)
        
        # 添加重连MQTT方法
        def reconnect_mqtt(self):
            """重新连接MQTT服务器"""
            try:
                if hasattr(self, 'mqtt_manager'):
                    # 使用MQTT管理器重连
                    self.mqtt_manager.stop()
                    self.mqtt_manager.setup_mqtt()
                    return True
                elif hasattr(self, 'mqtt_client'):
                    # 使用原始方法重连
                    self.mqtt_client.loop_stop()
                    self.mqtt_client.disconnect()
                    self.setup_mqtt()
                    return True
                else:
                    return False
            except Exception as e:
                self.logger.error(f"重连MQTT失败: {str(e)}")
                return False
        
        # 添加重连NTRIP方法
        def reconnect_ntrip(self):
            """重新连接NTRIP服务器"""
            try:
                if self.ntrip_client:
                    try:
                        self.ntrip_client.close()
                    except:
                        pass
                
                self.setup_ntrip()
                self.ntrip_initialized = False
                return True
            except Exception as e:
                self.logger.error(f"重连NTRIP失败: {str(e)}")
                return False
        
        # 添加平滑轨迹方法
        def smooth_trajectory(self, points):
            """平滑轨迹"""
            if hasattr(self, 'smoother'):
                return self.smoother.smooth_points(points)
            else:
                return points
        
        # 将新方法添加到GNSSNetClient类
        GNSSNetClient.__init__ = new_init
        GNSSNetClient.setup_mqtt_manager = setup_mqtt_manager
        GNSSNetClient.publish_mqtt_message_v2 = publish_mqtt_message_v2
        GNSSNetClient.reconnect_mqtt = reconnect_mqtt
        GNSSNetClient.reconnect_ntrip = reconnect_ntrip
        GNSSNetClient.smooth_trajectory = smooth_trajectory
        
        logger.info("Ntrip客户端已修改，集成了v2的改进功能")
        return True
    except Exception as e:
        logger.error(f"修改Ntrip客户端失败: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def main():
    """主函数"""
    logger.info("开始集成v2版本的改进功能到v1版本")
    
    # 检查依赖库
    if not check_dependencies():
        return
    
    # 集成各模块
    if not integrate_network_manager():
        return
    
    if not integrate_error_logger():
        return
    
    if not integrate_mqtt_manager():
        return
    
    if not integrate_millimeter_smoother():
        return
    
    # 修改Ntrip客户端
    if not patch_ntrip_client():
        return
    
    logger.info("集成完成，可以运行Ntrip.py测试功能")

if __name__ == "__main__":
    main() 