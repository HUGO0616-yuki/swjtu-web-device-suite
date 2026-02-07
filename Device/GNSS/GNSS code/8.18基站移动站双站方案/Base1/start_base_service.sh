#!/bin/bash
# 文件名: start_base_service.sh
# 简化版：激活虚拟环境，启动runner，启动监控脚本

# 设置项目目录（使用脚本所在目录作为项目目录）
export PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 切换到项目目录
cd $PROJECT_DIR

# 设置虚拟环境路径
VENV_DIR="/root/env_rover/bin/activate"

# 激活虚拟环境
source "$VENV_DIR"

# 设置环境变量，传递虚拟环境信息给监控脚本
export VENV_DIR="/root/env_rover"
export VENV_ACTIVATED=1

# 启动监控脚本
/bin/bash $PROJECT_DIR/monitor_base.sh > /dev/null 2>&1 &

# 创建日志目录（如果不存在）
mkdir -p $PROJECT_DIR/log

# 启动Base程序（前台运行）
echo "启动Base程序，日志将写入 $PROJECT_DIR/log/base_console.log"
exec python $PROJECT_DIR/runner.py > $PROJECT_DIR/log/base_console.log 2>&1
