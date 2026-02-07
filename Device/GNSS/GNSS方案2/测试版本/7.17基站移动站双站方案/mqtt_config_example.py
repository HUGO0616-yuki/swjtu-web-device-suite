#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MQTT配置示例
展示在物联网卡场景下如何配置MQTT服务器
"""

# 通用MQTT配置 - 使用公共MQTT服务器
MQTT_CONFIG_PUBLIC = {
    "broker": "mqtt.eclipseprojects.io",  # Eclipse公共MQTT服务器
    "port": 1883,
    "keepalive": 60,
    "base_qos": 1,            # 基站QoS设为1，保证消息大概率送达
    "rover_qos": 0,           # 移动站QoS设为0，以降低延迟
    "base_topic": "GPS/Base/RTCM",
    "rover_topic": "GPS/Rover/NMEA",
    "status_topic": "GPS/Status",
    # 移动网络参数
    "connection_timeout": 60,     # 连接超时时间
    "reconnect_delay_min": 1,     # 最小重连延迟
    "reconnect_delay_max": 120    # 最大重连延迟
}

# 可靠性优先配置 - 适用于信号不稳定的场景
MQTT_CONFIG_RELIABLE = {
    "broker": "broker.hivemq.com",  # HiveMQ公共MQTT服务器
    "port": 1883,
    "keepalive": 120,          # 增加keepalive时间
    "base_qos": 2,             # QoS级别2，确保消息仅传递一次
    "rover_qos": 1,            # 移动站QoS提高到1
    "base_topic": "GPS/Base/RTCM",
    "rover_topic": "GPS/Rover/NMEA",
    "status_topic": "GPS/Status",
    # 移动网络参数 - 针对不稳定网络优化
    "connection_timeout": 90,
    "reconnect_delay_min": 2,
    "reconnect_delay_max": 300,
    "clean_session": False     # 保持会话，即使连接断开
}

# 速度优先配置 - 适用于信号稳定的场景
MQTT_CONFIG_FAST = {
    "broker": "broker.emqx.io",  # EMQX公共MQTT服务器
    "port": 1883,
    "keepalive": 30,           # 减少keepalive时间
    "base_qos": 0,             # 使用QoS 0，最快但可能丢失消息
    "rover_qos": 0,            # 移动站也使用QoS 0
    "base_topic": "GPS/Base/RTCM",
    "rover_topic": "GPS/Rover/NMEA",
    "status_topic": "GPS/Status",
    # 移动网络参数 - 针对低延迟优化
    "connection_timeout": 30,
    "reconnect_delay_min": 1,
    "reconnect_delay_max": 60
}

# 自定义服务器配置 - 使用私有MQTT服务器
MQTT_CONFIG_CUSTOM = {
    "broker": "192.168.1.100",  # 使用您自己的MQTT服务器
    "port": 1883,
    "keepalive": 60,
    "username": "gnss_user",    # 认证信息
    "password": "gnss_password",
    "base_qos": 1,
    "rover_qos": 1,
    "base_topic": "GNSS/Base/RTCM",
    "rover_topic": "GNSS/Rover/NMEA",
    "status_topic": "GNSS/Status",
    # TLS/SSL配置
    "use_tls": False,          # 是否使用TLS加密
    "tls_ca_certs": None,      # CA证书路径
    "tls_certfile": None,      # 客户端证书路径
    "tls_keyfile": None,       # 客户端密钥路径
    # 移动网络参数
    "connection_timeout": 60,
    "reconnect_delay_min": 1,
    "reconnect_delay_max": 120
}

# 物联网平台配置 - 阿里云物联网平台示例
MQTT_CONFIG_ALIYUN = {
    "broker": "iot-as-mqtt.cn-shanghai.aliyuncs.com",
    "port": 1883,
    "keepalive": 60,
    # 阿里云IOT认证信息
    "client_id": "device_id|securemode=3,signmethod=hmacsha1|",
    "username": "device_name&product_key",
    "password": "sign_password",  # 使用设备密钥生成的签名
    # MQTT主题，需根据阿里云规则配置
    "base_topic": "/product_key/device_name/user/rtcm",
    "rover_topic": "/product_key/device_name/user/nmea",
    "status_topic": "/product_key/device_name/user/status",
    "base_qos": 1,
    "rover_qos": 0,
    # 移动网络参数
    "connection_timeout": 60,
    "reconnect_delay_min": 5,
    "reconnect_delay_max": 300,
    "clean_session": False
}

# 导出默认配置 - 使用公共服务器配置作为默认配置
MQTT_CONFIG = MQTT_CONFIG_PUBLIC

# 使用配置的示例代码
if __name__ == "__main__":
    import paho.mqtt.client as mqtt
    import time
    import sys
    
    # 选择配置
    config_type = sys.argv[1] if len(sys.argv) > 1 else "public"
    
    if config_type == "reliable":
        config = MQTT_CONFIG_RELIABLE
        print("使用可靠性优先配置")
    elif config_type == "fast":
        config = MQTT_CONFIG_FAST
        print("使用速度优先配置")
    elif config_type == "custom":
        config = MQTT_CONFIG_CUSTOM
        print("使用自定义服务器配置")
    elif config_type == "aliyun":
        config = MQTT_CONFIG_ALIYUN
        print("使用阿里云物联网平台配置")
    else:
        config = MQTT_CONFIG_PUBLIC
        print("使用通用公共服务器配置")
    
    # 连接回调
    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print(f"已连接到MQTT服务器 {config['broker']}:{config['port']}")
            # 订阅主题
            client.subscribe(config["base_topic"], qos=config.get("base_qos", 1))
            print(f"已订阅主题: {config['base_topic']}")
        else:
            print(f"连接失败，返回码: {rc}")
    
    # 消息回调
    def on_message(client, userdata, msg):
        print(f"收到消息: 主题={msg.topic}, QoS={msg.qos}, 大小={len(msg.payload)}字节")
    
    # 创建客户端
    client_id = config.get("client_id", f"gnss_test_{time.time()}")
    client = mqtt.Client(client_id=client_id)
    
    # 设置回调
    client.on_connect = on_connect
    client.on_message = on_message
    
    # 设置认证信息(如果有)
    if "username" in config and "password" in config:
        client.username_pw_set(config["username"], config["password"])
    
    # 设置TLS/SSL(如果启用)
    if config.get("use_tls", False):
        client.tls_set(
            ca_certs=config.get("tls_ca_certs"),
            certfile=config.get("tls_certfile"),
            keyfile=config.get("tls_keyfile")
        )
    
    # 设置连接参数
    client.connect(
        config["broker"],
        port=config["port"],
        keepalive=config["keepalive"]
    )
    
    # 启动循环
    client.loop_start()
    
    try:
        # 发送一些测试消息
        for i in range(5):
            payload = f"测试消息 #{i}".encode()
            client.publish(config["status_topic"], payload, qos=config.get("base_qos", 1))
            print(f"已发送消息 #{i}")
            time.sleep(1)
        
        print("按Ctrl+C退出")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("退出...")
    finally:
        client.loop_stop()
        client.disconnect() 