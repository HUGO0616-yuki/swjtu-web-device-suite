#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文件管理配置"""
import os
import platform
import gzip
import shutil
import logging
import threading
import time
import csv
import queue
import tarfile
import json
import psutil
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union, Tuple

# 导入配置
try:
    from Config_FileManager import (
        FILE_CONFIG, FILE_MANAGER_CONFIG, FIELD_VALIDATION,
        NTRIP_DIR, LOG_DIR, CSV_DIR, ZIP_DIR,
        CSV_RAW_DIR, CSV_RTK_DIR, CSV_SMOOTH_DIR,
        ZIP_RAW_DIR, ZIP_RTK_DIR, ZIP_SMOOTH_DIR
    )
except ImportError:
    # 如果导入失败，使用默认值
    from Config_FileManager import *

class FileManager:
    """文件管理器，处理数据文件的创建、写入、压缩和清理"""
    
    def __init__(self, module_name: str, logger=None):
        """
        初始化文件管理器
        
        Args:
            module_name: 模块名称
            logger: 日志记录器
        """
        self.module_name = module_name
        self.logger = logger or logging.getLogger(f"FileManager-{module_name}")
        
        # 检查模块是否在配置中
        if module_name not in FILE_CONFIG['module_dirs']:
            self.logger.warning(f"模块 {module_name} 不在配置中，使用默认目录")
            FILE_CONFIG['module_dirs'][module_name] = {
                'data': os.path.join(module_name, 'csv'),
                'zip': os.path.join(module_name, 'zip')
            }
        
        # 获取目录配置
        self.base_dir = FILE_CONFIG['base_dir']
        self.data_dir = os.path.join(self.base_dir, FILE_CONFIG['module_dirs'][module_name]['data'])
        self.zip_dir = os.path.join(self.base_dir, FILE_CONFIG['module_dirs'][module_name]['zip'])
        
        # 确保目录存在
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.zip_dir, exist_ok=True)
        
        # 获取采样率
        from Config_Ntrip import SAMPLING_RATE
        self.sampling_rate = SAMPLING_RATE
        
        # 当前文件
        self.current_file = None
        self.current_writer = None
        self.current_file_path = None
        self.current_file_date = None
        self.current_file_records = 0
        self.last_flush_time = time.time()
        
        # 文件缓冲
        self.buffer = []
        self.buffer_lock = threading.RLock()
        
        # 压缩和清理线程
        self.compress_thread = None
        self.cleanup_thread = None
        self.stop_event = threading.Event()
        
        # 打开的文件跟踪
        self.open_files = {}
        self.open_files_lock = threading.RLock()
        
        # 统计信息
        self.stats = {
            'total_writes': 0,
            'total_files': 0,
            'total_records': 0,
            'total_bytes': 0,
            'compressed_files': 0,
            'deleted_files': 0,
            'errors': 0,
            'last_write_time': 0,
            'last_compress_time': 0,
            'last_cleanup_time': 0
        }
        
        # 启动后台线程
        if FILE_MANAGER_CONFIG['threads']['enabled']:
            self._start_background_threads()
            
        self.logger.info(f"文件管理器已初始化: {module_name}")
    
    def _start_background_threads(self):
        """启动后台线程"""
        # 压缩线程
        self.compress_thread = threading.Thread(
            target=self._compress_loop,
            daemon=True,
            name=f"FileCompress-{self.module_name}"
        )
        self.compress_thread.start()
        
        # 清理线程
        self.cleanup_thread = threading.Thread(
            target=self._cleanup_loop,
            daemon=True,
            name=f"FileCleanup-{self.module_name}"
        )
        self.cleanup_thread.start()
        
        self.logger.debug("后台线程已启动")
    
    def _get_current_file_path(self, data_type: str = None) -> str:
        """
        获取当前文件路径
        
        Args:
            data_type: 数据类型，如'raw'、'rtk'、'smooth'等
            
        Returns:
            str: 文件路径
        """
        # 获取当前时间
        now = datetime.now()
        date_str = now.strftime(FILE_CONFIG['date_format'])
        time_str = now.strftime(FILE_CONFIG['time_format'])
        timestamp = f"{date_str}_{time_str}"
        
        # 确定模块名
        module = self.module_name
        if data_type:
            module = f"{self.module_name}_{data_type}"
        
        # 确定目录
        target_dir = self.data_dir
        if data_type and data_type in FILE_CONFIG['data_types']:
            if 'dir' in FILE_CONFIG['data_types'][data_type]:
                target_dir = FILE_CONFIG['data_types'][data_type]['dir']
            
            # 确保目录存在
        os.makedirs(target_dir, exist_ok=True)
        
        # 构建文件名
        filename = FILE_CONFIG['filename_format'].format(
            module=module,
            sampling_rate=self.sampling_rate,
            timestamp=timestamp
        )
        
        return os.path.join(target_dir, filename)
    
    def _open_file(self, file_path: str, mode: str = 'a', newline: str = '') -> Tuple[Any, Any]:
        """
        打开文件并跟踪
        
        Args:
            file_path: 文件路径
            mode: 打开模式
            newline: 换行符设置
            
        Returns:
            Tuple[Any, Any]: (文件对象, CSV写入器)
        """
        with self.open_files_lock:
            # 检查是否已达到最大打开文件数
            if len(self.open_files) >= FILE_MANAGER_CONFIG['performance']['max_open_files']:
                # 关闭最早打开的文件
                oldest_path = min(self.open_files.keys(), key=lambda k: self.open_files[k]['time'])
                self._close_file(oldest_path)
            
            # 确保目录存在
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            # 打开文件
            file_obj = open(file_path, mode, newline=newline, encoding='utf-8')
            
            # 创建CSV写入器
            writer = csv.writer(
                file_obj,
                delimiter=FILE_CONFIG['csv']['delimiter'],
                quotechar=FILE_CONFIG['csv']['quotechar'],
                quoting=FILE_CONFIG['csv']['quoting']
            )
            
            # 记录打开的文件
            self.open_files[file_path] = {
                'file': file_obj,
                'writer': writer,
                'time': time.time(),
                'records': 0
            }
            
            return file_obj, writer
    
    def _close_file(self, file_path: str):
        """
        关闭文件并移除跟踪
        
        Args:
            file_path: 文件路径
        """
        with self.open_files_lock:
            if file_path in self.open_files:
                try:
                    self.open_files[file_path]['file'].close()
                except Exception as e:
                    self.logger.error(f"关闭文件时出错: {file_path} - {str(e)}")
                finally:
                    del self.open_files[file_path]
    
    def _close_all_files(self):
        """关闭所有打开的文件"""
        with self.open_files_lock:
            for file_path in list(self.open_files.keys()):
                self._close_file(file_path)
    
    def write_data(self, data: Dict[str, Any], data_type: str = None):
        """
        写入数据到文件
        
        Args:
            data: 数据字典
            data_type: 数据类型，如'raw'、'rtk'、'smooth'等
        """
        try:
            with self.buffer_lock:
                # 添加到缓冲区
                self.buffer.append((data, data_type))
                
                # 检查是否需要刷新
                if len(self.buffer) >= FILE_CONFIG['csv']['buffer_size'] or \
                   time.time() - self.last_flush_time >= FILE_CONFIG['csv']['flush_interval']:
                    self._flush_buffer()
                    
        except Exception as e:
            self.logger.error(f"写入数据时出错: {str(e)}")
            self.stats['errors'] += 1
    
    def _flush_buffer(self):
        """刷新缓冲区数据到文件"""
        if not self.buffer:
            return
            
        with self.buffer_lock:
            # 按数据类型分组
            grouped_data = {}
            for data, data_type in self.buffer:
                if data_type not in grouped_data:
                    grouped_data[data_type] = []
                grouped_data[data_type].append(data)
                
            # 清空缓冲区
            self.buffer.clear()
            
            # 更新刷新时间
            self.last_flush_time = time.time()
            
        # 分别写入每种数据类型
        for data_type, data_list in grouped_data.items():
            self._write_to_file(data_list, data_type)
    
    def _write_to_file(self, data_list: List[Dict[str, Any]], data_type: str = None):
        """
        写入数据列表到文件
        
        Args:
            data_list: 数据列表
            data_type: 数据类型
        """
        if not data_list:
            return
            
        try:
            # 获取文件路径
            file_path = self._get_current_file_path(data_type)
            
            # 检查是否需要创建新文件
            is_new_file = not os.path.exists(file_path)
            
            # 打开文件
            file_obj, writer = self._open_file(file_path, 'a' if not is_new_file else 'w')
            
            # 如果是新文件，写入表头
            if is_new_file and FILE_CONFIG['csv']['header']:
                # 确定字段列表
                fields = list(data_list[0].keys())
                if data_type and data_type in FILE_CONFIG['data_types']:
                    if 'fields' in FILE_CONFIG['data_types'][data_type]:
                        fields = FILE_CONFIG['data_types'][data_type]['fields']
                
                writer.writerow(fields)
            
            # 写入数据
            for data in data_list:
                # 如果有字段定义，按字段顺序写入
                if data_type and data_type in FILE_CONFIG['data_types'] and 'fields' in FILE_CONFIG['data_types'][data_type]:
                    fields = FILE_CONFIG['data_types'][data_type]['fields']
                    row = [data.get(field, '') for field in fields]
                else:
                    # 否则直接写入所有值
                    row = list(data.values())
                
                writer.writerow(row)
                
                # 更新统计信息
                self.stats['total_records'] += 1
                self.open_files[file_path]['records'] += 1
            
            # 强制刷新
            file_obj.flush()
            
            # 更新统计信息
            self.stats['total_writes'] += 1
            self.stats['last_write_time'] = time.time()
            
            # 如果是新文件，增加文件计数
            if is_new_file:
                self.stats['total_files'] += 1
            
        except Exception as e:
            self.logger.error(f"写入文件时出错: {str(e)}")
            self.stats['errors'] += 1
    
    def _compress_loop(self):
        """压缩文件循环"""
        self.logger.debug("压缩线程已启动")
        
        while not self.stop_event.is_set():
            try:
                # 执行压缩
                self._compress_old_files()
                
                # 更新统计信息
                self.stats['last_compress_time'] = time.time()
                
            except Exception as e:
                self.logger.error(f"压缩文件时出错: {str(e)}")
                self.stats['errors'] += 1
                
            # 等待下一次检查
            self.stop_event.wait(FILE_MANAGER_CONFIG['threads']['compress_interval'])
    
    def _cleanup_loop(self):
        """清理文件循环"""
        self.logger.debug("清理线程已启动")
        
        while not self.stop_event.is_set():
            try:
                # 执行清理
                self._cleanup_old_files()
                
                # 更新统计信息
                self.stats['last_cleanup_time'] = time.time()
                
            except Exception as e:
                self.logger.error(f"清理文件时出错: {str(e)}")
                self.stats['errors'] += 1
                
            # 等待下一次检查
            self.stop_event.wait(FILE_MANAGER_CONFIG['threads']['cleanup_interval'])
    
    def _compress_old_files(self):
        """压缩旧文件"""
        if not FILE_CONFIG['compress']['enabled']:
            return
            
        self.logger.debug("开始检查需要压缩的文件")
        
        # 计算压缩阈值时间
        compress_threshold = datetime.now() - timedelta(hours=FILE_CONFIG['compress']['compress_after_hours'])
        
        # 获取数据目录中的所有CSV文件
        csv_files = []
        for root, _, files in os.walk(self.data_dir):
            for file in files:
                if file.endswith('.csv'):
                    file_path = os.path.join(root, file)
                    # 获取文件修改时间
                    mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    # 如果文件足够旧，添加到列表
                    if mod_time < compress_threshold:
                        csv_files.append(file_path)
        
        # 如果没有足够的文件，不进行压缩
        if len(csv_files) < FILE_CONFIG['compress']['compress_threshold']:
            self.logger.debug(f"没有足够的文件需要压缩 ({len(csv_files)} < {FILE_CONFIG['compress']['compress_threshold']})")
            return
            
        # 按日期分组文件
        files_by_date = {}
        for file_path in csv_files:
            # 从文件名中提取日期
            file_name = os.path.basename(file_path)
            parts = file_name.split('_')
            if len(parts) >= 3:
                date_str = parts[-2]  # 假设日期是倒数第二个部分
                if date_str not in files_by_date:
                    files_by_date[date_str] = []
                files_by_date[date_str].append(file_path)
        
        # 压缩每个日期的文件
        for date_str, files in files_by_date.items():
            try:
                # 确定压缩文件名
                archive_name = FILE_CONFIG['archive_format'].format(
                    module=self.module_name,
                    sampling_rate=self.sampling_rate,
                    date=date_str
                )
                archive_path = os.path.join(self.zip_dir, archive_name)
                
                # 创建压缩文件
                with tarfile.open(archive_path, 'w:gz') as tar:
                    for file_path in files:
                        # 确保文件未被打开
                        self._close_file(file_path)
                        
                        # 添加到压缩文件
                        tar.add(file_path, arcname=os.path.basename(file_path))
                
                # 如果配置为删除源文件，则删除
                if FILE_CONFIG['compress']['delete_source']:
                    for file_path in files:
                        try:
                            os.remove(file_path)
                        except Exception as e:
                            self.logger.error(f"删除源文件时出错: {file_path} - {str(e)}")
                
                # 更新统计信息
                self.stats['compressed_files'] += len(files)
                self.logger.info(f"已压缩 {len(files)} 个文件到 {archive_path}")
                
            except Exception as e:
                self.logger.error(f"压缩日期 {date_str} 的文件时出错: {str(e)}")
                self.stats['errors'] += 1
    
    def _cleanup_old_files(self):
        """清理旧文件"""
        if not FILE_CONFIG['cleanup']['enabled']:
            return
            
        self.logger.debug("开始检查需要清理的文件")
        
        # 检查磁盘空间
        try:
            disk_usage = psutil.disk_usage(self.base_dir)
            free_space = disk_usage.free
            
            # 如果空间不足，记录警告
            if free_space < FILE_CONFIG['cleanup']['min_free_space']:
                self.logger.warning(f"磁盘空间不足: {free_space / (1024*1024*1024):.2f} GB < {FILE_CONFIG['cleanup']['min_free_space'] / (1024*1024*1024):.2f} GB")
        except Exception as e:
            self.logger.error(f"检查磁盘空间时出错: {str(e)}")
        
        # 计算清理阈值时间
        csv_threshold = datetime.now() - timedelta(days=FILE_CONFIG['cleanup']['max_age_days']['csv'])
        zip_threshold = datetime.now() - timedelta(days=FILE_CONFIG['cleanup']['max_age_days']['zip'])
        log_threshold = datetime.now() - timedelta(days=FILE_CONFIG['cleanup']['max_age_days']['log'])
        
        # 清理CSV文件
        self._cleanup_files_by_extension(self.data_dir, '.csv', csv_threshold)
        
        # 清理压缩文件
        self._cleanup_files_by_extension(self.zip_dir, '.tar.gz', zip_threshold)
        
        # 清理日志文件
        if os.path.exists(LOG_DIR):
            self._cleanup_files_by_extension(LOG_DIR, '.log', log_threshold)
    
    def _cleanup_files_by_extension(self, directory: str, extension: str, threshold: datetime):
        """
        清理指定目录中的指定扩展名的旧文件
        
        Args:
            directory: 目录路径
            extension: 文件扩展名
            threshold: 阈值时间
        """
        try:
            # 遍历目录
            for root, _, files in os.walk(directory):
                for file in files:
                    if file.endswith(extension):
                        file_path = os.path.join(root, file)
                        
                        # 获取文件修改时间
                        mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                        
                        # 如果文件足够旧，删除
                        if mod_time < threshold:
                            try:
                                # 确保文件未被打开
                                self._close_file(file_path)
                                
                                # 删除文件
                                os.remove(file_path)
                                
                                # 更新统计信息
                                self.stats['deleted_files'] += 1
                                self.logger.debug(f"已删除旧文件: {file_path}")
                                
                            except Exception as e:
                                self.logger.error(f"删除文件时出错: {file_path} - {str(e)}")
                                self.stats['errors'] += 1

        except Exception as e:
            self.logger.error(f"清理目录时出错: {directory} - {str(e)}")
            self.stats['errors'] += 1
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict: 统计信息
        """
        # 添加一些实时信息
        stats = self.stats.copy()
        stats['buffer_size'] = len(self.buffer)
        stats['open_files'] = len(self.open_files)
        
        return stats
    
    def stop(self):
        """停止文件管理器"""
        self.logger.info("正在停止文件管理器...")
        
        # 刷新缓冲区
        self._flush_buffer()
        
        # 停止后台线程
        self.stop_event.set()
        if self.compress_thread and self.compress_thread.is_alive():
            self.compress_thread.join(timeout=2)
        if self.cleanup_thread and self.cleanup_thread.is_alive():
            self.cleanup_thread.join(timeout=2)
            
        # 关闭所有文件
        self._close_all_files()
        
        self.logger.info("文件管理器已停止")
    
    def __del__(self):
        """析构函数"""
        try:
            self.stop()
        except:
            pass  # 忽略析构时的错误


# 如果直接运行此文件，则进行测试
if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 创建文件管理器
    file_manager = FileManager("test")
    
    # 写入一些测试数据
    for i in range(10):
        # 原始数据
        file_manager.write_data({
            'timestamp': datetime.now().isoformat(),
            'latitude': 40.0 + i * 0.001,
            'longitude': 116.0 + i * 0.001,
            'altitude': 100.0 + i,
            'speed': i,
            'course': i * 10,
            'satellites': 10,
            'hdop': 1.0,
            'quality': 2
        }, 'raw')
        
        # RTK数据
        file_manager.write_data({
            'timestamp': datetime.now().isoformat(),
            'latitude': 40.0 + i * 0.001,
            'longitude': 116.0 + i * 0.001,
            'altitude': 100.0 + i,
            'speed': i,
            'course': i * 10,
            'satellites': 10,
            'hdop': 1.0,
            'quality': 2,
            'fix_type': 4,
            'age': 0.5
        }, 'rtk')
        
        # 平滑数据
        file_manager.write_data({
            'timestamp': datetime.now().isoformat(),
            'latitude': 40.0 + i * 0.001,
            'longitude': 116.0 + i * 0.001,
            'altitude': 100.0 + i,
            'speed': i,
            'course': i * 10,
            'satellites': 10,
            'hdop': 1.0,
            'quality': 2,
            'fix_type': 4,
            'age': 0.5,
            'smoothed': True
        }, 'smooth')
        
        # 暂停一下
        time.sleep(0.1)
    
    # 刷新缓冲区
    file_manager._flush_buffer()
    
    # 打印统计信息
    print(file_manager.get_stats())
    
    # 停止文件管理器
    file_manager.stop()