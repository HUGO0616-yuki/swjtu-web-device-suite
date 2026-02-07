"""
NTRIP客户端模块 - 实现NTRIP协议通信
负责连接NTRIP服务器、发送GGA数据和接收RTCM差分数据
"""

import base64
import socket
import time
import logging
import threading
import select
from typing import Dict, Any, Callable, Optional, List, Tuple
from queue import Queue

class NtripClient:
    """NTRIP客户端类，管理与NTRIP服务器的连接"""
    
    def __init__(self, config: Dict[str, Any], on_data_received: Callable = None):
        """
        初始化NTRIP客户端
        
        Args:
            config: NTRIP配置，包含ip, port, mountpoint等
            on_data_received: 接收RTCM数据的回调函数
        """
        self.logger = logging.getLogger("NtripClient")
        self.config = config
        
        # NTRIP服务器配置
        self.ip = config.get('ip', '')
        self.port = config.get('port', 2101)
        self.mountpoint = config.get('mountpoint', '')
        self.username = config.get('username', '')
        self.password = config.get('password', '')
        self.user_agent = config.get('user_agent', 'GNSS-System/1.0')
        
        # GGA配置
        self.gga_interval = config.get('gga_interval', 10)  # 发送GGA间隔（秒）
        self.gga_sentence = config.get('gga_sentence', '')  # 预设GGA语句
        
        # 重连配置
        self.auto_reconnect = config.get('auto_reconnect', True)
        self.reconnect_delay = config.get('reconnect_delay', 5)  # 初始重连延迟(秒)
        self.max_reconnect_delay = config.get('max_reconnect_delay', 60)  # 最大重连延迟(秒)
        self.max_reconnect_attempts = config.get('max_reconnect_attempts', 10)
        self.reconnect_attempts = 0
        
        # 网络配置
        self.socket_timeout = config.get('socket_timeout', 5)  # 套接字超时时间(秒)
        self.buffer_size = config.get('buffer_size', 1024)  # 接收缓冲区大小
        
        # 回调函数
        self.on_data_received = on_data_received
        
        # 状态变量
        self.is_connected = False
        self.is_running = False
        self.connect_time = 0
        self.disconnect_time = 0
        self.last_data_time = 0
        self.last_gga_time = 0
        
        # 数据队列
        self.rtcm_queue = Queue(maxsize=100)
        
        # 线程和锁
        self.connect_lock = threading.RLock()
        self.receive_thread = None
        self.gga_thread = None
        self.socket = None
        
        # 统计信息
        self.stats = {
            'bytes_received': 0,
            'packets_received': 0,
            'connection_attempts': 0,
            'successful_connections': 0,
            'disconnections': 0,
            'gga_sent': 0,
            'socket_errors': 0,
            'last_error': ''
        }
        
        self.logger.info(f"NTRIP客户端初始化完成，服务器: {self.ip}:{self.port}, 挂载点: {self.mountpoint}")
    
    def connect(self) -> bool:
        """
        连接到NTRIP服务器
        
        Returns:
            bool: 是否连接成功
        """
        with self.connect_lock:
            if self.is_connected:
                self.logger.warning("已经连接到NTRIP服务器，无需再次连接")
                return True
                
            self.logger.info(f"开始连接到NTRIP服务器: {self.ip}:{self.port}, 挂载点: {self.mountpoint}")
            
            try:
                # 关闭旧连接
                self._close_socket()
                
                # 创建新套接字
                self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.socket.settimeout(self.socket_timeout)
                
                # 连接服务器
                self.socket.connect((self.ip, self.port))
                
                # 构造请求报文
                request = self._build_request()
                
                # 发送请求
                self.socket.sendall(request.encode())
                
                # 读取响应
                response = self._read_response()
                
                # 检查响应
                if not self._check_response(response):
                    self._close_socket()
                    self.stats['connection_attempts'] += 1
                    self.stats['last_error'] = "服务器拒绝连接请求"
                    return False
                
                # 连接成功
                self.is_connected = True
                self.connect_time = time.time()
                self.last_data_time = time.time()
                self.reconnect_attempts = 0  # 重置重连尝试次数
                self.stats['successful_connections'] += 1
                
                # 启动接收线程
                self.is_running = True
                self.receive_thread = threading.Thread(target=self._receive_loop)
                self.receive_thread.daemon = True
                self.receive_thread.start()
                
                # 启动GGA发送线程
                if self.gga_interval > 0:
                    self.gga_thread = threading.Thread(target=self._gga_loop)
                    self.gga_thread.daemon = True
                    self.gga_thread.start()
                
                self.logger.info(f"成功连接到NTRIP服务器: {self.ip}:{self.port}, 挂载点: {self.mountpoint}")
                return True
                
            except socket.timeout:
                self.stats['socket_errors'] += 1
                self.stats['last_error'] = "连接超时"
                self.logger.error(f"连接NTRIP服务器超时: {self.ip}:{self.port}")
                return False
                
            except ConnectionRefusedError:
                self.stats['socket_errors'] += 1
                self.stats['last_error'] = "连接被拒绝"
                self.logger.error(f"连接被拒绝: {self.ip}:{self.port}")
                return False
                
            except Exception as e:
                self.stats['socket_errors'] += 1
                self.stats['last_error'] = str(e)
                self.logger.error(f"连接NTRIP服务器出错: {str(e)}")
                return False
    
    def disconnect(self) -> bool:
        """
        断开与NTRIP服务器的连接
        
        Returns:
            bool: 是否成功断开连接
        """
        with self.connect_lock:
            if not self.is_connected:
                self.logger.warning("未连接到NTRIP服务器，无需断开连接")
                return True
                
            self.logger.info("断开NTRIP连接...")
            
            # 停止线程
            self.is_running = False
            
            # 等待线程结束
            if self.receive_thread and self.receive_thread.is_alive():
                self.receive_thread.join(timeout=2)
                
            if self.gga_thread and self.gga_thread.is_alive():
                self.gga_thread.join(timeout=2)
            
            # 关闭套接字
            self._close_socket()
            
            # 更新状态
            self.is_connected = False
            self.disconnect_time = time.time()
            self.stats['disconnections'] += 1
            
            self.logger.info("NTRIP连接已断开")
            return True
    
    def reconnect(self) -> bool:
        """
        重新连接到NTRIP服务器
        
        Returns:
            bool: 是否重连成功
        """
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            self.logger.error(f"超过最大重连尝试次数({self.max_reconnect_attempts})，放弃重连")
            return False
            
        self.logger.info(f"尝试重连NTRIP服务器 (尝试 {self.reconnect_attempts + 1}/{self.max_reconnect_attempts})...")
        
        # 断开当前连接
        self.disconnect()
        
        # 计算延迟时间（使用指数退避）
        delay = min(self.reconnect_delay * (2 ** self.reconnect_attempts), self.max_reconnect_delay)
        self.logger.info(f"等待 {delay} 秒后重连...")
        time.sleep(delay)
        
        # 递增重连尝试次数
        self.reconnect_attempts += 1
        self.stats['connection_attempts'] += 1
        
        # 尝试连接
        success = self.connect()
        
        if success:
            self.logger.info("NTRIP重连成功")
        else:
            self.logger.warning("NTRIP重连失败")
            
            # 如果配置了自动重连，则继续尝试
            if self.auto_reconnect and self.reconnect_attempts < self.max_reconnect_attempts:
                threading.Timer(1, self.reconnect).start()
                
        return success
    
    def _close_socket(self):
        """关闭套接字连接"""
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            finally:
                self.socket = None
    
    def _build_request(self) -> str:
        """
        构造NTRIP连接请求
        
        Returns:
            str: NTRIP请求字符串
        """
        # 构造基本请求
        request = f"GET /{self.mountpoint} HTTP/1.1\r\n" + \
                 f"User-Agent: {self.user_agent}\r\n"
        
        # 添加认证头
        if self.username and self.password:
            auth = f"{self.username}:{self.password}"
            auth_b64 = base64.b64encode(auth.encode()).decode()
            request += f"Authorization: Basic {auth_b64}\r\n"
            
        # 添加其他头
        request += f"Host: {self.ip}:{self.port}\r\n" + \
                  "Connection: close\r\n" + \
                  "Transfer-Encoding: identity\r\n" + \
                  "\r\n"
        
        return request
    
    def _read_response(self) -> str:
        """
        读取服务器响应
        
        Returns:
            str: 服务器响应内容
        """
        response = ""
        try:
            # 读取直到遇到空行（HTTP头结束）
            while True:
                data = self.socket.recv(1024).decode('utf-8', errors='ignore')
                if not data:
                    break
                    
                response += data
                if "\r\n\r\n" in response:
                    break
        except Exception as e:
            self.logger.error(f"读取服务器响应出错: {str(e)}")
            
        return response
    
    def _check_response(self, response: str) -> bool:
        """
        检查服务器响应是否成功
        
        Args:
            response: 服务器响应内容
            
        Returns:
            bool: 是否连接成功
        """
        # 检查是否包含HTTP状态码
        if not response:
            self.logger.error("未收到服务器响应")
            return False
            
        # 检查HTTP状态
        if "200 OK" in response:
            return True
            
        if "401 Unauthorized" in response:
            self.logger.error("NTRIP认证失败，用户名或密码错误")
        elif "404 Not Found" in response:
            self.logger.error(f"NTRIP挂载点不存在: {self.mountpoint}")
        else:
            self.logger.error(f"NTRIP服务器拒绝连接，响应: {response.splitlines()[0] if response else 'None'}")
            
        return False
    
    def _receive_loop(self):
        """接收RTCM数据循环"""
        self.logger.info("启动RTCM接收线程")
        
        while self.is_running and self.is_connected:
            try:
                # 设置套接字为非阻塞模式
                self.socket.setblocking(0)
                
                # 使用select监听套接字
                readable, _, exceptional = select.select([self.socket], [], [self.socket], 1.0)
                
                # 处理异常情况
                if exceptional:
                    self.logger.error("套接字出现异常")
                    break
                
                # 读取数据
                if readable:
                    try:
                        data = self.socket.recv(self.buffer_size)
                        
                        if not data:  # 连接关闭
                            self.logger.warning("NTRIP服务器关闭了连接")
                            break
                            
                        # 处理接收到的数据
                        self._process_received_data(data)
                    except ConnectionResetError:
                        self.logger.error("连接被重置")
                        break
                    except ConnectionAbortedError:
                        self.logger.error("连接被中止")
                        break
                    except socket.timeout:
                        # 超时是正常的，继续尝试
                        continue
                    except Exception as e:
                        self.logger.error(f"接收数据出错: {str(e)}")
                        break
                        
            except Exception as e:
                self.logger.error(f"接收线程出错: {str(e)}")
                self.stats['socket_errors'] += 1
                self.stats['last_error'] = str(e)
                break
        
        # 线程结束时，如果不是主动断开，则尝试重连
        if self.is_running:
            self.is_connected = False
            self.logger.warning("RTCM接收线程异常结束，准备重连")
            
            # 如果配置了自动重连，则尝试重连
            if self.auto_reconnect:
                threading.Timer(1, self.reconnect).start()
        
        self.logger.info("RTCM接收线程已结束")
    
    def _gga_loop(self):
        """GGA数据发送循环"""
        self.logger.info("启动GGA发送线程")
        
        while self.is_running and self.is_connected:
            try:
                # 检查是否需要发送GGA
                current_time = time.time()
                if current_time - self.last_gga_time >= self.gga_interval:
                    # 发送GGA数据
                    if self.gga_sentence:
                        self.send_gga(self.gga_sentence)
                        
                # 休眠一段时间
                time.sleep(1)
                
            except Exception as e:
                self.logger.error(f"GGA发送线程出错: {str(e)}")
                time.sleep(1)  # 出错后暂停一下
        
        self.logger.info("GGA发送线程已结束")
    
    def _process_received_data(self, data: bytes):
        """
        处理接收到的RTCM数据
        
        Args:
            data: 接收到的二进制数据
        """
        if not data:
            return
            
        # 更新统计信息
        self.stats['bytes_received'] += len(data)
        self.stats['packets_received'] += 1
        self.last_data_time = time.time()
        
        # 将数据添加到队列
        try:
            self.rtcm_queue.put(data, block=False)
        except:
            # 队列已满，丢弃旧数据
            try:
                self.rtcm_queue.get_nowait()
                self.rtcm_queue.put(data, block=False)
            except:
                pass
        
        # 调用回调函数
        if self.on_data_received:
            try:
                self.on_data_received(data)
            except Exception as e:
                self.logger.error(f"数据接收回调出错: {str(e)}")
    
    def send_gga(self, gga_sentence: str) -> bool:
        """
        发送GGA数据到NTRIP服务器
        
        Args:
            gga_sentence: NMEA格式的GGA语句
            
        Returns:
            bool: 是否发送成功
        """
        if not self.is_connected or not self.socket:
            self.logger.warning("未连接到NTRIP服务器，无法发送GGA数据")
            return False
            
        # 确保GGA语句以\r\n结尾
        if not gga_sentence.endswith('\r\n'):
            gga_sentence += '\r\n'
            
        try:
            self.socket.sendall(gga_sentence.encode())
            self.last_gga_time = time.time()
            self.stats['gga_sent'] += 1
            self.logger.debug(f"已发送GGA数据: {gga_sentence.strip()}")
            return True
            
        except Exception as e:
            self.stats['socket_errors'] += 1
            self.stats['last_error'] = str(e)
            self.logger.error(f"发送GGA数据出错: {str(e)}")
            
            # 如果发送失败，可能是连接断开了，尝试重连
            if self.auto_reconnect:
                self.is_connected = False
                threading.Timer(1, self.reconnect).start()
                
            return False
    
    def set_gga_sentence(self, gga_sentence: str):
        """
        设置默认GGA语句
        
        Args:
            gga_sentence: NMEA格式的GGA语句
        """
        self.gga_sentence = gga_sentence
        self.logger.info(f"已设置默认GGA语句: {gga_sentence}")
    
    def get_rtcm_data(self) -> Optional[bytes]:
        """
        从队列获取RTCM数据
        
        Returns:
            bytes: RTCM数据，如果队列为空则返回None
        """
        try:
            return self.rtcm_queue.get_nowait()
        except:
            return None
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取NTRIP统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = self.stats.copy()
        stats['is_connected'] = self.is_connected
        stats['queue_size'] = self.rtcm_queue.qsize()
        
        if self.connect_time > 0:
            stats['connect_time'] = self.connect_time
            stats['connected_duration'] = time.time() - self.connect_time if self.is_connected else 0
            
        if self.disconnect_time > 0:
            stats['disconnect_time'] = self.disconnect_time
            
        if self.last_data_time > 0:
            stats['last_data_time'] = self.last_data_time
            stats['data_age'] = time.time() - self.last_data_time
            
        return stats
    
    def is_alive(self) -> bool:
        """
        检查连接是否活跃
        
        Returns:
            bool: 连接是否活跃
        """
        # 检查是否连接
        if not self.is_connected:
            return False
            
        # 检查最后数据时间
        current_time = time.time()
        if current_time - self.last_data_time > self.socket_timeout * 2:
            self.logger.warning(f"NTRIP连接超过 {self.socket_timeout * 2} 秒未收到数据，可能已断开")
            return False
            
        return True