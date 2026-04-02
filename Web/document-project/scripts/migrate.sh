#!/bin/bash
# 数据库迁移脚本 - Linux/Mac
# 用法:
#   ./migrate.sh status       - 查看迁移状态
#   ./migrate.sh up           - 执行所有待处理迁移
#   ./migrate.sh up 003       - 执行到指定版本

set -e

# 设置项目根目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 切换到项目根目录
cd "$PROJECT_ROOT"

# 检查Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 Python3，请确保已安装 Python 3.10+"
    exit 1
fi

# 检查 pymysql
if ! python3 -c "import pymysql" &> /dev/null; then
    echo "安装 pymysql..."
    pip3 install pymysql
fi

# 执行迁移
python3 scripts/migrate.py "$@"
