#!/bin/bash
#
# EC20 GNSS 差分系统安装脚本
# 用于安装依赖、设置权限等
#

# 使用彩色输出
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}======================================${NC}"
echo -e "${BLUE}   EC20 GNSS 差分系统安装程序       ${NC}"
echo -e "${BLUE}======================================${NC}"

# 检查是否以root权限运行
if [ "$EUID" -ne 0 ]; then
  echo -e "${YELLOW}注意: 未以root权限运行，某些操作可能需要提权${NC}"
fi

# 创建目录
echo -e "${YELLOW}创建必要目录...${NC}"
mkdir -p /home/radxa/logs
mkdir -p /home/radxa/RoverStation/csv
mkdir -p /home/radxa/RoverStation/raw
mkdir -p /home/radxa/RoverStation/smoothed

# 设置执行权限
echo -e "${YELLOW}设置脚本执行权限...${NC}"
chmod +x start_base.sh
chmod +x start_rover.sh
chmod +x network_init.py
chmod +x ec20_setup.py
chmod +x update_mqtt_config.py
chmod +x ec20_monitor.py

# 安装依赖
echo -e "${YELLOW}正在安装Python依赖...${NC}"
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo -e "${RED}安装Python依赖失败，尝试使用pip3...${NC}"
    pip3 install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo -e "${RED}安装依赖失败，请手动安装以下包:${NC}"
        echo "pyserial paho-mqtt numpy"
    fi
fi

# 检查串口访问权限
echo -e "${YELLOW}检查串口访问权限...${NC}"
current_user=$(whoami)

if [ -e "/dev/ttyUSB0" ] || [ -e "/dev/ttyUSB1" ] || [ -e "/dev/ttyUSB2" ]; then
    # 检查当前用户是否在dialout组中
    if id -nG "$current_user" | grep -qw "dialout"; then
        echo -e "${GREEN}用户 $current_user 已在dialout组中，可以访问串口设备${NC}"
    else
        echo -e "${YELLOW}添加当前用户到dialout组以访问串口设备...${NC}"
        if [ "$EUID" -eq 0 ]; then
            usermod -a -G dialout "$current_user"
            echo -e "${GREEN}已将用户 $current_user 添加到dialout组${NC}"
            echo -e "${YELLOW}请注销并重新登录以使权限生效${NC}"
        else
            echo -e "${YELLOW}请以root权限运行以下命令:${NC}"
            echo "sudo usermod -a -G dialout $current_user"
            echo -e "${YELLOW}然后注销并重新登录以使权限生效${NC}"
        fi
    fi
else
    echo -e "${YELLOW}未检测到USB串口设备，请确保EC20模块已连接${NC}"
fi

# 创建requirements.txt
echo -e "${YELLOW}创建依赖文件...${NC}"
cat > requirements.txt << EOF
pyserial>=3.4
paho-mqtt>=1.5.0
numpy>=1.19.0
EOF

echo -e "${GREEN}安装完成!${NC}"
echo -e "${YELLOW}使用说明:${NC}"
echo -e "  1. 启动基站: ${GREEN}./start_base.sh${NC}"
echo -e "  2. 启动移动站: ${GREEN}./start_rover.sh${NC}"
echo -e "  3. 监控EC20状态: ${GREEN}python ec20_monitor.py${NC}"
echo ""
echo -e "${YELLOW}注意:${NC}"
echo "  - 请确保EC20模块已连接并且SIM卡已插入"
echo "  - 如果使用不同的物联网卡，请修改APN设置"
echo "  - 默认配置使用公共MQTT服务器，可能需要根据您的网络环境进行调整"
echo ""
echo -e "${BLUE}如需帮助，请参阅文档或联系技术支持${NC}" 