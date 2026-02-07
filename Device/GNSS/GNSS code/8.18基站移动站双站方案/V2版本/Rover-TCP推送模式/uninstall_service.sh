#!/bin/bash
# Rover服务卸载脚本
# 用于卸载Rover systemd服务

# 检查是否以root权限运行
if [ "$EUID" -ne 0 ]; then
  echo "请以root权限运行此脚本"
  exit 1
fi

# 设置变量
SERVICE_NAME="rover"
INSTALL_DIR="/opt/rover"

echo "===== Rover服务卸载程序 ====="

# 停止服务
echo "停止服务..."
systemctl stop $SERVICE_NAME

# 禁用服务
echo "禁用服务..."
systemctl disable $SERVICE_NAME

# 删除服务文件
echo "删除服务文件..."
rm -f /etc/systemd/system/${SERVICE_NAME}.service

# 重新加载systemd配置
echo "重新加载systemd配置..."
systemctl daemon-reload
systemctl reset-failed

# 询问是否删除安装目录
read -p "是否删除安装目录 $INSTALL_DIR? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
  echo "删除安装目录..."
  rm -rf $INSTALL_DIR
  echo "安装目录已删除"
else
  echo "保留安装目录"
fi

echo "===== 卸载完成 ====="
