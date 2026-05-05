#!/bin/bash
# ============================================
# 使用 cpolar 创建免费隧道映射
# 在内网服务器上执行
# ============================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }

clear
echo "=============================================="
echo "   cpolar 隧道配置 - 免费公网访问"
echo "=============================================="
echo ""

# 检查 cpolar 是否安装
if ! command -v cpolar &> /dev/null; then
    log_warn "cpolar 未安装，正在安装..."

    # 一键安装 cpolar
    curl -L https://www.cpolar.com/static/downloads/install-release-cpolar.sh | sudo bash

    if [ $? -eq 0 ]; then
        log_info "cpolar 安装成功"
    else
        log_error "cpolar 安装失败"
        echo "请手动安装: https://www.cpolar.com/docs/"
        exit 1
    fi
fi

# 检查是否已登录
log_info "检查 cpolar 登录状态..."
if ! cpolar status &> /dev/null; then
    log_warn "cpolar 未登录，请先登录:"
    echo ""
    echo "1. 访问 https://dashboard.cpolar.com/signup"
    echo "2. 注册账号"
    echo "3. 获取 Authtoken"
    echo "4. 运行: cpolar authtoken <your-token>"
    echo ""
    read -p "按回车继续..."
fi

echo ""
log_info "创建隧道映射..."
echo ""

# ============================================
# 方案 1: 使用 cpolar 命令行创建隧道
# ============================================

log_info "启动隧道..."

# 前端隧道 (HTTP)
cpolar http 3002 &
FRONTEND_PID=$!
log_info "  前端隧道启动: 端口 3002"

# Document API (TCP)
cpolar tcp 8003 &
API_PID=$!
log_info "  Document API 隧道启动: 端口 8003"

# Shared API (TCP)
cpolar tcp 8011 &
AUTH_PID=$!
log_info "  Shared API 隧道启动: 端口 8011"

sleep 3

echo ""
log_info "====================================="
log_info "隧道已启动!"
log_info "====================================="
echo ""
echo "查看隧道状态和公网地址:"
echo "  cpolar status"
echo ""
echo "查看日志:"
echo "  journalctl -u cpolar -f"
echo "  或"
echo "  cpolar logs -f"
echo ""
echo "====================================="
echo ""

# 等待用户查看
read -p "按回车查看当前隧道状态..."

# 显示状态
cpolar status
