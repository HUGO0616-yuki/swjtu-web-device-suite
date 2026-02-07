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
            self.mqtt_client = mqtt.Client(
                client_id=client_id,
                clean_session=self.mqtt_config.get("clean_session", True)
            )
            
            # 设置用户名密码
            if "username" in self.mqtt_config and "password" in self.mqtt_config:
                self.mqtt_client.username_pw_set(
                    self.mqtt_config["username"], 
                    self.mqtt_config["password"]
                )
            
            # 设置回调
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_disconnect = self._on_disconnect
            self.mqtt_client.on_publish = self._on_publish
            
            # 设置自动重连
            self.mqtt_client.reconnect_delay_set(min_delay=1, max_delay=60)
            
            # 设置遗嘱消息，便于服务器清理断开的连接
            will_topic = f"{self.mqtt_config.get('topic', 'default')}/status"
            will_payload = json.dumps({
                "status": "offline",
                "client_id": client_id,
                "timestamp": time.time()
            })
            self.mqtt_client.will_set(
                will_topic,
                will_payload,
                qos=1,
                retain=True
            )
            
            self.logger.info(f"MQTT客户端已初始化: {client_id}")
        except Exception as e:
            self.logger.error(f"初始化MQTT客户端时出错: {str(e)}")
    
    def connect(self):
        """连接到MQTT服务器"""
        if self.connected:
            return True
        
        try:
            # 连接前先尝试断开旧连接
            self._disconnect_old_sessions()
            
            # 连接MQTT服务器
            self.mqtt_client.connect(
                self.mqtt_config["broker"],
                self.mqtt_config["port"],
                self.mqtt_config["keepalive"]
            )
            
            # 启动网络循环
            self.mqtt_client.loop_start()
            
            # 启动工作线程
            self._start_worker_thread()
            
            return True
        except Exception as e:
            self.logger.error(f"连接MQTT服务器失败: {str(e)}")
            self.stats["connection_status"] = "error"
            return False
    
    def _disconnect_old_sessions(self):
        """断开可能存在的旧连接会话"""
        try:
            # 创建一个临时客户端用于发布断开消息
            temp_client_id = f"temp_disconnect_{int(time.time())}"
            temp_client = mqtt.Client(client_id=temp_client_id, clean_session=True)
            
            # 设置用户名密码
            if "username" in self.mqtt_config and "password" in self.mqtt_config:
                temp_client.username_pw_set(
                    self.mqtt_config["username"], 
                    self.mqtt_config["password"]
                )
            
            # 连接服务器
            temp_client.connect(
                self.mqtt_config["broker"],
                self.mqtt_config["port"],
                keepalive=10
            )
            
            # 发布断开旧会话的消息
            client_id = self.mqtt_config.get('client_id')
            if not client_id:
                client_id = f"mqtt_{self.module_name}"
                
            disconnect_topic = f"{self.mqtt_config.get('topic', 'default')}/disconnect"
            disconnect_payload = json.dumps({
                "action": "disconnect_old_session",
                "client_id": client_id,
                "timestamp": time.time()
            })
            
            temp_client.publish(
                disconnect_topic,
                disconnect_payload,
                qos=1,
                retain=False
            )
            
            # 等待消息发送
            temp_client.loop_start()
            time.sleep(0.5)
            
            # 断开临时客户端
            temp_client.loop_stop()
            temp_client.disconnect()
            
            self.logger.info(f"已发送断开旧会话请求: {client_id}")
            
        except Exception as e:
            self.logger.warning(f"断开旧会话时出错: {str(e)}")
            # 继续连接，不中断流程
    
    def disconnect(self):
        """断开MQTT连接"""
        try:
            # 停止工作线程
            self._stop_worker_thread()
            
            # 停止MQTT网络循环
            if self.mqtt_client:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
            
            self.connected = False
            self.disconnect_time = time.time()
            self.stats["connection_status"] = "disconnected"
            
            self.logger.info("已断开MQTT连接")
            
            return True
        except Exception as e:
            self.logger.error(f"断开MQTT连接时出错: {str(e)}")
            return False
    
    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.connected = True
            self.connect_time = time.time()
            self.stats["connection_status"] = "connected"
            self.logger.info("成功连接到MQTT服务器")
            
            # 发布在线状态
            try:
                client_id = self.mqtt_config.get('client_id')
                if not client_id:
                    client_id = f"mqtt_{self.module_name}"
                    
                status_topic = f"{self.mqtt_config.get('topic', 'default')}/status"
                status_payload = json.dumps({
                    "status": "online",
                    "client_id": client_id,
                    "timestamp": time.time(),
                    "module": self.module_name
                })
                
                self.mqtt_client.publish(
                    status_topic,
                    status_payload,
                    qos=1,
                    retain=True  # 使用保留消息，便于其他客户端获取最新状态
                )
                
                self.logger.info("已发布在线状态")
            except Exception as e:
                self.logger.warning(f"发布在线状态时出错: {str(e)}")
            
            # 调用用户回调
            if self.on_connect_callback:
                try:
                    self.on_connect_callback(client, userdata, flags, rc)
                except Exception as e:
                    self.logger.error(f"执行连接回调时出错: {str(e)}")
        else:
            self.connected = False
            self.stats["connection_status"] = f"failed: {rc}"
            self.logger.error(f"连接MQTT服务器失败, 返回码: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.connected = False
        self.disconnect_time = time.time()
        
        if rc == 0:
            self.stats["connection_status"] = "disconnected"
            self.logger.info("已正常断开MQTT连接")
        else:
            self.stats["connection_status"] = f"unexpected_disconnect: {rc}"
            self.logger.warning(f"MQTT连接意外断开, 返回码: {rc}")
            
            # 尝试自动重连
            self._handle_reconnect()
        
        # 调用用户回调
        if self.on_disconnect_callback:
            try:
                self.on_disconnect_callback(client, userdata, rc)
            except Exception as e:
                self.logger.error(f"执行断开连接回调时出错: {str(e)}")
    
    def _on_publish(self, client, userdata, mid):
        """MQTT发布回调"""
        self.stats["sent_messages"] += 1
        self.stats["last_sent_time"] = time.time()
        
        # 记录每小时统计
        hour = datetime.now().strftime("%Y-%m-%d %H")
        if hour not in self.stats["hourly_stats"]:
            self.stats["hourly_stats"][hour] = {
                "sent": 0,
                "failed": 0,
                "bytes": 0
            }
        self.stats["hourly_stats"][hour]["sent"] += 1
        
        # 清理过期的小时统计
        if len(self.stats["hourly_stats"]) > 24:
            # 保留最近24小时的统计
            keys = sorted(self.stats["hourly_stats"].keys())
            for k in keys[:-24]:
                del self.stats["hourly_stats"][k]
        
        # 调用用户回调
        if self.on_publish_callback:
            try:
                self.on_publish_callback(client, userdata, mid)
            except Exception as e:
                self.logger.error(f"执行发布回调时出错: {str(e)}")
    
    def _handle_reconnect(self):
        """处理重连"""
        if self.reconnect_count >= self.max_reconnect_attempts:
            self.logger.error(f"已达到最大重连次数 ({self.max_reconnect_attempts})，停止重连")
            return
        
        self.reconnect_count += 1
        delay = self.reconnect_delay * (2 ** (self.reconnect_count - 1))  # 指数退避
        delay = min(delay, 300)  # 最多5分钟
        
        self.logger.info(f"将在 {delay} 秒后尝试第 {self.reconnect_count} 次重连")
        
        # 使用线程进行重连
        def reconnect_task():
            time.sleep(delay)
            try:
                self.mqtt_client.reconnect()
            except Exception as e:
                self.logger.error(f"重连MQTT服务器失败: {str(e)}")
                # 递归尝试下一次重连
                self._handle_reconnect()
        
        threading.Thread(target=reconnect_task, daemon=True).start()
    
    def add_message(self, topic: str, payload: Any, qos: int = None) -> bool:
        """
        添加消息到队列
        
        Args:
            topic: MQTT主题
            payload: 消息内容 (如果是字典或对象，将自动转换为JSON)
            qos: 服务质量 (如果为None，则使用配置中的默认值)
            
        Returns:
            bool: 是否成功添加到队列
        """
        if not topic:
            self.logger.error("无法添加消息: 主题为空")
            return False
        
        # 检查是否暂停接收消息
        queue_size = self.message_queue.qsize()
        queue_usage = queue_size / self.message_queue.maxsize if self.message_queue.maxsize > 0 else 0
        
        # 如果队列使用率超过高水位，暂停接收
        if queue_usage >= self.queue_high_watermark and not self.reception_paused:
            self.pause_message_reception()
            
        # 如果已暂停接收且不是关键消息，直接丢弃
        if self.reception_paused and not topic.endswith('/status') and not topic.endswith('/heartbeat'):
            self.logger.warning(f"消息接收已暂停，非关键消息已丢弃: {topic}")
            return False
        
        try:
            # 处理QoS
            if qos is None:
                qos = self.mqtt_config.get("qos", 0)
            
            # 处理payload
            if isinstance(payload, dict) or isinstance(payload, list):
                payload = json.dumps(payload)
            elif not isinstance(payload, str) and not isinstance(payload, bytes):
                payload = str(payload)
            
            # 如果payload是字符串，转换为字节
            if isinstance(payload, str):
                payload = payload.encode('utf-8')
            
            # 创建消息对象
            message = {
                "topic": topic,
                "payload": payload,
                "qos": qos,
                "retain": False,
                "timestamp": time.time(),
                "attempts": 0,
                "size": len(payload) if payload else 0
            }
            
            # 尝试将消息添加到队列
            try:
                self.message_queue.put(message, block=False)
                self.stats["queued_messages"] += 1
                
                # 记录消息类型
                if topic not in self.stats["message_types"]:
                    self.stats["message_types"][topic] = 0
                self.stats["message_types"][topic] += 1
                
                return True
            except queue.Full:
                self.stats["queue_overflow"] += 1
                
                # 如果开启了持久化，将消息添加到持久化队列
                if self.enable_persistence:
                    self.persistence_queue.append(message)
                    self.logger.warning(f"消息队列已满，消息已添加到持久化队列 (队列大小: {len(self.persistence_queue)})")
                else:
                    self.logger.warning("消息队列已满，消息已丢弃")
                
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
        self.logger.info("MQTT工作线程已启动")
    
    def _stop_worker_thread(self):
        """停止工作线程"""
        if not self._worker_thread or not self._worker_thread.is_alive():
            return
        
        self._stop_event.set()
        self._worker_thread.join(timeout=5)
        self.logger.info("MQTT工作线程已停止")
    
    def _worker_loop(self):
        """工作线程循环"""
        while not self._stop_event.is_set():
            try:
                # 处理令牌桶
                self._update_tokens()
                
                # 如果没有连接，等待一段时间
                if not self.connected:
                    time.sleep(1)
                    continue
                
                # 处理队列中的消息
                self._process_queue()
                
                # 处理持久化
                if self.enable_persistence:
                    self._process_persistence()
                
                # 短暂休息，减少CPU使用
                time.sleep(0.01)
                
            except Exception as e:
                self.logger.error(f"MQTT工作线程出错: {str(e)}")
                time.sleep(5)  # 出错后休息一段时间
    
    def _update_tokens(self):
        """更新令牌桶"""
        current_time = time.time()
        elapsed = current_time - self.last_token_time
        
        # 添加令牌
        tokens_to_add = elapsed / self.token_rate
        if tokens_to_add > 0:
            self.publish_tokens = min(
                self.publish_tokens + tokens_to_add,
                self.max_publish_tokens
            )
            self.last_token_time = current_time
    
    def _process_queue(self):
        """处理消息队列"""
        # 如果没有令牌，无法发送
        if self.publish_tokens < 1:
            return
        
        # 检查队列是否为空
        if self.message_queue.empty():
            return
        
        try:
            # 从队列获取消息
            message = self.message_queue.get(block=False)
            
            # 消费一个令牌
            self.publish_tokens -= 1
            
            # 发布消息
            if self.connected and self.mqtt_client:
                info = self.mqtt_client.publish(
                    message["topic"],
                    message["payload"],
                    qos=message["qos"],
                    retain=message["retain"]
                )
                
                # 检查发布结果
                if info.rc != 0:
                    self.logger.warning(f"发布消息失败: {mqtt.error_string(info.rc)}")
                    self.stats["failed_messages"] += 1
                    
                    # 重试消息
                    message["attempts"] += 1
                    if message["attempts"] < 3:  # 最多重试3次
                        self.message_queue.put(message)
                else:
                    # 更新统计
                    self.stats["total_bytes_sent"] += message["size"]
                    
                    # 记录每小时统计
                    hour = datetime.now().strftime("%Y-%m-%d %H")
                    if hour in self.stats["hourly_stats"]:
                        self.stats["hourly_stats"][hour]["bytes"] += message["size"]
            else:
                # 如果未连接，将消息放回队列或持久化
                if self.enable_persistence:
                    self.persistence_queue.append(message)
                else:
                    # 重新加入队列
                    message["attempts"] += 1
                    if message["attempts"] < 5:  # 最多重试5次
                        self.message_queue.put(message)
                    else:
                        self.logger.warning(f"消息重试次数过多，已丢弃: {message['topic']}")
                        self.stats["failed_messages"] += 1
            
            # 标记任务完成
            self.message_queue.task_done()
            
            # 检查是否需要恢复接收消息
            if self.reception_paused:
                queue_size = self.message_queue.qsize()
                queue_usage = queue_size / self.message_queue.maxsize if self.message_queue.maxsize > 0 else 0
                if queue_usage <= self.queue_low_watermark:
                    self.resume_message_reception()
            
        except queue.Empty:
            pass
        except Exception as e:
            self.logger.error(f"处理消息队列时出错: {str(e)}")
    
    def _process_persistence(self):
        """处理消息持久化"""
        current_time = time.time()
        
        # 检查是否需要持久化
        if current_time - self.last_persistence_time >= self.persistence_interval:
            self._save_persistent_queue()
            self.last_persistence_time = current_time
        
        # 尝试从持久化队列恢复消息到主队列
        self._restore_from_persistence()
    
    def _save_persistent_queue(self):
        """保存持久化队列到文件"""
        if not self.persistence_queue:
            return
        
        try:
            import pickle
            
            with open(self.persistence_file, 'wb') as f:
                pickle.dump(list(self.persistence_queue), f)
            
            self.logger.info(f"已保存 {len(self.persistence_queue)} 条消息到持久化文件")
        except Exception as e:
            self.logger.error(f"保存持久化队列时出错: {str(e)}")
    
    def _restore_from_persistence(self):
        """从持久化文件恢复消息"""
        # 如果消息队列几乎满了，不要恢复
        if self.message_queue.qsize() > self.message_queue.maxsize * 0.9:
            return
        
        # 从持久化队列恢复一些消息
        messages_to_restore = min(10, len(self.persistence_queue))
        for _ in range(messages_to_restore):
            if not self.persistence_queue:
                break
            
            try:
                message = self.persistence_queue.popleft()
                self.message_queue.put(message, block=False)
            except queue.Full:
                # 如果主队列已满，将消息放回持久化队列
                self.persistence_queue.appendleft(message)
                break
            except Exception as e:
                self.logger.error(f"从持久化队列恢复消息时出错: {str(e)}")
    
    def _load_persistent_messages(self):
        """从文件加载持久化消息"""
        if not os.path.exists(self.persistence_file):
            return
        
        try:
            import pickle
            
            with open(self.persistence_file, 'rb') as f:
                saved_messages = pickle.load(f)
            
            # 添加到持久化队列
            for message in saved_messages:
                self.persistence_queue.append(message)
            
            self.logger.info(f"从持久化文件加载了 {len(saved_messages)} 条消息")
            
            # 重命名已加载的文件
            os.rename(self.persistence_file, f"{self.persistence_file}.{int(time.time())}.bak")
            
        except Exception as e:
            self.logger.error(f"加载持久化消息时出错: {str(e)}")
    
    def enable_message_persistence(self, enable=True):
        """
        启用或禁用消息持久化
        
        Args:
            enable: 是否启用持久化
        """
        self.enable_persistence = enable
        
        if enable:
            self._load_persistent_messages()
            self.logger.info("已启用消息持久化")
        else:
            self.logger.info("已禁用消息持久化")
    
    def pause_message_reception(self):
        """暂停消息接收"""
        if not self.reception_paused:
            self.reception_paused = True
            self.logger.warning("消息队列接近容量上限，已暂停接收新消息")
            
            # 发送状态通知消息
            status_message = {
                "status": "paused",
                "reason": "queue_full",
                "queue_size": self.message_queue.qsize(),
                "max_size": self.message_queue.maxsize,
                "timestamp": time.time()
            }
            
            # 使用特殊路径添加状态消息，绕过暂停检查
            self._add_status_message(f"{self.module_name}/status", status_message)
    
    def resume_message_reception(self):
        """恢复消息接收"""
        if self.reception_paused:
            self.reception_paused = False
            self.logger.info("队列负载已降低，恢复接收新消息")
            
            # 发送状态通知消息
            status_message = {
                "status": "resumed",
                "reason": "queue_below_threshold",
                "queue_size": self.message_queue.qsize(),
                "max_size": self.message_queue.maxsize,
                "timestamp": time.time()
            }
            
            # 使用特殊路径添加状态消息，绕过暂停检查
            self._add_status_message(f"{self.module_name}/status", status_message)
    
    def _add_status_message(self, topic, payload):
        """添加状态消息（绕过暂停检查）"""
        try:
            if isinstance(payload, dict) or isinstance(payload, list):
                payload = json.dumps(payload)
            elif not isinstance(payload, str) and not isinstance(payload, bytes):
                payload = str(payload)
            
            if isinstance(payload, str):
                payload = payload.encode('utf-8')
                
            message = {
                "topic": topic,
                "payload": payload,
                "qos": 1,  # 状态消息使用QoS 1确保传递
                "retain": True,  # 保留最后一条状态
                "timestamp": time.time(),
                "attempts": 0,
                "size": len(payload) if payload else 0
            }
            
            try:
                self.message_queue.put(message, block=False)
                return True
            except queue.Full:
                self.logger.error("无法添加状态消息：队列已满")
                return False
                
        except Exception as e:
            self.logger.error(f"添加状态消息时出错: {str(e)}")
            return False
    
    def set_on_connect_callback(self, callback: Callable):
        """设置连接回调"""
        self.on_connect_callback = callback
    
    def set_on_disconnect_callback(self, callback: Callable):
        """设置断开连接回调"""
        self.on_disconnect_callback = callback
    
    def set_on_publish_callback(self, callback: Callable):
        """设置发布回调"""
        self.on_publish_callback = callback
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息
        """
        # 更新队列大小
        self.stats["queued_messages"] = self.message_queue.qsize()
        
        return {
            "module_name": self.module_name,
            "connection_status": self.stats["connection_status"],
            "connected": self.connected,
            "reception_paused": self.reception_paused,
            "reconnect_count": self.reconnect_count,
            "connect_time": self.connect_time,
            "uptime": time.time() - self.connect_time if self.connect_time > 0 else 0,
            "sent_messages": self.stats["sent_messages"],
            "failed_messages": self.stats["failed_messages"],
            "queued_messages": self.stats["queued_messages"],
            "queue_max_size": self.message_queue.maxsize,
            "queue_usage": self.stats["queued_messages"] / self.message_queue.maxsize if self.message_queue.maxsize > 0 else 0,
            "queue_overflow": self.stats["queue_overflow"],
            "total_bytes_sent": self.stats["total_bytes_sent"],
            "last_sent_time": self.stats["last_sent_time"],
            "token_bucket": self.publish_tokens,
            "persistence_enabled": self.enable_persistence,
            "persistence_queue_size": len(self.persistence_queue) if self.enable_persistence else 0
        }
    
    def get_detailed_stats(self) -> Dict[str, Any]:
        """
        获取详细统计信息
        
        Returns:
            Dict: 详细统计信息
        """
        stats = self.get_stats()
        stats.update({
            "message_types": self.stats["message_types"],
            "hourly_stats": self.stats["hourly_stats"]
        })
        
        return stats
    
    def __del__(self):
        """析构函数"""
        self.disconnect() 