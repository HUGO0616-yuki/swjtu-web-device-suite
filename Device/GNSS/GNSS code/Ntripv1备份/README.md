# GNSS数据采集与处理系统

![Version](https://img.shields.io/badge/Version-1.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.11+-green)
![License](https://img.shields.io/badge/License-Proprietary-red)

## 📋 概述

GNSS数据采集与处理系统是一个用于实时采集、处理和传输GNSS数据和温度传感器数据的综合解决方案。系统采用MQTT协议进行数据传输，支持数据压缩存储和自动化管理，适用于需要高精度定位和环境监测的场景。

### 主要功能

- NTRIP协议RTK差分数据获取与处理
- Modbus协议温度传感器数据采集
- 数据自动压缩与长期存储管理
- 基于MQTT的实时数据传输
- 自动重连与错误恢复机制

## 🔧 系统要求

| 项目 | 要求 |
|------|------|
| 操作系统 | Linux (推荐 Ubuntu 20.04+) |
| Python版本 | 3.11+ |
| 内存 | 至少2GB RAM |
| 存储空间 | 至少16GB |
| 硬件 | 支持串口通信的设备 |

## 🚀 安装指南

### 创建并激活虚拟环境

```bash
# 创建虚拟环境
python3 -m venv env_rover

# 激活虚拟环境(Linux/Mac)
source env_rover/bin/activate

# 激活虚拟环境(Windows)
env_rover\Scripts\activate
```

### 安装依赖库

```bash
# 安装所有依赖
pip install -r requirements.txt
```

## 📁 项目结构

```
project/
├── Ntrip.py              # GNSS网络客户端
├── Temperature_MQTT.py   # 温度传感器数据采集
├── file_manager.py       # 文件管理系统
├── buffer_manager.py     # 数据缓冲管理器
├── mqtt_manager.py       # MQTT连接管理器
├── network_manager.py    # 网络连接管理器
├── error_logger.py       # 错误处理与日志模块
├── monitor_ntrip.sh      # 监控脚本
├── Config_*.py           # 配置文件
└── requirements.txt      # 依赖库列表
```

## 🔄 系统功能

**GNSS数据采集**

- 支持NTRIP协议获取RTK差分数据
- 自动重连机制，确保稳定连接
- 支持多种NMEA消息格式解析
- 数据质量监控与自动恢复

**温度数据采集**

- 支持Modbus协议温度传感器
- 温度异常报警机制
- 自动重连与错误恢复

**数据存储与管理**

- CSV格式数据存储，按小时自动分割
- 自动压缩与清理机制
- 可配置的数据保留期限

**网络通信**

- 基于MQTT协议的数据发布
- 断线自动重连，支持指数退避策略
- 消息队列缓存，防止数据丢失

**系统监控**

- 进程监控与自动恢复
- 资源使用监控
- 详细日志记录

## 💾 文件管理机制

系统实现了完善的文件管理机制，自动处理数据文件和日志文件：

**数据文件管理**

| 特性 | 说明 |
|------|------|
| 存储格式 | CSV文件，按小时自动分割 |
| 存储位置 | `/home/rock/{模块名}/csv/{日期}/` |
| 压缩策略 | 创建后1小时自动压缩为.gz格式 |
| 原始文件 | 压缩后删除原始CSV文件 |
| 压缩文件位置 | `/home/rock/{模块名}/zip/{日期}/` |
| 保留期限 | 压缩文件保留360天后自动删除 |

**日志文件管理**

| 特性 | 说明 |
|------|------|
| 日志位置 | 主日志：`/home/rock/logs/{日期}/`<br>模块日志：`/home/rock/{模块名}/log/{日期}/` |
| 压缩策略 | 创建后24小时自动压缩为.gz格式 |
| 原始文件 | 压缩后删除原始日志文件 |
| 压缩文件位置 | 对应目录的`zip`子目录中 |
| 保留期限 | 压缩后的日志文件保留60天后自动删除 |

**存储空间估算**

- **数据文件**：约9.3GB（360天，每周约180MB压缩数据）
- **日志文件**：约120MB（60天，每天约2MB压缩日志）
- **总存储需求**：约9.5GB

## ⚙️ 系统服务配置

**使用统一服务（推荐）**

1. 创建统一服务文件：

```bash
sudo nano /etc/systemd/system/gnss-services.service
```

内容：
```ini
[Unit]
Description=GNSS and Temperature Services
After=network.target

[Service]
Type=forking
User=root
Group=root
WorkingDirectory=/home/rock
ExecStart=/bin/bash /home/rock/start_all_services.sh
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

2. 创建启动脚本：

```bash
sudo nano /home/rock/start_all_services.sh
```

内容：
```bash
#!/bin/bash
# 设置日志文件
LOG_FILE="/tmp/gnss_services.log"

# 清空之前的日志
> $LOG_FILE

# 记录启动时间
echo "===== GNSS服务启动 $(date '+%Y-%m-%d %H:%M:%S') =====" >> $LOG_FILE

# 设置环境变量
export PROJECT_DIR="/home/rock"
export ENV_PATH="/root/env_rover"

# 激活虚拟环境
source $ENV_PATH/bin/activate

# 启动监控脚本
echo "启动监控脚本..." >> $LOG_FILE
/bin/bash $PROJECT_DIR/monitor_ntrip.sh > /dev/null 2>&1 &
MONITOR_PID=$!
echo "监控脚本已启动，PID: $MONITOR_PID" >> $LOG_FILE

# 启动Ntrip程序
echo "启动Ntrip程序..." >> $LOG_FILE
python3 $PROJECT_DIR/Ntrip.py > /dev/null 2>&1 &
NTRIP_PID=$!
echo "Ntrip程序已启动，PID: $NTRIP_PID" >> $LOG_FILE

# 启动温度监控程序
echo "启动温度监控程序..." >> $LOG_FILE
python3 $PROJECT_DIR/Temperature_MQTT.py > /dev/null 2>&1 &
TEMP_PID=$!
echo "温度监控程序已启动，PID: $TEMP_PID" >> $LOG_FILE

# 将PID写入文件，方便后续管理
echo $NTRIP_PID > /tmp/ntrip.pid
echo $TEMP_PID > /tmp/temperature.pid
echo $MONITOR_PID > /tmp/monitor.pid

echo "所有服务启动完成 - $(date '+%Y-%m-%d %H:%M:%S')" >> $LOG_FILE
```

3. 设置执行权限：

```bash
sudo chmod +x /home/rock/start_all_services.sh
```

4. 启用并启动服务：

```bash
# 重新加载systemd配置
sudo systemctl daemon-reload
# 启用服务（开机自启）
sudo systemctl enable gnss-services.service
# 启动服务
sudo systemctl start gnss-services.service
# 查看服务状态
sudo systemctl status gnss-services.service
```

**单独服务配置（可选）**

<details>
<summary>点击展开详细配置</summary>

1. 创建Ntrip服务文件：

```bash
sudo nano /etc/systemd/system/ntrip.service
```

内容：
```ini
[Unit]
Description=GNSS Ntrip Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/home/rock
ExecStart=/root/env_rover/bin/python3 /home/rock/Ntrip.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

2. 创建温度传感器服务文件：

```bash
sudo nano /etc/systemd/system/temperature-mqtt.service
```

内容：
```ini
[Unit]
Description=Temperature Sensor Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/home/rock
ExecStart=/root/env_rover/bin/python3 /home/rock/Temperature_MQTT.py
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
sudo systemctl enable temperature-mqtt.service
# 启动服务
sudo systemctl start ntrip.service
sudo systemctl start temperature-mqtt.service
# 查看服务状态
sudo systemctl status ntrip.service
sudo systemctl status temperature-mqtt.service
```
</details>

## 🔍 系统监控与维护

**查看服务状态**

```bash
# 查看统一服务状态
sudo systemctl status gnss-services.service
# 查看日志
cat /tmp/gnss_services.log
```
**检查数据文件**
```bash
# 查看当日数据文件
ls -la /home/rock/Ntrip/csv/$(date +%Y%m%d)/
ls -la /home/rock/Temperature/csv/$(date +%Y%m%d)/
# 查看压缩文件
ls -la /home/rock/Ntrip/zip/
ls -la /home/rock/Temperature/zip/
```

**检查存储空间**
```bash
# 查看存储空间使用情况
df -h
# 查看数据目录大小
du -sh /home/rock/Ntrip/zip/
du -sh /home/rock/Temperature/zip/
du -sh /home/rock/logs/
```

**手动管理文件**
```bash
# 手动触发文件管理（在Python环境中）
python3 -c "from file_manager import FileManager; fm = FileManager('ntrip'); fm.manage_old_files()"
```
## ⚙️ 配置说明

系统的主要配置文件包括：
- `Config_Ntrip.py`: NTRIP客户端配置
- `Config_Temper.py`: 温度传感器配置
- `Config_FileManager.py`: 文件管理配置

**关键配置项**

| 配置项 | 值 |
|-------|-----|
| 数据文件保留期限 | 360天 |
| 日志文件保留期限 | 60天 |
| MQTT服务器设置 | 在各模块配置文件中设置 |
| 串口设置 | 在各模块配置文件中设置 |

## ❓ 故障排除

**服务无法启动**

1. 检查日志文件：
```bash
cat /tmp/gnss_services.log
```

2. 检查Python环境：
```bash
source /root/env_rover/bin/activate
pip list | grep paho-mqtt
```

3. 检查串口权限：
```bash
ls -l /dev/ttyS4
ls -l /dev/ttyACM1
```

**数据文件未生成**

1. 检查目录权限：
```bash
ls -la /home/rock/Ntrip/csv/
ls -la /home/rock/Temperature/csv/
```

2. 手动运行程序测试：
```bash
source /root/env_rover/bin/activate
python3 /home/rock/Ntrip.py
```

**MQTT连接问题**

1. 检查网络连接：
```bash
ping -c 4 [MQTT服务器地址]
```

2. 检查MQTT配置：
```bash
grep -r "BROKER\|broker" /home/rock/*.py
```

## 📞 联系与支持

如有问题，请自行解决doge