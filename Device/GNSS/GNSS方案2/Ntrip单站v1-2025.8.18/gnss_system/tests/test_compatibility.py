"""
配置兼容性和缓冲区管理测试脚本
"""

import sys
import os
import time
import logging
import json

# 添加项目根目录到系统路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("CompatibilityTest")

def test_config_compatibility():
    """测试配置兼容性"""
    logger.info("===== 测试配置兼容性 =====")
    
    from config.config_compatibility import config_compatibility
    
    # 尝试加载旧版配置
    legacy_config = config_compatibility.load_legacy_config()
    
    if legacy_config:
        logger.info("成功加载旧版配置:")
        # 打印加载的配置内容（仅显示键）
        for section in legacy_config:
            if isinstance(legacy_config[section], dict):
                section_keys = list(legacy_config[section].keys())
                logger.info(f"  - {section}: {section_keys}")
            else:
                logger.info(f"  - {section}: {legacy_config[section]}")
        
        # 确认重要配置部分存在
        required_sections = ['mqtt', 'ntrip', 'serial']
        missing_sections = [section for section in required_sections if section not in legacy_config]
        
        if missing_sections:
            logger.warning(f"警告: 缺少必要配置部分: {missing_sections}")
        else:
            logger.info("所有必要配置部分均已加载")
            
        # 检查是否成功加载了温度配置
        if any(section.startswith('temperature') for section in legacy_config):
            logger.info("成功加载温度配置部分")
        else:
            logger.warning("未找到温度配置部分")
            
        return True
    else:
        logger.error("无法加载旧版配置")
        return False

def test_config_manager():
    """测试配置管理器"""
    logger.info("===== 测试配置管理器 =====")
    
    from config.config_manager import ConfigManager
    
    # 创建配置管理器（开启旧版配置支持）
    config_manager = ConfigManager(legacy_support=True)
    
    # 获取所有配置
    all_config = config_manager.get_all()
    
    if all_config:
        logger.info("成功加载配置:")
        # 打印配置部分
        for section in all_config:
            logger.info(f"  - {section}")
            
        # 测试获取特定部分
        mqtt_config = config_manager.get('mqtt')
        ntrip_config = config_manager.get('ntrip')
        
        if mqtt_config and ntrip_config:
            logger.info(f"MQTT主题: {mqtt_config.get('topic')}")
            logger.info(f"NTRIP挂载点: {ntrip_config.get('mountpoint')}")
            
            # 尝试更改配置
            old_client_id = mqtt_config.get('client_id')
            new_client_id = f"test_client_{int(time.time())}"
            
            config_manager.set('mqtt', 'client_id', new_client_id)
            updated_mqtt = config_manager.get('mqtt')
            
            if updated_mqtt.get('client_id') == new_client_id:
                logger.info(f"成功更新配置: client_id 从 {old_client_id} 到 {new_client_id}")
                return True
            else:
                logger.error("更新配置失败")
                return False
        else:
            logger.error("无法获取MQTT或NTRIP配置")
            return False
    else:
        logger.error("配置管理器初始化失败")
        return False

def test_buffer_manager():
    """测试缓冲区管理器"""
    logger.info("===== 测试缓冲区管理器 =====")
    
    from utils.buffer_manager import BufferManager
    
    # 创建缓冲区管理器
    buffer_config = {
        'max_buffer_size': 100,
        'flush_interval': 2,
        'batch_size': 10,
        'queue_size': 200
    }
    buffer_manager = BufferManager(buffer_config)
    
    # 测试添加数据
    test_data = [
        {"timestamp": time.time(), "value": i, "test": True}
        for i in range(15)
    ]
    
    # 添加到不同的数据源
    source_ids = ["gga", "rmc", "temperature"]
    
    for source_id in source_ids:
        for data in test_data:
            # 添加一个源标识
            data_with_source = data.copy()
            data_with_source["source"] = source_id
            should_flush = buffer_manager.add_data(source_id, data_with_source)
            
            if should_flush:
                logger.info(f"数据源 {source_id} 的缓冲区已满")
    
    # 检查缓冲区大小
    sizes = buffer_manager.get_all_buffer_sizes()
    logger.info(f"当前缓冲区大小: {sizes}")
    
    # 获取统计信息
    stats = buffer_manager.get_stats()
    logger.info(f"缓冲区统计: 添加={stats['total_added']}, 已满计数={stats['buffer_full_count']}")
    
    # 测试刷新逻辑
    for source_id in source_ids:
        if buffer_manager.should_flush(source_id):
            logger.info(f"数据源 {source_id} 应当刷新")
            data = buffer_manager.get_buffer_data(source_id)
            logger.info(f"已刷新数据源 {source_id}，获取了 {len(data)} 条数据")
            
    # 等待刷新间隔
    logger.info("等待刷新间隔...")
    time.sleep(buffer_config['flush_interval'] + 0.5)
    
    # 再次检查刷新
    for source_id in source_ids:
        if buffer_manager.should_flush(source_id):
            logger.info(f"由于时间间隔，数据源 {source_id} 应当刷新")
    
    # 清空特定缓冲区
    buffer_manager.clear_buffer("gga")
    logger.info(f"清空后的缓冲区大小: {buffer_manager.get_all_buffer_sizes()}")
    
    # 清空所有缓冲区
    buffer_manager.clear_buffer()
    final_sizes = buffer_manager.get_all_buffer_sizes()
    logger.info(f"全部清空后的缓冲区大小: {final_sizes}")
    
    # 检查是否成功清空
    if all(size == 0 for size in final_sizes.values()):
        logger.info("缓冲区管理器测试通过")
        return True
    else:
        logger.error("缓冲区清空操作失败")
        return False

def main():
    """主函数"""
    logger.info("开始运行兼容性测试...")
    
    # 运行测试
    config_compat_result = test_config_compatibility()
    config_manager_result = test_config_manager()
    buffer_manager_result = test_buffer_manager()
    
    # 汇总结果
    results = {
        "配置兼容性测试": "通过" if config_compat_result else "失败",
        "配置管理器测试": "通过" if config_manager_result else "失败",
        "缓冲区管理器测试": "通过" if buffer_manager_result else "失败",
    }
    
    logger.info("===== 测试结果汇总 =====")
    for test, result in results.items():
        logger.info(f"{test}: {result}")
    
    all_passed = all([config_compat_result, config_manager_result, buffer_manager_result])
    if all_passed:
        logger.info("所有测试通过!")
        return 0
    else:
        logger.error("部分测试失败")
        return 1

if __name__ == "__main__":
    sys.exit(main())
