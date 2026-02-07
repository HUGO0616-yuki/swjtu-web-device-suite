import logging
import serial
import paho.mqtt.client as mqtt
import json
import time
from datetime import datetime, timedelta
import sys
import os
from Config_RTK import *
from file_manager import FileManager
from SAMPLING import SamplingRateCalculator

class OptimizedRoverStation:
    """优化的移动站类，用于接收RTCM差分数据并输出高精度定位"""
    
    def __init__(self):
        """初始化移动站"""
        # 基础组件初始化
        self.file_manager = FileManager('rover')
        self.logger = self._setup_logging()
        self.gps = None
        self.mqtt_client = None
        
        # 采样率计算器
        self.sampling_calculator = SamplingRateCalculator(sample_size=30)
        self.auto_setup_completed = False
        self.rtcm_data_count = 0
        
        # 串口缓冲区管理
        self.buffer_check_interval = 30  # 每30秒检查一次
        self.last_buffer_check = time.time()
        
        # RTK设备管理
        self.rtk_reset_interval = 3600 * 8  # 每8小时重置一次
        self.last_rtk_reset = time.time()
        self.rtk_reset_commands = [
            b"$PMTK104*37\r\n",  # 全冷启动命令
            b"$PMTK101*32\r\n",  # 热启动命令
        ]
        
        # 状态跟踪
        self.current_status = {
            "time": "",
            "quality": 0,
            "satellites": 0,
            "latitude": 0.0,
            "longitude": 0.0,
            "hdop": 0.0,
            "status": "No Fix",
            "altitude": 0.0
        }
        
        # CSV字段定义
        self.csv_fields = [
            "Time (Beijing)",
            "Raw Data",
            "Latitude",
            "Longitude",
            "Altitude (m)",
            "Quality",
            "Satellites",
            "HDOP",
            "Status",
            "Fix Type"
        ]
        
        # GPGGA统计
        self.gpgga_stats = {
            "total_messages": 0,
            "quality_stats": {0: 0, 1: 0, 2: 0, 4: 0, 5: 0},
            "last_summary_time": time.time(),
            "summary_interval": 60  # 每分钟统计一次
        }
        
        # 初始化MQTT
        self._setup_mqtt()
        
        self.logger.info("移动站初始化完成")
    
    def _setup_logging(self):
        """设置日志记录"""
        logger = logging.getLogger("rover_station")
        logger.setLevel(logging.INFO)
        return logger
    
    def _setup_mqtt(self):
        """设置MQTT连接"""
        try:
            client_id = f"{ROVER_MQTT_AUTH['client_id']}_{int(time.time())}"
            self.mqtt_client = mqtt.Client(client_id)
            self.mqtt_client.username_pw_set(
                ROVER_MQTT_AUTH["username"], 
                ROVER_MQTT_AUTH["password"]
            )
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_message = self._on_message
            
            self.mqtt_client.connect(
                MQTT_CONFIG["broker"], 
                MQTT_CONFIG["port"], 
                MQTT_CONFIG["keepalive"]
            )
            self.mqtt_client.subscribe(MQTT_CONFIG["base_topic"])
            self.mqtt_client.loop_start()
            self.logger.info(f"MQTT已连接到 {MQTT_CONFIG['broker']}:{MQTT_CONFIG['port']}")
        except Exception as e:
            self.logger.error(f"MQTT连接失败: {str(e)}")
    
    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self.logger.info("MQTT连接成功")
            client.subscribe(MQTT_CONFIG["base_topic"])
        else:
            self.logger.error(f"MQTT连接失败，代码: {rc}")
    
    def _on_message(self, client, userdata, msg):
        """MQTT消息回调"""
        try:
            # 增加接收计数
            self.rtcm_data_count += 1
            
            # 自动化设置阶段
            if not self.auto_setup_completed and self.rtcm_data_count <= 30:
                # 添加采样并检查是否已收集足够样本
                if self.sampling_calculator.add_sample() and self.rtcm_data_count >= 30:
                    rate = self.sampling_calculator.calculate_rate()
                    self.logger.info(f"自动检测到数据采样率: {rate:.2f} Hz")
                    self._complete_auto_setup(rate)
                    
                # 前30条数据仅用于采样率计算，不处理
                if not self.auto_setup_completed:
                    return
            
            # 验证RTCM数据
            if self._is_valid_rtcm(msg.payload):
                self._process_rtcm_data(msg.payload)
                
        except Exception as e:
            self.logger.error(f"处理MQTT消息时出错: {str(e)}")
    
    def _complete_auto_setup(self, sampling_rate):
        """完成自动设置过程"""
        self.logger.info("=== 自动化设置阶段完成 ===")
        self.logger.info(f"数据采样率: {sampling_rate:.2f} Hz")
        
        # 设置串口
        self._setup_serial()
        
        # 检查网络和MQTT连接
        self._check_connections()
        
        # 标记自动设置完成
        self.auto_setup_completed = True
    
    def _check_connections(self):
        """检查各种连接状态"""
        # 检查MQTT连接
        if self.mqtt_client.is_connected():
            self.logger.info("MQTT连接正常")
        else:
            self.logger.warning("MQTT连接异常，尝试重连")
            try:
                self.mqtt_client.reconnect()
            except:
                self.logger.error("MQTT重连失败")
        
        # 检查串口连接
        if self.gps and self.gps.is_open:
            self.logger.info(f"串口连接正常: {ROVER_SERIAL_CONFIG['port']}")
        else:
            self.logger.warning("串口连接异常，尝试重连")
            self._setup_serial()
    
    def _is_valid_rtcm(self, data):
        """检查是否是有效的RTCM数据"""
        if len(data) < 3:
            return False
        if data[0] != 0xD3:  # RTCM3标准起始字节
            return False
        return True
    
    def _process_rtcm_data(self, data):
        """处理RTCM数据"""
        # 提取RTCM消息类型
        msg_length = (data[1] << 8) + data[2]
        msg_type = ((data[3] & 0xFC) >> 2) | ((data[4] & 0xF0) >> 4)
        
        # 写入到GPS模块
        if not self._write_to_gps(data):
            return
        
        # 读取GPS响应
        self._read_gps_response()
    
    def _setup_serial(self):
        """设置串口连接"""
        try:
            # 关闭现有连接
            if self.gps and self.gps.is_open:
                self.gps.close()
            
            # 建立新连接
            self.gps = serial.Serial(
                ROVER_SERIAL_CONFIG["port"],
                ROVER_SERIAL_CONFIG["baudrate"],
                timeout=ROVER_SERIAL_CONFIG["timeout"]
            )
            self.logger.info(f"串口已连接: {ROVER_SERIAL_CONFIG['port']}")
            
            # 配置GPS
            self._configure_gps()
        except Exception as e:
            self.logger.error(f"串口连接失败: {str(e)}")
    
    def _configure_gps(self):
        """配置GPS模块为移动站模式"""
        try:
            self.logger.info("配置GPS模块...")
            
            # 配置命令列表
            commands = [
                "$UNLOGALL",  # 清除所有输出
                "$GPMODE ROVER",  # 设置为移动站模式
                "$GPSOURCE AUTO",  # 自动选择RTK数据源
                "$GPMASK 10",  # 设置高度角掩码
                "$GPRTK 3D",  # 使用3D RTK解算
                "$GPDYNAMIC LOW",  # 低动态模式
                "$GPGGA 1",  # 每秒输出一次GPGGA数据
                "$SAVECONFIG"  # 保存配置
            ]
            
            # 发送配置命令
            for cmd in commands:
                self._send_gps_command(cmd)
                time.sleep(0.5)  # 命令间隔
                
            self.logger.info("GPS配置完成")
        except Exception as e:
            self.logger.error(f"配置GPS模块失败: {str(e)}")
    
    def _send_gps_command(self, cmd):
        """发送GPS命令"""
        if not (self.gps and self.gps.is_open):
            return None
        
        try:
            # 清空缓冲区
            self.gps.reset_input_buffer()
            
            # 发送命令
            full_cmd = f"{cmd}\r\n"
            self.gps.write(full_cmd.encode())
            
            # 等待响应
            time.sleep(0.5)
            if self.gps.in_waiting:
                response = self.gps.read(self.gps.in_waiting)
                return response.decode('ascii', errors='ignore').strip()
            return None
        except Exception as e:
            self.logger.error(f"发送GPS命令失败: {str(e)}")
            return None
    
    def _write_to_gps(self, data):
        """写入数据到GPS模块"""
        if not (self.gps and self.gps.is_open):
            self.logger.error("GPS未连接，尝试重连")
            self._setup_serial()
            return False
        
        try:
            bytes_written = self.gps.write(data)
            return True
        except serial.SerialException as e:
            self.logger.error(f"写入GPS数据失败: {str(e)}")
            self._setup_serial()
            return False
    
    def _read_gps_response(self):
        """读取GPS响应"""
        if not (self.gps and self.gps.is_open):
            return
        
        try:
            # 等待GPS处理数据
            time.sleep(0.1)
            
            if not self.gps.in_waiting:
                return
            
            # 读取数据
            response = self.gps.read(self.gps.in_waiting)
            if not response:
                return
            
            # 解析ASCII响应
            ascii_response = response.decode('ascii', errors='ignore')
            messages = ascii_response.strip().split('\r\n')
            
            for msg in messages:
                if not msg.strip():
                    continue
                if msg.startswith('$GPGGA'):
                    self._parse_gpgga(msg)
        except Exception as e:
            self.logger.error(f"读取GPS响应失败: {str(e)}")
    
    def _parse_gpgga(self, gpgga):
        """解析GPGGA数据"""
        try:
            # 验证校验和
            if '*' in gpgga:
                message, checksum = gpgga.split('*')
                calc_checksum = 0
                for c in message[1:]:  # 跳过$符号
                    calc_checksum ^= ord(c)
                if format(calc_checksum, '02X') != checksum.strip():
                    return False
            
            # 分割字段
            parts = gpgga.split(',')
            if len(parts) < 15:
                return False
            
            # 提取字段
            time_str = parts[1].strip()
            lat_str = parts[2].strip()
            lat_dir = parts[3].strip()
            lon_str = parts[4].strip()
            lon_dir = parts[5].strip()
            quality = int(parts[6]) if parts[6].strip() else 0
            satellites = int(parts[7]) if parts[7].strip() else 0
            hdop = float(parts[8]) if parts[8].strip() else 0.0
            altitude = float(parts[9]) if parts[9].strip() else 0.0
            
            # 转换坐标
            if lat_str and lon_str:
                lat = float(lat_str)
                lat_deg = int(lat / 100)
                lat_min = lat - lat_deg * 100
                latitude = lat_deg + lat_min / 60
                
                lon = float(lon_str)
                lon_deg = int(lon / 100)
                lon_min = lon - lon_deg * 100
                longitude = lon_deg + lon_min / 60
                
                if lat_dir == 'S':
                    latitude = -latitude
                if lon_dir == 'W':
                    longitude = -longitude
            else:
                latitude = 0.0
                longitude = 0.0
            
            # 获取状态描述
            status = self._get_quality_description(quality)
            
            # 转换为北京时间
            beijing_time = self._convert_to_beijing_time(time_str)
            
            # 更新统计信息
            self.gpgga_stats["total_messages"] += 1
            if quality in self.gpgga_stats["quality_stats"]:
                self.gpgga_stats["quality_stats"][quality] += 1
            
            # 更新当前状态
            self.current_status.update({
                "time": beijing_time,
                "raw_data": gpgga,
                "latitude": round(latitude, 8),
                "longitude": round(longitude, 8),
                "quality": quality,
                "satellites": satellites,
                "hdop": round(hdop, 2),
                "altitude": round(altitude, 2),
                "status": status
            })
            
            # 写入CSV
            self._write_to_csv(self.current_status)
            
            # 发布MQTT
            self._publish_to_mqtt(self.current_status)
            
            # 检查是否需要输出统计摘要
            current_time = time.time()
            if current_time - self.gpgga_stats["last_summary_time"] >= self.gpgga_stats["summary_interval"]:
                self._output_gpgga_summary()
                self.gpgga_stats["last_summary_time"] = current_time
            
            return True
        except Exception as e:
            self.logger.error(f"解析GPGGA数据失败: {str(e)}")
            return False
    
    def _get_quality_description(self, quality):
        """获取定位质量描述"""
        status_map = {
            0: "无定位",
            1: "单点定位",
            2: "差分定位",
            4: "RTK固定解",
            5: "RTK浮点解"
        }
        return status_map.get(quality, f"未知状态({quality})")
    
    def _convert_to_beijing_time(self, gps_time):
        """将GPS时间转换为北京时间"""
        try:
            if not gps_time or len(gps_time) < 6:
                return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 解析GPS时间 (HHMMSS.SS)
            hours = int(gps_time[:2])
            minutes = int(gps_time[2:4])
            seconds = float(gps_time[4:])
            
            # 获取当前UTC时间
            current_utc = datetime.utcnow()
            
            # 创建GPS时间的datetime对象
            gps_datetime = current_utc.replace(
                hour=hours,
                minute=minutes,
                second=int(seconds),
                microsecond=int((seconds % 1) * 1000000)
            )
            
            # 转换为北京时间 (UTC+8)
            beijing_time = gps_datetime + timedelta(hours=8)
            
            # 返回格式化的时间字符串
            return beijing_time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            self.logger.error(f"时间转换失败: {str(e)}")
            return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def _write_to_csv(self, data):
        """将数据写入CSV文件"""
        try:
            # 准备CSV数据
            csv_data = {
                "Time (Beijing)": data.get("time", ""),
                "Raw Data": data.get("raw_data", ""),
                "Latitude": str(data.get("latitude", "")),
                "Longitude": str(data.get("longitude", "")),
                "Altitude (m)": str(data.get("altitude", "")),
                "Quality": str(data.get("quality", "")),
                "Satellites": str(data.get("satellites", "")),
                "HDOP": str(data.get("hdop", "")),
                "Status": data.get("status", ""),
                "Fix Type": self._get_quality_description(data.get("quality", 0))
            }
            
            # 使用文件管理器写入数据
            self.file_manager.write_data(csv_data, self.csv_fields)
        except Exception as e:
            self.logger.error(f"写入CSV失败: {str(e)}")
    
    def _publish_to_mqtt(self, data):
        """发布数据到MQTT"""
        try:
            if self.mqtt_client and self.mqtt_client.is_connected():
                self.mqtt_client.publish(
                    MQTT_CONFIG["rover_topic"],
                    json.dumps(data),
                    qos=MQTT_CONFIG["rover_qos"]
                )
        except Exception as e:
            self.logger.error(f"发布MQTT消息失败: {str(e)}")
    
    def _output_gpgga_summary(self):
        """输出GPGGA消息统计摘要"""
        try:
            if self.gpgga_stats["total_messages"] == 0:
                return
                
            self.logger.info("\n=== GNSS状态统计 ===")
            self.logger.info(f"总消息数: {self.gpgga_stats['total_messages']}条")
            
            # 输出定位质量分布
            self.logger.info("定位质量分布:")
            for quality, count in self.gpgga_stats["quality_stats"].items():
                if count > 0:
                    quality_desc = self._get_quality_description(quality)
                    percentage = (count / self.gpgga_stats["total_messages"]) * 100
                    self.logger.info(f"  - {quality_desc}: {count}次 ({percentage:.1f}%)")
            
            # 重置统计数据
            self.gpgga_stats["total_messages"] = 0
            self.gpgga_stats["quality_stats"] = {0: 0, 1: 0, 2: 0, 4: 0, 5: 0}
        except Exception as e:
            self.logger.error(f"输出统计摘要失败: {str(e)}")
    
    def _check_serial_buffer(self):
        """检查串口缓冲区状态"""
        try:
            if not (self.gps and self.gps.is_open):
                return
                
            # 获取当前输入缓冲区等待字节数
            in_waiting = self.gps.in_waiting
            
            # 如果缓冲区积累超过阈值，清空
            if in_waiting > 4096:  # 4KB阈值
                self.logger.warning(f"串口缓冲区积累过多: {in_waiting}字节，执行清空操作")
                self.gps.reset_input_buffer()
        except Exception as e:
            self.logger.error(f"检查串口缓冲区失败: {str(e)}")
    
    def _reset_rtk_device(self):
        """重置RTK设备状态"""
        try:
            self.logger.info("执行RTK设备重置")
            
            # 保存当前串口配置
            if not (self.gps and self.gps.is_open):
                self._setup_serial()
                return
                
            # 发送重置命令
            for command in self.rtk_reset_commands:
                self.gps.write(command)
                time.sleep(1)
            
            # 清空缓冲区
            self.gps.reset_input_buffer()
            self.gps.reset_output_buffer()
            
            # 重新配置GPS
            self._configure_gps()
            
            self.logger.info("RTK设备重置完成")
        except Exception as e:
            self.logger.error(f"重置RTK设备失败: {str(e)}")
    
    def run(self):
        """主执行循环"""
        try:
            self.logger.info("移动站启动...")
            
            while True:
                current_time = time.time()
                
                # 定期检查串口缓冲区状态
                if current_time - self.last_buffer_check > self.buffer_check_interval:
                    self._check_serial_buffer()
                    self.last_buffer_check = current_time
                
                # 定期重置RTK设备
                if current_time - self.last_rtk_reset > self.rtk_reset_interval:
                    self._reset_rtk_device()
                    self.last_rtk_reset = current_time
                
                # 如果已完成自动设置，读取GPS数据
                if self.auto_setup_completed and self.gps and self.gps.is_open:
                    try:
                        if self.gps.in_waiting:
                            data = self.gps.read(self.gps.in_waiting)
                            if data:
                                ascii_response = data.decode('ascii', errors='ignore')
                                messages = ascii_response.strip().split('\r\n')
                                
                                for msg in messages:
                                    if msg.startswith('$GPGGA'):
                                        self._parse_gpgga(msg)
                    except Exception as e:
                        self.logger.error(f"读取GPS数据失败: {str(e)}")
                
                # 避免CPU占用过高
                time.sleep(0.01)
                
        except KeyboardInterrupt:
            self.logger.info("程序被用户中断")
        except Exception as e:
            self.logger.error(f"运行时错误: {str(e)}")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """清理资源"""
        self.logger.info("清理资源...")
        
        # 清理串口资源
        if self.gps and self.gps.is_open:
            try:
                self.gps.close()
                self.logger.info("串口已关闭")
            except:
                pass
        
        # 清理MQTT资源
        if self.mqtt_client:
            try:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()
                self.logger.info("MQTT已断开")
            except:
                pass
        
        # 清理文件资源
        if self.file_manager:
            try:
                self.file_manager.cleanup()
                self.file_manager.manage_old_files()
                self.logger.info("文件管理器已清理")
            except:
                pass
        
        self.logger.info("资源清理完成")


if __name__ == "__main__":
    rover = OptimizedRoverStation()
    rover.run() 