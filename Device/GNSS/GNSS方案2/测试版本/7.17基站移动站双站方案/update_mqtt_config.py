#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MQTT配置更新工具
用于修改MQTT配置，支持物联网卡上网场景
"""
import os
import sys
import re
import logging
import argparse
import shutil

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S')
logger = logging.getLogger("MQTTConfig")

# 公共MQTT服务器列表
PUBLIC_MQTT_SERVERS = {
    "eclipse": "mqtt.eclipseprojects.io",
    "hivemq": "broker.hivemq.com",
    "emqx": "broker.emqx.io",
    "mosquitto": "test.mosquitto.org"
}

def update_mqtt_config(config_file, broker=None, port=None, 
                       keep_alive=None, base_qos=None, rover_qos=None,
                       backup=True):
    """
    更新MQTT配置文件
    
    Args:
        config_file: 配置文件路径
        broker: MQTT服务器地址
        port: MQTT服务器端口
        keep_alive: 保持连接时间（秒）
        base_qos: 基站QoS级别
        rover_qos: 移动站QoS级别
        backup: 是否创建备份
        
    Returns:
        bool: 是否成功更新配置
    """
    logger.info(f"开始更新MQTT配置: {config_file}")
    
    # 检查文件是否存在
    if not os.path.exists(config_file):
        logger.error(f"配置文件不存在: {config_file}")
        return False
    
    # 创建备份
    if backup:
        backup_file = f"{config_file}.bak"
        logger.info(f"创建配置文件备份: {backup_file}")
        shutil.copy2(config_file, backup_file)
    
    # 读取配置文件
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        logger.error(f"读取配置文件失败: {str(e)}")
        return False
    
    # 查找MQTT配置字典
    mqtt_config_match = re.search(r'MQTT_CONFIG\s*=\s*\{([^}]+)\}', content, re.DOTALL)
    if not mqtt_config_match:
        logger.error("未找到MQTT_CONFIG配置字典")
        return False
    
    mqtt_config_text = mqtt_config_match.group(0)
    mqtt_config_content = mqtt_config_match.group(1)
    
    # 更新配置
    if broker:
        # 检查预设MQTT服务器
        if broker in PUBLIC_MQTT_SERVERS:
            broker_addr = PUBLIC_MQTT_SERVERS[broker]
            logger.info(f"使用预设MQTT服务器: {broker} -> {broker_addr}")
        else:
            broker_addr = broker
            
        # 更新broker字段
        if '"broker"' in mqtt_config_content or "'broker'" in mqtt_config_content:
            mqtt_config_content = re.sub(
                r'(["\'])broker["\']:\s*(["\'])[^"\']*\2', 
                f"'broker': '{broker_addr}'", 
                mqtt_config_content
            )
        else:
            # 如果不存在，添加到配置字典
            mqtt_config_content = mqtt_config_content.rstrip() + f",\n    \"broker\": \"{broker_addr}\"\n"
    
    # 更新端口
    if port:
        if '"port"' in mqtt_config_content or "'port'" in mqtt_config_content:
            mqtt_config_content = re.sub(
                r'(["\'])port["\']:\s*\d+', 
                f"'port': {port}", 
                mqtt_config_content
            )
        else:
            mqtt_config_content = mqtt_config_content.rstrip() + f",\n    \"port\": {port}\n"
    
    # 更新keep_alive
    if keep_alive:
        if '"keepalive"' in mqtt_config_content or "'keepalive'" in mqtt_config_content:
            mqtt_config_content = re.sub(
                r'(["\'])keepalive["\']:\s*\d+', 
                f"'keepalive': {keep_alive}", 
                mqtt_config_content
            )
        else:
            mqtt_config_content = mqtt_config_content.rstrip() + f",\n    \"keepalive\": {keep_alive}\n"
    
    # 更新base_qos
    if base_qos:
        if '"base_qos"' in mqtt_config_content or "'base_qos'" in mqtt_config_content:
            mqtt_config_content = re.sub(
                r'(["\'])base_qos["\']:\s*\d+', 
                f"'base_qos': {base_qos}", 
                mqtt_config_content
            )
        else:
            mqtt_config_content = mqtt_config_content.rstrip() + f",\n    \"base_qos\": {base_qos}\n"
    
    # 更新rover_qos
    if rover_qos:
        if '"rover_qos"' in mqtt_config_content or "'rover_qos'" in mqtt_config_content:
            mqtt_config_content = re.sub(
                r'(["\'])rover_qos["\']:\s*\d+', 
                f"'rover_qos': {rover_qos}", 
                mqtt_config_content
            )
        else:
            mqtt_config_content = mqtt_config_content.rstrip() + f",\n    \"rover_qos\": {rover_qos}\n"
    
    # 添加必要的移动网络参数
    # 添加连接超时
    if '"connection_timeout"' not in mqtt_config_content and "'connection_timeout'" not in mqtt_config_content:
        mqtt_config_content = mqtt_config_content.rstrip() + ",\n    # 连接超时设置\n    \"connection_timeout\": 60"
        
    # 添加重连参数
    if '"reconnect_delay_min"' not in mqtt_config_content and "'reconnect_delay_min'" not in mqtt_config_content:
        mqtt_config_content = mqtt_config_content.rstrip() + ",\n    # 重连设置\n    \"reconnect_delay_min\": 1,\n    \"reconnect_delay_max\": 120"
        
    # 生成新的配置字典文本
    new_mqtt_config = f"MQTT_CONFIG = {{{mqtt_config_content}}}"
    
    # 替换配置文件内容
    new_content = content.replace(mqtt_config_text, new_mqtt_config)
    
    # 写入新配置
    try:
        with open(config_file, 'w', encoding='utf-8') as f:
            f.write(new_content)
        logger.info(f"MQTT配置已更新: {config_file}")
        return True
    except Exception as e:
        logger.error(f"写入配置文件失败: {str(e)}")
        return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MQTT配置更新工具")
    
    # 配置文件路径
    parser.add_argument("--config", required=True, help="配置文件路径")
    
    # MQTT配置参数
    parser.add_argument("--broker", help="MQTT服务器地址或预设名称 (eclipse, hivemq, emqx, mosquitto)")
    parser.add_argument("--port", type=int, help="MQTT服务器端口")
    parser.add_argument("--keep-alive", type=int, help="保持连接时间（秒）")
    parser.add_argument("--base-qos", type=int, choices=[0, 1, 2], help="基站QoS级别")
    parser.add_argument("--rover-qos", type=int, choices=[0, 1, 2], help="移动站QoS级别")
    
    # 其他选项
    parser.add_argument("--no-backup", action="store_true", help="不创建备份")
    
    # 预设配置选项
    parser.add_argument("--use-preset", choices=["public", "reliable", "fast"], 
                        help="使用预设配置：public(公共服务器), reliable(可靠传输), fast(快速传输)")
    
    args = parser.parse_args()
    
    # 使用预设配置
    if args.use_preset:
        if args.use_preset == "public":
            # 公共服务器预设
            args.broker = "eclipse"
            args.port = 1883
            args.keep_alive = 60
            args.base_qos = 1
            args.rover_qos = 0
        elif args.use_preset == "reliable":
            # 可靠传输预设
            args.keep_alive = 120
            args.base_qos = 2
            args.rover_qos = 1
        elif args.use_preset == "fast":
            # 快速传输预设
            args.keep_alive = 30
            args.base_qos = 0
            args.rover_qos = 0
    
    # 如果没有指定任何参数，使用公共服务器预设
    if not any([args.broker, args.port, args.keep_alive, args.base_qos, args.rover_qos]):
        logger.warning("未指定任何参数，使用公共服务器预设")
        args.broker = "eclipse"
        args.port = 1883
        args.keep_alive = 60
    
    # 更新配置
    if update_mqtt_config(
        args.config, 
        broker=args.broker, 
        port=args.port, 
        keep_alive=args.keep_alive, 
        base_qos=args.base_qos, 
        rover_qos=args.rover_qos, 
        backup=not args.no_backup
    ):
        logger.info("MQTT配置更新成功")
        sys.exit(0)
    else:
        logger.error("MQTT配置更新失败")
        sys.exit(1) 