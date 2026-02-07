"""
数据处理模块 - 处理GNSS原始数据并转换为结构化数据
负责过滤、验证和格式化NMEA数据
"""

import time
import logging
import re
import json
from typing import Dict, Any, Optional, List, Callable, Union, Tuple
import pynmea2

from .nmea_parser import NMEAParser

class DataProcessor:
    """数据处理类，处理NMEA数据并提取信息"""
    
    def __init__(self, config: Dict[str, Any] = None, on_processed_data: Callable = None):
        """
        初始化数据处理器
        
        Args:
            config: 配置参数
            on_processed_data: 数据处理完成后的回调函数
        """
        self.logger = logging.getLogger("DataProcessor")
        self.config = config or {}
        self.on_processed_data = on_processed_data
        
        # 创建NMEA解析器
        self.nmea_parser = NMEAParser()
        
        # 质量过滤配置
        self.min_satellites = self.config.get('min_satellites', 4)  # 最小卫星数
        self.min_fix_quality = self.config.get('min_fix_quality', 0)  # 最小定位质量
        self.max_hdop = self.config.get('max_hdop', 5.0)  # 最大水平精度因子
        self.max_data_age = self.config.get('max_data_age', 10.0)  # 最大数据有效期（秒）
        
        # GGA语句处理配置
        self.publish_low_quality = self.config.get('publish_low_quality', False)  # 是否发布低质量数据
        
        # 设备采样率估计
        self.sampling_rate = self.config.get('sampling_rate', 1.0)  # 默认采样率（Hz）
        self.sampling_window = []  # 用于估算采样率的时间窗口
        self.max_sampling_window = 20  # 时间窗口大小
        
        # 统计信息
        self.stats = {
            'total_sentences': 0,
            'valid_sentences': 0,
            'invalid_sentences': 0,
            'gga_sentences': 0,
            'rmc_sentences': 0,
            'vtg_sentences': 0,
            'gsa_sentences': 0,
            'filtered_sentences': 0,
            'published_messages': 0,
            'last_fix_quality': 0,
            'last_satellites': 0,
            'last_hdop': 0.0,
            'estimated_sampling_rate': 1.0
        }
        
        # 设备状态
        self.last_gga_time = 0
        self.last_rmc_time = 0
        self.last_fix_time = 0
        self.max_satellites_seen = 0
        
        # RTCM状态
        self.rtcm_stats = {
            'bytes_received': 0,
            'packets_received': 0,
            'last_rtcm_time': 0
        }
        
        self.logger.info("数据处理器初始化完成")
    
    def process_nmea(self, nmea_data: Union[str, bytes], source_id: str = "default") -> Optional[Dict[str, Any]]:
        """
        处理NMEA数据
        
        Args:
            nmea_data: NMEA语句字符串或二进制数据
            source_id: 数据源标识
            
        Returns:
            dict: 处理后的数据，如果数据无效则返回None
        """
        self.stats['total_sentences'] += 1
        
        try:
            # 预处理NMEA数据（修复可能的格式问题）
            clean_data = self._clean_nmea_data(nmea_data)
            
            # 解析NMEA语句
            nmea_obj = self.nmea_parser.parse(clean_data)
            
            if nmea_obj is None:
                self.stats['invalid_sentences'] += 1
                return None
                
            self.stats['valid_sentences'] += 1
            
            # 处理特定类型的NMEA语句
            if isinstance(nmea_obj, pynmea2.GGA):
                self.stats['gga_sentences'] += 1
                return self._process_gga(nmea_obj, source_id)
                
            elif isinstance(nmea_obj, pynmea2.RMC):
                self.stats['rmc_sentences'] += 1
                return self._process_rmc(nmea_obj, source_id)
                
            elif isinstance(nmea_obj, pynmea2.VTG):
                self.stats['vtg_sentences'] += 1
                # VTG语句处理逻辑可以在这里添加
                return None
                
            elif isinstance(nmea_obj, pynmea2.GSA):
                self.stats['gsa_sentences'] += 1
                # GSA语句处理逻辑可以在这里添加
                return None
                
            # 其他类型的NMEA语句暂不处理
            return None
            
        except Exception as e:
            self.logger.error(f"处理NMEA数据出错: {str(e)}")
            return None
    
    def _clean_nmea_data(self, nmea_data: Union[str, bytes]) -> str:
        """
        清理和修复NMEA数据
        
        Args:
            nmea_data: 原始NMEA数据
            
        Returns:
            str: 清理后的NMEA字符串
        """
        # 转换为字符串
        if isinstance(nmea_data, bytes):
            try:
                nmea_str = nmea_data.decode('ascii', errors='replace')
            except UnicodeDecodeError:
                nmea_str = nmea_data.decode('latin-1', errors='replace')
        else:
            nmea_str = nmea_data
            
        # 去除两端空白字符
        nmea_str = nmea_str.strip()
        
        # 确保以$或!开头
        if not nmea_str.startswith('$') and not nmea_str.startswith('!'):
            if any(x in nmea_str for x in ['GGA', 'RMC', 'VTG', 'GSA']):
                # 可能缺少开始字符
                nmea_str = '$' + nmea_str
                
        # 检查是否有校验和部分
        if '*' not in nmea_str and ',' in nmea_str:
            # 尝试修复GGA消息
            if 'GGA' in nmea_str:
                nmea_str = self._fix_gga_message(nmea_str)
                
        return nmea_str
    
    def _fix_gga_message(self, gga_str: str) -> str:
        """
        尝试修复不完整的GGA消息
        
        Args:
            gga_str: GGA消息字符串
            
        Returns:
            str: 修复后的GGA字符串
        """
        # 基本GGA模式：$GPGGA,time,lat,N/S,lon,E/W,quality,sats,hdop,alt,M,geoid,M,age,ref*CS
        pattern = r"\$(GP|GN)GGA,(\d{6}\.\d+),(\d+\.\d+),([NS]),(\d+\.\d+),([EW]),(\d),(\d+),(.+)"
        match = re.match(pattern, gga_str)
        
        if match:
            # 提取已有部分
            talker = match.group(1)
            time = match.group(2)
            lat = match.group(3)
            lat_dir = match.group(4)
            lon = match.group(5)
            lon_dir = match.group(6)
            quality = match.group(7)
            sats = match.group(8)
            rest = match.group(9).split(',')
            
            # 构建完整的GGA消息
            fixed_gga = f"${talker}GGA,{time},{lat},{lat_dir},{lon},{lon_dir},{quality},{sats}"
            
            # 添加剩余部分
            if len(rest) >= 1:
                hdop = rest[0] if rest[0] else "0.0"
                fixed_gga += f",{hdop}"
                
                if len(rest) >= 2:
                    alt = rest[1] if rest[1] else "0.0"
                    fixed_gga += f",{alt},M"
                    
                    if len(rest) >= 4:
                        geoid = rest[3] if rest[3] else "0.0"
                        fixed_gga += f",{geoid},M"
                        
                        if len(rest) >= 6:
                            age = rest[5] if rest[5] else ""
                            ref_id = rest[6].split('*')[0] if len(rest) > 6 and '*' in rest[6] else ""
                            fixed_gga += f",{age},{ref_id}"
            
            # 添加校验和
            fixed_gga = self.nmea_parser.add_checksum(fixed_gga)
            return fixed_gga
            
        # 无法修复，返回原始字符串
        return gga_str
    
    def _process_gga(self, gga: pynmea2.GGA, source_id: str) -> Optional[Dict[str, Any]]:
        """
        处理GGA语句
        
        Args:
            gga: GGA语句对象
            source_id: 数据源标识
            
        Returns:
            dict: 处理后的数据，如果数据无效则返回None
        """
        # 更新设备状态
        current_time = time.time()
        self.last_gga_time = current_time
        
        # 估算采样率
        self._update_sampling_rate(current_time)
        
        # 提取GGA字段
        try:
            timestamp = current_time
            latitude = float(gga.latitude) if gga.latitude else 0.0
            longitude = float(gga.longitude) if gga.longitude else 0.0
            altitude = float(gga.altitude) if gga.altitude else 0.0
            fix_quality = int(gga.gps_qual) if gga.gps_qual else 0
            satellites = int(gga.num_sats) if gga.num_sats else 0
            hdop = float(gga.horizontal_dil) if gga.horizontal_dil else 0.0
            geoid_height = float(gga.geo_sep) if gga.geo_sep else 0.0
            age = float(gga.age_gps_data) if gga.age_gps_data else 0.0
            ref_station_id = gga.ref_station_id
            
            # 更新状态
            self.stats['last_fix_quality'] = fix_quality
            self.stats['last_satellites'] = satellites
            self.stats['last_hdop'] = hdop
            
            # 跟踪最大卫星数
            if satellites > self.max_satellites_seen:
                self.max_satellites_seen = satellites
            
            # 质量检查
            is_high_quality = (
                fix_quality >= self.min_fix_quality and
                satellites >= self.min_satellites and
                hdop <= self.max_hdop and
                latitude != 0.0 and
                longitude != 0.0
            )
            
            # 如果数据不满足质量要求，检查是否发布低质量数据
            if not is_high_quality and not self.publish_low_quality:
                self.stats['filtered_sentences'] += 1
                return None
                
            # 如果是有效定位，更新最后定位时间
            if fix_quality > 0:
                self.last_fix_time = current_time
            
            # 构建数据对象
            data = {
                "timestamp": timestamp,
                "type": "position",
                "source": source_id,
                "latitude": latitude,
                "longitude": longitude,
                "altitude": altitude,
                "fix_quality": fix_quality,
                "fix_type": self._get_fix_type(fix_quality),
                "satellites": satellites,
                "hdop": hdop,
                "geoid_height": geoid_height,
                "age": age,
                "ref_station": ref_station_id,
                "quality": "high" if is_high_quality else "low",
                "sampling_rate": self.stats['estimated_sampling_rate']
            }
            
            # 调用回调函数
            if self.on_processed_data:
                try:
                    self.on_processed_data(data, source_id)
                    self.stats['published_messages'] += 1
                except Exception as e:
                    self.logger.error(f"数据回调出错: {str(e)}")
            
            return data
            
        except Exception as e:
            self.logger.error(f"处理GGA语句出错: {str(e)}")
            return None
    
    def _process_rmc(self, rmc: pynmea2.RMC, source_id: str) -> Optional[Dict[str, Any]]:
        """
        处理RMC语句
        
        Args:
            rmc: RMC语句对象
            source_id: 数据源标识
            
        Returns:
            dict: 处理后的数据，如果数据无效则返回None
        """
        # 更新设备状态
        current_time = time.time()
        self.last_rmc_time = current_time
        
        # 提取RMC字段
        try:
            # 检查状态是否有效
            if rmc.status != 'A':  # A=Active, V=Void
                self.stats['filtered_sentences'] += 1
                return None
                
            timestamp = current_time
            latitude = float(rmc.latitude) if rmc.latitude else 0.0
            longitude = float(rmc.longitude) if rmc.longitude else 0.0
            speed = float(rmc.spd_over_grnd) if rmc.spd_over_grnd else 0.0
            course = float(rmc.true_course) if rmc.true_course else 0.0
            date_str = rmc.datestamp.strftime('%Y-%m-%d') if rmc.datestamp else ''
            time_str = rmc.timestamp.strftime('%H:%M:%S') if rmc.timestamp else ''
            
            # 质量检查
            is_high_quality = (
                rmc.status == 'A' and
                latitude != 0.0 and
                longitude != 0.0
            )
            
            # 构建数据对象
            data = {
                "timestamp": timestamp,
                "type": "navigation",
                "source": source_id,
                "latitude": latitude,
                "longitude": longitude,
                "speed": speed,
                "course": course,
                "date": date_str,
                "time": time_str,
                "status": rmc.status,
                "magnetic_variation": float(rmc.mag_variation) if rmc.mag_variation else 0.0,
                "quality": "high" if is_high_quality else "low"
            }
            
            # 调用回调函数
            if self.on_processed_data and is_high_quality:
                try:
                    self.on_processed_data(data, source_id)
                    self.stats['published_messages'] += 1
                except Exception as e:
                    self.logger.error(f"数据回调出错: {str(e)}")
            
            return data
            
        except Exception as e:
            self.logger.error(f"处理RMC语句出错: {str(e)}")
            return None
    
    def _get_fix_type(self, fix_quality: int) -> str:
        """
        获取定位类型的文本描述
        
        Args:
            fix_quality: GGA语句中的定位质量值
            
        Returns:
            str: 定位类型描述
        """
        fix_types = {
            0: "no_fix",
            1: "gps_fix",
            2: "dgps_fix",
            4: "rtk_fix",
            5: "float_rtk",
            6: "estimated"
        }
        return fix_types.get(fix_quality, "unknown")
    
    def _update_sampling_rate(self, current_time: float):
        """
        更新估算的采样率
        
        Args:
            current_time: 当前时间戳
        """
        if self.sampling_window:
            # 计算与上一样本的时间间隔
            interval = current_time - self.sampling_window[-1]
            
            # 只有当间隔合理时才更新采样窗口
            if 0.01 < interval < 10.0:  # 0.1Hz到100Hz之间
                self.sampling_window.append(current_time)
                
                # 保持窗口大小
                if len(self.sampling_window) > self.max_sampling_window:
                    self.sampling_window.pop(0)
                    
                # 计算平均采样率
                if len(self.sampling_window) > 1:
                    total_interval = self.sampling_window[-1] - self.sampling_window[0]
                    if total_interval > 0:
                        rate = (len(self.sampling_window) - 1) / total_interval
                        self.stats['estimated_sampling_rate'] = rate
        else:
            # 第一个样本
            self.sampling_window.append(current_time)
    
    def update_rtcm_stats(self, rtcm_data: bytes):
        """
        更新RTCM统计信息
        
        Args:
            rtcm_data: RTCM二进制数据
        """
        self.rtcm_stats['bytes_received'] += len(rtcm_data)
        self.rtcm_stats['packets_received'] += 1
        self.rtcm_stats['last_rtcm_time'] = time.time()
    
    def create_gga_sentence(self, latitude: float, longitude: float, 
                          altitude: float = 0.0, quality: int = 1, 
                          satellites: int = 4, hdop: float = 1.0) -> str:
        """
        创建GGA语句
        
        Args:
            latitude: 纬度（度）
            longitude: 经度（度）
            altitude: 海拔（米）
            quality: 定位质量
            satellites: 卫星数
            hdop: 水平精度因子
            
        Returns:
            str: NMEA格式的GGA语句
        """
        # 转换为NMEA格式的经纬度
        lat_deg = int(latitude)
        lat_min = (latitude - lat_deg) * 60
        lat_str = f"{lat_deg:02d}{lat_min:09.6f}"
        lat_dir = "N" if latitude >= 0 else "S"
        
        lon_deg = int(longitude)
        lon_min = (longitude - lon_deg) * 60
        lon_str = f"{lon_deg:03d}{lon_min:09.6f}"
        lon_dir = "E" if longitude >= 0 else "W"
        
        # 获取当前时间
        current_time = time.gmtime()
        time_str = time.strftime("%H%M%S.00", current_time)
        
        # 构建GGA语句
        gga = f"$GPGGA,{time_str},{lat_str},{lat_dir},{lon_str},{lon_dir},{quality},{satellites:02d},{hdop:.1f},{altitude:.1f},M,0.0,M,,"
        
        # 添加校验和
        return self.nmea_parser.add_checksum(gga)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取数据处理器统计信息
        
        Returns:
            dict: 统计信息
        """
        stats = self.stats.copy()
        stats['rtcm'] = self.rtcm_stats.copy()
        stats['nmea_parser'] = self.nmea_parser.get_stats()
        
        # 添加时间相关信息
        current_time = time.time()
        stats['time'] = current_time
        
        if self.last_gga_time > 0:
            stats['gga_age'] = current_time - self.last_gga_time
            
        if self.last_rmc_time > 0:
            stats['rmc_age'] = current_time - self.last_rmc_time
            
        if self.last_fix_time > 0:
            stats['fix_age'] = current_time - self.last_fix_time
            
        if self.rtcm_stats['last_rtcm_time'] > 0:
            stats['rtcm_age'] = current_time - self.rtcm_stats['last_rtcm_time']
        
        return stats