#!/bin/bash
#
# 基站启动脚本
# 用于EC20模块物联网卡环境下启动基站
#

# 脚本目录
SCRIPT_DIR=$(dirname "$(readlink -f "$0")")
cd "$SCRIPT_DIR"

# 项目路径
PROJECT_DIR="/home/radxa"
CONFIG_FILE="$PROJECT_DIR/Config_RTK.py"

# 日志路径
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/base_station_$(date +%Y%m%d_%H%M%S).log"

# 确保日志目录存在
mkdir -p "$LOG_DIR"

# 使用彩色输出
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}======================================${NC}"
echo -e "${BLUE}        GNSS基站启动程序            ${NC}"
echo -e "${BLUE}======================================${NC}"

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}错误: 未找到Python3${NC}"
    echo "请安装Python3后再运行此脚本"
    exit 1
fi

# 检查Python依赖
echo -e "${YELLOW}正在检查Python依赖...${NC}"
python3 -c "
import sys
missing = []
for pkg in ['serial', 'paho.mqtt.client']:
    try:
        __import__(pkg)
    except ImportError:
        missing.append(pkg)
if missing:
    print('缺少以下Python包: ' + ', '.join(missing))
    sys.exit(1)
else:
    print('所有依赖已安装')
    sys.exit(0)
"

if [ $? -ne 0 ]; then
    echo -e "${YELLOW}正在安装缺少的依赖...${NC}"
    pip install pyserial paho-mqtt
    if [ $? -ne 0 ]; then
        echo -e "${RED}安装依赖失败，请手动安装：${NC}"
        echo "pip install pyserial paho-mqtt"
        exit 1
    fi
fi

# 初始化EC20网络
echo -e "${YELLOW}正在初始化EC20网络连接...${NC}"
python3 network_init.py --apn mobile
if [ $? -ne 0 ]; then
    echo -e "${RED}EC20网络连接失败!${NC}"
    echo "请检查:"
    echo "  1. EC20模块是否正确连接"
    echo "  2. SIM卡是否插入并激活"
    echo "  3. APN设置是否正确(默认'mobile'表示移动物联网卡)"
    echo ""
    echo "您可以尝试手动运行: python3 network_init.py --apn [您的APN] --force"
    echo "支持的预设APN: mobile(移动), unicom(联通), telecom(电信)"
    
    # 询问是否继续
    read -p "是否继续启动基站程序? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# 更新MQTT配置
echo -e "${YELLOW}正在更新MQTT配置...${NC}"
python3 update_mqtt_config.py --config "$CONFIG_FILE" --use-preset public
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}MQTT配置更新失败，将使用默认配置${NC}"
fi

# 启动基站
echo -e "${GREEN}正在启动基站程序...${NC}"
echo -e "${YELLOW}日志将保存到: $LOG_FILE${NC}"
echo -e "${YELLOW}按Ctrl+C终止程序${NC}"

# 启动基站程序，日志同时输出到终端和文件
python3 $PROJECT_DIR/BaseStation.py 2>&1 | tee "$LOG_FILE"

# 捕获退出状态
exit_status=$?

if [ $exit_status -ne 0 ]; then
    echo -e "${RED}基站程序异常退出，退出码: $exit_status${NC}"
    echo "详细日志请查看: $LOG_FILE"
else
    echo -e "${GREEN}基站程序已关闭${NC}"
fi

exit $exit_status 