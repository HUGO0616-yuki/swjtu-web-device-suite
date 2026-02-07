"""
配置管理器 - 管理系统配置，支持动态重载和验证
"""

import os
import sys
import logging
import importlib
import copy
from datetime import datetime

# 导入默认配置
from config.default_config import DEFAULT_CONFIG

class ConfigManager:
    """配置管理器类，处理配置加载、验证和重载"""
    
    def __init__(self, config_path=None, legacy_support=True):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径，如果为None则使用默认配置
            legacy_support: 是否支持旧版本配置，默认为True
        """
        self.logger = logging.getLogger("ConfigManager")
        self.config_path = config_path
        self.legacy_support = legacy_support
        
        # 初始化为默认配置的深拷贝（防止修改默认值）
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        
        # 旧版兼容模式已移除
        if self.legacy_support:
            self.logger.info("旧版兼容模式已弃用，将使用用户配置文件")
        
        # 加载用户配置（如果有）
        if config_path:
            try:
                user_config = self._load_config(config_path)
                self._merge_config(user_config)
                self.logger.info(f"已加载用户配置: {config_path}")
            except Exception as e:
                self.logger.error(f"加载用户配置失败: {str(e)}")
        
        # 验证配置有效性
        self._validate_config()
    
    def _get_default_config(self):
        """获取默认配置"""
        return copy.deepcopy(DEFAULT_CONFIG)
    
    def _load_config(self, config_path):
        """
        从Python模块或JSON文件加载配置
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            dict: 加载的配置
            
        Raises:
            ImportError: 当无法导入配置模块时
            ValueError: 当配置文件格式不支持时
        """
        if config_path.endswith('.py'):
            # 如果是Python文件，作为模块导入
            module_name = os.path.basename(config_path).replace('.py', '')
            spec = importlib.util.spec_from_file_location(module_name, config_path)
            if not spec:
                raise ImportError(f"无法加载配置文件: {config_path}")
                
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # 提取配置字典
            config = {}
            
            # 检查模块是否有USER_CONFIG属性（适配user_config.py）
            if hasattr(module, 'USER_CONFIG'):
                return module.USER_CONFIG
                
            # 检查模块是否有DEFAULT_CONFIG属性
            if hasattr(module, 'DEFAULT_CONFIG'):
                return module.DEFAULT_CONFIG
                
            # 否则，提取所有*_CONFIG变量
            for key in dir(module):
                if key.endswith('_CONFIG'):
                    section = key.replace('_CONFIG', '').lower()
                    config[section] = getattr(module, key)
            return config
            
        elif config_path.endswith('.json'):
            # 如果是JSON文件
            import json
            with open(config_path, 'r') as f:
                return json.load(f)
        else:
            raise ValueError(f"不支持的配置文件格式: {config_path}")
    
    def _merge_config(self, user_config):
        """
        将用户配置合并到当前配置中
        
        Args:
            user_config: 用户配置字典
        """
        # 遍历用户配置的每个部分
        for section, values in user_config.items():
            if section in self.config:
                # 如果是已有部分，更新现有值
                if isinstance(self.config[section], dict) and isinstance(values, dict):
                    self.config[section].update(values)
                else:
                    self.config[section] = values
            else:
                # 如果是新部分，直接添加
                self.config[section] = values
    
    def _validate_config(self):
        """
        验证配置合法性
        
        Returns:
            bool: 配置是否有效
        """
        valid = True
        
        # 检查MQTT配置
        if 'mqtt' in self.config:
            mqtt = self.config['mqtt']
            required_fields = ['broker', 'port', 'topic']
            for field in required_fields:
                if field not in mqtt:
                    self.logger.error(f"MQTT配置缺少必要字段: {field}")
                    valid = False
        else:
            self.logger.error("配置中缺少MQTT部分")
            valid = False
        
        # 检查NTRIP配置
        if 'ntrip' in self.config:
            ntrip = self.config['ntrip']
            required_fields = ['ip', 'port', 'mountpoint']
            for field in required_fields:
                if field not in ntrip:
                    self.logger.error(f"NTRIP配置缺少必要字段: {field}")
                    valid = False
        else:
            self.logger.error("配置中缺少NTRIP部分")
            valid = False
        
        # 检查串口配置
        if 'serial' in self.config:
            serial = self.config['serial']
            required_fields = ['port', 'baudrate']
            for field in required_fields:
                if field not in serial:
                    self.logger.error(f"串口配置缺少必要字段: {field}")
                    valid = False
        else:
            self.logger.error("配置中缺少串口部分")
            valid = False
        
        # 如果有温度传感器配置，检查其必要字段
        if 'temperature_mqtt' in self.config:
            temp_mqtt = self.config['temperature_mqtt']
            required_fields = ['broker', 'port', 'topic']
            for field in required_fields:
                if field not in temp_mqtt:
                    self.logger.error(f"温度MQTT配置缺少必要字段: {field}")
                    valid = False
                    
        # 如果有温度串口配置，检查其必要字段
        if 'temperature_serial' in self.config:
            temp_serial = self.config['temperature_serial']
            required_fields = ['port', 'baudrate']
            for field in required_fields:
                if field not in temp_serial:
                    self.logger.error(f"温度串口配置缺少必要字段: {field}")
                    valid = False
        
        return valid
    
    def get(self, section, default=None):
        """
        获取指定部分的配置
        
        Args:
            section: 配置部分名称
            default: 如果部分不存在返回的默认值
            
        Returns:
            dict: 配置部分，如果不存在则返回默认值
        """
        return self.config.get(section, default)
    
    def set(self, section, key, value):
        """
        设置配置值
        
        Args:
            section: 配置部分
            key: 配置键
            value: 配置值
            
        Returns:
            bool: 是否设置成功
        """
        if section not in self.config:
            self.config[section] = {}
        
        self.config[section][key] = value
        self.logger.debug(f"配置已更新: {section}.{key} = {value}")
        return True
    
    def reload(self):
        """
        重新加载配置
        
        Returns:
            bool: 是否重载成功
        """
        if not self.config_path:
            self.logger.warning("没有指定配置文件路径，无法重载")
            return False
            
        try:
            # 备份当前配置
            old_config = copy.deepcopy(self.config)
            
            # 重新加载配置
            self.config = self._get_default_config()
            
            # 旧版兼容模式已移除
            if self.legacy_support:
                self.logger.info("旧版兼容模式已弃用，重载将使用用户配置文件")
            
            # 加载用户配置
            user_config = self._load_config(self.config_path)
            self._merge_config(user_config)
            
            # 验证新配置
            if not self._validate_config():
                # 如果验证失败，恢复旧配置
                self.logger.error("新配置验证失败，恢复旧配置")
                self.config = old_config
                return False
                
            self.logger.info("配置重载成功")
            return True
        except Exception as e:
            self.logger.error(f"重载配置失败: {str(e)}")
            return False
    
    def save(self, path=None):
        """
        保存当前配置到文件
        
        Args:
            path: 保存路径，如果为None则使用当前配置路径
            
        Returns:
            bool: 是否保存成功
        """
        save_path = path or self.config_path
        
        if not save_path:
            save_path = f"config_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            
        try:
            # 根据文件格式选择保存方式
            if save_path.endswith('.json'):
                import json
                with open(save_path, 'w') as f:
                    json.dump(self.config, f, indent=4)
            elif save_path.endswith('.py'):
                with open(save_path, 'w') as f:
                    f.write("# 配置文件 - 自动生成于 " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "\n\n")
                    
                    # 对于每个配置部分，生成单独的变量
                    for section, values in self.config.items():
                        var_name = f"{section.upper()}_CONFIG"
                        f.write(f"{var_name} = ")
                        
                        # 使用repr来保持Python字典格式
                        import pprint
                        formatted_dict = pprint.pformat(values, indent=4)
                        f.write(formatted_dict)
                        f.write("\n\n")
                        
                    # 添加DEFAULT_CONFIG变量
                    f.write("# 汇总所有配置\n")
                    f.write("DEFAULT_CONFIG = {\n")
                    for i, section in enumerate(self.config.keys()):
                        f.write(f"    \"{section}\": {section.upper()}_CONFIG")
                        if i < len(self.config) - 1:
                            f.write(",")
                        f.write("\n")
                    f.write("}\n")
            else:
                # 默认保存为JSON
                import json
                if not save_path.endswith('.json'):
                    save_path += '.json'
                with open(save_path, 'w') as f:
                    json.dump(self.config, f, indent=4)
                    
            self.logger.info(f"配置已保存到: {save_path}")
            return True
        except Exception as e:
            self.logger.error(f"保存配置失败: {str(e)}")
            return False
    
    def get_all(self):
        """
        获取所有配置
        
        Returns:
            dict: 所有配置
        """
        return copy.deepcopy(self.config)