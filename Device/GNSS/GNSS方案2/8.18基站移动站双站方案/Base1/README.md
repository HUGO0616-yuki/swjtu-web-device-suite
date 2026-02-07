# 基站数据处理程序

## 概述

该基站程序负责接收GNSS模块数据，提取RTCM差分修正数据，并通过MQTT发布给移动站。程序满足以下要求：

1. 通过串口获取GNSS模块数据
2. 使用115200波特率进行数据传输
3. 基站以10Hz频率输出数据
4. 对原始数据进行处理，提取适合发送给移动站的RTCM数据

## 文件结构

- `BaseStation.py` - 主程序文件，包含基站的核心功能
- `Config_Base.py` - 配置文件，包含串口、MQTT和其他设置
- `buffer_manager.py` - 数据缓存管理模块
- `file_manager.py` - 文件管理模块，用于日志和数据存储
- `nmea_parser.py` - NMEA语句解析模块
- `rtcm_processor.py` - RTCM数据处理模块
- `runner.py` - 启动脚本，包含环境检查和程序启动功能
- `test_serial.py` - 串口测试工具，用于验证硬件连接

## 安装依赖

程序依赖以下Python包：

```bash
pip install pyserial>=3.5 paho-mqtt>=1.5.0
```

## 配置

在启动前，请检查并根据需要修改`Config_Base.py`文件中的配置：

1. 串口设置
   - 端口名称（COM口或/dev/ttyXX）
   - 波特率（默认115200）
   - 流控制选项

2. MQTT设置
   - 服务器地址和端口
   - 认证信息
   - 主题名称

## 使用方法

### 启动基站

使用以下命令启动基站：

```bash
python runner.py
```

启动脚本会自动检查环境、依赖和配置，然后启动基站服务。

### 测试串口连接

使用以下命令测试串口连接：

```bash
python test_serial.py COM10  # Windows
# 或
python test_serial.py /dev/ttyS4  # Linux
```

可以指定波特率和测试时长：

```bash
python test_serial.py COM10 -b 115200 -d 30
```

## 数据流

1. 从GPS模块接收混合数据流（NMEA + RTCM）
2. 分离NMEA和RTCM数据
3. 解析NMEA数据以获取位置信息
4. 提取和验证RTCM消息
5. 将RTCM消息通过MQTT发布给移动站

## 日志

日志文件存储在`log`目录下，格式为`base_station_YYYYMMDD_HHMMSS.log`。可以通过修改`Config_Base.py`中的`LOG_CONFIG["level"]`调整日志详细程度。

## 故障排除

1. **串口连接问题**
   - 检查硬件连接
   - 验证端口名称和权限
   - 使用`test_serial.py`测试连接

2. **数据接收问题**
   - 验证波特率设置
   - 检查GPS模块配置
   - 查看日志文件中的错误信息

3. **MQTT连接问题**
   - 检查网络连接
   - 验证MQTT服务器地址和凭据
   - 检查防火墙设置
