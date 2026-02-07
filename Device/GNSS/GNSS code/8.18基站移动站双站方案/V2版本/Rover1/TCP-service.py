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
import datetime

class ThreadedTCPRequestHandler(socketserver.BaseRequestHandler):
    """
    TCP请求处理器
    为每个客户端连接创建一个独立的处理线程
    支持服务器推送和客户端拉取两种模式
    """
    def handle(self):
        """处理客户端连接"""
        client_addr = self.request.getpeername()
        client_id = id(self.request)  # 为每个客户端分配唯一ID
        
        # 默认使用服务器配置的默认模式
        client_mode = self.server.default_mode
        client_capabilities = {}
        
        # 发送欢迎消息，包含服务器支持的模式
        welcome_message = {
            "type": "welcome",
            "server_id": f"gnss-rover-{id(self.server) % 10000:04d}",
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "message": "GNSS高精度定位服务已连接",
            "supported_modes": {
                "push": self.server.push_mode_enabled,
                "pull": self.server.pull_mode_enabled
            },
            "default_mode": self.server.default_mode,
            "version": "2.0.0"
        }
        
        try:
            # 发送欢迎消息
            welcome_data = json.dumps(welcome_message).encode('utf-8') + b'\n'
            self.request.sendall(welcome_data)
            
            # 等待客户端初始化请求，最多等待5秒
            self.request.settimeout(5.0)
            try:
                init_data = self.request.recv(4096)
                if init_data:
                    init_str = init_data.decode('utf-8').strip()
                    if init_str:
                        try:
                            init_request = json.loads(init_str)
                            if isinstance(init_request, dict) and init_request.get('type') == 'init':
                                # 处理客户端初始化请求
                                client_capabilities = init_request.get('capabilities', {})
                                preferred_mode = init_request.get('preferred_mode')
                                
                                # 如果客户端指定了首选模式且服务器支持，则使用该模式
                                if preferred_mode == 'push' and self.server.push_mode_enabled:
                                    client_mode = 'push'
                                elif preferred_mode == 'pull' and self.server.pull_mode_enabled:
                                    client_mode = 'pull'
                                
                                # 发送初始化响应
                                init_response = {
                                    "type": "init_response",
                                    "selected_mode": client_mode,
                                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                                    "push_interval_ms": self.server.push_interval_ms if client_mode == 'push' else None,
                                    "push_batch_size": self.server.push_batch_size if client_mode == 'push' else None
                                }
                                
                                response_data = json.dumps(init_response).encode('utf-8') + b'\n'
                                self.request.sendall(response_data)
                        except json.JSONDecodeError:
                            # 不是有效的JSON，忽略
                            pass
            except socket.timeout:
                # 超时，使用默认模式
                self.server.logger.info(f"客户端 {client_addr} 初始化超时，使用默认模式: {client_mode}")
            except Exception as e:
                # 其他错误，使用默认模式
                self.server.logger.warning(f"客户端初始化出错: {str(e)}，使用默认模式: {client_mode}")
            
            # 重置超时
            self.request.settimeout(None)
        except Exception as e:
            self.server.logger.error(f"发送欢迎消息失败: {str(e)}")
            return
            
        # 添加客户端，指定通信模式和能力
        self.server.add_client(self.request, client_id, client_mode, client_capabilities)
        self.server.logger.info(f"客户端 {client_addr} (ID: {client_id}) 已连接")
        
        # 设置TCP保活选项
        try:
            self.request.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            # 在支持的平台上设置更多TCP保活选项
            if hasattr(socket, 'TCP_KEEPIDLE'):
                self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 30)
            if hasattr(socket, 'TCP_KEEPINTVL'):
                self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 5)
            if hasattr(socket, 'TCP_KEEPCNT'):
                self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
        except Exception as e:
            self.server.logger.warning(f"设置TCP保活选项失败: {str(e)}")
        
        # 发送初始连接确认
        try:
            welcome_msg = json.dumps({"type": "welcome", "message": "连接成功，请发送数据请求"}).encode('utf-8') + b'\n'
            self.request.sendall(welcome_msg)
        except Exception as e:
            self.server.logger.warning(f"发送欢迎消息失败: {str(e)}")
        
        # 为当前连接设置超时
        self.request.settimeout(30)  # 30秒超时
        buffer = ""
        
        try:
            # 保持连接直到客户端断开或服务器关闭
            while self.server.running:
                try:
                    # 从客户端读取数据
                    data = self.request.recv(4096)
                    if not data:  # 连接已关闭
                        self.server.logger.info(f"客户端 {client_addr} (ID: {client_id}) 已关闭连接")
                        break
                    
                    # 解码数据
                    buffer += data.decode('utf-8')
                    
                    # 处理完整的消息
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        if line:
                            # 更新活动时间
                            self.server.update_client_activity(client_id)
                            
                            # 处理客户端请求
                            try:
                                self._process_client_request(line, client_id)
                            except Exception as e:
                                self.server.logger.error(f"处理客户端请求时出错: {str(e)}")
                                import traceback
                                self.server.logger.error(traceback.format_exc())
                    
                except socket.timeout:
                    # 检查连接是否仍然有效
                    if not self._check_connection_alive():
                        self.server.logger.warning(f"客户端 {client_addr} (ID: {client_id}) 连接超时")
                        break
                    continue
                    
                except (ConnectionError, BrokenPipeError) as e:
                    self.server.logger.warning(f"客户端 {client_addr} (ID: {client_id}) 连接错误: {str(e)}")
                    break
                    
                except Exception as e:
                    self.server.logger.error(f"客户端 {client_addr} (ID: {client_id}) 处理异常: {str(e)}")
                    import traceback
                    self.server.logger.error(traceback.format_exc())
                    break
                    
        except Exception as e:
            self.server.logger.error(f"客户端 {client_addr} (ID: {client_id}) 处理异常: {str(e)}")
        finally:
            self.server.remove_client(self.request, client_id)
            self.server.logger.info(f"客户端 {client_addr} (ID: {client_id}) 已断开")
    
    def _process_client_request(self, request_str, client_id):
        """处理客户端请求"""
        try:
            # 解析请求
            request = json.loads(request_str)
            request_type = request.get('type', '')
            
            # 记录请求类型
            self.server.logger.debug(f"收到客户端请求: {request_type}")
            
            # 处理不同类型的请求
            if request_type == 'get_data':
                # 获取最新数据的请求
                count = request.get('count', 1)  # 默认获取1条数据
                self._send_latest_data(client_id, count)
                
            elif request_type == 'heartbeat':
                # 心跳请求，只需回应
                response = json.dumps({"type": "heartbeat_response", "time": time.time()}).encode('utf-8') + b'\n'
                self._safe_send(client_id, response)
                
            elif request_type == 'get_status':
                # 获取服务器状态
                status_data = self.server.get_status()
                response = json.dumps({"type": "status", "data": status_data}).encode('utf-8') + b'\n'
                self._safe_send(client_id, response)
                
            else:
                # 未知请求类型
                response = json.dumps({"type": "error", "message": f"未知请求类型: {request_type}"}).encode('utf-8') + b'\n'
                self._safe_send(client_id, response)
                
        except json.JSONDecodeError:
            self.server.logger.warning(f"无效的JSON请求: {request_str[:50]}...")
            response = json.dumps({"type": "error", "message": "无效的JSON格式"}).encode('utf-8') + b'\n'
            self._safe_send(client_id, response)
            
        except Exception as e:
            self.server.logger.error(f"处理请求时出错: {str(e)}")
            response = json.dumps({"type": "error", "message": f"处理请求失败: {str(e)}"}).encode('utf-8') + b'\n'
            self._safe_send(client_id, response)
    
    def _send_latest_data(self, client_id, count=1):
        """发送最新数据给客户端"""
        try:
            # 获取客户端套接字
            client_sock = None
            with self.server.clients_lock:
                if client_id in self.server.clients:
                    client_sock, _ = self.server.clients[client_id]
            
            if not client_sock:
                self.server.logger.warning(f"客户端 ID: {client_id} 不存在或已断开")
                return
            
            # 从队列获取最新数据
            # 默认移除数据（remove_data=True），避免数据重复和队列堆积
            data_batch = self.server.get_latest_data(count, remove_data=True)
            
            # 在发送前移除内部时间戳，客户端不需要
            for item in data_batch:
                if isinstance(item, dict) and 'queue_time' in item:
                    del item['queue_time']
            
            if not data_batch:
                # 如果没有可用数据，发送空批次
                response = json.dumps({"type": "data", "data": []}).encode('utf-8') + b'\n'
                self.server.logger.debug(f"向客户端 {client_id} 发送空数据响应")
            else:
                # 封装数据并发送(更改为最低级别debug)
                response = json.dumps({"type": "data", "data": data_batch}).encode('utf-8') + b'\n'
                if self.server.logger.isEnabledFor(logging.DEBUG):  # 仅在启用DEBUG时记录
                    self.server.logger.debug(f"向客户端 {client_id} 发送 {len(data_batch)} 条数据")
            
            # 设置超时，防止阻塞
            client_sock.settimeout(2.0)
            
            # 发送数据
            client_sock.sendall(response)
            
            # 更新统计信息
            self.server.stats["messages_sent"] += 1
            self.server.stats["data_points_sent"] += len(data_batch) if data_batch else 0
            self.server.stats["data_points_requested"] += count  # 记录请求的数据点数量
            
            # 更新客户端活动时间
            self.server.update_client_activity(client_id)
            
        except Exception as e:
            self.server.logger.error(f"发送数据失败: {str(e)}")
            if client_sock:
                self.server.handle_connection_error(client_sock, e)
    
    def _safe_send(self, client_id, data):
        """安全地发送数据给客户端"""
        try:
            # 获取客户端套接字
            client_sock = None
            with self.server.clients_lock:
                if client_id in self.server.clients:
                    client_sock, _ = self.server.clients[client_id]
            
            if not client_sock:
                self.server.logger.warning(f"客户端 ID: {client_id} 不存在或已断开")
                return False
            
            # 发送数据
            client_sock.sendall(data)
            return True
            
        except Exception as e:
            self.server.logger.error(f"安全发送失败: {str(e)}")
            # 如果发送失败，处理连接错误
            if client_sock:
                self.server.handle_connection_error(client_sock, e)
            return False
            
    def _check_connection_alive(self):
        """检查连接是否活跃"""
        try:
            # 将套接字设为非阻塞模式
            self.request.setblocking(False)
            
            # 尝试接收数据，检查连接状态
            try:
                data = self.request.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
                if len(data) == 0:  # 连接已关闭
                    return False
            except (BlockingIOError, socket.error):
                # 没有数据可读但连接仍有效
                pass
                
            # 恢复阻塞模式
            self.request.setblocking(True)
            return True
            
        except Exception:
            return False

class TCPServer(socketserver.ThreadingTCPServer):
    """
    TCP服务器
    管理客户端连接并发送数据
    支持服务器推送和客户端拉取两种模式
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
        self.clients = {}  # 客户端字典 {client_id: (socket, last_active_time, mode, capabilities)}
        self.clients_lock = threading.Lock()  # 客户端集合锁
        self.running = False  # 运行状态
        
        # 配置
        self.config = config or {}
        
        # 数据队列配置
        buffer_size = self.config.get('buffer_size', 500)  # 默认值从100改为500
        self.data_queue = queue.Queue(maxsize=buffer_size)  # 数据队列
        
        # 通信模式配置
        self.push_mode_enabled = self.config.get('push_mode_enabled', True)
        self.pull_mode_enabled = self.config.get('pull_mode_enabled', True)
        self.default_mode = self.config.get('default_mode', 'push')
        self.push_interval_ms = self.config.get('push_interval_ms', 50)  # 20Hz
        self.push_batch_size = self.config.get('push_batch_size', 5)
        
        # 增加默认配置项
        default_config = {
            # 连接管理配置
            'heartbeat_interval': 2,     # 心跳间隔(秒)
            'heartbeat_timeout': 10,     # 心跳超时(秒)
            'connection_check_interval': 5, # 连接检查间隔(秒)
            
            # 队列管理配置
            'max_queue_size': 500,       # 队列最大大小
            'target_queue_size': 200,    # 清理后的目标大小
            'max_data_age': 30,          # 数据最大保留时间(秒)
            'data_check_interval': 1.0,  # 数据清理检查间隔(秒)
            'max_batch_size': 20,        # 单次请求最大数据量
            
            # 日志配置
            'queue_stats_interval': 10,  # 队列统计日志间隔(秒)
            'log_level': 'INFO'          # 日志级别
        }
        
        # 使用默认配置覆盖未设置的项
        for key, value in default_config.items():
            if key not in self.config:
                self.config[key] = value
        
        # 日志
        self.logger = logger or logging.getLogger("TCPServer")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.getLevelName(self.config['log_level']))
        
        # 统计信息
        self.stats = {
            "clients_connected": 0,        # 当前连接的客户端数量
            "total_clients": 0,            # 历史连接的客户端总数
            "messages_sent": 0,            # 已发送的消息数量
            "data_points_sent": 0,         # 已发送的数据点数量
            "queue_high_water": 0,         # 队列高水位
            "start_time": time.time(),     # 启动时间
            "connection_errors": 0,        # 连接错误数量
            "last_error_time": 0,          # 最后错误时间
            "healthy_sends": 0,            # 成功发送次数
            "data_points_added": 0,        # 添加到队列的数据点数量
            "data_points_removed": 0,      # 从队列中移除的数据点数量
            "data_points_expired": 0,      # 过期移除的数据点数量
            "data_points_requested": 0,    # 被客户端请求的数据点数量
            "data_points_pushed": 0,       # 推送模式发送的数据点数量
            "push_messages_sent": 0,       # 推送模式发送的消息数量
            "push_clients": 0,             # 推送模式客户端数量
            "pull_clients": 0,             # 拉取模式客户端数量
            "last_data_time": time.time()  # 最后添加数据的时间
        }
        
        self.logger.info(f"TCP服务初始化完成，配置: 缓冲区大小={buffer_size}, 最大队列={self.config['max_queue_size']}, 数据保留时间={self.config['max_data_age']}秒")
    
    def add_client(self, client_socket, client_id, mode=None, capabilities=None):
        """
        添加客户端
        
        参数:
            client_socket: socket.socket, 客户端套接字
            client_id: int, 客户端唯一标识
            mode: str, 客户端通信模式 'push' 或 'pull'，默认使用服务器默认模式
            capabilities: dict, 客户端能力信息
        """
        # 确定客户端模式
        if mode is None:
            mode = self.default_mode
            
        # 验证模式是否支持
        if mode == 'push' and not self.push_mode_enabled:
            mode = 'pull'  # 回退到拉取模式
        elif mode == 'pull' and not self.pull_mode_enabled:
            mode = 'push'  # 回退到推送模式
            
        # 如果两种模式都不支持，使用拉取模式（更保守的选择）
        if mode not in ['push', 'pull']:
            mode = 'pull'
            
        with self.clients_lock:
            # 记录添加前的客户端数量
            clients_before = len(self.clients)
            
            # 添加新客户端，增加模式和能力信息
            self.clients[client_id] = (client_socket, time.time(), mode, capabilities or {})
            
            # 更新统计
            clients_after = len(self.clients)
            self.stats["clients_connected"] = clients_after
            self.stats["total_clients"] += 1
            
            # 更新模式统计
            if mode == 'push':
                self.stats["push_clients"] += 1
                self.logger.info(f"客户端 {client_id} 已连接，使用推送模式")
            else:
                self.stats["pull_clients"] += 1
                self.logger.info(f"客户端 {client_id} 已连接，使用拉取模式")
    
            # 检查是否是第一个连接的客户端
            if clients_before == 0 and clients_after == 1:
                self._handle_first_client_connected()
    
    def remove_client(self, client_socket, client_id=None):
        """
        移除客户端
        
        参数:
            client_socket: socket.socket, 客户端套接字
            client_id: int, 客户端唯一标识
        """
        with self.clients_lock:
            # 记录移除前的客户端数量
            clients_before = len(self.clients)
            removed_mode = None
            
            if client_id is not None and client_id in self.clients:
                # 获取客户端模式信息
                client_data = self.clients[client_id]
                if len(client_data) >= 3:
                    removed_mode = client_data[2]  # 获取客户端模式
                del self.clients[client_id]
            else:
                # 兼容旧代码，通过套接字查找并删除
                to_remove = []
                for cid, client_data in self.clients.items():
                    sock = client_data[0]  # 套接字是第一个元素
                    if sock == client_socket:
                        if len(client_data) >= 3:
                            removed_mode = client_data[2]  # 获取客户端模式
                        to_remove.append(cid)
                        
                for cid in to_remove:
                    if cid in self.clients:
                        del self.clients[cid]
            
            # 更新连接统计
            clients_after = len(self.clients)
            self.stats["clients_connected"] = clients_after
            
            # 更新模式统计
            if removed_mode == 'push' and self.stats["push_clients"] > 0:
                self.stats["push_clients"] -= 1
                self.logger.debug(f"推送模式客户端已断开，剩余推送客户端: {self.stats['push_clients']}")
            elif removed_mode == 'pull' and self.stats["pull_clients"] > 0:
                self.stats["pull_clients"] -= 1
                self.logger.debug(f"拉取模式客户端已断开，剩余拉取客户端: {self.stats['pull_clients']}")
            
            # 检查是否所有客户端都断开了
            if clients_before > 0 and clients_after == 0:
                # 最后一个客户端断开连接，触发快速队列清理
                self._handle_all_clients_disconnected()
            
    def update_client_activity(self, client_id):
        """
        更新客户端活动时间
        
        参数:
            client_id: int, 客户端唯一标识
        """
        with self.clients_lock:
            if client_id in self.clients:
                socket, _ = self.clients[client_id]
                self.clients[client_id] = (socket, time.time())
    
    def _handle_first_client_connected(self):
        """处理第一个客户端连接的情况"""
        queue_size = self.data_queue.qsize()
        
        # 记录客户端连接事件
        # 不输出队列日志
        
        # 如果队列过大，可能是之前没有客户端时积累的数据
        # 保留最近的一部分数据，丢弃过旧的数据
        if queue_size > 100:  # 如果积累了大量数据
            # 保留最近的50条数据
            retain_count = 50
            items_to_remove = queue_size - retain_count
            
            if items_to_remove > 0:
                # 静默清理旧数据，不输出日志
                self._clean_old_data(items_to_remove)
                
                # 更新统计信息
                self.stats["data_points_removed"] += items_to_remove
        
        # 恢复正常队列大小限制
        self.logger.info("客户端已连接，恢复正常数据处理模式")
    
    def _handle_all_clients_disconnected(self):
        """处理所有客户端断开连接的情况"""
        queue_size = self.data_queue.qsize()
        
        if queue_size > 0:
            # 不记录日志，静默清理队列
            
            # 保留最小数量的最新数据，其余全部清除
            retain_count = self.config.get('no_client_retain_count', 20)
            if queue_size > retain_count:
                items_to_remove = queue_size - retain_count
                # 静默清理，不输出日志
                self._clean_old_data(items_to_remove)
                
                # 更新统计信息
                self.stats["data_points_removed"] += items_to_remove
            
            # 压缩队列大小限制，避免无客户端时快速堆积
            original_max = self.config.get('max_queue_size', 500)
            original_target = self.config.get('target_queue_size', 200)
            
            # 临时设置更小的队列限制
            no_client_max = self.config.get('no_client_max_queue', 50)
            no_client_target = self.config.get('no_client_target_queue', 20)
            
            self.logger.info(f"无客户端模式：队列限制从 {original_max}/{original_target} 调整为 {no_client_max}/{no_client_target}")
            
            # 记录状态变化
            self.logger.info("等待新客户端连接...")
    
    def handle_connection_error(self, client, error):
        """
        处理连接错误
        
        参数:
            client: socket.socket, 客户端套接字
            error: Exception, 错误信息
        """
        try:
        client_addr = client.getpeername() if hasattr(client, 'getpeername') else "未知"
            client_id = None
            
            # 查找客户端ID
            with self.clients_lock:
                for cid, (sock, _) in list(self.clients.items()):
                    if sock == client:
                        client_id = cid
                    break
    
            # 记录详细错误信息
            error_type = type(error).__name__
            error_msg = str(error)
            self.logger.warning(f"客户端 {client_addr} {f'(ID: {client_id})' if client_id else ''} 连接错误: [{error_type}] {error_msg}")
            
            # 更新统计信息
            self.stats["connection_errors"] += 1
            self.stats["last_error_time"] = time.time()
            
            # 主动尝试关闭连接
            try:
                client.shutdown(socket.SHUT_RDWR)
            except:
                pass  # 忽略关闭错误
                
            # 确保移除客户端
            self.remove_client(client, client_id)
            
            # 注意：不再需要在这里清理队列，因为remove_client会检查是否所有客户端已断开
            # 并在需要时调用_handle_all_clients_disconnected()
            
        except Exception as e:
            self.logger.error(f"处理连接错误时发生异常: {str(e)}")
            # 确保客户端被移除
            try:
                self.remove_client(client)
            except:
                pass
    
    def _connection_monitor_thread(self):
        """
        连接监控线程
        定期检查客户端连接状态并清理无效连接
        管理数据队列，防止数据积压
        """
        # 获取配置参数
        connection_check_interval = self.config.get('connection_check_interval', 5)  # 连接检查间隔
        data_check_interval = 0.5  # 数据清理检查间隔，更频繁（从1.0减少到0.5秒）
        
        # 队列大小配置
        max_queue_size = self.config.get('max_queue_size', 500)  # 减小到500
        target_queue_size = self.config.get('target_queue_size', 200)  # 减小到200
        
        # 无客户端时的特殊配置
        no_client_max_queue = self.config.get('no_client_max_queue', 50)  # 无客户端时的最大队列
        no_client_target_queue = self.config.get('no_client_target_queue', 20)  # 无客户端时的目标队列
        
        # 数据保留时间（秒）
        max_data_age = self.config.get('max_data_age', 30)  # 默认保留30秒
        no_client_max_age = self.config.get('no_client_max_age', 5)  # 无客户端时的最大保留时间，大幅减少
        
        # 记录启动信息
        self.logger.info(f"TCP连接监控线程启动，连接检查间隔: {connection_check_interval}秒，数据清理间隔: {data_check_interval}秒")
        self.logger.info(f"队列配置: 最大大小={max_queue_size}, 目标大小={target_queue_size}, 数据最大保留时间={max_data_age}秒")
        self.logger.info(f"无客户端配置: 最大队列={no_client_max_queue}, 目标队列={no_client_target_queue}, 最大保留时间={no_client_max_age}秒")
        
        last_connection_check = time.time()
        last_data_check = time.time()
        last_stats_log = time.time()
        last_warning_time = 0  # 用于控制警告日志频率
        
        while self.running:
            try:
                current_time = time.time()
                
                # 定期检查客户端连接
                if current_time - last_connection_check >= connection_check_interval:
                    self._check_client_connections()
                    last_connection_check = current_time
                
                # 更频繁地检查和管理数据队列
                if current_time - last_data_check >= data_check_interval:
                    # 记录队列状态
                queue_size = self.data_queue.qsize()
                if queue_size > self.stats["queue_high_water"]:
                    self.stats["queue_high_water"] = queue_size
                
                    # 定期记录队列状态（改为DEBUG级别，减少日志输出）
                    if current_time - last_stats_log >= 30:  # 从10秒改为30秒
                        client_count = len(self.clients)
                        # 只有客户端连接时才输出队列状态
                        if client_count > 0:
                            self.logger.debug(f"数据队列状态: 当前大小={queue_size}, 高水位={self.stats['queue_high_water']}, 客户端数量={client_count}")
                        last_stats_log = current_time
                    
                    # 检查是否有活跃的客户端连接
                    has_active_clients = len(self.clients) > 0
                    
                    # 积极的队列管理策略
                    if queue_size > 0:
                        # 根据客户端连接状态选择清理策略
                        if has_active_clients:
                            # 有客户端连接时的清理策略
                            if queue_size > max_queue_size:
                                items_to_remove = queue_size - target_queue_size
                                # 控制警告日志频率
                                if current_time - last_warning_time > 30:  # 最多30秒一次警告
                                    self.logger.warning(f"数据队列过大 ({queue_size}), 移除 {items_to_remove} 条旧数据")
                                    last_warning_time = current_time
                                else:
                                    self.logger.debug(f"数据队列过大 ({queue_size}), 移除 {items_to_remove} 条旧数据")
                                
                                # 批量移除旧数据
                                self._clean_old_data(items_to_remove)
                            else:
                                # 检查队列前面的数据是否过期
                                self._clean_expired_data(max_data_age, max_items_to_check=100)
                        else:
                            # 无客户端连接时的更激进清理策略
                            if queue_size > no_client_max_queue:
                                # 更积极地清理，保留更少的数据
                                items_to_remove = queue_size - no_client_target_queue
                                # 清理数据但不输出日志
                                self._clean_old_data(items_to_remove)
                            
                            # 无论大小，都使用更短的过期时间清理数据
                            self._clean_expired_data(no_client_max_age, max_items_to_check=200)
                    
                    last_data_check = current_time
                
                # 短暂休眠，确保及时响应
                time.sleep(0.1)
                
            except Exception as e:
                self.logger.error(f"连接监控线程异常: {str(e)}")
                import traceback
                self.logger.error(f"连接监控异常详情: {traceback.format_exc()}")
                time.sleep(1)  # 减少出错后的等待时间
                
    def _clean_old_data(self, count):
        """移除指定数量的旧数据"""
        try:
            removed = 0
            for i in range(min(count, self.data_queue.qsize())):
                try:
                    self.data_queue.get_nowait()
                    removed += 1
                except queue.Empty:
                    break
                
                # 避免阻塞太长时间
                if i > 0 and i % 1000 == 0:
                    # 静默清理，不输出进度日志
                    pass
            
            if removed > 0:
                # 完全静默清理，不输出任何日志
                pass
                        
                    except Exception as e:
            self.logger.error(f"清理旧数据失败: {str(e)}")
            
    def _clean_expired_data(self, max_age, max_items_to_check=100):
        """移除超过最大保留时间的数据"""
        try:
            current_time = time.time()
            expired_count = 0
            checked_count = 0
            
            # 创建临时队列存储未过期的数据
            temp_queue = queue.Queue()
            
            # 最多检查指定数量的项目
            while not self.data_queue.empty() and checked_count < max_items_to_check:
                item = self.data_queue.get()
                checked_count += 1
                
                # 检查数据是否过期
                if isinstance(item, dict) and 'queue_time' in item:
                    age = current_time - item['queue_time']
                    if age > max_age:
                        expired_count += 1
                        continue  # 不放回队列
                
                # 未过期的数据放回临时队列
                temp_queue.put(item)
            
            # 将未过期的数据放回原队列
            while not temp_queue.empty():
                self.data_queue.put(temp_queue.get())
            
            # 静默清理过期数据，不输出日志
            if expired_count > 0:
                pass
        except Exception as e:
            self.logger.error(f"清理过期数据失败: {str(e)}")
            import traceback
            self.logger.debug(traceback.format_exc())
    
    def get_latest_data(self, count=1, remove_data=True):
        """
        获取最新数据
        
        参数:
            count: int, 获取的数据点数量
            remove_data: bool, 是否从队列中移除已获取的数据
            
        返回:
            list: 数据点列表，最新的数据在最后
        """
        try:
            # 如果队列为空，返回空列表
            if self.data_queue.empty():
                return []
            
            # 确保请求的数量合理
            count = max(1, min(count, self.config.get('max_batch_size', 20)))
            
            # 获取当前队列中的数据
            current_size = self.data_queue.qsize()
            data_points = []
            
            # 数据太多时进行日志记录
            if current_size > 100:
                self.logger.warning(f"数据队列中有 {current_size} 条数据积压，可能导致延迟")
            
            # 临时存储队列
            temp_queue = queue.Queue()
            
            # 如果请求的数据量大于队列中的数据，返回所有可用数据
            if count >= current_size:
                # 获取全部数据
                for _ in range(current_size):
                    item = self.data_queue.get()
                    # 为每个数据点添加时间戳（如果没有）
                    if isinstance(item, dict) and 'queue_time' not in item:
                        item['queue_time'] = time.time()
                    data_points.append(item)
                    
                    # 如果不移除数据，将其放回临时队列
                    if not remove_data:
                        temp_queue.put(item)
            else:
                # 只获取最新的count个数据点，舍弃旧数据
                skip_count = current_size - count
                
                # 先移除旧数据（不放回队列）
                for _ in range(skip_count):
                    old_item = self.data_queue.get()
                    # 如果不移除数据，将旧数据也放回临时队列
                    if not remove_data:
                        temp_queue.put(old_item)
                    else:
                        # 记录已丢弃的数据量
                        if _ % 100 == 0:  # 避免日志过多
                            self.logger.debug(f"丢弃 {skip_count} 条旧数据中的第 {_+1} 条")
                
                # 获取最新的数据
                for _ in range(count):
                    item = self.data_queue.get()
                    # 为每个数据点添加时间戳（如果没有）
                    if isinstance(item, dict) and 'queue_time' not in item:
                        item['queue_time'] = time.time()
                    data_points.append(item)
                    
                    # 如果不移除数据，将其放回临时队列
                    if not remove_data:
                        temp_queue.put(item)
            
            # 如果不移除数据，将临时队列中的所有数据放回原队列
            if not remove_data:
                while not temp_queue.empty():
                    self.data_queue.put(temp_queue.get())
            else:
                if data_points:
                    self.logger.debug(f"从队列中移除了 {len(data_points)} 条数据，当前队列大小: {self.data_queue.qsize()}")
            
            return data_points
                        
            except Exception as e:
            self.logger.error(f"获取最新数据失败: {str(e)}")
                import traceback
                self.logger.debug(traceback.format_exc())
            return []
    
    def _check_client_connections(self):
        """定期检查客户端连接状态"""
        try:
            current_time = time.time()
            expired_clients = []
            
            # 找出超时的客户端
            with self.clients_lock:
                for client_id, (client_sock, last_active) in list(self.clients.items()):
                    # 超过心跳超时时间的客户端
                    if current_time - last_active > self.config.get('heartbeat_timeout', 10):
                        expired_clients.append((client_id, client_sock))
            
            # 移除超时客户端
            for client_id, client_sock in expired_clients:
                self.logger.warning(f"客户端 ID:{client_id} 超时未活动，移除连接")
                self.handle_connection_error(client_sock, "连接超时")
                
            # 如果发现过期连接，记录日志
            if expired_clients:
                self.logger.info(f"连接检查：移除了 {len(expired_clients)} 个超时客户端，当前连接数: {len(self.clients)}")
                
        except Exception as e:
            self.logger.error(f"检查客户端连接时出错: {str(e)}")
    
    def _check_connection(self, sock, client_id):
        """检查单个连接是否有效"""
        try:
            # 使用非阻塞方式尝试接收数据
            sock.settimeout(0)
            try:
                # 使用MSG_PEEK不实际接收数据
                data = sock.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
                if len(data) == 0:  # 连接已关闭
                    raise ConnectionError("连接已关闭")
            except (BlockingIOError, socket.error):
                # 没有数据可读但连接正常
                pass
            finally:
                # 恢复阻塞模式
                sock.settimeout(None)
                
            return True
            
        except Exception as e:
            self.handle_connection_error(sock, f"连接检查失败: {str(e)}")
            return False
    
    def _push_thread(self):
        """
        数据推送线程
        定期向推送模式的客户端发送数据
        """
        push_interval = self.push_interval_ms / 1000.0  # 转换为秒
        push_batch_size = self.push_batch_size
        
        self.logger.info(f"数据推送线程已启动，推送间隔: {self.push_interval_ms}ms (约{1/push_interval:.1f}Hz)，批量大小: {push_batch_size}")
        
        last_push_time = time.time()
        
        while self.running:
            try:
                current_time = time.time()
                
                # 检查是否有推送模式的客户端
                push_clients_exist = False
                with self.clients_lock:
                    for _, client_data in self.clients.items():
                        if len(client_data) >= 3 and client_data[2] == 'push':
                            push_clients_exist = True
                            break
                
                # 如果有推送模式客户端且到达推送时间
                if push_clients_exist and (current_time - last_push_time) >= push_interval:
                    # 获取最新数据
                    data_points = self.get_latest_data(push_batch_size, remove_data=True)
                    
                    if data_points:
                        # 构建推送消息
                        push_message = {
                            "type": "data_push",
                            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                            "sequence": self.stats["push_messages_sent"] + 1,
                            "data": data_points
                        }
                        
                        # 序列化消息
                        try:
                            message_data = json.dumps(push_message).encode('utf-8') + b'\n'
                            
                            # 向所有推送模式的客户端发送数据
                            with self.clients_lock:
                                for client_id, client_data in list(self.clients.items()):
                                    if len(client_data) >= 3 and client_data[2] == 'push':
                                        client_sock = client_data[0]
                                        try:
                                            client_sock.sendall(message_data)
                                            self.stats["push_messages_sent"] += 1
                                            self.stats["data_points_pushed"] += len(data_points)
                                            self.stats["messages_sent"] += 1
                                            self.stats["data_points_sent"] += len(data_points)
                                            self.stats["healthy_sends"] += 1
                                            self.update_client_activity(client_id)
                                        except Exception as e:
                                            self.logger.error(f"向客户端 {client_id} 推送数据失败: {str(e)}")
                                            self.handle_connection_error(client_sock, e)
                        except Exception as e:
                            self.logger.error(f"序列化推送消息失败: {str(e)}")
                    
                    # 更新最后推送时间
                    last_push_time = current_time
                
                # 短暂休眠，避免CPU占用过高
                time.sleep(min(push_interval / 10, 0.01))  # 最多休眠10ms
                
            except Exception as e:
                self.logger.error(f"推送线程错误: {str(e)}")
                time.sleep(1)  # 错误后等待较长时间
    
    def start(self):
        """
        启动TCP服务器
        
        返回:
            threading.Thread: 服务器线程
        """
        self.running = True
        
        # 启动连接监控线程
        self.monitor_thread = threading.Thread(target=self._connection_monitor_thread, daemon=True)
        self.monitor_thread.name = "TCPMonitorThread"
        self.monitor_thread.start()
        self.logger.info("TCP连接监控线程已启动")
        
        # 如果启用了推送模式，启动推送线程
        if self.push_mode_enabled:
            self.push_thread = threading.Thread(target=self._push_thread, daemon=True)
            self.push_thread.name = "TCPPushThread"
            self.push_thread.start()
            self.logger.info(f"TCP推送线程已启动，频率: {1000/self.push_interval_ms:.1f}Hz")
        
        # 启动服务器线程
        server_thread = threading.Thread(target=self.serve_forever, daemon=True)
        server_thread.name = "TCPServerThread"
        server_thread.start()
        
        # 输出服务器状态
        mode_info = []
        if self.push_mode_enabled:
            mode_info.append("推送模式")
        if self.pull_mode_enabled:
            mode_info.append("拉取模式")
        
        self.logger.info(f"TCP服务已启动，监听地址: {self.server_address}，支持: {' 和 '.join(mode_info)}")
        
        return server_thread
    
    def stop(self):
        """停止TCP服务器"""
        self.running = False
        
        # 等待线程结束
        try:
            # 关闭服务器
            self.shutdown()
            self.server_close()
            
            # 等待推送线程结束
            if hasattr(self, 'push_thread') and self.push_thread.is_alive():
                self.push_thread.join(timeout=2.0)
                
            # 等待监控线程结束
            if hasattr(self, 'monitor_thread') and self.monitor_thread.is_alive():
                self.monitor_thread.join(timeout=2.0)
                
            self.logger.info("TCP服务已停止，所有线程已清理")
        except Exception as e:
            self.logger.error(f"停止TCP服务时出错: {str(e)}")
            self.logger.info("TCP服务已强制停止")
    
    def get_status(self):
        """
        获取服务器状态
        
        返回:
            Dict: 状态信息
        """
        current_time = time.time()
        uptime = current_time - self.stats["start_time"]
        
        # 计算发送速率
        send_rate = 0
        if uptime > 0:
            send_rate = self.stats["data_points_sent"] / uptime
        
        # 获取客户端连接状态
        client_status = []
        with self.clients_lock:
            for client_id, (client_sock, last_active) in self.clients.items():
                try:
                    peer_name = client_sock.getpeername() if hasattr(client_sock, 'getpeername') else "未知"
                    client_status.append({
                        "id": client_id,
                        "address": str(peer_name),
                        "last_active": current_time - last_active,  # 秒数
                        "connected_time": "未知"  # 在未来版本可以记录连接时间
                    })
                except:
                    # 忽略获取连接信息时的错误
                    pass
        
        # 计算错误率
        error_rate = 0
        total_operations = self.stats["messages_sent"] + self.stats["connection_errors"]
        if total_operations > 0:
            error_rate = (self.stats["connection_errors"] / total_operations) * 100
        
        # 客户端活动时间分布
        active_times = []
        with self.clients_lock:
            for _, (_, last_active) in self.clients.items():
                active_times.append(current_time - last_active)
        
        # 计算最后错误时间距今多久
        last_error_ago = 0
        if self.stats["last_error_time"] > 0:
            last_error_ago = current_time - self.stats["last_error_time"]
        
        return {
            "enabled": True,
            "uptime": uptime,
            "clients_connected": self.stats["clients_connected"],
            "total_clients": self.stats["total_clients"],
            "messages_sent": self.stats["messages_sent"],
            "data_points_sent": self.stats["data_points_sent"],
            "send_rate": send_rate,
            "queue_size": self.data_queue.qsize(),
            "queue_capacity": self.config.get('buffer_size', 500),  # 使用配置值而不是实际队列大小
            "queue_usage": (self.data_queue.qsize() / self.config.get('buffer_size', 500)) * 100,  # 使用配置值计算使用率
            "queue_high_water": self.stats["queue_high_water"],
            # 新增错误和健康状态信息
            "connection_errors": self.stats["connection_errors"],
            "error_rate": error_rate,
            "healthy_sends": self.stats["healthy_sends"],
            "last_error_seconds_ago": last_error_ago,
            "client_details": client_status,
            "client_activity": {
                "min": min(active_times) if active_times else 0,
                "max": max(active_times) if active_times else 0,
                "avg": sum(active_times) / len(active_times) if active_times else 0,
            },
            # 通信模式信息
            "communication_modes": {
                "push_enabled": self.push_mode_enabled,
                "pull_enabled": self.pull_mode_enabled,
                "default_mode": self.default_mode,
                "push_clients": self.stats["push_clients"],
                "pull_clients": self.stats["pull_clients"],
                "push_messages_sent": self.stats["push_messages_sent"],
                "data_points_pushed": self.stats["data_points_pushed"],
                "push_interval_ms": self.push_interval_ms,
                "push_batch_size": self.push_batch_size
            },
            "diagnostic": {
                "data_batch_size": self.config.get('batch_size', 5),
                "heartbeat_interval": self.config.get('heartbeat_interval', 2),
                "heartbeat_timeout": self.config.get('heartbeat_timeout', 10),
            }
        }


# 测试代码
if __name__ == "__main__":
    # 设置日志
    logging.basicConfig(level=logging.DEBUG, 
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger = logging.getLogger("TCPServerTest")
    
    # 配置
    config = {
        "buffer_size": 500,  # 从100改为500，与主配置保持一致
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
