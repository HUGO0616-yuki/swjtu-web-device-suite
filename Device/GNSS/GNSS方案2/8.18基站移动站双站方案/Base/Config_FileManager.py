"""文件管理模块"""
import os
import gzip
import shutil
import logging
import threading
import time
import csv
from datetime import datetime, timedelta
from Config_FileManager import (
    STORAGE_CONFIG, FILE_PATTERNS, COMPRESSION_CONFIG,
    FILE_CONFIG, SAMPLING_RATES, BUFFER_CONFIG,
    get_module_dir, get_date_dir, get_archive_dir,
    get_filename, get_archive_name, calculate_max_lines,
    DATA_DIR  # 添加DATA_DIR的导入
)

class FileManager:
    def __init__(self, module_name):
        """
        初始化文件管理器
        :param module_name: 模块名称 ('rover', 'base', 'subscriber', 'ntrip')
        """
        self.module_name = module_name
        self.config = STORAGE_CONFIG[module_name]
        self.sampling_rate = SAMPLING_RATES.get(module_name, 1)
        self.max_lines = calculate_max_lines(self.sampling_rate)
        self.current_file = None
        self.current_row_count = 0
        self.buffer = []
        self.setup_logging()
        self.setup_directories()

        # 启动压缩检查线程
        if FILE_CONFIG['compress']['enabled']:
            self._start_compression_thread()

    def setup_logging(self):
        """设置日志"""
        self.logger = logging.getLogger(f'{self.module_name}_file_manager')

    def setup_directories(self):
        """创建必要的目录结构"""
        try:
            # 确保基础数据目录存在
            os.makedirs(DATA_DIR, exist_ok=True)
            self.logger.info(f"基础数据目录: {DATA_DIR}")

            # 确保模块目录存在
            module_path = os.path.join(DATA_DIR, FILE_CONFIG['module_dirs'][self.module_name])
            os.makedirs(module_path, exist_ok=True)
            self.logger.info(f"模块数据目录: {module_path}")

            # 确保存档目录存在
            archive_path = os.path.join(module_path, 'archives')
            os.makedirs(archive_path, exist_ok=True)
            self.logger.info(f"存档目录: {archive_path}")

            # 设置当前工作目录
            self.config['data_dir'] = module_path
            self.logger.info(f"数据目录已创建并配置: {self.config['data_dir']}")
        except Exception as e:
            self.logger.error(f"创建目录结构时出错: {str(e)}")
            raise

    def get_new_filename(self):
        """生成新的文件名"""
        now = datetime.now()
        date_str = now.strftime(FILE_CONFIG['date_format'])
        timestamp = now.strftime(FILE_CONFIG['time_format'])

        # 创建日期目录
        date_dir = os.path.join(self.config['data_dir'], date_str)
        os.makedirs(date_dir, exist_ok=True)

        # 生成文件名
        filename = FILE_CONFIG['filename_format'].format(
            module=self.module_name,
            sampling_rate=self.sampling_rate,
            timestamp=timestamp
        )

        # 完整的文件路径
        return os.path.join(date_dir, filename)

    def create_new_file(self):
        """创建新的CSV文件"""
        self.current_file = self.get_new_filename()
        self.current_row_count = 0
        self.logger.info(f"创建新文件: {self.current_file}")
        return self.current_file

    def write_data(self, data, fieldnames):
        """
        写入数据到CSV文件
        :param data: 字典格式的数据
        :param fieldnames: CSV文件的字段名列表
        """
        try:
            # 如果没有当前文件或者行数超过限制，创建新文件
            if not self.current_file or self.current_row_count >= self.max_lines:
                self.current_file = self.get_new_filename()
                self.current_row_count = 0
                self.logger.info(f"创建新文件: {self.current_file}")

            # 检查文件是否存在，不存在则需要写入表头
            file_exists = os.path.exists(self.current_file)

            with open(self.current_file, 'a', newline='') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                # 如果是新文件，写入表头
                if not file_exists:
                    writer.writeheader()

                # 写入数据行
                writer.writerow(data)
                self.current_row_count += 1

                # 记录进度
                if self.current_row_count % 5000 == 0:
                    hours = self.current_row_count / (self.sampling_rate * 3600)
                    self.logger.info(
                        f"当前文件行数: {self.current_row_count}, "
                        f"已记录约 {hours:.2f} 小时的数据"
                    )

        except Exception as e:
            self.logger.error(f"写入数据失败: {str(e)}")
            raise

    def _flush_buffer(self, fieldnames):
        """
        将缓冲区数据写入文件
        :param fieldnames: CSV文件的字段名列表
        """
        try:
            if not self.buffer:
                return

            for data in self.buffer:
                self.write_data(data, fieldnames)

            self.buffer.clear()
            self.logger.info("缓冲区数据已成功写入文件")
        except Exception as e:
            self.logger.error(f"刷新缓冲区时出错: {str(e)}")
            raise

    def compress_file(self, filepath):
        """压缩指定的文件"""
        try:
            compressed_path = filepath + '.gz'
            with open(filepath, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb', compresslevel=COMPRESSION_CONFIG['level']) as f_out:
                    shutil.copyfileobj(f_in, f_out, COMPRESSION_CONFIG['chunk_size'])

            # 验证压缩文件
            if os.path.exists(compressed_path) and os.path.getsize(compressed_path) > 0:
                os.remove(filepath)  # 删除原文件
                self.logger.info(f"文件已压缩: {compressed_path}")
            else:
                self.logger.error(f"文件压缩失败: {filepath}")
                if os.path.exists(compressed_path):
                    os.remove(compressed_path)

        except Exception as e:
            self.logger.error(f"压缩文件时出错: {str(e)}")
            if os.path.exists(compressed_path):
                os.remove(compressed_path)
            raise

    def manage_old_files(self):
        """管理旧文件（压缩和删除）"""
        try:
            current_time = datetime.now()
            compress_delta = timedelta(days=self.config['compress_after_days'])
            delete_delta = timedelta(days=self.config['delete_after_days'])

            for root, _, files in os.walk(self.config['data_dir']):
                for filename in files:
                    if not filename.endswith('.csv'):
                        continue

                    filepath = os.path.join(root, filename)
                    file_time = datetime.fromtimestamp(os.path.getctime(filepath))

                    # 检查是否需要压缩
                    if current_time - file_time > compress_delta:
                        if self.config['compression']:
                            try:
                                self.compress_file(filepath)
                            except Exception as e:
                                self.logger.error(f"压缩文件失败 {filepath}: {str(e)}")

                    # 检查是否需要删除
                    elif current_time - file_time > delete_delta:
                        try:
                            os.remove(filepath)
                            self.logger.info(f"已删除过期文件: {filepath}")
                        except Exception as e:
                            self.logger.error(f"删除文件失败 {filepath}: {str(e)}")

        except Exception as e:
            self.logger.error(f"管理旧文件时出错: {str(e)}")
            raise

    def update_sampling_rate(self, new_rate):
        """
        更新采样率
        :param new_rate: 新的采样率（Hz）
        """
        try:
            self.config['sampling_rate'] = new_rate
            self.config['max_rows_per_hour'] = new_rate * 3600
            self.max_lines = calculate_max_lines(new_rate)
            self.logger.info(f"采样率已更新: {new_rate}Hz, 每小时最大行数: {self.config['max_rows_per_hour']}")

            # 创建新文件以应用新的采样率
            self.create_new_file()
        except Exception as e:
            self.logger.error(f"更新采样率时出错: {str(e)}")
            raise

    def get_storage_stats(self):
        """获取存储统计信息"""
        try:
            stats = {
                'total_files': 0,
                'total_size': 0,
                'compressed_files': 0,
                'compressed_size': 0
            }

            for filename in os.listdir(self.config['data_dir']):
                filepath = os.path.join(self.config['data_dir'], filename)
                if filename.endswith('.csv'):
                    stats['total_files'] += 1
                    stats['total_size'] += os.path.getsize(filepath)
                elif filename.endswith('.gz'):
                    stats['compressed_files'] += 1
                    stats['compressed_size'] += os.path.getsize(filepath)

            return stats
        except Exception as e:
            self.logger.error(f"获取存储统计信息时出错: {str(e)}")
            return None

    def _start_compression_thread(self):
        """启动压缩检查线程"""
        def compression_checker():
            while True:
                try:
                    self.manage_old_files()
                except Exception as e:
                    self.logger.error(f"压缩检查线程出错: {str(e)}")
                time.sleep(3600)  # 每小时检查一次

        threading.Thread(target=compression_checker, daemon=True).start()
        self.logger.info("压缩检查线程已启动")

    def _compress_daily_files(self):
        """压缩当天的所有文件"""
        try:
            # 获取昨天的日期（因为是在23:59压缩）
            yesterday = (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                       - datetime.timedelta(days=1))
            date_str = yesterday.strftime(FILE_CONFIG['date_format'])
            date_dir = get_date_dir(self.module_name, date_str)

            if not os.path.exists(date_dir):
                self.logger.info(f"没有找到需要压缩的目录: {date_dir}")
                return

            # 获取该目录下的所有CSV文件
            csv_files = [f for f in os.listdir(date_dir) if f.endswith('.csv')]
            if len(csv_files) < FILE_CONFIG['compress']['compress_threshold']:
                self.logger.info(f"文件数量（{len(csv_files)}）小于阈值，跳过压缩")
                return

            # 创建压缩包
            archive_dir = get_archive_dir(self.module_name)
            archive_name = get_archive_name(self.module_name, date_str)
            archive_path = os.path.join(archive_dir, archive_name)

            with tarfile.open(archive_path, 'w:gz') as tar:
                for csv_file in csv_files:
                    file_path = os.path.join(date_dir, csv_file)
                    tar.add(file_path, arcname=csv_file)

            # 如果配置了删除源文件，则删除原始文件和目录
            if FILE_CONFIG['compress']['delete_source']:
                for csv_file in csv_files:
                    os.remove(os.path.join(date_dir, csv_file))
                if not os.listdir(date_dir):  # 如果目录为空
                    os.rmdir(date_dir)

            self.logger.info(f"成功压缩{len(csv_files)}个文件到: {archive_path}")

        except Exception as e:
            self.logger.error(f"压缩文件时出错: {str(e)}")
            raise

    def _write_header(self, fieldnames):
        """写入CSV文件头"""
        try:
            with open(self.current_file, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
        except Exception as e:
            self.logger.error(f"写入文件头时出错: {str(e)}")
            raise

    def __del__(self):
        """析构时确保数据都已写入"""
        try:
            if self.buffer:
                self._flush_buffer([])
        except Exception as e:
            self.logger.error(f"清理时出错: {str(e)}")