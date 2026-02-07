"""
MQTT客户端模块 - 提供MQTT通信功能
负责连接MQTT服务器、发布消息和管理重连
"""

import time
import json
import uuid
import queue
import logging
import threading
from typing import Dict, Any, List, Callable, Optional, Union
import paho.mqtt.client as mqtt

class MQTTClient:
    """MQTT客户端类，处理消息发布和连接管理"""
    
    def __init__(self, config: Dict[str, Any], 
                 on_connect: Callable = None,
                 on_disconnect: Callable = None):
        """
        初始化MQTT客户端
        
        Args:
            config: MQTT配置，包含broker, port, username等
            on_connect: 连接成功的回调函数
            on_disconnect: 连接断开的回调函数
        """
        self.logger = logging.getLogger("MQTTClient")
        self.config = config
        self.client_id = config.get('client_id', f"gnss_mqtt_{uuid.uuid4().hex[:8]}")
        self.broker = config.get('broker', 'localhost')
        self.port = config.get('port', 1883)
        self.username = config.get('username', '')
        self.password = config.get('password', '')
        self.keepalive = config.get('keepalive', 60)
        self.qos = config.get('qos', 0)
        self.topic = config.get('topic', 'gnss/data')
        
        # 连接状态
        self.is_connected_flag = False
        self.connect_time = 0
        self.disconnect_time = 0
        self.connection_attempts = 0
        self.max_reconnect_attempts = config.get('max_reconnect_attempts', 10)
        self.reconnect_delay = config.get('reconnect_delay', 5)  # 初始重连延迟(秒)
        self.max_reconnect_delay = config.get('max_reconnect_delay', 300)  # 最大重连延迟(秒)
        self.auto_reconnect = config.get('auto_reconnect', True)
        
        # 消息队列和限速
        self.message_queue = queue.Queue(maxsize=config.get('queue_size', 5000))
        self.max_inflight_messages = config.get('max_inflight_messages', 20)
        self.publish_interval = config.get('publish_interval', 0.05)  # 发布间隔(秒)
        self.last_publish_time = 0
        self.inflight_messages = 0
        
        # 消息持久化
        self.persist_messages = config.get('persist_messages', False)
        self.persist_file = config.get('persist_file', 'mqtt_queue.dat')
        
        # 统计信息
        self.stats = {
            'publish_count': 0,
            'publish_failures': 0,
            'reconnect_count': 0,
            'dropped_messages': 0,
            'queue_full_count': 0
        }
        
        # 线程和事件对象
        self.publish_thread = None
        self.publish_thread_running = False
        self.stop_event = threading.Event()
        
        # 创建MQTT客户端
        self.client = mqtt.Client(client_id=self.client_id, clean_session=True)
        
        # 设置回调
        self.user_on_connect = on_connect
        self.user_on_disconnect = on_disconnect
        
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_publish = self._on_publish
        
        # 设置认证
        if self.username and self.password:
            self.client.username_pw_set(self.username, self.password)
        
        # 设置遗嘱消息
        will_topic = f"{self.topic}/status"
        will_payload = json.dumps({"status": "offline", "timestamp": time.time()})
        self.client.will_set(will_topic, will_payload, qos=1, retain=True)
        
        self.logger.info(f"MQTT客户端初始化完成，Broker: {self.broker}:{self.port}, Client ID: {self.client_id}")
    
    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.is_connected_flag = True
            self.connect_time = time.time()
            self.connection_attempts = 0  # 重置连接尝试次数
            
            self.logger.info(f"MQTT连接成功，Broker: {self.broker}:{self.port}")
            
            # 发布在线状态
            status_topic = f"{self.topic}/status"
            status_payload = json.dumps({
                "status": "online",
                "timestamp": time.time(),
                "client_id": self.client_id
            })
            client.publish(status_topic, status_payload, qos=1, retain=True)
            
            # 调用用户自定义连接回调
            if self.user_on_connect:
                try:
                    self.user_on_connect(client, userdata, flags, rc)
                except Exception as e:
                    self.logger.error(f"用户连接回调出错: {str(e)}")
        else:
            self.is_connected_flag = False
            error_messages = {
                1: "协议版本不支持",
                2: "无效的客户端标识符",
                3: "服务器不可用",
                4: "用户名或密码错误",
                5: "未授权"
            }
            error_msg = error_messages.get(rc, f"未知错误: {rc}")
            self.logger.error(f"MQTT连接失败: {error_msg}")
    
    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self.is_connected_flag = False
        self.disconnect_time = time.time()
        
        if rc == 0:
            self.logger.info("MQTT正常断开连接")
        else:
            self.logger.warning(f"MQTT意外断开连接，代码: {rc}")
            
            # 尝试重连
            if self.auto_reconnect:
                self.logger.info("计划自动重连...")
                reconnect_thread = threading.Thread(target=self._reconnect_thread)
                reconnect_thread.daemon = True
                reconnect_thread.start()
        
        # 调用用户自定义断开连接回调
        if self.user_on_disconnect:
            try:
                self.user_on_disconnect(client, userdata, rc)
            except Exception as e:
                self.logger.error(f"用户断开连接回调出错: {str(e)}")
    
    def _on_publish(self, client, userdata, mid):
        """消息发布回调"""
        self.inflight_messages -= 1
        if self.inflight_messages < 0:
            self.inflight_messages = 0
    
    def _reconnect_thread(self):
        """重连线程"""
        if self.connection_attempts >= self.max_reconnect_attempts:
            self.logger.error(f"超过最大重连尝试次数({self.max_reconnect_attempts})，不再尝试重连")
            return
            
        # 使用指数退避算法计算延迟
        delay = min(self.reconnect_delay * (2 ** self.connection_attempts), self.max_reconnect_delay)
        self.logger.info(f"将在 {delay} 秒后尝试重连 (尝试 {self.connection_attempts + 1}/{self.max_reconnect_attempts})")
        
        # 等待指定时间
        time.sleep(delay)
        
        # 增加重连计数
        self.connection_attempts += 1
        self.stats['reconnect_count'] += 1
        
        # 尝试重连
        try:
            self.logger.info(f"尝试重新连接到 {self.broker}:{self.port}...")
            self.client.reconnect()
        except Exception as e:
            self.logger.error(f"重连失败: {str(e)}")
            
            # 继续尝试重连
            if self.connection_attempts < self.max_reconnect_attempts:
                self._reconnect_thread()
    
    def start(self):
        """启动MQTT客户端"""
        try:
            self.logger.info(f"启动MQTT客户端，连接到 {self.broker}:{self.port}...")
            
            # 连接到MQTT服务器
            self.client.connect_async(self.broker, self.port, self.keepalive)
            
            # 启动MQTT循环
            self.client.loop_start()
            
            # 启动发布线程
            self.publish_thread_running = True
            self.publish_thread = threading.Thread(target=self._publish_loop)
            self.publish_thread.daemon = True
            self.publish_thread.start()
            
            self.logger.info("MQTT客户端启动成功")
            return True
        except Exception as e:
            self.logger.error(f"启动MQTT客户端失败: {str(e)}")
            return False
    
    def stop(self):
        """停止MQTT客户端"""
        self.logger.info("停止MQTT客户端...")
        
        try:
            # 发布离线状态
            if self.is_connected_flag:
                status_topic = f"{self.topic}/status"
                status_payload = json.dumps({
                    "status": "offline", 
                    "timestamp": time.time(),
                    "client_id": self.client_id
                })
                self.client.publish(status_topic, status_payload, qos=1, retain=True)
            
            # 停止发布线程
            self.publish_thread_running = False
            self.stop_event.set()
            if self.publish_thread and self.publish_thread.is_alive():
                self.publish_thread.join(timeout=2)
            
            # 断开连接并停止循环
            self.client.disconnect()
            self.client.loop_stop()
            
            self.logger.info("MQTT客户端已停止")
            return True
        except Exception as e:
            self.logger.error(f"停止MQTT客户端失败: {str(e)}")
            return False
    
    def _publish_loop(self):
        """消息发布循环"""
        self.logger.info("启动消息发布线程")
        
        while self.publish_thread_running:
            try:
                # 检查是否有消息要发布
                if not self.message_queue.empty() and self.is_connected():
                    # 检查是否达到最大飞行消息数量
                    if self.inflight_messages < self.max_inflight_messages:
                        # 检查发布间隔
                        current_time = time.time()
                        if current_time - self.last_publish_time >= self.publish_interval:
                            # 获取消息
                            try:
                                message = self.message_queue.get(block=False)
                                topic = message['topic']
                                payload = message['payload']
                                qos = message.get('qos', self.qos)
                                
                                # 发布消息
                                self.client.publish(topic, payload, qos=qos)
                                self.inflight_messages += 1
                                self.last_publish_time = current_time
                                self.stats['publish_count'] += 1
                                
                                # 标记任务完成
                                self.message_queue.task_done()
                            except queue.Empty:
                                pass
                
                # 降低CPU使用率
                time.sleep(0.01)
                
                # 检查是否有停止信号
                if self.stop_event.is_set():
                    break
                    
            except Exception as e:
                self.logger.error(f"发布线程出错: {str(e)}")
                self.stats['publish_failures'] += 1
                time.sleep(1)  # 出错后暂停一下
        
        self.logger.info("消息发布线程已停止")
    
    def publish_data(self, topic: str, data: Union[Dict, List[Dict]], qos: int = None) -> bool:
        """
        发布数据到MQTT
        
        Args:
            topic: MQTT主题
            data: 要发布的数据，字典或字典列表
            qos: 服务质量级别，如果为None则使用默认值
            
        Returns:
            bool: 是否成功添加到队列
        """
        try:
            if isinstance(data, list):
                # 批量处理多个数据项
                if not data:  # 空列表，无需处理
                    return True
                    
                # 合并为一个JSON数组
                payload = json.dumps(data)
                
                # 添加到消息队列
                return self._add_to_queue(topic, payload, qos)
            else:
                # 单个数据项
                payload = json.dumps(data)
                
                # 添加到消息队列
                return self._add_to_queue(topic, payload, qos)
                
        except Exception as e:
            self.logger.error(f"准备发布数据时出错: {str(e)}")
            return False
    
    def _add_to_queue(self, topic: str, payload: str, qos: Optional[int] = None) -> bool:
        """
        将消息添加到队列
        
        Args:
            topic: MQTT主题
            payload: 消息内容
            qos: 服务质量级别
            
        Returns:
            bool: 是否成功添加到队列
        """
        if qos is None:
            qos = self.qos
            
        message = {
            'topic': topic,
            'payload': payload,
            'qos': qos,
            'timestamp': time.time()
        }
        
        try:
            self.message_queue.put(message, block=False)
            return True
        except queue.Full:
            self.logger.warning(f"消息队列已满，消息将被丢弃: {topic}")
            self.stats['dropped_messages'] += 1
            self.stats['queue_full_count'] += 1
            
            # 如果配置了消息持久化，将消息保存到文件
            if self.persist_messages:
                self._persist_message(message)
                
            return False
    
    def _persist_message(self, message: Dict[str, Any]):
        """将消息保存到文件"""
        if not self.persist_messages:
            return
            
        try:
            with open(self.persist_file, 'a') as f:
                f.write(json.dumps(message) + '\n')
        except Exception as e:
            self.logger.error(f"保存消息到文件失败: {str(e)}")
    
    def is_connected(self) -> bool:
        """
        检查是否已连接到MQTT服务器
        
        Returns:
            bool: 连接状态
        """
        return self.is_connected_flag
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取MQTT统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = self.stats.copy()
        stats['queue_size'] = self.message_queue.qsize()
        stats['inflight_messages'] = self.inflight_messages
        stats['is_connected'] = self.is_connected()
        stats['connection_attempts'] = self.connection_attempts
        
        if self.connect_time > 0:
            stats['connect_time'] = self.connect_time
            stats['connected_duration'] = time.time() - self.connect_time if self.is_connected() else 0
            
        if self.disconnect_time > 0:
            stats['disconnect_time'] = self.disconnect_time
            
        return stats
    
    def subscribe(self, topic: str, qos: int = 0, callback: Callable = None):
        """
        订阅MQTT主题
        
        Args:
            topic: 要订阅的主题
            qos: 服务质量级别
            callback: 消息接收回调函数
            
        Returns:
            bool: 是否成功发送订阅请求
        """
        try:
            if callback:
                self.client.message_callback_add(topic, callback)
                
            result, _ = self.client.subscribe(topic, qos)
            if result == mqtt.MQTT_ERR_SUCCESS:
                self.logger.info(f"已订阅主题: {topic}, QoS: {qos}")
                return True
            else:
                self.logger.error(f"订阅主题 {topic} 失败，错误码: {result}")
                return False
                
        except Exception as e:
            self.logger.error(f"订阅主题出错: {str(e)}")
            return False
    
    def unsubscribe(self, topic: str):
        """
        取消订阅MQTT主题
        
        Args:
            topic: 要取消订阅的主题
            
        Returns:
            bool: 是否成功发送取消订阅请求
        """
        try:
            result, _ = self.client.unsubscribe(topic)
            if result == mqtt.MQTT_ERR_SUCCESS:
                self.logger.info(f"已取消订阅主题: {topic}")
                
                # 移除消息回调
                self.client.message_callback_remove(topic)
                return True
            else:
                self.logger.error(f"取消订阅主题 {topic} 失败，错误码: {result}")
                return False
                
        except Exception as e:
            self.logger.error(f"取消订阅主题出错: {str(e)}")
            return False