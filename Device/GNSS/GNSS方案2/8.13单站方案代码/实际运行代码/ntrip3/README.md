# GNSS数据采集与处理系统

## 系统环境要求

- Python 3.7+
- 操作系统：Linux (推荐 Ubuntu 20.04 或更高版本)
- 硬件要求：支持串口通信的设备

## 安装指南

### 1. 创建并激活虚拟环境

```bash
# 创建虚拟环境
python3 -m venv env_gnss

# 激活虚拟环境
# Linux/Mac
source env_gnss/bin/activate
# Windows
env_gnss\Scripts\activate
```

### 2. 安装依赖库

```bash
# 安装所有依赖
pip install -r requirements.txt
```

## 项目结构

- `Ntrip.py`: GNSS网络客户端，通过MQTT协议发送数据
- `Temperature_MQTT.py`: 温度传感器数据采集与发布
- `Wind_MQTT.py`: 风速传感器数据采集与发布
- `GNSS_Subscription.py`: GNSS数据订阅端
- `Temperature_Subscription.py`: 温度数据订阅端
- `Wind_Subscription.py`: 风速数据订阅端
- `file_manager.py`: 文件管理系统
- `buffer_manager.py`: 数据缓冲管理器
- `Config_*.py`: 各模块配置文件

## 系统服务配置

### 创建systemd服务（Linux）

1. 创建Ntrip服务文件：

```bash
sudo nano /etc/systemd/system/ntrip.service
```

内容：
```
[Unit]
Description=GNSS Ntrip Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/path/to/project
ExecStart=/path/to/env_gnss/bin/python3 /path/to/project/Ntrip.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

2. 创建温度传感器服务文件：

```bash
sudo nano /etc/systemd/system/temperature.service
```

内容：
```
[Unit]
Description=Temperature Sensor Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/path/to/project
ExecStart=/path/to/env_gnss/bin/python3 /path/to/project/Temperature_MQTT.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

3. 启用并启动服务：

```bash
# 重新加载systemd配置
sudo systemctl daemon-reload

# 启用服务（开机自启）
sudo systemctl enable ntrip.service
sudo systemctl enable temperature.service

# 启动服务
sudo systemctl start ntrip.service
sudo systemctl start temperature.service

# 查看服务状态
sudo systemctl status ntrip.service
sudo systemctl status temperature.service
``` 