# GNSS移动站系统

## 项目介绍

GNSS移动站系统是一个高精度、高频率(20Hz)的GNSS数据采集、处理和发布系统。系统接收来自基站的RTCM差分数据，结合本地GNSS接收机数据，实现厘米级甚至毫米级的定位精度。

主要功能：
- 20Hz频率的GNSS数据采集和处理
- RTCM差分数据接收与应用
- 高精度平滑处理(毫米级)
- TCP实时数据服务
- 自动化管理(自动重连、错误恢复、文件管理)
- Web仪表盘状态监控

## 系统要求

- Python 3.6+
- 串口设备(连接GNSS接收机)
- 网络连接(用于MQTT通信)
- Linux或Windows操作系统

## 安装指南

### 1. 克隆或下载项目

```bash
git clone <项目仓库地址>
cd <项目目录>
```

### 2. 安装依赖

使用提供的启动脚本会自动安装依赖，或者手动安装：

```bash
# 创建虚拟环境
python -m venv env_rover
source env_rover/bin/activate  # Linux
# 或
env_rover\Scripts\activate.bat  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 配置说明

### 主要配置文件

1. **Config_Rover.py**: 基本配置
   - MQTT连接参数
   - 串口参数
   - 日志配置

2. **Config_AutoManage.py**: 自动化管理配置
   - TCP服务配置
   - 平滑处理配置
   - 网络监控配置
   - 重连配置
   - 自动重置配置
   - 文件管理配置

### 配置串口

在`Config_Rover.py`中修改串口配置：

```python
SERIAL_CONFIG = {
    "port": "/dev/ttyS4",  # Linux，请根据实际串口设备修改
    # 或
    "port": "COM3",        # Windows，请根据实际串口设备修改
    "baudrate": 460800,    # 波特率
    # 其他参数...
}
```

### 配置MQTT

在`Config_Rover.py`中修改MQTT配置：

```python
MQTT_CONFIG = {
    "broker": "47.109.186.34",  # MQTT服务器地址
    "port": 1883,               # MQTT服务器端口
    "topic": "/Rover/RTCM/1",   # 发布主题
    "username": "Rover_CD",     # 用户名
    "password": "root123.",     # 密码
    "base_station_topic": "/Base/RTCM/1"  # 基站RTCM数据主题
}
```

## 启动系统

### Linux

```bash
# 添加执行权限
chmod +x start.sh

# 启动系统
./start.sh
```

### Windows

双击`start.bat`或在命令提示符中运行：

```
start.bat
```

## 使用Web仪表盘

系统启动后，Web仪表盘将在`http://localhost:8080`上运行。通过浏览器访问可以：

- 查看系统状态
- 监控卫星信息
- 查看网络连接状态
- 执行命令(重启服务、重置RTK设备)
- 更新配置

## TCP数据服务

系统提供TCP数据服务，默认监听`0.0.0.0:9999`。可以使用提供的测试客户端进行连接：

```bash
python test_tcp_client.py --host localhost --port 9999 --visualize
```

## 日志和数据文件

- 日志文件: `Rover/log/YYYYMMDD/GNSS_Rover.log`
- 数据文件: `data/rover_data_YYYYMMDD_HHMMSS.csv`

## 故障排除

### 串口连接问题

1. 检查串口设备是否存在
2. 检查串口权限(Linux)
3. 检查波特率设置是否正确
4. 检查串口是否被其他程序占用

### MQTT连接问题

1. 检查网络连接
2. 验证MQTT服务器地址和端口
3. 确认用户名和密码正确
4. 检查MQTT主题是否正确

### 数据接收异常

1. 检查GNSS接收机是否正常工作
2. 确认基站是否正常发送RTCM数据
3. 检查日志中的错误信息
4. 可能需要重置RTK设备(通过Web仪表盘或重启系统)

## 系统架构

系统由以下主要模块组成：

1. **Rover.py**: 主程序，协调各模块工作
2. **buffer_manager.py**: 缓冲区管理
3. **mm-smoothing.py**: 毫米级平滑处理
4. **TCP-service.py**: TCP数据服务
5. **webShow.py**: Web仪表盘
6. **NetworkMonitor.py**: 网络监控
7. **SatelliteMonitor.py**: 卫星监控
8. **recovery_manager.py**: 恢复管理
9. **file_manager.py**: 文件管理

## 许可证

[添加许可证信息]
