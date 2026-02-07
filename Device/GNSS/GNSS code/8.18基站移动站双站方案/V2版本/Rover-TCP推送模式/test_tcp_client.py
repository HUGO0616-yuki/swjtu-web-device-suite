#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TCP客户端测试工具
用于连接到TCP服务器并接收高频定位数据
支持数据记录、统计分析和可视化
支持服务器推送模式和客户端拉取模式
"""
import socket
import json
import time
import argparse
import logging
import os
import csv
import threading
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
from pathlib import Path

def setup_logger(log_file=None):
    """设置日志记录器"""
    logger = logging.getLogger("TCPClient")
    logger.setLevel(logging.INFO)
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # 文件处理器
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    return logger

class TCPClient:
    """TCP客户端"""
    def __init__(self, host, port, log_file=None, csv_file=None, visualize=False, plot_interval=5):
        """
        初始化TCP客户端
        
        参数:
            host: str, 服务器地址
            port: int, 服务器端口
            log_file: str, 日志文件路径
            csv_file: str, CSV文件路径
            visualize: bool, 是否启用实时可视化
            plot_interval: int, 更新可视化图表的间隔（秒）
        """
        self.host = host
        self.port = port
        self.sock = None
        self.connected = False
        self.running = False
        self.visualize = visualize
        self.plot_interval = plot_interval
        
        # 连接模式
        self.push_mode = False  # 默认为拉取模式，连接后根据服务器欢迎消息确定
        self.push_interval = 0.05  # 默认推送间隔(秒)
        self.push_batch_size = 5  # 默认推送批量大小
        
        # 日志
        self.logger = setup_logger(log_file)
        
        # CSV文件
        self.csv_file = csv_file
        self.csv_writer = None
        self.csv_file_handle = None
        
        # 可视化相关
        self.fig = None
        self.axes = None
        self.trajectory_data = {
            'lats': [],
            'lons': [],
            'alts': [],
            'times': [],
            'is_smoothed': []
        }
        self.max_points = 1000  # 最大存储点数
        
        # 统计信息
        self.stats = {
            "messages_received": 0,
            "points_received": 0,
            "start_time": None,
            "last_timestamp": None,
            "last_point_time": None,
            "min_interval": float('inf'),
            "max_interval": 0,
            "total_interval": 0,
            "interval_count": 0,
            "smoothed_count": 0,
            "quality_counts": {0: 0, 1: 0, 2: 0, 4: 0, 5: 0},  # 各类定位质量的计数
            "satellite_stats": {"min": float('inf'), "max": 0, "total": 0, "count": 0}  # 卫星数量统计
        }
    
    def connect(self):
        """连接到服务器"""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5)  # 设置超时
            
            # 尝试连接
            self.logger.info(f"尝试连接到 {self.host}:{self.port}...")
            self.sock.connect((self.host, self.port))
            self.connected = True
            self.logger.info(f"已成功连接到 {self.host}:{self.port}")
            return True
        except socket.timeout:
            self.logger.error(f"连接到 {self.host}:{self.port} 超时")
            self.connected = False
            return False
        except ConnectionRefusedError:
            self.logger.error(f"连接被拒绝: {self.host}:{self.port}")
            self.connected = False
            return False
        except Exception as e:
            self.logger.error(f"连接失败: {str(e)}")
            self.connected = False
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.sock:
            try:
                self.sock.close()
            except:
                pass
            finally:
                self.sock = None
                self.connected = False
                self.logger.info("已断开连接")
    
    def setup_csv(self):
        """设置CSV文件"""
        if self.csv_file:
            try:
                # 确保目录存在
                csv_dir = os.path.dirname(self.csv_file)
                if csv_dir and not os.path.exists(csv_dir):
                    os.makedirs(csv_dir)
                
                # 打开CSV文件
                is_new_file = not os.path.exists(self.csv_file)
                self.csv_file_handle = open(self.csv_file, 'a', newline='')
                self.csv_writer = csv.writer(self.csv_file_handle)
                
                # 如果是新文件，写入表头
                if is_new_file:
                    self.csv_writer.writerow([
                        "timestamp", "latitude", "longitude", "altitude", 
                        "quality", "satellites", "hdop", "is_smoothed", 
                        "plane_accuracy_mm", "height_accuracy_mm"
                    ])
                
                self.logger.info(f"CSV文件已设置: {self.csv_file}")
                return True
            except Exception as e:
                self.logger.error(f"设置CSV文件失败: {str(e)}")
                if self.csv_file_handle:
                    self.csv_file_handle.close()
                    self.csv_file_handle = None
                self.csv_writer = None
                return False
        return True
    
    def close_csv(self):
        """关闭CSV文件"""
        if self.csv_file_handle:
            self.csv_file_handle.close()
            self.csv_file_handle = None
            self.csv_writer = None
    
    def setup_visualization(self):
        """设置可视化"""
        if not self.visualize:
            return True
            
        try:
            # 创建图形和子图
            plt.ion()  # 开启交互模式
            self.fig, self.axes = plt.subplots(2, 2, figsize=(12, 8))
            self.fig.canvas.manager.set_window_title(f"TCP客户端 - {self.host}:{self.port}")
            
            # 配置子图
            self.axes[0, 0].set_title("轨迹")
            self.axes[0, 0].set_xlabel("经度")
            self.axes[0, 0].set_ylabel("纬度")
            self.axes[0, 0].grid(True)
            
            self.axes[0, 1].set_title("高度变化")
            self.axes[0, 1].set_xlabel("时间")
            self.axes[0, 1].set_ylabel("高度 (m)")
            self.axes[0, 1].grid(True)
            
            self.axes[1, 0].set_title("定位质量分布")
            self.axes[1, 0].set_xlabel("定位质量")
            self.axes[1, 0].set_ylabel("数量")
            self.axes[1, 0].grid(True)
            
            self.axes[1, 1].set_title("接收速率")
            self.axes[1, 1].set_xlabel("时间 (s)")
            self.axes[1, 1].set_ylabel("点/秒")
            self.axes[1, 1].grid(True)
            
            # 调整布局
            plt.tight_layout()
            plt.show(block=False)
            
            return True
        except Exception as e:
            self.logger.error(f"设置可视化失败: {str(e)}")
            self.visualize = False
            return False
    
    def update_visualization(self):
        """更新可视化图表"""
        if not self.visualize or not self.fig or not plt.fignum_exists(self.fig.number):
            return
            
        try:
            # 清除图表
            for ax in self.axes.flat:
                ax.clear()
                
            # 1. 轨迹图
            lats = self.trajectory_data['lats']
            lons = self.trajectory_data['lons']
            is_smoothed = self.trajectory_data['is_smoothed']
            
            if lats and lons:
                # 分离平滑和非平滑点
                smoothed_indices = [i for i, smooth in enumerate(is_smoothed) if smooth]
                raw_indices = [i for i, smooth in enumerate(is_smoothed) if not smooth]
                
                # 绘制轨迹
                if raw_indices:
                    self.axes[0, 0].scatter(
                        [lons[i] for i in raw_indices], 
                        [lats[i] for i in raw_indices], 
                        c='blue', s=10, alpha=0.7, label='原始'
                    )
                if smoothed_indices:
                    self.axes[0, 0].scatter(
                        [lons[i] for i in smoothed_indices], 
                        [lats[i] for i in smoothed_indices], 
                        c='red', s=10, alpha=0.7, label='平滑'
                    )
                
                # 绘制最新点
                if lats and lons:
                    self.axes[0, 0].scatter(lons[-1], lats[-1], c='green', s=50, marker='*', label='当前')
                
                self.axes[0, 0].legend()
                
            self.axes[0, 0].set_title("轨迹")
            self.axes[0, 0].set_xlabel("经度")
            self.axes[0, 0].set_ylabel("纬度")
            self.axes[0, 0].grid(True)
            
            # 2. 高度变化图
            alts = self.trajectory_data['alts']
            times = self.trajectory_data['times']
            
            if alts and times:
                # 计算相对时间（秒）
                rel_times = [(t - times[0]).total_seconds() for t in times]
                
                # 绘制高度变化
                self.axes[0, 1].plot(rel_times, alts, 'b-')
                
                # 标记平滑点
                if smoothed_indices:
                    self.axes[0, 1].scatter(
                        [rel_times[i] for i in smoothed_indices],
                        [alts[i] for i in smoothed_indices],
                        c='red', s=20, alpha=0.7
                    )
            
            self.axes[0, 1].set_title("高度变化")
            self.axes[0, 1].set_xlabel("时间 (s)")
            self.axes[0, 1].set_ylabel("高度 (m)")
            self.axes[0, 1].grid(True)
            
            # 3. 定位质量分布
            quality_counts = self.stats["quality_counts"]
            qualities = sorted(quality_counts.keys())
            counts = [quality_counts[q] for q in qualities]
            
            quality_labels = {
                0: "无定位",
                1: "单点定位",
                2: "差分定位",
                4: "RTK固定解",
                5: "RTK浮点解"
            }
            
            labels = [quality_labels.get(q, f"未知({q})") for q in qualities]
            
            self.axes[1, 0].bar(labels, counts)
            self.axes[1, 0].set_title("定位质量分布")
            self.axes[1, 0].set_ylabel("数量")
            
            # 4. 接收速率
            elapsed = time.time() - self.stats["start_time"] if self.stats["start_time"] else 0
            if elapsed > 0:
                rate = self.stats["points_received"] / elapsed
                
                # 添加当前速率到图表
                self.axes[1, 1].scatter(elapsed, rate, c='blue', s=10)
                
                # 绘制平均速率线
                self.axes[1, 1].axhline(y=rate, color='r', linestyle='--', alpha=0.5)
                self.axes[1, 1].text(0, rate, f"{rate:.1f} 点/秒", color='red')
            
            self.axes[1, 1].set_title("接收速率")
            self.axes[1, 1].set_xlabel("时间 (s)")
            self.axes[1, 1].set_ylabel("点/秒")
            self.axes[1, 1].grid(True)
            
            # 调整布局并更新图表
            plt.tight_layout()
            self.fig.canvas.draw_idle()
            self.fig.canvas.flush_events()
            
        except Exception as e:
            self.logger.error(f"更新可视化失败: {str(e)}")
    
    def start_visualization_thread(self):
        """启动可视化更新线程"""
        if not self.visualize:
            return None
            
        def visualization_thread():
            while self.running:
                self.update_visualization()
                time.sleep(self.plot_interval)
        
        thread = threading.Thread(target=visualization_thread, daemon=True)
        thread.name = "VisualizationThread"
        thread.start()
        return thread
    
    def write_to_csv(self, point):
        """
        写入数据点到CSV文件
        
        参数:
            point: Dict, 数据点
        """
        if self.csv_writer:
            try:
                self.csv_writer.writerow([
                    point.get('timestamp', ''),
                    point.get('latitude', 0),
                    point.get('longitude', 0),
                    point.get('altitude', 0),
                    point.get('quality', 0),
                    point.get('satellites', 0),
                    point.get('hdop', 0),
                    point.get('is_smoothed', False),
                    point.get('plane_accuracy_mm', 0),
                    point.get('height_accuracy_mm', 0)
                ])
                self.csv_file_handle.flush()
            except Exception as e:
                self.logger.error(f"写入CSV文件失败: {str(e)}")
    
    def update_stats(self, point):
        """
        更新统计信息
        
        参数:
            point: Dict, 数据点
        """
        # 更新平滑点计数
        if point.get('is_smoothed', False):
            self.stats["smoothed_count"] += 1
        
        # 更新时间间隔统计
        if self.stats["last_point_time"] is not None:
            current_time = time.time()
            interval = current_time - self.stats["last_point_time"]
            
            self.stats["min_interval"] = min(self.stats["min_interval"], interval)
            self.stats["max_interval"] = max(self.stats["max_interval"], interval)
            self.stats["total_interval"] += interval
            self.stats["interval_count"] += 1
            
        self.stats["last_point_time"] = time.time()
        self.stats["last_timestamp"] = point.get('timestamp', None)
        
        # 更新定位质量统计
        quality = point.get('quality', 0)
        if quality not in self.stats["quality_counts"]:
            self.stats["quality_counts"][quality] = 0
        self.stats["quality_counts"][quality] += 1
        
        # 更新卫星数量统计
        satellites = point.get('satellites', 0)
        if satellites > 0:
            self.stats["satellite_stats"]["min"] = min(self.stats["satellite_stats"]["min"], satellites)
            self.stats["satellite_stats"]["max"] = max(self.stats["satellite_stats"]["max"], satellites)
            self.stats["satellite_stats"]["total"] += satellites
            self.stats["satellite_stats"]["count"] += 1
        
        # 更新可视化数据
        if self.visualize:
            # 解析时间戳
            timestamp_str = point.get('timestamp', '')
            try:
                timestamp = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S.%f")
            except:
                timestamp = datetime.now()
            
            # 添加数据点
            self.trajectory_data['lats'].append(point.get('latitude', 0))
            self.trajectory_data['lons'].append(point.get('longitude', 0))
            self.trajectory_data['alts'].append(point.get('altitude', 0))
            self.trajectory_data['times'].append(timestamp)
            self.trajectory_data['is_smoothed'].append(point.get('is_smoothed', False))
            
            # 限制数据点数量
            if len(self.trajectory_data['lats']) > self.max_points:
                for key in self.trajectory_data:
                    self.trajectory_data[key] = self.trajectory_data[key][-self.max_points:]
    
    def print_stats(self):
        """打印统计信息"""
        if self.stats["start_time"] is None:
            return
        
        elapsed = time.time() - self.stats["start_time"]
        if elapsed <= 0:
            return
        
        # 计算接收速率
        rate = self.stats["points_received"] / elapsed
        
        # 计算平均间隔
        avg_interval = 0
        if self.stats["interval_count"] > 0:
            avg_interval = self.stats["total_interval"] / self.stats["interval_count"]
        
        # 计算平滑率
        smoothed_ratio = 0
        if self.stats["points_received"] > 0:
            smoothed_ratio = self.stats["smoothed_count"] / self.stats["points_received"] * 100
        
        # 计算平均卫星数量
        avg_satellites = 0
        if self.stats["satellite_stats"]["count"] > 0:
            avg_satellites = self.stats["satellite_stats"]["total"] / self.stats["satellite_stats"]["count"]
        
        self.logger.info(f"统计信息:")
        self.logger.info(f"  运行时间: {elapsed:.2f} 秒")
        self.logger.info(f"  接收消息: {self.stats['messages_received']} 条")
        self.logger.info(f"  接收数据点: {self.stats['points_received']} 个")
        self.logger.info(f"  接收速率: {rate:.2f} 点/秒")
        self.logger.info(f"  平滑数据点: {self.stats['smoothed_count']} 个 ({smoothed_ratio:.1f}%)")
        self.logger.info(f"  最小间隔: {self.stats['min_interval']*1000:.2f} 毫秒")
        self.logger.info(f"  最大间隔: {self.stats['max_interval']*1000:.2f} 毫秒")
        self.logger.info(f"  平均间隔: {avg_interval*1000:.2f} 毫秒")
        
        # 打印卫星统计
        if self.stats["satellite_stats"]["count"] > 0:
            self.logger.info(f"  卫星数量: 最小 {self.stats['satellite_stats']['min']}, "
                             f"最大 {self.stats['satellite_stats']['max']}, "
                             f"平均 {avg_satellites:.1f}")
        
        # 打印定位质量分布
        quality_counts = self.stats["quality_counts"]
        if quality_counts:
            quality_labels = {
                0: "无定位",
                1: "单点定位",
                2: "差分定位",
                4: "RTK固定解",
                5: "RTK浮点解"
            }
            quality_info = ", ".join([f"{quality_labels.get(q, f'未知({q})')}: {count}" 
                                     for q, count in quality_counts.items() if count > 0])
            self.logger.info(f"  定位质量分布: {quality_info}")
    
    def configure_push_mode(self, push_interval=None, push_batch_size=None):
        """
        配置推送模式参数
        
        参数:
            push_interval: float, 推送间隔(秒)
            push_batch_size: int, 每次推送的数据点数量
            
        返回:
            bool: 配置是否成功
        """
        if not self.push_mode:
            self.logger.warning("服务器不在推送模式下，无法配置推送参数")
            return False
            
        if not self.connected or not self.sock:
            self.logger.error("未连接到服务器，无法配置推送参数")
            return False
            
        try:
            # 创建配置请求
            config_request = {
                "type": "config_push",
                "client_info": {
                    "id": id(self),
                    "time": time.time()
                }
            }
            
            # 添加要配置的参数
            if push_interval is not None:
                config_request["push_interval"] = push_interval
                
            if push_batch_size is not None:
                config_request["push_batch_size"] = push_batch_size
            
            # 发送配置请求
            request_data = json.dumps(config_request).encode('utf-8') + b'\n'
            self.sock.sendall(request_data)
            self.logger.info(f"已发送推送模式配置请求: 间隔={push_interval}秒, 批量大小={push_batch_size}")
            return True
            
        except Exception as e:
            self.logger.error(f"发送配置请求失败: {str(e)}")
            return False
    
    def start_data_request_thread(self):
        """
        启动数据请求线程
        定期向服务器请求数据（仅在拉取模式下使用）
        
        返回:
            Thread: 请求线程
        """
        def request_thread():
            # 数据请求间隔(秒)，50ms对应约20Hz
            request_interval = 0.050
            
            # 每次请求的数据点数量
            batch_size = 5
            
            # 心跳间隔(秒)
            heartbeat_interval = 5
            last_heartbeat_time = time.time()
            
            while self.running:
                try:
                    current_time = time.time()
                    
                    # 根据连接模式决定是否发送数据请求
                    if not self.push_mode:
                        # 拉取模式：主动请求数据
                        self.request_data(batch_size)
                    
                    # 无论哪种模式，都定期发送心跳
                    if current_time - last_heartbeat_time >= heartbeat_interval:
                        self.send_heartbeat()
                        last_heartbeat_time = current_time
                    
                    # 等待下一次请求
                    time.sleep(request_interval)
                    
                except Exception as e:
                    self.logger.error(f"数据请求线程错误: {str(e)}")
                    time.sleep(1)  # 出错后等待较长时间再继续
        
        thread = threading.Thread(target=request_thread, daemon=True)
        thread.name = "DataRequestThread"
        thread.start()
        
        if self.push_mode:
            self.logger.info(f"数据请求线程已启动（仅发送心跳，不请求数据）")
        else:
            self.logger.info(f"数据请求线程已启动，频率约: {1/0.050:.1f}Hz")
            
        return thread
    
    def start_stats_thread(self, interval=5):
        """
        启动统计信息线程
        
        参数:
            interval: int, 统计信息打印间隔(秒)
        """
        def stats_thread():
            while self.running:
                self.print_stats()
                time.sleep(interval)
        
        thread = threading.Thread(target=stats_thread, daemon=True)
        thread.name = "StatsThread"
        thread.start()
        return thread
    
    def save_trajectory_plot(self, filename=None):
        """
        保存轨迹图到文件
        
        参数:
            filename: str, 文件名，如果为None则自动生成
        """
        if not self.visualize or not self.fig:
            self.logger.warning("可视化未启用，无法保存轨迹图")
            return False
            
        try:
            if filename is None:
                # 自动生成文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"trajectory_{timestamp}.png"
            
            # 确保目录存在
            filepath = Path(filename)
            if filepath.parent and not filepath.parent.exists():
                filepath.parent.mkdir(parents=True, exist_ok=True)
            
            # 保存图表
            self.fig.savefig(filename, dpi=300, bbox_inches='tight')
            self.logger.info(f"轨迹图已保存至: {filename}")
            return True
        except Exception as e:
            self.logger.error(f"保存轨迹图失败: {str(e)}")
            return False
    
    def request_data(self, count=5):
        """
        向服务器请求数据
        
        参数:
            count: int, 请求的数据点数量
            
        返回:
            bool: 请求是否成功
        """
        if not self.connected or not self.sock:
            self.logger.error("未连接到服务器，无法请求数据")
            return False
            
        try:
            # 创建请求消息
            request = {
                "type": "get_data",
                "count": count,
                "client_info": {
                    "id": id(self),
                    "time": time.time()
                }
            }
            
            # 发送请求
            request_data = json.dumps(request).encode('utf-8') + b'\n'
            self.sock.sendall(request_data)
            self.logger.debug(f"已发送数据请求，请求 {count} 个数据点")
            return True
            
        except Exception as e:
            self.logger.error(f"发送数据请求失败: {str(e)}")
            return False
    
    def send_heartbeat(self):
        """
        发送心跳请求
        
        返回:
            bool: 请求是否成功
        """
        if not self.connected or not self.sock:
            return False
            
        try:
            # 创建心跳消息
            heartbeat = {
                "type": "heartbeat",
                "time": time.time()
            }
            
            # 发送心跳
            heartbeat_data = json.dumps(heartbeat).encode('utf-8') + b'\n'
            self.sock.sendall(heartbeat_data)
            self.logger.debug("已发送心跳请求")
            return True
            
        except Exception as e:
            self.logger.error(f"发送心跳请求失败: {str(e)}")
            return False
    
    def run(self):
        """运行客户端"""
        if not self.connect():
            return False
        
        if not self.setup_csv():
            self.disconnect()
            return False
        
        if self.visualize and not self.setup_visualization():
            self.logger.warning("可视化设置失败，继续运行但不显示图表")
        
        self.running = True
        self.stats["start_time"] = time.time()
        
        # 启动统计信息线程
        stats_thread = self.start_stats_thread()
        
        # 如果启用了可视化，启动可视化线程
        vis_thread = None
        if self.visualize:
            vis_thread = self.start_visualization_thread()
            
        # 启动数据请求线程（仅在拉取模式下使用）
        request_thread = None
        if not self.push_mode:
            request_thread = self.start_data_request_thread()
            # 首次请求数据
            self.request_data(10)  # 首次多请求一些数据
        
        buffer = ""
        try:
            if self.push_mode:
                self.logger.info(f"开始接收数据(推送模式)，推送间隔: {self.push_interval}秒，批量大小: {self.push_batch_size}...")
            else:
                self.logger.info("开始接收数据(拉取模式)...")
            
            while self.running:
                try:
                    # 接收数据
                    data = self.sock.recv(4096)
                    if not data:
                        self.logger.info("服务器关闭了连接")
                        break
                    
                    # 解码并处理数据
                    buffer += data.decode('utf-8')
                    
                    # 处理完整的消息
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        if not line:
                            continue
                        
                        try:
                            # 解析JSON
                            message = json.loads(line)
                            
                            # 更新统计信息
                            self.stats["messages_received"] += 1
                            
                            # 处理不同类型的消息
                            if isinstance(message, dict):
                                message_type = message.get('type', '')
                                
                                if message_type == 'welcome':
                                    # 处理欢迎消息，确定连接模式
                                    welcome_msg = message.get('message', '')
                                    mode = message.get('mode', 'pull')
                                    
                                    # 设置连接模式
                                    self.push_mode = (mode == 'push')
                                    
                                    # 如果是推送模式，获取推送参数
                                    if self.push_mode:
                                        self.push_interval = message.get('push_interval', 0.05)
                                        self.push_batch_size = message.get('push_batch_size', 5)
                                        self.logger.info(f"服务器欢迎消息: {welcome_msg} (推送模式，间隔: {self.push_interval}秒，批量: {self.push_batch_size})")
                                    else:
                                        self.logger.info(f"服务器欢迎消息: {welcome_msg} (拉取模式)")
                                    
                                    continue
                                    
                                elif message_type == 'heartbeat_response':
                                    self.logger.debug("收到心跳响应")
                                    continue
                                
                                elif message_type == 'info':
                                    self.logger.info(f"服务器信息: {message.get('message', '')}")
                                    continue
                                
                                elif message_type == 'config_response':
                                    # 处理配置响应
                                    push_interval = message.get('push_interval', 0.05)
                                    push_batch_size = message.get('push_batch_size', 5)
                                    self.logger.info(f"推送配置已更新: 间隔={push_interval}秒, 批量大小={push_batch_size}")
                                    continue
                                    
                                elif message_type == 'data':
                                    # 处理数据响应
                                    data_points = message.get('data', [])
                                    batch_size = len(data_points)
                                    
                                    if batch_size == 0:
                                        self.logger.debug("收到空数据响应")
                                        continue
                                    
                                    self.stats["points_received"] += batch_size
                                    
                                    # 处理每个数据点
                                    for point in data_points:
                                        if isinstance(point, dict):
                                            # 更新统计信息
                                            self.update_stats(point)
                                            
                                            # 写入CSV
                                            self.write_to_csv(point)
                                    
                                    # 打印第一个点的信息
                                    if data_points and isinstance(data_points[0], dict):
                                        point = data_points[0]
                                        timestamp = point.get('timestamp', 'unknown')
                                        lat = point.get('latitude', 0)
                                        lon = point.get('longitude', 0)
                                        alt = point.get('altitude', 0)
                                        quality = point.get('quality', 0)
                                        satellites = point.get('satellites', 0)
                                        is_smoothed = point.get('is_smoothed', False)
                                        
                                        quality_labels = {
                                            0: "无定位",
                                            1: "单点定位",
                                            2: "差分定位",
                                            4: "RTK固定解",
                                            5: "RTK浮点解"
                                        }
                                        quality_str = quality_labels.get(quality, f"未知({quality})")
                                        
                                        self.logger.info(
                                            f"收到数据批次: {batch_size}点, "
                                            f"首点: [{timestamp}] ({lat:.8f}, {lon:.8f}, {alt:.3f}m) "
                                            f"{quality_str} {satellites}颗星 "
                                            f"{'[平滑]' if is_smoothed else ''}"
                                        )
                                
                                elif message_type == 'error':
                                    self.logger.error(f"服务器错误: {message.get('message', '未知错误')}")
                                    continue
                                    
                                elif message_type == 'status':
                                    status_data = message.get('data', {})
                                    self.logger.info(f"服务器状态: {status_data}")
                                    continue
                                
                            # 兼容旧格式的批量数据
                            elif isinstance(message, list):
                                batch_size = len(message)
                                self.stats["points_received"] += batch_size
                                
                                # 处理每个数据点
                                for point in message:
                                    if isinstance(point, dict):
                                        # 更新统计信息
                                        self.update_stats(point)
                                        
                                        # 写入CSV
                                        self.write_to_csv(point)
                                
                                # 打印第一个点的信息
                                if message and isinstance(message[0], dict):
                                    point = message[0]
                                    timestamp = point.get('timestamp', 'unknown')
                                    lat = point.get('latitude', 0)
                                    lon = point.get('longitude', 0)
                                    alt = point.get('altitude', 0)
                                    quality = point.get('quality', 0)
                                    satellites = point.get('satellites', 0)
                                    is_smoothed = point.get('is_smoothed', False)
                                    
                                    quality_labels = {
                                        0: "无定位",
                                        1: "单点定位",
                                        2: "差分定位",
                                        4: "RTK固定解",
                                        5: "RTK浮点解"
                                    }
                                    quality_str = quality_labels.get(quality, f"未知({quality})")
                                    
                                    self.logger.info(
                                        f"收到数据批次: {batch_size}点, "
                                        f"首点: [{timestamp}] ({lat:.8f}, {lon:.8f}, {alt:.3f}m) "
                                        f"{quality_str} {satellites}颗星 "
                                        f"{'[平滑]' if is_smoothed else ''}"
                                    )
                            
                        except json.JSONDecodeError:
                            self.logger.warning(f"无效的JSON数据: {line}")
                        except Exception as e:
                            self.logger.error(f"处理数据时出错: {str(e)}")
                    
                except socket.timeout:
                    self.logger.debug("接收超时，继续...")
                    continue
                
        except KeyboardInterrupt:
            self.logger.info("用户中断，退出...")
        except Exception as e:
            self.logger.error(f"运行时错误: {str(e)}")
            import traceback
            self.logger.debug(traceback.format_exc())
        finally:
            self.running = False
            self.disconnect()
            self.close_csv()
            
            # 保存最终轨迹图
            if self.visualize and self.fig:
                self.save_trajectory_plot()
            
            # 打印最终统计信息
            self.print_stats()
            
            # 如果有可视化窗口，等待用户关闭
            if self.visualize and self.fig and plt.fignum_exists(self.fig.number):
                self.logger.info("请关闭图表窗口以退出程序...")
                plt.ioff()
                plt.show(block=True)
            
            return True

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='TCP客户端测试工具')
    parser.add_argument('--host', default='localhost', help='服务器地址')
    parser.add_argument('--port', type=int, default=9999, help='服务器端口')
    parser.add_argument('--fallback-port', type=int, default=9998, help='备用服务器端口')
    parser.add_argument('--log', default='tcp_client.log', help='日志文件')
    parser.add_argument('--csv', default='tcp_data.csv', help='CSV文件')
    parser.add_argument('--visualize', action='store_true', help='启用可视化')
    parser.add_argument('--plot-interval', type=int, default=5, help='图表更新间隔(秒)')
    parser.add_argument('--push-interval', type=float, help='推送模式下的推送间隔(秒)，如0.05表示20Hz')
    parser.add_argument('--push-batch-size', type=int, help='推送模式下的批量大小')
    args = parser.parse_args()
    
    # 创建并运行客户端，尝试主端口
    logger = setup_logger(args.log)
    logger.info(f"尝试连接到 {args.host}:{args.port}...")
    
    client = TCPClient(
        args.host, 
        args.port, 
        args.log, 
        args.csv, 
        args.visualize, 
        args.plot_interval
    )
    
    # 先尝试主端口
    if not client.connect():
        # 主端口连接失败，尝试备用端口
        logger.info(f"连接到 {args.host}:{args.port} 失败，尝试备用端口 {args.fallback_port}...")
        client.port = args.fallback_port
        if not client.connect():
            logger.error("所有连接尝试均失败，退出。")
            return False
    
    # 如果指定了推送参数，等待连接建立并确认模式后配置
    if args.push_interval is not None or args.push_batch_size is not None:
        # 等待一小段时间，确保接收到欢迎消息并确定连接模式
        time.sleep(1)
        
        # 如果是推送模式，配置推送参数
        if client.push_mode:
            logger.info("检测到服务器运行在推送模式下，配置推送参数...")
            client.configure_push_mode(
                push_interval=args.push_interval,
                push_batch_size=args.push_batch_size
            )
        else:
            logger.warning("服务器运行在拉取模式下，忽略推送参数配置")
    
    # 运行客户端
    return client.run()

if __name__ == "__main__":
    main()