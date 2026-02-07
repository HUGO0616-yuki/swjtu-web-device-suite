"""
MQTT管理器模块
处理MQTT通信，支持数据发送监控和断线重连
"""
import logging
import time
import threading
import queue
import paho.mqtt.client as mqtt
from typing import Dict, Any, Optional, Callable
from collections import deque
from datetime import datetime
import os
import json


class MQTTManager:
    def __init__(self, mqtt_config, module_name="ntrip"):
        """
        初始化MQTT管理器
        
        Args:
            mqtt_config: MQTT配置字典
            module_name: 模块名称
        """
        self.module_name = module_name
        self.mqtt_config = mqtt_config
        self.logger = logging.getLogger(f"MQTTManager-{module_name}")
        
        # MQTT客户端
        self.mqtt_client = None
        
        # 连接状态
        self.connected = False
        self.connect_time = 0
        self.disconnect_time = 0
        self.reconnect_count = 0
        self.max_reconnect_attempts = 10
        self.reconnect_delay = 5  # 秒
        
        # 消息队列 (线程安全)
        self.message_queue = queue.Queue(maxsize=10000)  # 限制队列大小，防止内存溢出
        
        # 消息接收控制
        self.reception_paused = False
        self.queue_high_watermark = 0.9  # 队列使用率超过90%时暂停接收
        self.queue_low_watermark = 0.7   # 队列使用率低于70%时恢复接收
        
        # 消息统计
        self.stats = {
            "sent_messages": 0,
            "failed_messages": 0,
            "queued_messages": 0,
            "queue_overflow": 0,
            "last_sent_time": 0,
            "total_bytes_sent": 0,
            "connection_status": "disconnected",
            "message_types": {},
            "hourly_stats": {}
        }
        
        # 控制线程
        self._worker_thread = None
        self._stop_event = threading.Event()
        
        # 发送控制
        self.publish_rate_limit = 100  # 每秒最大发布消息数
        self.last_publish_time = 0
        self.publish_tokens = 100  # 令牌桶算法
        self.max_publish_tokens = 100
        self.token_rate = 0.01  # 每10毫秒添加一个令牌
        self.last_token_time = time.time()
        
        # 消息持久化
        self.enable_persistence = False
        self.persistence_queue = deque(maxlen=1000)  # 持久化队列
        self.persistence_file = f"mqtt_backup_{module_name}.dat"
        self.persistence_interval = 60  # 秒
        self.last_persistence_time = time.time()
        
        # 回调函数
        self.on_connect_callback = None
        self.on_disconnect_callback = None
        self.on_publish_callback = None
        
        # 初始化
        self.setup_mqtt()
    
    def setup_mqtt(self):
        """设置MQTT连接"""
        try:
            # 严格使用配置中的固定客户端ID，不添加任何后缀
            client_id = self.mqtt_config.get('client_id')
            if not client_id:
                # 只有在配置中没有指定client_id时才使用默认值
                client_id = f"mqtt_{self.module_name}"
            
            # 记录使用的客户端ID
            self.logger.info(f"使用MQTT客户端ID: {client_id}")
            
            # 创建MQTT客户端
            self.mqtt_client = mqtt.Client(client_id=client_id)
            
            # 设置用户名和密码
            if 'username' in self.mqtt_config and self.mqtt_config['username']:
                self.mqtt_client.username_pw_set(
                    self.mqtt_config['username'],
                    self.mqtt_config['password'] if 'password' in self.mqtt_config else None
                )
            
            # 设置回调函数
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_disconnect = self._on_disconnect
            self.mqtt_client.on_publish = self._on_publish
            self.mqtt_client.on_message = self._on_message
            
            # 设置遗嘱消息
            if 'will_topic' in self.mqtt_config and self.mqtt_config['will_topic']:
                will_payload = json.dumps({
                    "status": "offline",
                    "client_id": client_id,
                    "timestamp": int(time.time())
                })
                self.mqtt_client.will_set(
                    self.mqtt_config['will_topic'],
                    will_payload,
                    qos=self.mqtt_config.get('will_qos', 1),
                    retain=self.mqtt_config.get('will_retain', True)
                )
            
            # 设置TLS/SSL
            if self.mqtt_config.get('use_tls', False):
                self.mqtt_client.tls_set(
                    ca_certs=self.mqtt_config.get('ca_certs'),
                    certfile=self.mqtt_config.get('certfile'),
                    keyfile=self.mqtt_config.get('keyfile')
                )
                
                if self.mqtt_config.get('tls_insecure', False):
                    self.mqtt_client.tls_insecure_set(True)
            
            # 启动工作线程
            self._start_worker_thread()
            
            # 尝试连接
            self.connect()
            
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {str(e)}")
            raise
    
    def connect(self):
        """连接到MQTT服务器"""
        if self.connected:
            return True
            
        try:
            # 获取连接参数
            broker = self.mqtt_config.get('broker', 'localhost')
            port = self.mqtt_config.get('port', 1883)
            keepalive = self.mqtt_config.get('keepalive', 60)
            
            # 连接到服务器
            self.logger.info(f"正在连接到MQTT服务器 {broker}:{port}...")
            self.mqtt_client.connect_async(broker, port, keepalive)
            
            # 启动网络循环
            self.mqtt_client.loop_start()
            
            # 等待连接完成
            start_time = time.time()
            while not self.connected and time.time() - start_time < 10:
                time.sleep(0.1)
                
            return self.connected
            
        except Exception as e:
            self.logger.error(f"MQTT连接失败: {str(e)}")
            return False
    
    def disconnect(self):
        """断开MQTT连接"""
        if not self.connected:
            return
            
        try:
            # 发送在线状态更新
            if 'status_topic' in self.mqtt_config:
                status_payload = json.dumps({
                    "status": "offline",
                    "client_id": self.mqtt_client._client_id.decode(),
                    "timestamp": int(time.time())
                })
                self.mqtt_client.publish(
                    self.mqtt_config['status_topic'],
                    status_payload,
                    qos=1,
                    retain=True
                )
            
            # 断开连接
            self.mqtt_client.disconnect()
            self.mqtt_client.loop_stop()
            self.connected = False
            self.disconnect_time = time.time()
            self.stats["connection_status"] = "disconnected"
            
            self.logger.info("已断开MQTT连接")
            
        except Exception as e:
            self.logger.error(f"断开MQTT连接时出错: {str(e)}")
    
    def publish(self, topic, payload, qos=0, retain=False):
        """
        发布MQTT消息
        
        Args:
            topic: 主题
            payload: 消息内容，可以是字符串或字典（会自动转换为JSON）
            qos: 服务质量等级
            retain: 是否保留消息
            
        Returns:
            bool: 是否成功加入发送队列
        """
        try:
            # 如果payload是字典，转换为JSON字符串
            if isinstance(payload, dict):
                payload = json.dumps(payload)
                
            # 创建消息对象
            message = {
                "topic": topic,
                "payload": payload,
                "qos": qos,
                "retain": retain,
                "timestamp": time.time()
            }
            
            # 添加到发送队列
            try:
                self.message_queue.put_nowait(message)
                self.stats["queued_messages"] += 1
                
                # 更新消息类型统计
                message_type = topic.split('/')[-1]
                if message_type not in self.stats["message_types"]:
                    self.stats["message_types"][message_type] = 0
                self.stats["message_types"][message_type] += 1
                
                return True
                
            except queue.Full:
                self.stats["queue_overflow"] += 1
                self.logger.warning(f"消息队列已满，消息被丢弃: {topic}")
                
                # 如果启用了持久化，保存到持久化队列
                if self.enable_persistence:
                    self.persistence_queue.append(message)
                    
                return False
                
        except Exception as e:
            self.logger.error(f"添加消息到队列时出错: {str(e)}")
            self.stats["failed_messages"] += 1
            return False
    
    def _start_worker_thread(self):
        """启动工作线程"""
        if self._worker_thread and self._worker_thread.is_alive():
            return
            
        self._stop_event.clear()
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            daemon=True,
            name=f"MQTT-Worker-{self.module_name}"
        )
        self._worker_thread.start()
        self.logger.debug("MQTT工作线程已启动")
    
    def _worker_loop(self):
        """工作线程循环"""
        self.logger.debug("MQTT工作线程开始运行")
        
        while not self._stop_event.is_set():
            try:
                # 检查是否需要重连
                if not self.connected and self.reconnect_count < self.max_reconnect_attempts:
                    self._try_reconnect()
                
                # 处理发送队列
                self._process_send_queue()
                
                # 处理持久化
                if self.enable_persistence:
                    self._process_persistence()
                
                # 更新统计信息
                self._update_stats()
                
                # 短暂休眠
                time.sleep(0.01)  # 10ms
                
            except Exception as e:
                self.logger.error(f"MQTT工作线程出错: {str(e)}")
                time.sleep(1)  # 出错后稍微休眠一下
        
        self.logger.debug("MQTT工作线程已停止")
    
    def _process_send_queue(self):
        """处理发送队列"""
        # 如果未连接，不处理发送
        if not self.connected:
            return
            
        # 更新令牌桶
        current_time = time.time()
        time_diff = current_time - self.last_token_time
        tokens_to_add = time_diff / self.token_rate
        self.publish_tokens = min(self.publish_tokens + tokens_to_add, self.max_publish_tokens)
        self.last_token_time = current_time
        
        # 如果没有足够的令牌，不处理发送
        if self.publish_tokens < 1:
            return
            
        # 处理队列中的消息
        try:
            # 非阻塞获取消息
            message = self.message_queue.get_nowait()
            
            # 消耗一个令牌
            self.publish_tokens -= 1
            
            # 发布消息
            result = self.mqtt_client.publish(
                message["topic"],
                message["payload"],
                qos=message["qos"],
                retain=message["retain"]
            )
            
            # 更新统计信息
            self.stats["sent_messages"] += 1
            self.stats["last_sent_time"] = current_time
            
            # 估算发送的字节数
            payload_size = len(message["payload"]) if isinstance(message["payload"], str) else len(str(message["payload"]))
            topic_size = len(message["topic"])
            self.stats["total_bytes_sent"] += payload_size + topic_size
            
            # 更新小时统计
            hour_key = datetime.now().strftime("%Y%m%d%H")
            if hour_key not in self.stats["hourly_stats"]:
                self.stats["hourly_stats"][hour_key] = 0
            self.stats["hourly_stats"][hour_key] += 1
            
            # 标记任务完成
            self.message_queue.task_done()
            
        except queue.Empty:
            # 队列为空，不做任何处理
            pass
        except Exception as e:
            self.logger.error(f"处理MQTT消息时出错: {str(e)}")
            self.stats["failed_messages"] += 1
    
    def _process_persistence(self):
        """处理消息持久化"""
        current_time = time.time()
        
        # 检查是否需要持久化
        if current_time - self.last_persistence_time < self.persistence_interval:
            return
            
        # 如果有未发送的消息，保存到文件
        if len(self.persistence_queue) > 0:
            try:
                with open(self.persistence_file, 'w') as f:
                    # 只保存基本信息，不包括时间戳
                    simplified_queue = [
                        {k: v for k, v in msg.items() if k != 'timestamp'}
                        for msg in self.persistence_queue
                    ]
                    json.dump(simplified_queue, f)
                    
                self.logger.debug(f"已保存 {len(self.persistence_queue)} 条消息到持久化文件")
                
            except Exception as e:
                self.logger.error(f"保存消息到持久化文件时出错: {str(e)}")
                
        self.last_persistence_time = current_time
    
    def _update_stats(self):
        """更新统计信息"""
        # 清理过期的小时统计
        current_hour = datetime.now().strftime("%Y%m%d%H")
        for hour_key in list(self.stats["hourly_stats"].keys()):
            # 保留最近24小时的统计
            if hour_key < current_hour.replace(hour=str(int(current_hour[-2:]) - 24).zfill(2)):
                del self.stats["hourly_stats"][hour_key]
    
    def _try_reconnect(self):
        """尝试重新连接"""
        # 检查是否应该重连
        current_time = time.time()
        if current_time - self.disconnect_time < self.reconnect_delay:
            return
            
        self.logger.info(f"尝试重新连接MQTT服务器 (尝试 {self.reconnect_count + 1}/{self.max_reconnect_attempts})...")
        
        try:
            # 重新连接
            result = self.connect()
            
            if result:
                self.logger.info("MQTT重连成功")
                self.reconnect_count = 0
            else:
                self.reconnect_count += 1
                # 使用指数退避策略
                self.reconnect_delay = min(30, self.reconnect_delay * 2)
                self.logger.warning(f"MQTT重连失败，将在 {self.reconnect_delay} 秒后重试")
                
        except Exception as e:
            self.reconnect_count += 1
            self.logger.error(f"MQTT重连时出错: {str(e)}")
    
    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.connected = True
            self.connect_time = time.time()
            self.reconnect_delay = 5  # 重置重连延迟
            self.stats["connection_status"] = "connected"
            
            self.logger.info(f"已连接到MQTT服务器，返回码: {rc}")
            
            # 发送在线状态更新
            if 'status_topic' in self.mqtt_config:
                status_payload = json.dumps({
                    "status": "online",
                    "client_id": client._client_id.decode(),
                    "timestamp": int(time.time())
                })
                client.publish(
                    self.mqtt_config['status_topic'],
                    status_payload,
                    qos=1,
                    retain=True
                )
            
            # 订阅主题
            if 'subscribe_topics' in self.mqtt_config:
                for topic in self.mqtt_config['subscribe_topics']:
                    qos = 0
                    if isinstance(topic, tuple):
                        topic, qos = topic
                    client.subscribe(topic, qos)
                    self.logger.info(f"已订阅主题: {topic} (QoS {qos})")
            
            # 调用用户回调
            if self.on_connect_callback:
                try:
                    self.on_connect_callback(client, userdata, flags, rc)
                except Exception as e:
                    self.logger.error(f"用户连接回调出错: {str(e)}")
                    
        else:
            self.connected = False
            self.logger.error(f"MQTT连接失败，返回码: {rc}")
            
            # 常见错误代码解释
            error_messages = {
                1: "连接被拒绝 - 协议版本不正确",
                2: "连接被拒绝 - 客户端ID无效",
                3: "连接被拒绝 - 服务器不可用",
                4: "连接被拒绝 - 用户名或密码不正确",
                5: "连接被拒绝 - 未授权"
            }
            
            if rc in error_messages:
                self.logger.error(f"错误详情: {error_messages[rc]}")
    
    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.connected = False
        self.disconnect_time = time.time()
        self.stats["connection_status"] = "disconnected"
        
        if rc == 0:
            self.logger.info("已正常断开MQTT连接")
        else:
            self.logger.warning(f"MQTT连接意外断开，返回码: {rc}")
        
        # 调用用户回调
        if self.on_disconnect_callback:
            try:
                self.on_disconnect_callback(client, userdata, rc)
            except Exception as e:
                self.logger.error(f"用户断开连接回调出错: {str(e)}")
    
    def _on_publish(self, client, userdata, mid):
        """MQTT发布回调"""
        self.logger.debug(f"消息已发布，消息ID: {mid}")
        
        # 调用用户回调
        if self.on_publish_callback:
            try:
                self.on_publish_callback(client, userdata, mid)
            except Exception as e:
                self.logger.error(f"用户发布回调出错: {str(e)}")
    
    def _on_message(self, client, userdata, msg):
        """MQTT消息接收回调"""
        self.logger.debug(f"收到消息: {msg.topic}")
        
        # 这里可以添加消息处理逻辑
        # 默认不做任何处理，由用户设置自己的回调
    
    def set_on_message_callback(self, callback):
        """
        设置消息接收回调
        
        Args:
            callback: 回调函数，接收client, userdata, message参数
        """
        self.mqtt_client.on_message = callback
    
    def set_on_connect_callback(self, callback):
        """
        设置连接回调
        
        Args:
            callback: 回调函数，接收client, userdata, flags, rc参数
        """
        self.on_connect_callback = callback
    
    def set_on_disconnect_callback(self, callback):
        """
        设置断开连接回调
        
        Args:
            callback: 回调函数，接收client, userdata, rc参数
        """
        self.on_disconnect_callback = callback
    
    def set_on_publish_callback(self, callback):
        """
        设置发布回调
        
        Args:
            callback: 回调函数，接收client, userdata, mid参数
        """
        self.on_publish_callback = callback
    
    def get_stats(self):
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息字典
        """
        # 添加一些实时信息
        stats = self.stats.copy()
        stats["queue_size"] = self.message_queue.qsize()
        stats["queue_capacity"] = self.message_queue.maxsize
        stats["queue_usage"] = self.message_queue.qsize() / self.message_queue.maxsize if self.message_queue.maxsize > 0 else 0
        stats["connected"] = self.connected
        stats["connect_time"] = self.connect_time
        stats["disconnect_time"] = self.disconnect_time
        stats["uptime"] = time.time() - self.connect_time if self.connected else 0
        stats["reconnect_count"] = self.reconnect_count
        
        return stats
    
    def stop(self):
        """停止MQTT管理器"""
        self.logger.info("正在停止MQTT管理器...")
        
        # 停止工作线程
        self._stop_event.set()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2)
            
        # 断开MQTT连接
        self.disconnect()
        
        # 处理未发送的消息
        if self.enable_persistence and not self.message_queue.empty():
            # 将队列中的消息转移到持久化队列
            while not self.message_queue.empty():
                try:
                    message = self.message_queue.get_nowait()
                    self.persistence_queue.append(message)
                    self.message_queue.task_done()
                except queue.Empty:
                    break
                    
            # 保存持久化队列
            try:
                with open(self.persistence_file, 'w') as f:
                    simplified_queue = [
                        {k: v for k, v in msg.items() if k != 'timestamp'}
                        for msg in self.persistence_queue
                    ]
                    json.dump(simplified_queue, f)
                    
                self.logger.info(f"已保存 {len(self.persistence_queue)} 条未发送的消息到持久化文件")
                
            except Exception as e:
                self.logger.error(f"保存消息到持久化文件时出错: {str(e)}")
                
        self.logger.info("MQTT管理器已停止")
    
    def __del__(self):
        """析构函数"""
        try:
            self.stop()
        except:
            pass 