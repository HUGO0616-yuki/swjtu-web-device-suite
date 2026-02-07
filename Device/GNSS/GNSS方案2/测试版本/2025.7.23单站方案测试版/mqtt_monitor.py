"""
MQTT监控工具
监控MQTT连接状态和消息流
"""
import sys
import time
import json
import argparse
import paho.mqtt.client as mqtt
from datetime import datetime
import os

# 尝试导入配置
try:
    from Config_Ntrip import MQTT_CONFIG
except ImportError:
    # 默认配置
    MQTT_CONFIG = {
        "broker": "8.137.34.245",
        "port": 1883,
        "topic": "rtk/gnss/1",
        "username": "Basestation",
        "password": "root123.",
        "client_id": "monitor_client",
        "keepalive": 60
    }

# 统计数据
stats = {
    "start_time": time.time(),
    "received_messages": 0,
    "received_bytes": 0,
    "gnss_messages": 0,
    "rtcm_messages": 0,
    "last_gnss_time": 0,
    "last_rtcm_time": 0,
    "gnss_rate": 0,  # 消息/秒
    "rtcm_rate": 0,  # 消息/秒
    "gnss_count": 0,
    "rtcm_count": 0,
    "gnss_bytes": 0,
    "rtcm_bytes": 0,
    "connected": False,
    "connect_time": 0,
    "error_count": 0
}

# 计算速率的窗口大小
RATE_WINDOW = 60  # 60秒内的消息计数

# 保存GNSS和RTCM消息时间戳
gnss_timestamps = []
rtcm_timestamps = []

# 处理控制台颜色
class Colors:
    RESET = '\033[0m'
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'


def on_connect(client, userdata, flags, rc):
    """连接回调"""
    if rc == 0:
        stats["connected"] = True
        stats["connect_time"] = time.time()
        print(f"{Colors.GREEN}成功连接到MQTT服务器{Colors.RESET}")
        
        # 订阅主题
        client.subscribe(MQTT_CONFIG["topic"])
        print(f"已订阅主题: {MQTT_CONFIG['topic']}")
        
        # 尝试订阅RTCM主题（如果有）
        rtcm_topic = "GPS/Base/RTCM"
        client.subscribe(rtcm_topic)
        print(f"已订阅RTCM主题: {rtcm_topic}")
    else:
        stats["connected"] = False
        stats["error_count"] += 1
        print(f"{Colors.RED}连接失败，返回码: {rc}{Colors.RESET}")


def on_message(client, userdata, msg):
    """消息回调"""
    current_time = time.time()
    message_size = len(msg.payload)
    
    stats["received_messages"] += 1
    stats["received_bytes"] += message_size
    
    if msg.topic == MQTT_CONFIG["topic"]:
        stats["gnss_messages"] += 1
        stats["gnss_count"] += 1
        stats["gnss_bytes"] += message_size
        stats["last_gnss_time"] = current_time
        gnss_timestamps.append(current_time)
        
        # 删除窗口外的时间戳
        while gnss_timestamps and current_time - gnss_timestamps[0] > RATE_WINDOW:
            gnss_timestamps.pop(0)
        
        # 计算速率
        if len(gnss_timestamps) > 1:
            stats["gnss_rate"] = len(gnss_timestamps) / (current_time - gnss_timestamps[0])
        
        # 解析GNSS数据
        try:
            data = json.loads(msg.payload)
            lat = data.get("latitude", 0)
            lon = data.get("longitude", 0)
            alt = data.get("altitude", 0)
            qual = data.get("fix_quality", 0)
            sats = data.get("num_sat", 0)
            
            print(f"{Colors.CYAN}GNSS: 纬度={lat:.6f}, 经度={lon:.6f}, 高度={alt:.1f}m, 质量={qual}, 卫星={sats}{Colors.RESET}")
        except:
            print(f"{Colors.YELLOW}无法解析GNSS数据，大小: {message_size}字节{Colors.RESET}")
        
    elif "RTCM" in msg.topic:
        stats["rtcm_messages"] += 1
        stats["rtcm_count"] += 1
        stats["rtcm_bytes"] += message_size
        stats["last_rtcm_time"] = current_time
        rtcm_timestamps.append(current_time)
        
        # 删除窗口外的时间戳
        while rtcm_timestamps and current_time - rtcm_timestamps[0] > RATE_WINDOW:
            rtcm_timestamps.pop(0)
        
        # 计算速率
        if len(rtcm_timestamps) > 1:
            stats["rtcm_rate"] = len(rtcm_timestamps) / (current_time - rtcm_timestamps[0])
        
        # 简单分析RTCM数据
        try:
            if len(msg.payload) > 3:
                frame_len = (msg.payload[1] << 8) + msg.payload[2]
                msg_type = ((msg.payload[3] & 0xFC) >> 2) | ((msg.payload[4] & 0xF0) >> 4)
                print(f"{Colors.BLUE}RTCM: 类型={msg_type}, 长度={frame_len}字节{Colors.RESET}")
        except:
            print(f"{Colors.YELLOW}无法解析RTCM数据，大小: {message_size}字节{Colors.RESET}")


def on_disconnect(client, userdata, rc):
    """断开连接回调"""
    stats["connected"] = False
    if rc != 0:
        stats["error_count"] += 1
        print(f"{Colors.RED}意外断开连接，返回码: {rc}{Colors.RESET}")
    else:
        print(f"{Colors.YELLOW}已断开与MQTT服务器的连接{Colors.RESET}")


def print_stats():
    """打印统计信息"""
    current_time = time.time()
    uptime = current_time - stats["start_time"]
    hours, remainder = divmod(uptime, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    gnss_delay = current_time - stats["last_gnss_time"] if stats["last_gnss_time"] > 0 else float('inf')
    rtcm_delay = current_time - stats["last_rtcm_time"] if stats["last_rtcm_time"] > 0 else float('inf')
    
    print("\n" + "="*50)
    print(f"MQTT监控统计 - 运行时间: {int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}")
    print(f"连接状态: {'已连接' if stats['connected'] else '未连接'}, 错误计数: {stats['error_count']}")
    print(f"总接收: {stats['received_messages']}条消息, {stats['received_bytes']/1024:.1f}KB")
    print("-"*50)
    print(f"GNSS数据:")
    print(f"  总计: {stats['gnss_count']}条消息, {stats['gnss_bytes']/1024:.1f}KB")
    print(f"  速率: {stats['gnss_rate']:.2f}消息/秒")
    print(f"  最后接收: {'%.2f秒前' % gnss_delay if gnss_delay != float('inf') else 'N/A'}")
    print("-"*50)
    print(f"RTCM数据:")
    print(f"  总计: {stats['rtcm_count']}条消息, {stats['rtcm_bytes']/1024:.1f}KB")
    print(f"  速率: {stats['rtcm_rate']:.2f}消息/秒")
    print(f"  最后接收: {'%.2f秒前' % rtcm_delay if rtcm_delay != float('inf') else 'N/A'}")
    print("="*50)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="MQTT监控工具")
    parser.add_argument("--host", default=MQTT_CONFIG["broker"], help="MQTT服务器地址")
    parser.add_argument("--port", type=int, default=MQTT_CONFIG["port"], help="MQTT服务器端口")
    parser.add_argument("--username", default=MQTT_CONFIG["username"], help="MQTT用户名")
    parser.add_argument("--password", default=MQTT_CONFIG["password"], help="MQTT密码")
    parser.add_argument("--topic", default=MQTT_CONFIG["topic"], help="MQTT主题")
    parser.add_argument("--interval", type=int, default=10, help="统计信息打印间隔（秒）")
    parser.add_argument("--verbose", action="store_true", help="显示详细信息")
    args = parser.parse_args()
    
    # 更新配置
    MQTT_CONFIG["broker"] = args.host
    MQTT_CONFIG["port"] = args.port
    MQTT_CONFIG["topic"] = args.topic

    # 创建MQTT客户端
    client_id = f"monitor_{int(time.time())}"
    client = mqtt.Client(client_id)
    client.username_pw_set(args.username, args.password)
    
    # 设置回调
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect
    
    try:
        # 连接MQTT服务器
        print(f"正在连接MQTT服务器 {args.host}:{args.port}...")
        client.connect(args.host, args.port, 60)
        
        # 开始网络循环
        client.loop_start()
        
        # 打印初始信息
        print(f"监控已启动，每{args.interval}秒打印统计信息")
        print(f"按Ctrl+C停止监控")
        
        # 主循环
        last_stats_time = time.time()
        while True:
            current_time = time.time()
            if current_time - last_stats_time >= args.interval:
                print_stats()
                last_stats_time = current_time
            
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n用户中断，正在停止监控...")
    except Exception as e:
        print(f"\n{Colors.RED}错误: {str(e)}{Colors.RESET}")
    finally:
        # 停止网络循环并断开连接
        client.loop_stop()
        client.disconnect()
        print("已停止监控")


if __name__ == "__main__":
    main() 