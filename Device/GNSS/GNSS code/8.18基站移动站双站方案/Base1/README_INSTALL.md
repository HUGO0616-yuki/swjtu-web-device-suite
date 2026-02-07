# Base站安装与配置指南

本文档提供了Base站程序的安装、配置和自动启动的详细说明。

## 1. 系统要求

- Python 3.6 或更高版本
- 支持的操作系统: Windows, Linux
- 依赖库: pyserial>=3.5, paho-mqtt>=1.5.0

## 2. 安装依赖

```bash
pip install pyserial>=3.5 paho-mqtt>=1.5.0
```

## 3. 配置Base站

编辑 `Config_Base.py` 文件，根据您的环境设置以下参数:

### 3.1 串口设置

```python
BASE_SERIAL_CONFIG = {
    "port": "COM10",       # Windows上的串口名称
    # "port": "/dev/ttyS4",  # Linux上的串口名称
    "baudrate": 115200,    # 波特率
    "timeout": 0.05,       # 串口超时设置
    "dsrdtr": False,       # DSR/DTR流控制
    "rtscts": False        # RTS/CTS流控制
}
```

### 3.2 MQTT设置

```python
MQTT_CONFIG = {
    "broker": "47.109.186.34",  # MQTT服务器地址
    "port": 1883,               # MQTT服务器端口
    "keepalive": 60,            # MQTT保持连接时间
    "base_qos": 2,              # 基站QoS级别
    "base_topic": "/Base/RTCM/1",  # 基站数据主题
}

BASE_MQTT_AUTH = {
    "client_id": "BASE_ChengDu",
    "username": "Base_CD",
    "password": "root123."
}
```

## 4. 手动启动Base站

您可以通过以下命令手动启动Base站:

```bash
# 直接启动Base站
python runner.py

# 或使用启动脚本
bash start_base_service.sh
```

## 5. 设置为系统服务 (自动启动)

### 5.1 Windows系统

1. 创建一个批处理文件 `start_base.bat`:

```batch
@echo off
cd /d %~dp0
start pythonw runner.py
```

2. 将此批处理文件的快捷方式放入启动文件夹:
   - 按下 `Win+R`，输入 `shell:startup`，点击确定
   - 将创建的批处理文件的快捷方式复制到打开的文件夹中

### 5.2 Linux系统

使用提供的安装脚本自动设置systemd服务:

```bash
# 赋予脚本执行权限
chmod +x install_base_service.sh

# 以root权限运行安装脚本
sudo ./install_base_service.sh
```

安装脚本将:
1. 创建systemd服务文件
2. 设置开机自启动
3. 提供服务管理命令

安装完成后，您可以使用以下命令管理服务:
- 启动: `sudo systemctl start base-station`
- 停止: `sudo systemctl stop base-station`
- 重启: `sudo systemctl restart base-station`
- 查看状态: `sudo systemctl status base-station`
- 查看日志: `sudo journalctl -u base-station`

## 6. 监控与故障恢复

系统包含一个监控脚本 `monitor_base.sh`，它会:
1. 定期检查Base站程序是否在运行
2. 监控网络连接状态
3. 在检测到故障时自动重启服务

监控脚本的日志保存在 `/var/log/base_monitor.log`，重启事件记录在 `/tmp/base_restart.log`。

## 7. 故障排除

如果遇到问题，请检查:

1. **串口连接问题**
   - 确认串口设备名称是否正确
   - 检查硬件连接是否牢固
   - 使用 `test_serial.py` 测试串口连接

2. **网络连接问题**
   - 确认MQTT服务器地址和端口是否正确
   - 检查网络连接是否正常
   - 验证MQTT认证信息是否正确

3. **服务启动问题**
   - 检查日志文件中的错误信息
   - 确认Python版本和依赖库是否正确安装
   - 验证脚本执行权限是否正确

## 8. 日志文件位置

- Base站程序日志: `log/base_station_YYYYMMDD_HHMMSS.log`
- 监控脚本日志: `/var/log/base_monitor.log`
- 重启事件记录: `/tmp/base_restart.log`
- 系统服务日志: `sudo journalctl -u base-station`
