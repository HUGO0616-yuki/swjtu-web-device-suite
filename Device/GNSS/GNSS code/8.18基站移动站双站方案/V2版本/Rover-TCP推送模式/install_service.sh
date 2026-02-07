#!/bin/bash
# Rover服务安装脚本
# 用于将Rover服务安装为systemd服务

# 检查是否以root权限运行
if [ "$EUID" -ne 0 ]; then
  echo "请以root权限运行此脚本"
  exit 1
fi

# 设置变量
CURRENT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_NAME="rover"
SERVICE_FILE="${SERVICE_NAME}.service"
USER_NAME="cat"  # 请替换为实际运行服务的用户名

echo "===== Rover服务安装程序 ====="
echo "当前目录: $CURRENT_DIR"
echo "服务将以用户 $USER_NAME 身份运行"

# 设置执行权限
echo "设置脚本执行权限..."
chmod +x $CURRENT_DIR/start_all_services.sh
chmod +x $CURRENT_DIR/monitor_rover.sh

# 确保脚本中的路径正确
echo "更新服务文件中的路径..."
sed -i "s|WorkingDirectory=.*|WorkingDirectory=$CURRENT_DIR|g" $SERVICE_FILE
sed -i "s|ExecStart=.*|ExecStart=/bin/bash $CURRENT_DIR/start_all_services.sh|g" $SERVICE_FILE
sed -i "s|User=.*|User=$USER_NAME|g" $SERVICE_FILE

# 复制服务文件
echo "安装systemd服务文件..."
cp $CURRENT_DIR/$SERVICE_FILE /etc/systemd/system/

# 重新加载systemd配置
echo "重新加载systemd配置..."
systemctl daemon-reload

# 启用服务
echo "启用服务开机自启动..."
systemctl enable $SERVICE_NAME

echo "===== 安装完成 ====="
echo "您可以使用以下命令管理服务:"
echo "启动服务: systemctl start $SERVICE_NAME"
echo "停止服务: systemctl stop $SERVICE_NAME"
echo "重启服务: systemctl restart $SERVICE_NAME"
echo "查看状态: systemctl status $SERVICE_NAME"
echo "查看日志: journalctl -u $SERVICE_NAME -f"