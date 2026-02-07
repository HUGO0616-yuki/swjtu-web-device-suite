#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缓冲区管理和消息队列模块
优化串口数据处理，提高实时性，防止数据丢失
"""

import time
import threading
import queue
import logging
from typing import Dict, List, Any, Optional, Tuple, Callable, Union


class CircularBuffer:
    """环形缓冲区，用于高效存储和处理流数据"""
    
    def __init__(self, capacity: int = 8192):
        """
        初始化环形缓冲区
        
        参数:
            capacity: 缓冲区容量（字节）
        """
        self.buffer = bytearray(capacity)
        self.capacity = capacity
        self.size = 0
        self.head = 0
        self.tail = 0
    
    def write(self, data: Union[bytes, bytearray]) -> int:
        """
        写入数据到缓冲区
        
        参数:
            data: 要写入的数据
            
        返回:
            int: 实际写入的字节数
        """
        if not data:
            return 0
        
        # 计算可写入的字节数
        data_len = len(data)
        write_size = min(data_len, self.capacity - self.size)
        
        if write_size == 0:
            return 0  # 缓冲区已满
        
        # 写入数据
        first_chunk = min(write_size, self.capacity - self.tail)
        second_chunk = write_size - first_chunk
        
        # 写入第一部分
        self.buffer[self.tail:self.tail + first_chunk] = data[:first_chunk]
        
        # 如果需要，写入第二部分（环绕）
        if second_chunk > 0:
            self.buffer[:second_chunk] = data[first_chunk:write_size]
        
        # 更新尾指针和大小
        self.tail = (self.tail + write_size) % self.capacity
        self.size += write_size
        
        return write_size
    
    def read(self, size: int = None) -> bytearray:
        """
        从缓冲区读取数据
        
        参数:
            size: 要读取的字节数，如果为None则读取所有可用数据
            
        返回:
            bytearray: 读取的数据
        """
        if self.size == 0:
            return bytearray()
        
        # 确定读取大小
        read_size = min(size if size is not None else self.size, self.size)
        
        # 分配结果缓冲区
        result = bytearray(read_size)
        
        # 读取数据
        first_chunk = min(read_size, self.capacity - self.head)
        second_chunk = read_size - first_chunk
        
        # 读取第一部分
        result[:first_chunk] = self.buffer[self.head:self.head + first_chunk]
        
        # 如果需要，读取第二部分（环绕）
        if second_chunk > 0:
            result[first_chunk:] = self.buffer[:second_chunk]
        
        # 更新头指针和大小
        self.head = (self.head + read_size) % self.capacity
        self.size -= read_size
        
        return result
    
    def peek(self, size: int = None) -> bytearray:
        """
        查看缓冲区数据（不移动指针）
        
        参数:
            size: 要查看的字节数，如果为None则查看所有可用数据
            
        返回:
            bytearray: 查看的数据
        """
        if self.size == 0:
            return bytearray()
        
        # 确定读取大小
        peek_size = min(size if size is not None else self.size, self.size)
        
        # 分配结果缓冲区
        result = bytearray(peek_size)
        
        # 临时头指针
        temp_head = self.head
        
        # 读取数据
        first_chunk = min(peek_size, self.capacity - temp_head)
        second_chunk = peek_size - first_chunk
        
        # 读取第一部分
        result[:first_chunk] = self.buffer[temp_head:temp_head + first_chunk]
        
        # 如果需要，读取第二部分（环绕）
        if second_chunk > 0:
            result[first_chunk:] = self.buffer[:second_chunk]
        
        return result
    
    def clear(self):
        """清空缓冲区"""
        self.size = 0
        self.head = 0
        self.tail = 0
    
    def get_size(self) -> int:
        """获取当前数据大小"""
        return self.size
    
    def get_capacity(self) -> int:
        """获取缓冲区容量"""
        return self.capacity
    
    def get_free_space(self) -> int:
        """获取可用空间大小"""
        return self.capacity - self.size
    
    def is_empty(self) -> bool:
        """检查缓冲区是否为空"""
        return self.size == 0
    
    def is_full(self) -> bool:
        """检查缓冲区是否已满"""
        return self.size == self.capacity


class PriorityMessageQueue:
    """优先级消息队列，支持不同优先级的消息处理"""
    
    def __init__(self, max_size: int = 1000):
        """
        初始化优先级消息队列
        
        参数:
            max_size: 队列最大大小
        """
        # 创建不同优先级的队列
        self.queues = {
            "high": queue.Queue(max_size),
            "normal": queue.Queue(max_size),
            "low": queue.Queue(max_size)
        }
        
        self.max_size = max_size
        self.total_items = 0
        self.lock = threading.Lock()
    
    def put(self, item: Any, priority: str = "normal", block: bool = True, timeout: Optional[float] = None) -> bool:
        """
        添加项目到队列
        
        参数:
            item: 要添加的项目
            priority: 优先级 ('high', 'normal', 'low')
            block: 是否阻塞
            timeout: 超时时间
            
        返回:
            bool: 是否成功添加
        """
        if priority not in self.queues:
            raise ValueError(f"无效的优先级: {priority}")
        
        try:
            # 添加到对应优先级的队列
            self.queues[priority].put(item, block=block, timeout=timeout)
            
            # 更新总项目数
            with self.lock:
                self.total_items += 1
            
            return True
        except queue.Full:
            return False
    
    def get(self, block: bool = True, timeout: Optional[float] = None) -> Tuple[Any, str]:
        """
        从队列获取项目，按优先级顺序
        
        参数:
            block: 是否阻塞
            timeout: 超时时间
            
        返回:
            Tuple[Any, str]: (项目, 优先级)
            
        异常:
            queue.Empty: 队列为空且非阻塞或超时
        """
        # 按优先级顺序检查队列
        for priority in ["high", "normal", "low"]:
            try:
                # 非阻塞检查
                item = self.queues[priority].get(block=False)
                
                # 更新总项目数
                with self.lock:
                    self.total_items -= 1
                
                return item, priority
            except queue.Empty:
                continue
        
        # 如果所有队列都为空且需要阻塞
        if block:
            start_time = time.time()
            remaining_timeout = timeout
            
            while True:
                for priority in ["high", "normal", "low"]:
                    try:
                        # 使用较短的超时时间，以便轮询其他队列
                        current_timeout = 0.1 if remaining_timeout is None else min(0.1, remaining_timeout)
                        item = self.queues[priority].get(block=True, timeout=current_timeout)
                        
                        # 更新总项目数
                        with self.lock:
                            self.total_items -= 1
                        
                        return item, priority
                    except queue.Empty:
                        continue
                
                # 检查是否超时
                if timeout is not None:
                    elapsed = time.time() - start_time
                    remaining_timeout = timeout - elapsed
                    if remaining_timeout <= 0:
                        raise queue.Empty("超时")
        
        # 如果非阻塞且所有队列为空
        raise queue.Empty("队列为空")
    
    def qsize(self) -> int:
        """获取队列总大小"""
        return self.total_items
    
    def empty(self) -> bool:
        """检查队列是否为空"""
        return self.total_items == 0
    
    def full(self) -> bool:
        """检查任一队列是否已满"""
        return any(q.full() for q in self.queues.values())
    
    def clear(self):
        """清空所有队列"""
        for priority in self.queues:
            while not self.queues[priority].empty():
                try:
                    self.queues[priority].get(block=False)
                except queue.Empty:
                    break
        
        with self.lock:
            self.total_items = 0


class BufferManager:
    """缓冲区管理器，用于管理多种数据缓冲和消息队列"""
    
    def __init__(self, logger=None):
        """初始化缓冲区管理器"""
        self.logger = logger or logging.getLogger("buffer_manager")
        
        # 串口数据缓冲区 - 为20Hz高频率优化
        self.serial_buffer = CircularBuffer(capacity=65536)  # 64KB缓冲区，增大以适应高频率
        
        # RTCM数据缓冲区 - 为20Hz高频率优化
        self.rtcm_buffer = CircularBuffer(capacity=131072)  # 128KB缓冲区，增大以适应高频率
        
        # NMEA数据缓冲区
        self.nmea_buffer = ""
        
        # 消息队列 - 为20Hz高频率优化
        self.message_queue = PriorityMessageQueue(max_size=5000)  # 增大队列容量以适应高频率
        
        # 统计信息
        self.stats = {
            "serial_bytes_read": 0,
            "serial_bytes_written": 0,
            "rtcm_messages_received": 0,
            "rtcm_bytes_received": 0,
            "nmea_sentences_parsed": 0,
            "queue_high_water_mark": 0,
            "queue_overflow_count": 0,
            "message_process_time": 0,
            "last_stats_reset": time.time()
        }
        
        # 处理器回调
        self.processors = {
            "rtcm": None,
            "nmea": None,
            "gpgga": None
        }
        
        # 启动健康检查线程
        self.health_check_thread = threading.Thread(target=self._buffer_health_check, daemon=True)
        self.health_check_thread.start()
        
        self.logger.info("缓冲区管理器初始化完成")
    
    def register_processor(self, data_type: str, processor: Callable):
        """
        注册数据处理器
        
        参数:
            data_type: 数据类型 ('rtcm', 'nmea', 'gpgga')
            processor: 处理函数，接收数据作为参数
        """
        if data_type in self.processors:
            self.processors[data_type] = processor
            self.logger.debug(f"已注册 {data_type} 处理器")
        else:
            self.logger.error(f"未知的数据类型: {data_type}")
    
    def write_serial_data(self, data: bytes) -> int:
        """
        写入数据到串口缓冲区
        
        参数:
            data: 要写入的数据
            
        返回:
            int: 实际写入的字节数
        """
        bytes_written = self.serial_buffer.write(data)
        self.stats["serial_bytes_written"] += bytes_written
        return bytes_written
    
    def read_serial_data(self, size: int = None) -> bytearray:
        """
        从串口缓冲区读取数据
        
        参数:
            size: 要读取的字节数，如果为None则读取所有可用数据
            
        返回:
            bytearray: 读取的数据
        """
        data = self.serial_buffer.read(size)
        self.stats["serial_bytes_read"] += len(data)
        return data
    
    def add_rtcm_data(self, data: bytes) -> bool:
        """
        添加RTCM数据
        
        参数:
            data: RTCM数据
            
        返回:
            bool: 是否成功添加
        """
        try:
            # 写入RTCM缓冲区 - 仅用于监控和统计，不再作为主要数据源
            # 因为处理后数据不会从缓冲区删除，导致缓冲区持续增长
            bytes_written = self.rtcm_buffer.write(data)
            
            # 更新统计信息
            self.stats["rtcm_messages_received"] += 1
            self.stats["rtcm_bytes_received"] += len(data)
            
            # 添加到消息队列 - 作为主要数据源
            result = self.message_queue.put(("rtcm", data), priority="high")
            
            # 记录RTCM数据缓冲情况
            if bytes_written < len(data):
                self.logger.warning(f"RTCM缓冲区接近满载: 尝试写入{len(data)}字节，实际写入{bytes_written}字节")
                
            return result
        except Exception as e:
            self.logger.error(f"添加RTCM数据时出错: {str(e)}")
            return False
    
    def add_nmea_data(self, data: str) -> bool:
        """
        添加NMEA数据
        
        参数:
            data: NMEA数据
            
        返回:
            bool: 是否成功添加
        """
        try:
            # 追加到NMEA缓冲区
            self.nmea_buffer += data
            
            # 处理NMEA缓冲区，提取完整的NMEA语句
            sentences = self._process_nmea_buffer()
            
            # 如果没有提取到完整语句，直接返回
            if not sentences:
                return True
            
            # 将完整的NMEA语句添加到消息队列
            for sentence in sentences:
                # GPGGA/GNGGA语句使用高优先级
                if sentence.startswith('$GPGGA') or sentence.startswith('$GNGGA'):
                    self.logger.debug(f"添加GGA数据到队列: {sentence}")
                    self.message_queue.put(("gpgga", sentence), priority="high")
                else:
                    self.message_queue.put(("nmea", sentence), priority="normal")
            
            # 更新统计信息
            self.stats["nmea_sentences_parsed"] += len(sentences)
            
            return True
        except Exception as e:
            self.logger.error(f"添加NMEA数据时出错: {str(e)}")
            return False
    
    def _process_nmea_buffer(self) -> List[str]:
        """
        处理NMEA缓冲区，提取完整的NMEA语句
        使用优化的算法提高高频率下的解析效率和准确性
        
        返回:
            List[str]: 提取的完整NMEA语句列表
        """
        import re
        sentences = []
        
        # 使用正则表达式一次性查找所有完整的NMEA语句
        # 格式: $开头 + 2-5个大写字母 + 任意非$*字符 + *校验和(2个十六进制字符)
        nmea_pattern = r'\$[A-Z]{2,5}[^$*]*\*[0-9A-F]{2}'
        
        # 查找所有匹配的NMEA语句
        matches = re.finditer(nmea_pattern, self.nmea_buffer, re.IGNORECASE)
        
        # 记录最后一个匹配的结束位置，用于稍后清理缓冲区
        last_end = 0
        
        # 处理所有匹配的语句
        for match in matches:
            sentence = match.group(0)
            start_pos = match.start()
            end_pos = match.end()
            
            # 更新最后匹配位置
            last_end = max(last_end, end_pos)
            
            # 验证校验和
            if self._validate_nmea_checksum(sentence):
                sentences.append(sentence)
                self.logger.debug(f"提取有效的NMEA语句: {sentence}")
            else:
                self.logger.debug(f"校验和无效的NMEA语句: {sentence}")
        
        # 清理已处理的部分，保留可能不完整的最后部分
        if last_end > 0:
            # 查找最后一个$的位置
            last_dollar = self.nmea_buffer.rfind('$', last_end)
            
            if last_dollar != -1:
                # 保留最后一个$开始的部分，它可能是不完整的语句
                self.nmea_buffer = self.nmea_buffer[last_dollar:]
            else:
                # 如果没有剩余的$，清空缓冲区
                self.nmea_buffer = ""
        elif '$' in self.nmea_buffer:
            # 如果没有完整的语句但有$，保留整个缓冲区等待更多数据
            pass
        else:
            # 如果没有$，清空缓冲区
            self.nmea_buffer = ""
            
        # 如果缓冲区过大，可能是因为积累了太多不完整的数据，进行清理
        if len(self.nmea_buffer) > 8192:  # 8KB
            # 查找最后一个$
            last_dollar = self.nmea_buffer.rfind('$')
            if last_dollar != -1:
                # 只保留最后一个$开始的部分
                self.nmea_buffer = self.nmea_buffer[last_dollar:]
            else:
                # 如果没有$，清空缓冲区
                self.nmea_buffer = ""
                
        return sentences
    
    def _validate_nmea_checksum(self, sentence: str) -> bool:
        """
        验证NMEA语句的校验和
        
        参数:
            sentence: NMEA语句
            
        返回:
            bool: 校验和是否有效
        """
        try:
            # 分离语句和校验和
            if '*' not in sentence:
                return False
            
            # 确保句子以$开头
            if not sentence.startswith('$'):
                return False
                
            # 提取校验和部分
            parts = sentence.split('*')
            if len(parts) != 2:
                return False
                
            message = parts[0]
            checksum = parts[1]
            
            # 确保校验和至少有两个字符
            if len(checksum) < 2:
                return False
            
            # 计算校验和
            calc_checksum = 0
            for c in message[1:]:  # 跳过$符号
                calc_checksum ^= ord(c)
            
            # 比较校验和（不区分大小写）
            expected = format(calc_checksum, '02X')
            actual = checksum[:2].upper()
            
            if expected != actual:
                self.logger.debug(f"校验和不匹配: 期望 {expected}，实际 {actual}，句子: {sentence}")
                
            return expected == actual
            
        except Exception as e:
            self.logger.error(f"校验和验证错误: {str(e)}")
            return False
    
    def process_messages(self, max_count: int = 40) -> int:  # 为20Hz高频率优化，增加默认处理数量
        """
        处理消息队列中的消息
        
        参数:
            max_count: 最大处理消息数
            
        返回:
            int: 实际处理的消息数
        """
        processed = 0
        start_time = time.time()
        
        # 如果RTCM缓冲区使用率超过80%，清理RTCM缓冲区
        # 因为主要数据已经在消息队列中，RTCM缓冲区只用于监控和统计
        rtcm_buffer_usage = self.rtcm_buffer.get_size() / self.rtcm_buffer.get_capacity()
        if rtcm_buffer_usage > 0.8:
            # 清理RTCM缓冲区，保留最近的数据用于监控
            preserve_size = int(self.rtcm_buffer.get_capacity() * 0.2)  # 保留20%的最新数据
            clear_size = self.rtcm_buffer.get_size() - preserve_size
            if clear_size > 0:
                self.rtcm_buffer.read(clear_size)  # 读取并丢弃旧数据
                self.logger.info(f"RTCM缓冲区使用率高: {rtcm_buffer_usage:.1f}%，已清理{clear_size}字节旧数据")
        
        # 处理队列中的消息
        for _ in range(max_count):
            try:
                # 从队列获取消息
                (msg_type, msg_data), priority = self.message_queue.get(block=False)
                
                # 处理消息
                try:
                    if msg_type == "rtcm" and self.processors["rtcm"]:
                        self.processors["rtcm"](msg_data)
                    elif msg_type == "nmea" and self.processors["nmea"]:
                        self.processors["nmea"](msg_data)
                    elif msg_type == "gpgga" and self.processors["gpgga"]:
                        self.logger.debug(f"处理GGA数据: {msg_data}")
                        self.processors["gpgga"](msg_data)
                    
                    processed += 1
                except Exception as e:
                    self.logger.error(f"处理{msg_type}数据时出错: {str(e)}")
                    # 即使处理失败也标记为已处理，避免问题数据重复处理
                    processed += 1
                
            except queue.Empty:
                break
            except Exception as e:
                self.logger.error(f"从队列获取消息时出错: {str(e)}")
        
        # 更新处理时间统计
        if processed > 0:
            self.stats["message_process_time"] = (time.time() - start_time) / processed
        
        # 更新队列高水位标记
        queue_size = self.message_queue.qsize()
        if queue_size > self.stats["queue_high_water_mark"]:
            self.stats["queue_high_water_mark"] = queue_size
        
        return processed
        
    def _buffer_health_check(self):
        """缓冲区健康检查线程"""
        self.logger.info("缓冲区健康检查线程已启动")
        
        while True:
            try:
                # 检查RTCM缓冲区使用率
                rtcm_usage = self.rtcm_buffer.get_size() / self.rtcm_buffer.get_capacity() * 100
                if rtcm_usage > 80:
                    self.logger.warning(f"RTCM缓冲区使用率高: {rtcm_usage:.1f}%，执行清理")
                    # 清理RTCM缓冲区，保留最近的数据用于监控
                    preserve_size = int(self.rtcm_buffer.get_capacity() * 0.2)  # 保留20%的最新数据
                    clear_size = self.rtcm_buffer.get_size() - preserve_size
                    if clear_size > 0:
                        self.rtcm_buffer.read(clear_size)  # 读取并丢弃旧数据
                        self.logger.info(f"RTCM缓冲区已清理{clear_size}字节旧数据")
                
                # 检查消息队列使用率
                queue_usage = self.message_queue.qsize() / self.message_queue.max_size * 100
                if queue_usage > 80:
                    self.logger.warning(f"消息队列使用率高: {queue_usage:.1f}%，增加处理频率")
                    # 处理更多消息
                    processed = 0
                    for _ in range(100):  # 增加一次性处理的消息数量
                        try:
                            # 从队列获取消息
                            (msg_type, msg_data), priority = self.message_queue.get(block=False)
                            
                            # 处理消息
                            try:
                                if msg_type == "rtcm" and self.processors["rtcm"]:
                                    self.processors["rtcm"](msg_data)
                                elif msg_type == "nmea" and self.processors["nmea"]:
                                    self.processors["nmea"](msg_data)
                                elif msg_type == "gpgga" and self.processors["gpgga"]:
                                    self.logger.debug(f"健康检查处理GGA数据: {msg_data}")
                                    self.processors["gpgga"](msg_data)
                                
                                processed += 1
                            except Exception as e:
                                self.logger.error(f"健康检查处理{msg_type}数据时出错: {str(e)}")
                                # 即使处理失败也标记为已处理，避免问题数据重复处理
                                processed += 1
                            
                        except queue.Empty:
                            break
                        except Exception as e:
                            self.logger.error(f"健康检查从队列获取消息时出错: {str(e)}")
                    
                    if processed > 0:
                        self.logger.info(f"健康检查处理了 {processed} 条队列消息")
                
                # 每5秒检查一次
                time.sleep(5)
                
            except Exception as e:
                self.logger.error(f"缓冲区健康检查出错: {str(e)}")
                time.sleep(30)  # 出错后等待30秒再继续
    
    def get_statistics(self) -> Dict:
        """获取缓冲区统计信息"""
        stats = self.stats.copy()
        stats.update({
            "serial_buffer_size": self.serial_buffer.get_size(),
            "serial_buffer_capacity": self.serial_buffer.get_capacity(),
            "rtcm_buffer_size": self.rtcm_buffer.get_size(),
            "rtcm_buffer_capacity": self.rtcm_buffer.get_capacity(),
            "nmea_buffer_size": len(self.nmea_buffer),
            "queue_size": self.message_queue.qsize(),
            "queue_capacity": self.message_queue.max_size,
            "uptime": time.time() - self.stats["last_stats_reset"]
        })
        return stats
    
    def reset_statistics(self):
        """重置统计信息"""
        self.stats = {
            "serial_bytes_read": 0,
            "serial_bytes_written": 0,
            "rtcm_messages_received": 0,
            "rtcm_bytes_received": 0,
            "nmea_sentences_parsed": 0,
            "queue_high_water_mark": 0,
            "queue_overflow_count": 0,
            "message_process_time": 0,
            "last_stats_reset": time.time()
        }
        self.logger.info("缓冲区统计信息已重置")
