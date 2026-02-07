"""
GNSS综合管理器
整合RTK设备管理、卫星监控和资源管理功能
"""
import logging
import time
import os
import threading
import serial
import psutil
# 删除 numpy 导入
from datetime import datetime
from collections import deque
from typing import Dict, Any, List, Optional, Callable


class GNSSManager:
    def __init__(self, device_type="base", serial_instance=None):
        """
        初始化GNSS管理器
        
        Args:
            device_type: 设备类型，'base'表示基站，'rover'表示移动站
            serial_instance: 串口实例
        """
        self.device_type = device_type
        self.serial = serial_instance
        self.logger = logging.getLogger(f"GNSSManager-{device_type}")
        
        # ===== RTK设备状态 =====
        self.reset_interval = 3600 * 8  # 每8小时重置一次
        self.last_reset_time = time.time()
        self.reset_commands = {
            "cold_start": b"$PMTK104*37\r\n",  # 全冷启动命令
            "hot_start": b"$PMTK101*32\r\n",   # 热启动命令
            "system_reset": b"$PMTK000*32\r\n"  # 系统重置命令
        }
        self.reset_strategy = ["hot_start", "cold_start", "system_reset"]
        self.current_reset_index = 0
        self.reset_attempts = 0
        self.max_reset_attempts = 3
        
        # ===== 卫星监控 =====
        self.satellites_history = []
        self.quality_history = []
        self.timestamp_history = []
        self.max_history_size = 20
        self.satellite_stats = {
            "max_satellites": 0,
            "min_satellites": 0,
            "avg_satellites": 0,
            "current_satellites": 0,
            "quality": 0,
            "max_quality": 0,
            "last_quality_high": 0,  # 上次高质量定位的时间
            "trend": "stable",  # 趋势：上升、稳定、下降
            "trend_slope": 0.0,  # 趋势斜率
            "satellite_threshold": 0.7,  # 卫星数量阈值（相对于最大值）
            "status": "normal"  # 状态：正常、警告、临界
        }
        
        # 设置移动站的特定阈值
        if device_type == "rover":
            self.quality_threshold = 4  # RTK固定解或浮点解
            self.min_satellites = 6
        else:
            self.quality_threshold = 2  # 差分定位
            self.min_satellites = 4
        
        # ===== 资源监控 =====
        self.resource_stats = {
            "memory": {"percent": 0, "used": 0, "total": 0, "history": []},
            "cpu": {"percent": 0, "history": []},
            "disk": {"percent": 0, "used": 0, "total": 0},
            "mqtt_inflight_messages": 0,
            "max_inflight_messages": 100
        }
        
        # 资源告警阈值
        self.resource_thresholds = {
            "memory": {"warning": 80, "critical": 90},
            "cpu": {"warning": 80, "critical": 90},
            "disk": {"warning": 80, "critical": 90}
        }
        
        # ===== 串口缓冲区 =====
        self.in_waiting_max = 0
        self.in_waiting_history = []
        self.buffer_check_interval = 60
        self.last_buffer_check = time.time()
        self.buffer_warning_threshold = 0.8
        self.buffer_critical_threshold = 0.9
        
        # ===== 自动检查线程 =====
        self._check_thread = None
        self._stop_event = threading.Event()
        self._check_interval = 300  # 资源检查间隔
        self.last_resource_check = time.time()
        
        # ===== MQTT客户端 =====
        self.mqtt_client = None
        self.mqtt_message_queue = deque(maxlen=1000)
        self.mqtt_publish_rate = 10  # 每秒最大发布消息数
        self.last_publish_time = 0
        
        # ===== 设备命令集 =====
        self.commands = {
            "query_version": b"$PMTK605*31\r\n",  # 查询固件版本
            "query_status": b"$PMTK183*38\r\n",   # 查询状态
            "enable_gga": b"$PMTK314,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0*29\r\n",  # 只输出GGA
            "set_rate_1hz": b"$PMTK220,1000*1F\r\n",  # 设置1Hz输出
            "set_rate_5hz": b"$PMTK220,200*2C\r\n",   # 设置5Hz输出
            "set_rate_10hz": b"$PMTK220,100*2F\r\n",  # 设置10Hz输出
        }
        
        # 添加基站特定命令
        if device_type == "base":
            self.commands.update({
                "set_base_mode": b"$PMTK257,0,0,0*58\r\n",  # 设置为基站模式
                "enable_rtcm_out": b"$PMTK310,1,1,1,1,0*2C\r\n"  # 启用RTCM输出
            })
        
        # 添加移动站特定命令
        elif device_type == "rover":
            self.commands.update({
                "set_rover_mode": b"$PMTK258*13\r\n",  # 设置为移动站模式
                "enable_rtcm_in": b"$PMTK301,1*2D\r\n"  # 启用RTCM输入
            })
    
    def set_serial(self, serial_instance):
        """设置串口实例"""
        self.serial = serial_instance
        self.logger.info(f"串口实例已设置: {serial_instance.port}")
    
    def set_mqtt_client(self, client):
        """设置MQTT客户端"""
        self.mqtt_client = client
        
        # 设置回调函数
        original_on_publish = client.on_publish
        
        def on_publish_wrapper(client, userdata, mid):
            # 减少正在传输的消息数量
            if 'mqtt_inflight_messages' in self.resource_stats:
                self.resource_stats['mqtt_inflight_messages'] -= 1
            # 调用原始回调
            if original_on_publish:
                original_on_publish(client, userdata, mid)
        
        client.on_publish = on_publish_wrapper
        self.logger.info("MQTT客户端已设置")
    
    def send_command(self, command_key):
        """
        向设备发送命令
        
        Args:
            command_key: 命令键名
            
        Returns:
            bool: 是否成功发送命令
        """
        if not self.serial or not self.serial.is_open:
            self.logger.warning(f"串口未连接，无法发送命令: {command_key}")
            return False
        
        if command_key not in self.commands:
            self.logger.warning(f"未知命令: {command_key}")
            return False
        
        try:
            cmd = self.commands[command_key]
            self.serial.write(cmd)
            self.logger.debug(f"已发送命令: {command_key}")
            return True
        except Exception as e:
            self.logger.error(f"发送命令时出错: {str(e)}")
            return False
    
    def reset_device(self, reset_type=None):
        """
        重置RTK设备
        
        Args:
            reset_type: 重置类型，如果为None则使用策略
        
        Returns:
            bool: 是否成功发送重置命令
        """
        if not self.serial or not self.serial.is_open:
            self.logger.warning("串口未连接，无法重置设备")
            return False
        
        try:
            # 确定要使用的重置命令
            if reset_type and reset_type in self.reset_commands:
                reset_cmd = self.reset_commands[reset_type]
                self.logger.info(f"执行指定的重置类型: {reset_type}")
            else:
                # 使用重置策略
                reset_type = self.reset_strategy[self.current_reset_index]
                reset_cmd = self.reset_commands[reset_type]
                self.logger.info(f"执行策略重置类型: {reset_type} (尝试 {self.reset_attempts + 1}/{self.max_reset_attempts})")
                
                # 更新索引
                self.reset_attempts += 1
                if self.reset_attempts >= self.max_reset_attempts:
                    self.reset_attempts = 0
                    self.current_reset_index = (self.current_reset_index + 1) % len(self.reset_strategy)
            
            # 发送重置命令
            self.serial.write(reset_cmd)
            self.last_reset_time = time.time()
            
            # 等待设备重启
            time.sleep(2)
            
            # 清空接收缓冲区
            if self.serial.in_waiting:
                _ = self.serial.read(self.serial.in_waiting)
            
            # 重新配置设备
            self._reconfigure_after_reset()
            
            return True
            
        except Exception as e:
            self.logger.error(f"重置设备时出错: {str(e)}")
            return False
    
    def _reconfigure_after_reset(self):
        """重置后重新配置设备"""
        try:
            time.sleep(2)  # 等待设备稳定
            
            # 发送基本配置命令
            self.send_command("set_rate_1hz")  # 先设置为1Hz以确保稳定
            time.sleep(0.5)
            
            # 根据设备类型发送特定配置
            if self.device_type == "base":
                self.send_command("set_base_mode")
                time.sleep(0.5)
                self.send_command("enable_rtcm_out")
            elif self.device_type == "rover":
                self.send_command("set_rover_mode")
                time.sleep(0.5)
                self.send_command("enable_rtcm_in")
            
            time.sleep(0.5)
            self.send_command("enable_gga")  # 确保输出GGA
            
            # 设置为期望的输出率
            time.sleep(0.5)
            self.send_command("set_rate_5hz")
            
            self.logger.info("设备已重新配置")
        
        except Exception as e:
            self.logger.error(f"重新配置设备时出错: {str(e)}")
    
    def update_satellite_info(self, satellites, quality):
        """
        更新卫星信息
        
        Args:
            satellites: 卫星数量
            quality: 定位质量
            
        Returns:
            Dict: 更新后的卫星统计信息
        """
        current_time = time.time()
        
        # 更新历史数据
        self.satellites_history.append(satellites)
        self.quality_history.append(quality)
        self.timestamp_history.append(current_time)
        
        # 限制历史大小
        if len(self.satellites_history) > self.max_history_size:
            self.satellites_history.pop(0)
            self.quality_history.pop(0)
            self.timestamp_history.pop(0)
        
        # 更新当前值
        self.satellite_stats["current_satellites"] = satellites
        self.satellite_stats["quality"] = quality
        
        # 更新最大值
        if satellites > self.satellite_stats["max_satellites"]:
            self.satellite_stats["max_satellites"] = satellites
        
        # 更新最小值（非零）
        if satellites > 0 and (self.satellite_stats["min_satellites"] == 0 or 
                              satellites < self.satellite_stats["min_satellites"]):
            self.satellite_stats["min_satellites"] = satellites
        
        # 更新平均值
        if self.satellites_history:
            self.satellite_stats["avg_satellites"] = sum(self.satellites_history) / len(self.satellites_history)
        
        # 更新最大质量
        if quality > self.satellite_stats["max_quality"]:
            self.satellite_stats["max_quality"] = quality
        
        # 更新良好质量定位时间
        if quality >= self.quality_threshold:
            self.satellite_stats["last_quality_high"] = current_time
        
        # 分析趋势
        self._analyze_satellite_trend()
        
        # 分析状态
        self._analyze_satellite_status()
        
        # 检查是否需要重置
        if self.should_reset():
            self.reset_device()
        
        return self.satellite_stats
    
    # 添加新的辅助函数，用于计算线性回归斜率
    def _calculate_slope(self, y_values):
        """计算线性回归的斜率，替代numpy的polyfit"""
        n = len(y_values)
        if n <= 1:
            return 0
        
        x_values = list(range(n))
        x_mean = sum(x_values) / n
        y_mean = sum(y_values) / n
        
        numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
        denominator = sum((x - x_mean) ** 2 for x in x_values)
        
        # 避免除零错误
        if denominator == 0:
            return 0
        
        return numerator / denominator

    def _analyze_satellite_trend(self):
        """分析卫星数量趋势"""
        if len(self.satellites_history) < 3:
            self.satellite_stats["trend"] = "stable"
            self.satellite_stats["trend_slope"] = 0.0
            return
        
        recent_satellites = self.satellites_history[-10:]
        
        # 使用标准库计算斜率，替代numpy的polyfit
        slope = self._calculate_slope(recent_satellites)
        self.satellite_stats["trend_slope"] = slope
        
        # 判断趋势
        if slope > 0.1:
            self.satellite_stats["trend"] = "rising"
        elif slope < -0.1:
            self.satellite_stats["trend"] = "falling"
        else:
            self.satellite_stats["trend"] = "stable"
    
    def _analyze_satellite_status(self):
        """分析卫星状态"""
        # 计算相对于最大值的百分比
        if self.satellite_stats["max_satellites"] > 0:
            relative_sat = self.satellite_stats["current_satellites"] / self.satellite_stats["max_satellites"]
        else:
            relative_sat = 0
        
        # 基站的状态分析
        if self.device_type == "base":
            # 卫星数量低于绝对最小值
            if self.satellite_stats["current_satellites"] < self.min_satellites:
                self.satellite_stats["status"] = "critical"
                self.logger.warning(f"卫星数量低于最小值: {self.satellite_stats['current_satellites']} < {self.min_satellites}")
                return
            
            # 卫星数量低于相对阈值
            if relative_sat < 0.5:  # 临界阈值
                self.satellite_stats["status"] = "critical"
                self.logger.warning(f"卫星数量低于临界阈值: {self.satellite_stats['current_satellites']}/{self.satellite_stats['max_satellites']} = {relative_sat:.2f}")
            elif relative_sat < 0.7:  # 警告阈值
                self.satellite_stats["status"] = "warning"
                self.logger.info(f"卫星数量低于警告阈值: {self.satellite_stats['current_satellites']}/{self.satellite_stats['max_satellites']} = {relative_sat:.2f}")
            else:
                self.satellite_stats["status"] = "normal"
        
        # 移动站的状态分析
        elif self.device_type == "rover":
            current_time = time.time()
            quality_loss_time = current_time - self.satellite_stats["last_quality_high"]
            
            # 如果已经有过高质量定位，但现在丢失
            if (self.satellite_stats["last_quality_high"] > 0 and 
                self.satellite_stats["quality"] < self.quality_threshold):
                
                if quality_loss_time > 10:  # 10秒无差分定位
                    self.satellite_stats["status"] = "critical"
                    self.logger.warning(f"差分定位丢失: {quality_loss_time:.1f}秒, 当前质量: {self.satellite_stats['quality']}")
                else:
                    self.satellite_stats["status"] = "warning"
                    self.logger.info(f"差分定位暂时丢失: {quality_loss_time:.1f}秒, 当前质量: {self.satellite_stats['quality']}")
            else:
                self.satellite_stats["status"] = "normal"
    
    def check_serial_buffer(self):
        """
        检查串口缓冲区状态
        
        Returns:
            Dict: 缓冲区状态信息
        """
        if not self.serial or not self.serial.is_open:
            return {"status": "error", "message": "串口未连接"}
        
        try:
            # 获取当前输入缓冲区大小
            in_waiting = self.serial.in_waiting
            
            # 更新最大值
            if in_waiting > self.in_waiting_max:
                self.in_waiting_max = in_waiting
            
            # 添加到历史记录
            self.in_waiting_history.append(in_waiting)
            if len(self.in_waiting_history) > 10:  # 保留10条记录
                self.in_waiting_history.pop(0)
            
            # 计算缓冲区使用率
            buffer_size = getattr(self.serial, 'in_buffer_size', 4096)  # 默认假设4K
            usage_ratio = in_waiting / buffer_size
            
            # 缓冲区状态信息
            buffer_status = {
                "in_waiting": in_waiting,
                "in_waiting_max": self.in_waiting_max,
                "usage_ratio": usage_ratio,
                "buffer_size": buffer_size,
                "status": "normal"
            }
            
            # 检查是否需要清理
            if usage_ratio >= self.buffer_critical_threshold:
                buffer_status["status"] = "critical"
                self.logger.warning(f"串口缓冲区使用率达到临界值: {usage_ratio:.2%}, 清理缓冲区")
                # 清理缓冲区
                _ = self.serial.read(in_waiting)
                buffer_status["cleared"] = True
            elif usage_ratio >= self.buffer_warning_threshold:
                buffer_status["status"] = "warning"
                self.logger.info(f"串口缓冲区使用率较高: {usage_ratio:.2%}")
            
            # 更新检查时间
            self.last_buffer_check = time.time()
            
            return buffer_status
            
        except Exception as e:
            self.logger.error(f"检查缓冲区时出错: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    def check_resources(self):
        """
        检查系统资源使用情况
            
        Returns:
            Dict: 资源使用情况
        """
        try:
            # 内存使用
            memory = psutil.virtual_memory()
            self.resource_stats["memory"]["percent"] = memory.percent
            self.resource_stats["memory"]["used"] = memory.used
            self.resource_stats["memory"]["total"] = memory.total
            self.resource_stats["memory"]["history"].append(memory.percent)
            
            # 限制历史记录长度
            if len(self.resource_stats["memory"]["history"]) > 10:
                self.resource_stats["memory"]["history"] = self.resource_stats["memory"]["history"][-10:]
            
            # CPU使用
            cpu_percent = psutil.cpu_percent(interval=0.1)
            self.resource_stats["cpu"]["percent"] = cpu_percent
            self.resource_stats["cpu"]["history"].append(cpu_percent)
            
            # 限制历史记录长度
            if len(self.resource_stats["cpu"]["history"]) > 10:
                self.resource_stats["cpu"]["history"] = self.resource_stats["cpu"]["history"][-10:]
            
            # 磁盘使用
            try:
                disk = psutil.disk_usage('/')
                self.resource_stats["disk"]["percent"] = disk.percent
                self.resource_stats["disk"]["used"] = disk.used
                self.resource_stats["disk"]["total"] = disk.total
            except Exception as disk_error:
                self.logger.error(f"获取磁盘信息时出错: {str(disk_error)}")
                
            # 检查资源阈值
            self._check_resource_thresholds()
            
            # 更新检查时间
            self.last_resource_check = time.time()
            
            return self.resource_stats
                
        except Exception as e:
            self.logger.error(f"检查资源时出错: {str(e)}")
            return {"error": str(e)}
    
    def _check_resource_thresholds(self):
        """检查资源使用是否超过阈值"""
        # 检查内存
        if self.resource_stats["memory"]["percent"] >= self.resource_thresholds["memory"]["critical"]:
            self.logger.critical(f"内存使用率达到临界值: {self.resource_stats['memory']['percent']}%")
            self._perform_garbage_collection()
        elif self.resource_stats["memory"]["percent"] >= self.resource_thresholds["memory"]["warning"]:
            self.logger.warning(f"内存使用率较高: {self.resource_stats['memory']['percent']}%")
        
        # 检查CPU
        if self.resource_stats["cpu"]["percent"] >= self.resource_thresholds["cpu"]["critical"]:
            self.logger.critical(f"CPU使用率达到临界值: {self.resource_stats['cpu']['percent']}%")
        elif self.resource_stats["cpu"]["percent"] >= self.resource_thresholds["cpu"]["warning"]:
            self.logger.warning(f"CPU使用率较高: {self.resource_stats['cpu']['percent']}%")
        
        # 检查磁盘
        if self.resource_stats["disk"]["percent"] >= self.resource_thresholds["disk"]["critical"]:
            self.logger.critical(f"磁盘使用率达到临界值: {self.resource_stats['disk']['percent']}%")
        elif self.resource_stats["disk"]["percent"] >= self.resource_thresholds["disk"]["warning"]:
            self.logger.warning(f"磁盘使用率较高: {self.resource_stats['disk']['percent']}%")
                
        # 检查MQTT消息队列
        if self.resource_stats["mqtt_inflight_messages"] >= self.resource_stats["max_inflight_messages"]:
            self.logger.warning(f"MQTT飞行中消息数量达到最大值: {self.resource_stats['mqtt_inflight_messages']}")
    
    def _perform_garbage_collection(self):
        """执行垃圾回收"""
        try:
            import gc
            gc.collect()
            self.logger.info("已执行垃圾回收")
        except Exception as e:
            self.logger.error(f"执行垃圾回收时出错: {str(e)}")
    
    def add_mqtt_message(self, topic, payload, qos=0, retain=False):
        """
        添加MQTT消息到队列
        
        Args:
            topic: 主题
            payload: 消息内容
            qos: 服务质量
            retain: 是否保留消息
        """
        if not self.mqtt_client:
            self.logger.warning("MQTT客户端未设置，无法发送消息")
            return False
        
        try:
            # 添加消息到队列
            message = {
                "topic": topic,
                "payload": payload,
                "qos": qos,
                "retain": retain,
                "timestamp": time.time()
            }
            self.mqtt_message_queue.append(message)
            
            # 处理队列
            self._process_mqtt_queue()
                
            return True
        except Exception as e:
            self.logger.error(f"添加MQTT消息到队列时出错: {str(e)}")
            return False
    
    def _process_mqtt_queue(self):
        """处理MQTT消息队列"""
        if not self.mqtt_client:
            return
        
        # 检查是否可以发布消息
        current_time = time.time()
        time_since_last_publish = current_time - self.last_publish_time
        
        # 控制发布速率
        if time_since_last_publish < (1.0 / self.mqtt_publish_rate):
            return
        
        # 检查飞行中的消息数量
        if self.resource_stats["mqtt_inflight_messages"] >= self.resource_stats["max_inflight_messages"]:
            return
        
        # 从队列中取出消息并发布
        try:
            if self.mqtt_message_queue:
                message = self.mqtt_message_queue.popleft()
                self.mqtt_client.publish(
                    message["topic"],
                    message["payload"],
                    qos=message["qos"],
                    retain=message["retain"]
                )
                self.resource_stats["mqtt_inflight_messages"] += 1
                self.last_publish_time = current_time
        except Exception as e:
            self.logger.error(f"处理MQTT消息队列时出错: {str(e)}")
    
    def should_reset(self):
        """
        检查是否应该重置设备
        
        Returns:
            bool: 是否应该重置
        """
        current_time = time.time()
        
        # 定期重置
        if current_time - self.last_reset_time > self.reset_interval:
            self.logger.info(f"设备运行时间达到重置间隔: {(current_time - self.last_reset_time) / 3600:.2f}小时")
            return True
        
        # 基站的重置策略 - 基于卫星数量下降
        if self.device_type == "base" and (self.satellite_stats["trend"] == "falling" and 
            self.satellite_stats["max_satellites"] > 0 and 
            self.satellite_stats["current_satellites"] < 
            self.satellite_stats["max_satellites"] * self.satellite_stats["satellite_threshold"]):
            
            self.logger.warning(
                f"卫星数量显著下降: {self.satellite_stats['current_satellites']}/"
                f"{self.satellite_stats['max_satellites']}")
            return True
        
        # 移动站的重置策略 - 基于差分定位时间
        if self.device_type == "rover" and self.satellite_stats["last_quality_high"] > 0:
            quality_loss_time = current_time - self.satellite_stats["last_quality_high"]
            # 如果10秒未达到差分定位，则执行重置
            if quality_loss_time > 10 and self.satellite_stats["quality"] < self.quality_threshold:
                self.logger.warning(f"差分定位丢失时间超过10秒: {quality_loss_time:.1f}秒，执行重置")
                return True
        
        # 状态为临界（仅对基站）
        if self.device_type == "base" and self.satellite_stats["status"] == "critical":
            self.logger.warning("卫星状态临界，需要重置")
            return True
        
        return False
    
    def start_monitoring(self):
        """启动监控线程"""
        if self._check_thread and self._check_thread.is_alive():
            self.logger.info("监控线程已在运行")
            return
        
        self._stop_event.clear()
        
        def monitor_loop():
            while not self._stop_event.is_set():
                try:
                    current_time = time.time()
                    
                    # 检查串口缓冲区
                    if current_time - self.last_buffer_check >= self.buffer_check_interval:
                        if self.serial and self.serial.is_open:
                            self.check_serial_buffer()
                        self.last_buffer_check = current_time
                    
                    # 检查系统资源
                    if current_time - self.last_resource_check >= self._check_interval:
                        self.check_resources()
                        self.last_resource_check = current_time
                    
                    # 处理MQTT消息队列
                    if self.mqtt_client and hasattr(self.mqtt_client, 'is_connected') and self.mqtt_client.is_connected():
                        self._process_mqtt_queue()
                    
                    time.sleep(1)
                    
                except Exception as e:
                    self.logger.error(f"监控循环出错: {str(e)}")
                    time.sleep(5)
        
        self._check_thread = threading.Thread(target=monitor_loop, daemon=True)
        self._check_thread.start()
        self.logger.info("已启动设备监控线程")
    
    def stop_monitoring(self):
        """停止监控线程"""
        if not self._check_thread or not self._check_thread.is_alive():
            return
        
        self._stop_event.set()
        self._check_thread.join(timeout=5)
        self.logger.info("已停止设备监控线程")
    
    def get_status_report(self):
        """
        获取状态报告
        
        Returns:
            Dict: 状态报告
        """
        return {
            "device_type": self.device_type,
            "satellite_stats": self.satellite_stats,
            "resource_stats": self.resource_stats,
            "buffer_stats": {
                "in_waiting_max": self.in_waiting_max,
                "in_waiting_history": self.in_waiting_history
            },
            "mqtt_stats": {
                "inflight_messages": self.resource_stats["mqtt_inflight_messages"],
                "queue_size": len(self.mqtt_message_queue)
            }
        }
    
    def __del__(self):
        """析构函数，确保停止线程"""
        self.stop_monitoring() 

