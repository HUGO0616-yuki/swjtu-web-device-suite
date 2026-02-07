"""
串口管理模块 - 管理RTK/GNSS设备的串口通信
负责读取NMEA数据和写入RTCM差分数据
"""

import time
import logging
import threading
import queue
from typing import Dict, Any, Callable, Optional, List
import serial

class SerialManager:
    """串口管理类，处理与RTK设备的串行通信"""
    
    def __init__(self, config: Dict[str, Any], on_data_received: Callable = None):
        """
        初始化串口管理器
        
        Args:
            config: 串口配置，包含port, baudrate等
            on_data_received: 接收数据的回调函数
        """
        self.logger = logging.getLogger("SerialManager")
        self.config = config
        
        # 串口配置
        self.port = config.get('port', '/dev/ttyS0')
        self.baudrate = config.get('baudrate', 115200)
        self.timeout = config.get('timeout', 0.1)
        self.bytesize = config.get('bytesize', serial.EIGHTBITS)
        self.parity = config.get('parity', serial.PARITY_NONE)
        self.stopbits = config.get('stopbits', serial.STOPBITS_ONE)
        self.xonxoff = config.get('xonxoff', False)
        self.rtscts = config.get('rtscts', False)
        self.dsrdtr = config.get('dsrdtr', False)
        
        # 读取配置
        self.read_buffer_size = config.get('read_buffer_size', 4096)
        self.read_line_mode = config.get('read_line_mode', True)  # 是否按行读取
        self.max_line_length = config.get('max_line_length', 512)  # 最大行长度
        self.strip_line = config.get('strip_line', True)  # 是否去除行尾空白字符
        
        # 写入配置
        self.write_buffer_size = config.get('write_buffer_size', 4096)
        self.write_timeout = config.get('write_timeout', 1.0)
        
        # 重连配置
        self.auto_reconnect = config.get('auto_reconnect', True)
        self.reconnect_delay = config.get('reconnect_delay', 1)  # 初始重连延迟(秒)
        self.max_reconnect_delay = config.get('max_reconnect_delay', 10)  # 最大重连延迟(秒)
        self.max_reconnect_attempts = config.get('max_reconnect_attempts', 10)
        self.reconnect_attempts = 0
        
        # 回调函数
        self.on_data_received = on_data_received
        
        # 状态变量
        self.is_connected = False
        self.is_running = False
        self.connect_time = 0
        self.disconnect_time = 0
        self.last_read_time = 0
        self.last_write_time = 0
        
        # 串口对象
        self.serial = None
        
        # 数据队列
        self.read_queue = queue.Queue(maxsize=100)
        self.write_queue = queue.Queue(maxsize=100)
        
        # 线程和锁
        self.connect_lock = threading.RLock()
        self.read_thread = None
        self.write_thread = None
        
        # 统计信息
        self.stats = {
            'bytes_read': 0,
            'bytes_written': 0,
            'packets_read': 0,
            'packets_written': 0,
            'read_errors': 0,
            'write_errors': 0,
            'connection_attempts': 0,
            'successful_connections': 0,
            'disconnections': 0,
            'last_error': ''
        }
        
        self.logger.info(f"串口管理器初始化完成，端口: {self.port}, 波特率: {self.baudrate}")
    
    def connect(self) -> bool:
        """
        连接到串口设备
        
        Returns:
            bool: 是否连接成功
        """
        with self.connect_lock:
            if self.is_connected:
                self.logger.warning(f"已连接到串口设备 {self.port}，无需再次连接")
                return True
                
            self.logger.info(f"开始连接串口设备 {self.port}...")
            
            try:
                # 关闭旧连接
                self._close_port()
                
                # 创建新连接
                self.serial = serial.Serial(
                    port=self.port,
                    baudrate=self.baudrate,
                    bytesize=self.bytesize,
                    parity=self.parity,
                    stopbits=self.stopbits,
                    timeout=self.timeout,
                    xonxoff=self.xonxoff,
                    rtscts=self.rtscts,
                    dsrdtr=self.dsrdtr,
                    write_timeout=self.write_timeout
                )
                
                # 清空缓冲区
                self.serial.reset_input_buffer()
                self.serial.reset_output_buffer()
                
                # 更新状态
                self.is_connected = True
                self.connect_time = time.time()
                self.reconnect_attempts = 0  # 重置重连尝试次数
                self.stats['successful_connections'] += 1
                
                # 启动读取线程
                self.is_running = True
                self.read_thread = threading.Thread(target=self._read_loop)
                self.read_thread.daemon = True
                self.read_thread.start()
                
                # 启动写入线程
                self.write_thread = threading.Thread(target=self._write_loop)
                self.write_thread.daemon = True
                self.write_thread.start()
                
                self.logger.info(f"成功连接到串口设备 {self.port}")
                return True
                
            except serial.SerialException as e:
                self.stats['last_error'] = str(e)
                self.logger.error(f"连接串口设备 {self.port} 出错: {str(e)}")
                return False
                
            except Exception as e:
                self.stats['last_error'] = str(e)
                self.logger.error(f"连接串口设备时出现未知错误: {str(e)}")
                return False
    
    def disconnect(self) -> bool:
        """
        断开与串口设备的连接
        
        Returns:
            bool: 是否成功断开连接
        """
        with self.connect_lock:
            if not self.is_connected:
                self.logger.warning(f"未连接到串口设备 {self.port}，无需断开连接")
                return True
                
            self.logger.info(f"断开与串口设备 {self.port} 的连接...")
            
            # 停止线程
            self.is_running = False
            
            # 等待线程结束
            if self.read_thread and self.read_thread.is_alive():
                self.read_thread.join(timeout=2)
                
            if self.write_thread and self.write_thread.is_alive():
                self.write_thread.join(timeout=2)
            
            # 关闭串口
            self._close_port()
            
            # 更新状态
            self.is_connected = False
            self.disconnect_time = time.time()
            self.stats['disconnections'] += 1
            
            self.logger.info(f"已断开与串口设备 {self.port} 的连接")
            return True
    
    def reconnect(self) -> bool:
        """
        重新连接到串口设备
        
        Returns:
            bool: 是否重连成功
        """
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            self.logger.error(f"超过最大重连尝试次数({self.max_reconnect_attempts})，放弃重连")
            return False
            
        self.logger.info(f"尝试重连串口设备 {self.port} (尝试 {self.reconnect_attempts + 1}/{self.max_reconnect_attempts})...")
        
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
            self.logger.info(f"串口设备 {self.port} 重连成功")
        else:
            self.logger.warning(f"串口设备 {self.port} 重连失败")
            
            # 如果配置了自动重连，则继续尝试
            if self.auto_reconnect and self.reconnect_attempts < self.max_reconnect_attempts:
                threading.Timer(1, self.reconnect).start()
                
        return success
    
    def _close_port(self):
        """关闭串口连接"""
        if self.serial:
            try:
                if self.serial.is_open:
                    self.serial.close()
            except:
                pass
            finally:
                self.serial = None
    
    def _read_loop(self):
        """串口读取循环"""
        self.logger.info(f"启动串口 {self.port} 读取线程")
        
        while self.is_running and self.is_connected:
            try:
                if not self.serial or not self.serial.is_open:
                    self.logger.error("串口已关闭，读取线程退出")
                    break
                
                # 按行读取模式
                if self.read_line_mode:
                    line = self.serial.readline(self.max_line_length)
                    
                    # 检查是否读取到数据
                    if line:
                        if self.strip_line:
                            line = line.rstrip(b'\r\n')
                            
                        # 处理读取到的数据
                        self._process_read_data(line)
                else:
                    # 字节块读取模式
                    if self.serial.in_waiting > 0:
                        data = self.serial.read(min(self.serial.in_waiting, self.read_buffer_size))
                        
                        # 处理读取到的数据
                        if data:
                            self._process_read_data(data)
                
                # 降低CPU使用率
                time.sleep(0.001)
                
            except serial.SerialException as e:
                self.stats['read_errors'] += 1
                self.stats['last_error'] = str(e)
                self.logger.error(f"串口读取错误: {str(e)}")
                break
                
            except Exception as e:
                self.stats['read_errors'] += 1
                self.stats['last_error'] = str(e)
                self.logger.error(f"串口读取线程出错: {str(e)}")
                time.sleep(0.1)  # 出错后暂停一下
        
        # 线程结束时，如果不是主动断开，则尝试重连
        if self.is_running:
            self.is_connected = False
            self.logger.warning(f"串口 {self.port} 读取线程异常结束，准备重连")
            
            # 如果配置了自动重连，则尝试重连
            if self.auto_reconnect:
                threading.Timer(1, self.reconnect).start()
        
        self.logger.info(f"串口 {self.port} 读取线程已结束")
    
    def _write_loop(self):
        """串口写入循环"""
        self.logger.info(f"启动串口 {self.port} 写入线程")
        
        while self.is_running and self.is_connected:
            try:
                if not self.serial or not self.serial.is_open:
                    self.logger.error("串口已关闭，写入线程退出")
                    break
                
                # 从队列获取数据
                try:
                    data = self.write_queue.get(block=True, timeout=0.1)
                    
                    # 写入数据
                    bytes_written = self.serial.write(data)
                    self.serial.flush()  # 确保数据被发送
                    
                    # 更新统计信息
                    self.last_write_time = time.time()
                    self.stats['bytes_written'] += bytes_written
                    self.stats['packets_written'] += 1
                    
                    # 标记任务完成
                    self.write_queue.task_done()
                    
                except queue.Empty:
                    # 队列为空，继续等待
                    pass
                
            except serial.SerialException as e:
                self.stats['write_errors'] += 1
                self.stats['last_error'] = str(e)
                self.logger.error(f"串口写入错误: {str(e)}")
                break
                
            except Exception as e:
                self.stats['write_errors'] += 1
                self.stats['last_error'] = str(e)
                self.logger.error(f"串口写入线程出错: {str(e)}")
                time.sleep(0.1)  # 出错后暂停一下
        
        self.logger.info(f"串口 {self.port} 写入线程已结束")
    
    def _process_read_data(self, data: bytes):
        """
        处理从串口读取到的数据
        
        Args:
            data: 读取到的二进制数据
        """
        if not data:
            return
            
        # 更新统计信息
        self.stats['bytes_read'] += len(data)
        self.stats['packets_read'] += 1
        self.last_read_time = time.time()
        
        # 将数据添加到队列
        try:
            self.read_queue.put(data, block=False)
        except queue.Full:
            # 队列已满，丢弃旧数据
            try:
                self.read_queue.get_nowait()
                self.read_queue.put(data, block=False)
            except:
                pass
        
        # 调用回调函数
        if self.on_data_received:
            try:
                self.on_data_received(data)
            except Exception as e:
                self.logger.error(f"数据接收回调出错: {str(e)}")
    
    def send_data(self, data: bytes) -> bool:
        """
        发送数据到串口
        
        Args:
            data: 要发送的二进制数据
            
        Returns:
            bool: 是否成功将数据添加到发送队列
        """
        if not self.is_connected:
            self.logger.warning(f"未连接到串口设备 {self.port}，无法发送数据")
            return False
            
        try:
            # 添加到写入队列
            self.write_queue.put(data, block=False)
            return True
            
        except queue.Full:
            self.logger.warning("写入队列已满，数据将被丢弃")
            return False
            
        except Exception as e:
            self.logger.error(f"添加数据到写入队列出错: {str(e)}")
            return False
    
    def send_string(self, string_data: str, encoding: str = 'utf-8', newline: bool = True) -> bool:
        """
        发送字符串到串口
        
        Args:
            string_data: 要发送的字符串
            encoding: 字符编码
            newline: 是否在末尾添加换行符
            
        Returns:
            bool: 是否成功将数据添加到发送队列
        """
        if newline and not string_data.endswith('\r\n'):
            string_data += '\r\n'
            
        return self.send_data(string_data.encode(encoding))
    
    def get_data(self) -> Optional[bytes]:
        """
        从队列获取数据
        
        Returns:
            bytes: 串口数据，如果队列为空则返回None
        """
        try:
            return self.read_queue.get_nowait()
        except queue.Empty:
            return None
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取串口统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = self.stats.copy()
        stats['is_connected'] = self.is_connected
        stats['read_queue_size'] = self.read_queue.qsize()
        stats['write_queue_size'] = self.write_queue.qsize()
        
        if self.connect_time > 0:
            stats['connect_time'] = self.connect_time
            stats['connected_duration'] = time.time() - self.connect_time if self.is_connected else 0
            
        if self.disconnect_time > 0:
            stats['disconnect_time'] = self.disconnect_time
            
        if self.last_read_time > 0:
            stats['last_read_time'] = self.last_read_time
            stats['read_age'] = time.time() - self.last_read_time
            
        if self.last_write_time > 0:
            stats['last_write_time'] = self.last_write_time
            stats['write_age'] = time.time() - self.last_write_time
            
        # 添加缓冲区信息
        if self.is_connected and self.serial:
            try:
                stats['in_waiting'] = self.serial.in_waiting
                stats['out_waiting'] = self.serial.out_waiting
            except:
                pass
            
        return stats
    
    def check_buffer(self) -> Dict[str, int]:
        """
        检查串口缓冲区大小
        
        Returns:
            dict: 缓冲区大小信息
        """
        result = {
            'in_waiting': 0,
            'out_waiting': 0
        }
        
        if self.is_connected and self.serial:
            try:
                result['in_waiting'] = self.serial.in_waiting
                result['out_waiting'] = self.serial.out_waiting
            except:
                pass
                
        return result
    
    def reset_buffer(self) -> bool:
        """
        重置串口缓冲区
        
        Returns:
            bool: 是否成功重置
        """
        if not self.is_connected or not self.serial:
            return False
            
        try:
            self.serial.reset_input_buffer()
            self.serial.reset_output_buffer()
            return True
        except:
            return False
    
    def reset_rtk(self, reset_type: str = 'hot') -> bool:
        """
        发送重置命令到RTK设备
        
        Args:
            reset_type: 重置类型，可选值：'hot', 'warm', 'cold', 'factory'
            
        Returns:
            bool: 是否成功发送重置命令
        """
        if not self.is_connected:
            self.logger.warning("未连接到RTK设备，无法发送重置命令")
            return False
            
        reset_commands = {
            'hot': b"\xB5\x62\x06\x04\x04\x00\x00\x00\x01\x00\x0F\x66",  # u-blox hot reset
            'warm': b"\xB5\x62\x06\x04\x04\x00\x01\x00\x01\x00\x10\x68",  # u-blox warm reset
            'cold': b"\xB5\x62\x06\x04\x04\x00\xFF\xFF\x01\x00\x0E\x64",  # u-blox cold reset
            'factory': b"\xB5\x62\x06\x09\x0D\x00\xFF\xFF\x00\x00\x00\x00\x00\x00\xFF\xFF\x00\x00\x03\x1D\x9A"  # u-blox factory reset
        }
        
        if reset_type not in reset_commands:
            self.logger.error(f"不支持的重置类型: {reset_type}")
            return False
            
        try:
            self.logger.info(f"发送 {reset_type} 重置命令到RTK设备")
            result = self.send_data(reset_commands[reset_type])
            
            # 如果是冷启动或出厂重置，需要等待设备重启
            if reset_type in ['cold', 'factory']:
                time.sleep(2)
                
            return result
        except Exception as e:
            self.logger.error(f"发送重置命令失败: {str(e)}")
            return False
    
    def start(self) -> bool:
        """
        启动串口管理器
        
        Returns:
            bool: 是否成功启动
        """
        return self.connect()
    
    def stop(self) -> bool:
        """
        停止串口管理器
        
        Returns:
            bool: 是否成功停止
        """
        return self.disconnect()