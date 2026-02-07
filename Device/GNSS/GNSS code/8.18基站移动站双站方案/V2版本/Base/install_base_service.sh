#!/bin/bash
# 文件名: install_base_service.sh
# 用途: 安装Base站服务到systemd系统

# 获取当前目录的绝对路径
CURRENT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "当前目录: $CURRENT_DIR"

# 确保脚本以root权限运行
if [ "$(id -u)" -ne 0 ]; then
    echo "请使用root权限运行此脚本"
    echo "例如: sudo $0"
    exit 1
fi

# 设置服务文件路径
SERVICE_NAME="base-GNSS"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

# 创建服务文件
echo "创建systemd服务文件..."
if [ -f "base.service" ]; then
    # 从base.service文件读取内容并替换路径
    sed "s|/path/to/base/directory|$CURRENT_DIR|g" base.service > $SERVICE_FILE
    echo "已从base.service模板创建服务文件"
else
    # 如果模板文件不存在，则直接创建服务文件
    cat > $SERVICE_FILE << EOF
[Unit]
Description=Base Station GNSS Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$CURRENT_DIR
ExecStart=/bin/bash $CURRENT_DIR/start_base_service.sh
Restart=always
RestartSec=10
StandardOutput=syslog
StandardError=syslog
SyslogIdentifier=base-station

[Install]
WantedBy=multi-user.target
EOF
    echo "已创建服务文件（未使用模板）"
fi

# 设置执行权限
echo "设置脚本执行权限..."
chmod +x "$CURRENT_DIR/start_base_service.sh"
chmod +x "$CURRENT_DIR/monitor_base.sh"

# 重新加载systemd配置
echo "重新加载systemd配置..."
systemctl daemon-reload

# 启用服务
echo "启用服务，设置开机自启动..."
systemctl enable $SERVICE_NAME

echo "服务安装完成。"
echo "使用以下命令管理服务:"
echo "  启动: sudo systemctl start $SERVICE_NAME"
echo "  停止: sudo systemctl stop $SERVICE_NAME"
echo "  重启: sudo systemctl restart $SERVICE_NAME"
echo "  查看状态: sudo systemctl status $SERVICE_NAME"
echo "  查看日志: sudo journalctl -u $SERVICE_NAME"
echo ""
echo "是否现在启动服务? (y/n)"
read -r answer
if [ "$answer" = "y" ] || [ "$answer" = "Y" ]; then
    echo "启动服务..."
    systemctl start $SERVICE_NAME
    sleep 2
    systemctl status $SERVICE_NAME
fi
