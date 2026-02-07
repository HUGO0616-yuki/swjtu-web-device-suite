#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TCP数据服务模块
用于通过TCP协议实时发送高频(20Hz)定位数据
"""
import socketserver
import threading
import queue
import json
import time
import logging
import socket

class ThreadedTCPRequestHandler(socketserver.BaseRequestHandler):
    """
    TCP请求处理器
    为每个客户端连接创建一个独立的处理线程
    """
    def handle(self):
        """处理客户端连接"""
        client_addr = self.request.getpeername()
        self.server.add_client(self.request)
        self.server.logger.info(f"客户端 {client_addr} 已连接")
        
        try:
            # 保持连接直到客户端断开或服务器关闭
            while self.server.running:
                try:
                    # 简单的心跳机制，每隔一段时间发送一次心跳
                    heartbeat_interval = self.server.config.get('heartbeat_interval', 5)
                    time.sleep(heartbeat_interval)
                    self.request.sendall(b'{"type":"heartbeat"}\n')
                except (ConnectionError, BrokenPipeError) as e:
                    self.server.logger.debug(f"客户端 {client_addr} 心跳检测失败: {str(e)}")
                    break
        except Exception as e:
            self.server.logger.error(f"客户端 {client_addr} 处理异常: {str(e)}")
        finally:
            self.server.remove_client(self.request)
            self.server.logger.info(f"客户端 {client_addr} 已断开")

class TCPServer(socketserver.ThreadingTCPServer):
    """
    TCP服务器
    管理客户端连接并发送数据
    """
    # 允许地址重用，便于服务重启
    allow_reuse_address = True
    
    def __init__(self, server_address, logger=None, config=None):
        """
        初始化TCP服务器
        
        参数:
            server_address: Tuple[str, int], 服务器地址(host, port)
            logger: logging.Logger, 日志记录器
            config: Dict, 配置字典
        """
        super().__init__(server_address, ThreadedTCPRequestHandler)
        self.clients = set()  # 客户端集合
        self.clients_lock = threading.Lock()  # 客户端集合锁
        self.running = False  # 运行状态
        
        # 配置
        self.config = config or {}
        buffer_size = self.config.get('buffer_size', 100)
        self.data_queue = queue.Queue(maxsize=buffer_size)  # 数据队列
        
        # 日志
        self.logger = logger or logging.getLogger("TCPServer")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
        
        # 统计信息
        self.stats = {
            "clients_connected": 0,  # 当前连接的客户端数量
            "total_clients": 0,      # 历史连接的客户端总数
            "messages_sent": 0,      # 已发送的消息数量
            "data_points_sent": 0,   # 已发送的数据点数量
            "queue_high_water": 0,   # 队列高水位
            "start_time": time.time() # 启动时间
        }
    
    def add_client(self, client_socket):
        """
        添加客户端
        
        参数:
            client_socket: socket.socket, 客户端套接字
        """
        with self.clients_lock:
            self.clients.add(client_socket)
            self.stats["clients_connected"] = len(self.clients)
            self.stats["total_clients"] += 1
    
    def remove_client(self, client_socket):
        """
        移除客户端
        
        参数:
            client_socket: socket.socket, 客户端套接字
        """
        with self.clients_lock:
            if client_socket in self.clients:
                self.clients.discard(client_socket)
                self.stats["clients_connected"] = len(self.clients)
    
    def handle_connection_error(self, client, error):
        """
        处理连接错误
        
        参数:
            client: socket.socket, 客户端套接字
            error: Exception, 错误信息
        """
        client_addr = client.getpeername() if hasattr(client, 'getpeername') else "未知"
        self.logger.warning(f"客户端 {client_addr} 连接错误: {error}")
        self.remove_client(client)
        
        # 如果所有客户端都断开了，可以考虑清理队列
        if not self.clients:
            self.logger.info("所有客户端已断开，清理发送队列")
            while not self.data_queue.empty():
                try:
                    self.data_queue.get_nowait()
                except queue.Empty:
                    break
    
    def _sender_thread(self):
        """
        发送线程
        从数据队列中获取数据并发送给所有客户端
        """
        batch_interval = self.config.get('batch_interval_ms', 50) / 1000.0  # 转换为秒
        batch_size = self.config.get('batch_size', 5)
        
        last_send_time = time.time()
        
        while self.running:
            try:
                # 计算等待时间，确保批处理间隔
                current_time = time.time()
                elapsed = current_time - last_send_time
                wait_time = max(0, batch_interval - elapsed)
                
                # 如果距离上次发送的时间不足batch_interval，等待
                if wait_time > 0:
                    time.sleep(wait_time)
                
                # 尝试获取一批数据
                data_batch = []
                try:
                    # 至少获取一条数据(阻塞)
                    data_batch.append(self.data_queue.get(block=True, timeout=1))
                    
                    # 尝试非阻塞获取更多数据，直到达到batch_size
                    while len(data_batch) < batch_size and not self.data_queue.empty():
                        data_batch.append(self.data_queue.get_nowait())
                        
                except queue.Empty:
                    # 队列为空，继续等待
                    continue
                
                # 更新队列高水位
                queue_size = self.data_queue.qsize()
                if queue_size > self.stats["queue_high_water"]:
                    self.stats["queue_high_water"] = queue_size
                
                # 如果有数据要发送
                if data_batch:
                    # 序列化数据
                    try:
                        serialized_data = json.dumps(data_batch).encode('utf-8') + b'\n'
                        
                        # 发送给所有客户端
                        with self.clients_lock:
                            for client in list(self.clients):
                                try:
                                    client.sendall(serialized_data)
                                except Exception as e:
                                    self.handle_connection_error(client, e)
                        
                        # 更新统计信息
                        self.stats["messages_sent"] += 1
                        self.stats["data_points_sent"] += len(data_batch)
                        
                        # 更新最后发送时间
                        last_send_time = time.time()
                        
                    except Exception as e:
                        self.logger.error(f"序列化数据失败: {str(e)}")
                        
            except Exception as e:
                self.logger.error(f"发送线程异常: {str(e)}")
                import traceback
                self.logger.debug(traceback.format_exc())
                time.sleep(1)  # 避免CPU占用过高
    
    def start(self):
        """
        启动TCP服务器
        
        返回:
            threading.Thread: 服务器线程
        """
        self.running = True
        
        # 启动发送线程
        self.sender_thread = threading.Thread(target=self._sender_thread, daemon=True)
        self.sender_thread.name = "TCPSenderThread"
        self.sender_thread.start()
        self.logger.info("TCP发送线程已启动")
        
        # 启动服务器线程
        server_thread = threading.Thread(target=self.serve_forever, daemon=True)
        server_thread.name = "TCPServerThread"
        server_thread.start()
        self.logger.info(f"TCP服务已启动，监听地址: {self.server_address}")
        
        return server_thread
    
    def stop(self):
        """停止TCP服务器"""
        self.running = False
        self.shutdown()
        self.server_close()
        self.logger.info("TCP服务已停止")
    
    def get_status(self):
        """
        获取服务器状态
        
        返回:
            Dict: 状态信息
        """
        uptime = time.time() - self.stats["start_time"]
        
        # 计算发送速率
        send_rate = 0
        if uptime > 0:
            send_rate = self.stats["data_points_sent"] / uptime
        
        return {
            "enabled": True,
            "uptime": uptime,
            "clients_connected": self.stats["clients_connected"],
            "total_clients": self.stats["total_clients"],
            "messages_sent": self.stats["messages_sent"],
            "data_points_sent": self.stats["data_points_sent"],
            "send_rate": send_rate,
            "queue_size": self.data_queue.qsize(),
            "queue_capacity": self.data_queue.maxsize,
            "queue_usage": self.data_queue.qsize() / self.data_queue.maxsize * 100 if self.data_queue.maxsize > 0 else 0,
            "queue_high_water": self.stats["queue_high_water"]
        }


# 测试代码
if __name__ == "__main__":
    # 设置日志
    logging.basicConfig(level=logging.DEBUG, 
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger = logging.getLogger("TCPServerTest")
    
    # 配置
    config = {
        "buffer_size": 100,
        "batch_size": 5,
        "batch_interval_ms": 50,
        "heartbeat_interval": 5
    }
    
    # 创建服务器
    server = TCPServer(("localhost", 9999), logger, config)
    server_thread = server.start()
    
    try:
        # 模拟数据发送
        for i in range(100):
            data = {
                "timestamp": time.strftime("%Y%m%d%H%M%S.%f")[:-3],
                "latitude": 30.123456 + i * 0.000001,
                "longitude": 120.123456 + i * 0.000001,
                "altitude": 100.0 + i * 0.01,
                "quality": 2,
                "satellites": 10,
                "hdop": 1.0,
                "is_smoothed": i % 2 == 0
            }
            server.data_queue.put(data)
            time.sleep(0.05)  # 20Hz
        
        # 等待所有数据发送完成
        while not server.data_queue.empty():
            time.sleep(0.1)
        
        # 打印状态
        status = server.get_status()
        logger.info(f"TCP服务状态: {status}")
        
    except KeyboardInterrupt:
        logger.info("用户中断，退出...")
    finally:
        server.stop()
        logger.info("测试完成")
