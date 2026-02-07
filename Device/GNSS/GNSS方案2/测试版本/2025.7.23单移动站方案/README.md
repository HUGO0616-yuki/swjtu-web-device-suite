# 统一网络状态管理器

这个项目实现了一个统一的网络状态管理器，用于解决GNSS数据采集系统中多处网络连接检查导致的冗余问题。通过事件驱动模式、指数退避算法和共享网络状态信息，提高了系统的效率和稳定性。

## 主要特点

1. **统一管理网络连接**：集中管理所有网络连接，避免重复检查
2. **事件驱动模式**：只在出现实际问题时才进行检查和通知
3. **指数退避算法**：根据连接失败次数动态调整重试间隔
4. **动态调整检查频率**：根据网络稳定性自动调整检查频率
5. **共享网络状态**：所有组件共享同一个网络状态信息
6. **一次性通知机制**：网络状态变化时一次性通知所有依赖组件

## 文件说明

- `network_manager.py`: 网络状态管理器的核心实现
- `network_integration.py`: 展示如何将网络管理器集成到现有项目中

## 安装方法

1. 将`network_manager.py`和`network_integration.py`复制到项目目录中
2. 在项目中导入网络管理器

```python
from network_manager import network_manager, ConnectionEvent
```

## 使用方法

### 1. 启动网络管理器

```python
# 启动网络管理器
network_manager.start()
```

### 2. 注册需要监控的连接

```python
# 注册NTRIP连接
network_manager.register_connection(
    "ntrip",                      # 连接ID
    check_ntrip_function,         # 检查连接状态的函数
    reconnect_ntrip_function,     # 重新连接的函数
    depends_on_network=True       # 是否依赖基础网络连接
)

# 注册MQTT连接
network_manager.register_connection(
    "mqtt",
    check_mqtt_function,
    reconnect_mqtt_function,
    depends_on_network=True
)
```

### 3. 添加事件监听器

```python
# 添加连接事件监听器
network_manager.add_event_listener("ntrip", ConnectionEvent.CONNECTED, on_ntrip_connected)
network_manager.add_event_listener("ntrip", ConnectionEvent.DISCONNECTED, on_ntrip_disconnected)

# 使用通配符监听所有连接的事件
network_manager.add_event_listener("*", ConnectionEvent.ERROR, on_connection_error)
```

### 4. 检查连接状态

```python
# 检查基础网络连接
is_network_available = network_manager.check_network()

# 检查特定连接
is_ntrip_connected = network_manager.check_connection("ntrip")
is_mqtt_connected = network_manager.check_connection("mqtt")
```

### 5. 获取状态信息

```python
# 获取所有连接状态
all_status = network_manager.get_connection_status()

# 获取特定连接状态
ntrip_status = network_manager.get_connection_status("ntrip")

# 获取统计信息
stats = network_manager.get_stats()
```

### 6. 强制重连

```python
# 强制重新连接NTRIP
network_manager.force_reconnect("ntrip")
```

### 7. 停止网络管理器

```python
# 程序结束时停止网络管理器
network_manager.stop()
```

## 集成到现有项目

要将网络管理器集成到现有的NTRIP项目中，请参考`network_integration.py`中的`setup_network_monitoring`函数：

```python
def setup_network_monitoring(ntrip_client):
    # 集成网络管理器
    net_manager = integrate_network_manager(ntrip_client)
    
    # 修改NTRIP客户端
    modify_ntrip_client(ntrip_client)
    
    # 初始检查
    net_manager.check_network(force=True)
    
    logger.info("网络监控设置完成")
    
    return net_manager
```

## 示例

```python
from network_manager import network_manager
from network_integration import setup_network_monitoring

# 假设已有NTRIP客户端实例
ntrip_client = GNSSNetClient()

# 设置网络监控
net_mgr = setup_network_monitoring(ntrip_client)

# 现在可以使用统一的网络管理器检查连接状态
if net_mgr.check_connection("ntrip"):
    print("NTRIP连接正常")
else:
    print("NTRIP连接断开")
```

## 优势

1. **减少网络操作**：避免多处重复的网络检查
2. **提高系统稳定性**：统一管理连接状态和重连逻辑
3. **降低资源消耗**：动态调整检查频率，减少不必要的网络操作
4. **简化错误处理**：集中处理网络错误和重连逻辑
5. **提供全局网络状态**：所有组件可以共享同一个网络状态信息

## 注意事项

1. 确保检查函数和重连函数不会抛出未处理的异常
2. 网络管理器使用守护线程，主程序结束时会自动停止
3. 在多线程环境中使用时，网络管理器内部已实现线程安全 