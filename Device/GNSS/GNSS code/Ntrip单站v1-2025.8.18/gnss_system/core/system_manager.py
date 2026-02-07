"""
系统管理器 - 系统核心控制器
负责协调各个模块的工作，处理系统启动、停止和异常恢复
"""

import os
import sys
import time
import logging
import threading
from datetime import datetime

# 导入配置管理器
from config.config_manager import ConfigManager

# 导入工具模块
from utils.threading_utils import SafeThread
from utils.buffer_manager import BufferManager

# 导入通信模块
# from communication.mqtt_client import MQTTClient
# from communication.ntrip_client import NtripClient
# from communication.serial_manager import SerialManager

# 导入数据处理模块
# from data.data_processor import DataProcessor

# 导入监控模块
# from monitoring.health_monitor import HealthMonitor

# 导入恢复模块
# from recovery.auto_recovery import RecoveryManager

class SystemManager:
    """系统管理器类，协调各模块工作"""
    
    def __init__(self, config_path=None):
        """
        初始化系统管理器
        
        Args:
            config_path: 配置文件路径，默认为None，使用默认配置
        """
        # 设置日志记录器
        self.logger = logging.getLogger("SystemManager")
        self.logger.info("初始化系统管理器")
        
        # 系统状态
        self.is_running = False
        self.components = {}
        self.start_time = time.time()
        
        # 初始化配置管理器，不再需要legacy_support
        self.config_manager = ConfigManager(config_path, legacy_support=False)
        # 获取配置
        self.config = self.config_manager.get_all()
        
        # 确保必要的目录和文件存在
        self._ensure_directories()
        
        # 初始化缓冲区管理器
        self.buffer_manager = BufferManager(self.config.get('buffer', {}))
        # 将缓冲区管理器添加到组件中
        self.components['buffer_manager'] = self.buffer_manager
        
        # 初始化监控组件
        self._init_monitoring()
        
        # 初始化通信组件
        self._init_communication()
        
        # 初始化数据处理组件
        self._init_data_processing()
        
        # 初始化恢复机制
        self._init_recovery()
        """
        
        self.logger.info("系统管理器初始化完成")

    def _ensure_directories(self):
        """确保必要的目录和文件存在"""
        try:
            # 获取文件路径配置
            file_paths = self.config.get('file_paths', {})
            base_dir = file_paths.get('base_dir', '.')
            
            # 创建日志目录
            log_dir = os.path.join(base_dir, file_paths.get('log_dir', 'logs'))
            os.makedirs(log_dir, exist_ok=True)
            self.logger.info(f"确保日志目录存在: {log_dir}")
            
            # 创建数据目录
            data_dir = os.path.join(base_dir, file_paths.get('data_dir', 'data'))
            os.makedirs(data_dir, exist_ok=True)
            self.logger.info(f"确保数据目录存在: {data_dir}")
            
            # 创建配置目录
            config_dir = os.path.join(base_dir, file_paths.get('config_dir', 'config'))
            os.makedirs(config_dir, exist_ok=True)
            self.logger.info(f"确保配置目录存在: {config_dir}")
            
            # 创建按日期分组的子目录
            today = datetime.now().strftime('%Y%m%d')
            date_log_dir = os.path.join(log_dir, today)
            os.makedirs(date_log_dir, exist_ok=True)
            self.logger.info(f"确保日期日志目录存在: {date_log_dir}")
            
            # 创建归档目录
            archive_dir = os.path.join(data_dir, 'archive')
            os.makedirs(archive_dir, exist_ok=True)
            self.logger.info(f"确保归档目录存在: {archive_dir}")
            
            # 创建状态目录
            state_dir = os.path.join(data_dir, 'state')
            os.makedirs(state_dir, exist_ok=True)
            self.logger.info(f"确保状态目录存在: {state_dir}")
            
        except Exception as e:
            self.logger.error(f"创建目录时出错: {str(e)}")
            
    # 已使用ConfigManager替换临时配置加载方法
    
    def _init_monitoring(self):
        """初始化监控组件"""
        self.logger.info("初始化监控组件")
        # TODO: 在监控模块实现后取消注释
        """
        from monitoring.health_monitor import HealthMonitor
        from monitoring.resource_monitor import ResourceMonitor
        from monitoring.satellite_monitor import SatelliteMonitor
        
        # 创建监控组件
        self.components['health_monitor'] = HealthMonitor(self.config_manager.get('monitoring'))
        self.components['resource_monitor'] = ResourceMonitor()
        self.components['satellite_monitor'] = SatelliteMonitor(
            callback=self.handle_satellite_issue
        )
        """
    
    def _init_communication(self):
        """初始化通信组件"""
        self.logger.info("初始化通信组件")
        # TODO: 在通信模块实现后取消注释
        """
        from communication.mqtt_client import MQTTClient
        from communication.ntrip_client import NtripClient
        from communication.serial_manager import SerialManager
        
        # 创建通信组件
        mqtt_config = self.config_manager.get('mqtt')
        ntrip_config = self.config_manager.get('ntrip')
        serial_config = self.config_manager.get('serial')
        
        self.components['mqtt_client'] = MQTTClient(
            mqtt_config,
            on_connect=self.handle_mqtt_connect,
            on_disconnect=self.handle_mqtt_disconnect
        )
        
        self.components['ntrip_client'] = NtripClient(
            ntrip_config,
            on_data_received=self.handle_rtcm_data
        )
        
        self.components['serial_manager'] = SerialManager(
            serial_config,
            on_data_received=self.handle_nmea_data
        )
        """
    
    def _init_data_processing(self):
        """初始化数据处理组件"""
        self.logger.info("初始化数据处理组件")
        # TODO: 在数据处理模块实现后取消注释
        """
        from data.data_processor import DataProcessor
        from data.file_manager import FileManager
        
        # 创建数据处理组件
        self.components['data_processor'] = DataProcessor(
            on_processed_data=self.handle_processed_data
        )
        
        self.components['file_manager'] = FileManager(
            self.config_manager.get('file_paths')
        )
        """
    
    def _init_recovery(self):
        """初始化恢复机制"""
        self.logger.info("初始化恢复机制")
        # TODO: 在恢复模块实现后取消注释
        """
        from recovery.auto_recovery import RecoveryManager
        from recovery.state_manager import StateManager
        
        # 创建恢复组件
        self.components['recovery_manager'] = RecoveryManager(self)
        self.components['state_manager'] = StateManager(
            self.config_manager.get('recovery')
        )
        
        # 尝试从上次状态恢复
        self.components['state_manager'].load_last_state()
        """
    
    def start(self):
        """启动系统"""
        self.logger.info("启动系统")
        self.is_running = True
        
        # TODO: 在其他模块实现后取消注释
        """
        # 按顺序启动各组件
        start_order = [
            'buffer_manager',
            'resource_monitor',
            'health_monitor',
            'serial_manager',
            'mqtt_client',
            'ntrip_client',
            'satellite_monitor'
        ]
        
        for component_name in start_order:
            try:
                component = self.components.get(component_name)
                if component:
                    self.logger.info(f"启动组件: {component_name}")
                    component.start()
            except Exception as e:
                self.logger.error(f"启动组件 {component_name} 失败: {str(e)}")
                self.handle_component_failure(component_name, e)
        """
        
        # 启动主循环
        try:
            self._main_loop()
        except KeyboardInterrupt:
            self.logger.info("接收到中断信号，正在停止系统")
        except Exception as e:
            self.logger.critical(f"主循环异常: {str(e)}", exc_info=True)
        finally:
            self.stop()
    
    def _main_loop(self):
        """系统主循环"""
        self.logger.info("进入系统主循环")
        
        while self.is_running:
            try:
                # 定期记录系统状态
                current_time = int(time.time())
                
                # 每分钟记录一次系统运行时间
                if current_time % 60 == 0:
                    runtime = time.time() - self.start_time
                    self.logger.info(f"系统已运行: {runtime/60:.1f}分钟")
                
                # 每5分钟记录一次缓冲区状态
                if current_time % 300 == 0 and self.buffer_manager:
                    buffer_stats = self.buffer_manager.get_stats()
                    buffer_sizes = buffer_stats.get('current_buffer_sizes', {})
                    self.logger.info(f"缓冲区状态: 已添加={buffer_stats.get('total_added', 0)}, "
                                    f"已刷新={buffer_stats.get('total_flushed', 0)}, "
                                    f"当前大小={buffer_sizes}")
            except Exception as e:
                self.logger.error(f"主循环处理错误: {str(e)}")
            
            # 避免CPU过载
            time.sleep(1)
    
    def stop(self):
        """停止系统"""
        self.logger.info("停止系统")
        self.is_running = False
        
        # TODO: 在其他模块实现后取消注释
        """
        # 按反序停止各组件
        stop_order = [
            'ntrip_client',
            'mqtt_client', 
            'serial_manager',
            'satellite_monitor',
            'health_monitor',
            'resource_monitor',
            'buffer_manager'
        ]
        
        for component_name in stop_order:
            try:
                component = self.components.get(component_name)
                if component:
                    self.logger.info(f"停止组件: {component_name}")
                    component.stop()
            except Exception as e:
                self.logger.error(f"停止组件 {component_name} 失败: {str(e)}")
        
        # 保存状态
        self.components['state_manager'].save_state()
        """
        
        self.logger.info("系统已停止")
    
    # 事件处理程序，将在实现其他模块后添加
    def handle_nmea_data(self, data):
        """处理NMEA数据"""
        pass
    
    def handle_rtcm_data(self, data):
        """处理RTCM数据"""
        pass
    
    def handle_processed_data(self, data, source_id="default"):
        """
        处理已解析的位置数据
        
        Args:
            data: 处理后的数据
            source_id: 数据源标识，默认为"default"
        """
        # 使用缓冲区管理器存储数据
        if self.buffer_manager:
            should_flush = self.buffer_manager.add_data(source_id, data)
            
            # 如果缓冲区已满或应该刷新，则处理数据
            if should_flush or self.buffer_manager.should_flush(source_id):
                buffered_data = self.buffer_manager.get_buffer_data(source_id)
                
                # 如果有MQTT客户端组件且已连接，发送数据
                mqtt_client = self.components.get('mqtt_client')
                if mqtt_client and mqtt_client.is_connected():
                    topic = f"{self.config['mqtt']['topic']}/{source_id}"
                    mqtt_client.publish_data(topic, buffered_data)
                
                # 如果有文件管理器组件，保存数据
                file_manager = self.components.get('file_manager')
                if file_manager:
                    file_manager.write_data(source_id, buffered_data)
    
    def handle_satellite_issue(self, issue):
        """处理卫星问题"""
        pass
    
    def handle_component_failure(self, component_name, error):
        """处理组件失败"""
        pass
    
    def handle_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        pass
    
    def handle_mqtt_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        pass
