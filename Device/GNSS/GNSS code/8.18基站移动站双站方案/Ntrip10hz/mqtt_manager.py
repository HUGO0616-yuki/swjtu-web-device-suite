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
            self.mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=client_id)
            
            # 设置回调函数
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_disconnect = self._on_disconnect
            self.mqtt_client.on_publish = self._on_publish
            
            # 设置认证
            if 'username' in self.mqtt_config and self.mqtt_config['username']:
                self.mqtt_client.username_pw_set(
                    self.mqtt_config['username'],
                    self.mqtt_config.get('password', '')
                )
            
            # 设置TLS/SSL
            if self.mqtt_config.get('use_tls', False):
                self.mqtt_client.tls_set(
                    ca_certs=self.mqtt_config.get('ca_certs'),
                    certfile=self.mqtt_config.get('certfile'),
                    keyfile=self.mqtt_config.get('keyfile')
                )
            
            # 设置遗嘱消息
            if 'will_topic' in self.mqtt_config:
                will_payload = self.mqtt_config.get('will_payload', '')
                will_qos = self.mqtt_config.get('will_qos', 0)
                will_retain = self.mqtt_config.get('will_retain', False)
                
                self.mqtt_client.will_set(
                    self.mqtt_config['will_topic'],
                    will_payload,
                    will_qos,
                    will_retain
                )
            
            # 连接MQTT服务器
            host = self.mqtt_config.get('broker', 'localhost')
            port = self.mqtt_config.get('port', 1883)
            keepalive = self.mqtt_config.get('keepalive', 60)
            
            self.logger.info(f"连接MQTT服务器: {host}:{port}")
            self.mqtt_client.connect(host, port, keepalive)
            
            # 启动MQTT循环
            self.mqtt_client.loop_start()
            
            # 启动工作线程
            self._start_worker_thread()
            
            # 加载持久化消息
            if self.enable_persistence:
                self._load_persisted_messages()
            
            self.logger.info("MQTT管理器初始化完成")
            
        except Exception as e:
            self.logger.error(f"MQTT设置失败: {str(e)}")
            raise
    
    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.connected = True
            self.connect_time = time.time()
            self.stats["connection_status"] = "connected"
            self.logger.info("MQTT连接成功")
            
            # 调用用户回调
            if self.on_connect_callback:
                try:
                    self.on_connect_callback(client, userdata, flags, rc)
                except Exception as e:
                    self.logger.error(f"用户连接回调出错: {str(e)}")
        else:
            self.connected = False
            self.stats["connection_status"] = f"failed (rc={rc})"
            self.logger.error(f"MQTT连接失败，返回码: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.connected = False
        self.disconnect_time = time.time()
        self.stats["connection_status"] = "disconnected"
        
        if rc == 0:
            self.logger.info("MQTT正常断开连接")
        else:
            self.logger.warning(f"MQTT意外断开连接，返回码: {rc}，将尝试重新连接")
            
        # 调用用户回调
        if self.on_disconnect_callback:
            try:
                self.on_disconnect_callback(client, userdata, rc)
            except Exception as e:
                self.logger.error(f"用户断开连接回调出错: {str(e)}")
    
    def _on_publish(self, client, userdata, mid):
        """MQTT发布消息回调"""
        self.stats["sent_messages"] += 1
        self.stats["last_sent_time"] = time.time()
        
        # 调用用户回调
        if self.on_publish_callback:
            try:
                self.on_publish_callback(client, userdata, mid)
            except Exception as e:
                self.logger.error(f"用户发布回调出错: {str(e)}")
    
    def _start_worker_thread(self):
        """启动工作线程"""
        if self._worker_thread is not None and self._worker_thread.is_alive():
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
                # 处理队列中的消息
                self._process_queue()
                
                # 检查是否需要重新连接
                self._check_reconnect()
                
                # 处理持久化
                if self.enable_persistence:
                    self._handle_persistence()
                    
                # 更新令牌桶
                self._update_tokens()
                
                # 检查队列水位
                self._check_queue_watermark()
                
                # 更新统计信息
                self._update_stats()
                
                # 短暂休眠
                time.sleep(0.01)  # 10ms
                
            except Exception as e:
                self.logger.error(f"MQTT工作线程出错: {str(e)}")
                time.sleep(1)  # 出错后等待1秒
                
        self.logger.debug("MQTT工作线程已停止")
    
    def _process_queue(self):
        """处理消息队列"""
        if not self.connected or self.message_queue.empty():
            return
            
        # 检查是否有足够的令牌
        if self.publish_tokens < 1:
            return
            
        try:
            # 非阻塞方式获取消息
            topic, payload, qos, retain = self.message_queue.get_nowait()
            
            # 发布消息
            self.mqtt_client.publish(topic, payload, qos, retain)
            
            # 消耗一个令牌
            self.publish_tokens -= 1
            
            # 更新统计信息
            self.stats["queued_messages"] -= 1
            if isinstance(payload, (bytes, bytearray)):
                self.stats["total_bytes_sent"] += len(payload)
            elif isinstance(payload, str):
                self.stats["total_bytes_sent"] += len(payload.encode())
                
            # 更新消息类型统计
            msg_type = topic.split('/')[-1] if '/' in topic else topic
            if msg_type not in self.stats["message_types"]:
                self.stats["message_types"][msg_type] = 0
            self.stats["message_types"][msg_type] += 1
            
            # 标记任务完成
            self.message_queue.task_done()
            
        except queue.Empty:
            pass
        except Exception as e:
            self.logger.error(f"处理MQTT消息队列时出错: {str(e)}")
            self.stats["failed_messages"] += 1
    
    def _check_reconnect(self):
        """检查是否需要重新连接"""
        if self.connected:
            return
            
        current_time = time.time()
        
        # 如果已断开连接且超过重连延迟时间
        if (self.disconnect_time > 0 and 
            current_time - self.disconnect_time > self.reconnect_delay):
            
            # 检查重连次数是否超过最大值
            if self.reconnect_count >= self.max_reconnect_attempts:
                self.logger.warning(f"已达到最大重连尝试次数({self.max_reconnect_attempts})，停止重连")
                self._stop_event.set()  # 停止工作线程
                return
                
            # 尝试重新连接
            try:
                self.logger.info(f"尝试重新连接MQTT服务器 (尝试 {self.reconnect_count + 1}/{self.max_reconnect_attempts})")
                self.mqtt_client.reconnect()
                self.reconnect_count += 1
                
                # 重置断开时间，避免立即再次尝试
                self.disconnect_time = current_time
                
            except Exception as e:
                self.logger.error(f"MQTT重连失败: {str(e)}")
                
                # 增加重连延迟（指数退避）
                self.reconnect_delay = min(self.reconnect_delay * 2, 300)  # 最大5分钟
                self.logger.info(f"下次重连将在 {self.reconnect_delay} 秒后尝试")
    
    def _update_tokens(self):
        """更新令牌桶"""
        current_time = time.time()
        elapsed = current_time - self.last_token_time
        
        # 计算新增令牌数
        new_tokens = elapsed / self.token_rate
        
        if new_tokens >= 1:
            # 添加令牌，但不超过最大值
            self.publish_tokens = min(self.publish_tokens + new_tokens, self.max_publish_tokens)
            self.last_token_time = current_time
    
    def _check_queue_watermark(self):
        """检查队列水位"""
        if self.message_queue.maxsize <= 0:
            return  # 队列无上限
            
        # 计算队列使用率
        queue_size = self.message_queue.qsize()
        usage_ratio = queue_size / self.message_queue.maxsize
        
        # 根据水位调整接收状态
        if not self.reception_paused and usage_ratio >= self.queue_high_watermark:
            self.reception_paused = True
            self.logger.warning(f"MQTT队列使用率达到 {usage_ratio:.1%}，暂停接收")
        elif self.reception_paused and usage_ratio <= self.queue_low_watermark:
            self.reception_paused = False
            self.logger.info(f"MQTT队列使用率降至 {usage_ratio:.1%}，恢复接收")
    
    def _handle_persistence(self):
        """处理消息持久化"""
        if not self.enable_persistence:
            return
            
        current_time = time.time()
        
        # 检查是否需要保存持久化数据
        if current_time - self.last_persistence_time >= self.persistence_interval:
            self._save_persisted_messages()
            self.last_persistence_time = current_time
    
    def _save_persisted_messages(self):
        """保存持久化消息"""
        if not self.persistence_queue:
            return
            
        try:
            with open(self.persistence_file, 'w') as f:
                # 将队列中的消息转换为JSON格式保存
                messages = list(self.persistence_queue)
                json.dump(messages, f)
                
            self.logger.debug(f"已保存 {len(self.persistence_queue)} 条消息到持久化文件")
            
        except Exception as e:
            self.logger.error(f"保存持久化消息失败: {str(e)}")
    
    def _load_persisted_messages(self):
        """加载持久化消息"""
        if not os.path.exists(self.persistence_file):
            return
            
        try:
            with open(self.persistence_file, 'r') as f:
                messages = json.load(f)
                
            # 将消息添加到队列
            for msg in messages:
                try:
                    self.publish(msg['topic'], msg['payload'], msg['qos'], msg['retain'])
                except Exception as e:
                    self.logger.error(f"加载持久化消息失败: {str(e)}")
                    
            self.logger.info(f"已加载 {len(messages)} 条持久化消息")
            
            # 加载后删除持久化文件
            os.remove(self.persistence_file)
            
        except Exception as e:
            self.logger.error(f"读取持久化消息文件失败: {str(e)}")
    
    def _update_stats(self):
        """更新统计信息"""
        # 更新按小时统计
        current_hour = datetime.now().strftime("%Y-%m-%d %H")
        if current_hour not in self.stats["hourly_stats"]:
            self.stats["hourly_stats"][current_hour] = {
                "sent": 0,
                "failed": 0,
                "bytes": 0
            }
            
        # 保留最近24小时的统计
        if len(self.stats["hourly_stats"]) > 24:
            # 找出最旧的小时
            oldest_hour = min(self.stats["hourly_stats"].keys())
            # 删除最旧的统计
            del self.stats["hourly_stats"][oldest_hour]
    
    def publish(self, topic: str, payload: Any, qos: int = 0, retain: bool = False) -> bool:
        """
        发布MQTT消息
        
        Args:
            topic: 主题
            payload: 消息内容
            qos: 服务质量
            retain: 是否保留消息
            
        Returns:
            bool: 是否成功加入队列
        """
        try:
            # 将消息放入队列
            try:
                self.message_queue.put_nowait((topic, payload, qos, retain))
                self.stats["queued_messages"] += 1
                return True
            except queue.Full:
                self.logger.warning(f"MQTT消息队列已满，消息被丢弃: {topic}")
                self.stats["queue_overflow"] += 1
                
                # 如果启用了持久化，将消息添加到持久化队列
                if self.enable_persistence:
                    # 将消息转换为可序列化格式
                    if isinstance(payload, (bytes, bytearray)):
                        payload_str = payload.decode('utf-8', errors='ignore')
                    else:
                        payload_str = str(payload)
                        
                    self.persistence_queue.append({
                        'topic': topic,
                        'payload': payload_str,
                        'qos': qos,
                        'retain': retain,
                        'timestamp': time.time()
                    })
                    
                return False
                
        except Exception as e:
            self.logger.error(f"添加MQTT消息到队列时出错: {str(e)}")
            self.stats["failed_messages"] += 1
            return False
    
    def publish_json(self, topic: str, data: Dict, qos: int = 0, retain: bool = False) -> bool:
        """
        发布JSON格式的MQTT消息
        
        Args:
            topic: 主题
            data: JSON数据
            qos: 服务质量
            retain: 是否保留消息
            
        Returns:
            bool: 是否成功加入队列
        """
        try:
            # 转换为JSON字符串
            payload = json.dumps(data)
            return self.publish(topic, payload, qos, retain)
        except Exception as e:
            self.logger.error(f"发布JSON消息时出错: {str(e)}")
            self.stats["failed_messages"] += 1
            return False
    
    def is_connected(self) -> bool:
        """
        检查是否已连接
        
        Returns:
            bool: 是否已连接
        """
        return self.connected
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息
        """
        # 添加队列信息
        stats = self.stats.copy()
        stats["queue_size"] = self.message_queue.qsize()
        stats["queue_capacity"] = self.message_queue.maxsize
        
        if self.message_queue.maxsize > 0:
            stats["queue_usage"] = stats["queue_size"] / stats["queue_capacity"]
        else:
            stats["queue_usage"] = 0
            
        # 添加连接信息
        if self.connected:
            stats["connected_time"] = time.time() - self.connect_time
        else:
            stats["disconnected_time"] = time.time() - self.disconnect_time
            
        return stats
    
    def set_on_connect_callback(self, callback: Callable):
        """
        设置连接回调函数
        
        Args:
            callback: 回调函数
        """
        self.on_connect_callback = callback
    
    def set_on_disconnect_callback(self, callback: Callable):
        """
        设置断开连接回调函数
        
        Args:
            callback: 回调函数
        """
        self.on_disconnect_callback = callback
    
    def set_on_publish_callback(self, callback: Callable):
        """
        设置发布消息回调函数
        
        Args:
            callback: 回调函数
        """
        self.on_publish_callback = callback
    
    def enable_message_persistence(self, enable: bool = True, interval: int = 60):
        """
        启用/禁用消息持久化
        
        Args:
            enable: 是否启用
            interval: 持久化间隔（秒）
        """
        self.enable_persistence = enable
        self.persistence_interval = interval
        
        if enable:
            self.logger.info(f"已启用MQTT消息持久化，间隔: {interval}秒")
        else:
            self.logger.info("已禁用MQTT消息持久化")
    
    def set_rate_limit(self, messages_per_second: int):
        """
        设置发送速率限制
        
        Args:
            messages_per_second: 每秒最大消息数
        """
        if messages_per_second <= 0:
            self.logger.warning("速率限制必须大于0，使用默认值100")
            messages_per_second = 100
            
        self.publish_rate_limit = messages_per_second
        self.max_publish_tokens = messages_per_second
        self.token_rate = 1.0 / messages_per_second
        
        self.logger.info(f"MQTT发送速率限制设置为 {messages_per_second} 消息/秒")
    
    def stop(self):
        """停止MQTT管理器"""
        # 停止工作线程
        self._stop_event.set()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2)
            
        # 保存持久化消息
        if self.enable_persistence:
            self._save_persisted_messages()
            
        # 断开MQTT连接
        if self.mqtt_client:
            try:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
            except:
                pass
                
        self.logger.info("MQTT管理器已停止")
    
    def __del__(self):
        """析构函数"""
        self.stop() 