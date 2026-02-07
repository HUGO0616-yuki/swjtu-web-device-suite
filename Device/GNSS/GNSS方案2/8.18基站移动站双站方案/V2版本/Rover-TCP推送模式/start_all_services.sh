#!/bin/bash
# 文件名: start_all_services.sh
# 简化版：激活虚拟环境，启动Rover程序和监控脚本

# 设置项目目录（使用脚本所在目录作为项目目录）
export PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 切换到项目目录
cd $PROJECT_DIR

# 设置conda环境名称
CONDA_ENV="env_rover"

# 初始化conda
# 注意：根据您的conda安装方式，可能需要调整以下路径
source /root/.bashrc
# 或者使用以下命令（取决于conda的安装位置）
# source /home/cat/miniconda3/etc/profile.d/conda.sh
# source /opt/conda/etc/profile.d/conda.sh

# 激活conda环境
echo "激活conda环境: $CONDA_ENV"
conda activate $CONDA_ENV

# 检查conda环境是否成功激活
if [ $? -ne 0 ]; then
    echo "错误: 无法激活conda环境 $CONDA_ENV"
    exit 1
fi

# 验证Python环境
echo "Python路径: $(which python)"
echo "Python版本: $(python --version)"

# 设置环境变量，传递虚拟环境信息给监控脚本
export CONDA_ENV_NAME=$CONDA_ENV
export CONDA_ACTIVATED=1

# 创建日志目录（如果不存在）
mkdir -p $PROJECT_DIR/log

# 启动监控脚本
echo "启动监控脚本..."
/bin/bash $PROJECT_DIR/monitor_rover.sh > /dev/null 2>&1 &
MONITOR_PID=$!
echo $MONITOR_PID > /tmp/monitor.pid
echo "监控脚本已启动，PID: $MONITOR_PID"

# 短暂等待
sleep 1

# 启动TCP服务
echo "启动TCP服务..."
python $PROJECT_DIR/TCP-service.py > $PROJECT_DIR/log/tcp_service.log 2>&1 &
TCP_PID=$!
echo $TCP_PID > /tmp/tcp-service.pid
echo "TCP服务已启动，PID: $TCP_PID"

# 启动Web仪表盘
echo "启动Web仪表盘..."
python $PROJECT_DIR/webShow.py > $PROJECT_DIR/log/webshow.log 2>&1 &
WEB_PID=$!
echo $WEB_PID > /tmp/webshow.pid
echo "Web仪表盘已启动，PID: $WEB_PID"

# 启动Rover程序（后台运行）
echo "启动Rover程序，日志将写入 $PROJECT_DIR/log/rover_console.log"
python $PROJECT_DIR/Rover.py > $PROJECT_DIR/log/rover_console.log 2>&1 &
ROVER_PID=$!
echo $ROVER_PID > /tmp/rover.pid
echo "Rover程序已启动，PID: $ROVER_PID"

# 保持脚本运行，避免systemd认为服务已退出
wait $ROVER_PID