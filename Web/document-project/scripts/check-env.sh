#!/bin/bash
# 环境变量预检查脚本
# 在部署前验证所有必需的环境变量是否已正确配置

set -e

echo "========================================"
echo "🔍 环境变量预检查"
echo "========================================"
echo

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0
WARNINGS=0

# 检查函数
check_var() {
    local var_name=$1
    local var_value=${!var_name}
    local min_length=$2
    local is_required=$3
    local description=$4

    if [ -z "$var_value" ]; then
        if [ "$is_required" = "true" ]; then
            echo -e "${RED}❌ $var_name${NC} - $description (必需)"
            ERRORS=$((ERRORS + 1))
        else
            echo -e "${YELLOW}⚠️  $var_name${NC} - $description (可选)"
            WARNINGS=$((WARNINGS + 1))
        fi
        return 1
    fi

    if [ -n "$min_length" ]; then
        actual_length=${#var_value}
        if [ $actual_length -lt $min_length ]; then
            echo -e "${RED}❌ $var_name${NC} - 长度不足 ($actual_length < $min_length)"
            ERRORS=$((ERRORS + 1))
            return 1
        fi
    fi

    echo -e "${GREEN}✅ $var_name${NC} - OK"
    return 0
}

# 检查必需的环境变量
echo "检查必需的环境变量..."
echo "----------------------"

# 从 .env 文件加载变量（如果存在）
if [ -f .env ]; then
    echo "发现 .env 文件，正在加载..."
    set -a
    source .env
    set +a
    echo
fi

# JWT 配置
check_var "SECRET_KEY" 64 true "JWT 签名密钥"

# 内部 API 密钥
check_var "INTERNAL_API_KEY" 32 true "服务间通信密钥"

# 数据库配置
check_var "MYSQL_ROOT_PASSWORD" 16 true "MySQL root 密码"
check_var "MYSQL_PASSWORD" 16 true "MySQL 应用用户密码"
check_var "DOCUMENT_DB_PASSWORD" 16 true "Document 数据库密码"

# Redis 配置
check_var "REDIS_PASSWORD" 16 false "Redis 密码（生产环境强烈建议）"

# 环境配置
check_var "APP_ENV" -1 true "运行环境 (production/staging)"
check_var "DEBUG" -1 true "调试模式 (生产环境应为 false)"

# CORS 配置
check_var "CORS_ORIGINS" -1 true "允许的跨域来源"

echo
echo "========================================"
echo "📊 检查结果汇总"
echo "========================================"

if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
    echo -e "${GREEN}✅ 所有检查通过！可以安全部署。${NC}"
    exit 0
elif [ $ERRORS -eq 0 ]; then
    echo -e "${YELLOW}⚠️  发现 $WARNINGS 个警告，建议修复后再部署。${NC}"
    exit 0
else
    echo -e "${RED}❌ 发现 $ERRORS 个错误，必须修复后才能部署！${NC}"
    exit 1
fi
