#!/bin/bash
# 部署脚本 - 部署到指定环境
# 用法: ./scripts/deploy.sh [staging|production]

set -e

ENVIRONMENT=${1:-staging}
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 环境配置
get_env_config() {
    case $ENVIRONMENT in
        staging)
            export COMPOSE_FILE="docker-compose.yml"
            export COMPOSE_PROJECT_NAME="document-staging"
            ;;
        production)
            export COMPOSE_FILE="docker-compose.yml:docker-compose.prod.yml"
            export COMPOSE_PROJECT_NAME="document-production"
            ;;
        *)
            log_error "Unknown environment: $ENVIRONMENT"
            exit 1
            ;;
    esac
}

# 预检查
pre_check() {
    log_info "Running pre-deployment checks..."

    # 检查Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi

    # 检查Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi

    # 检查环境变量文件
    if [ ! -f "$PROJECT_ROOT/.env" ]; then
        log_warn ".env file not found, using defaults"
    fi

    log_info "Pre-checks passed"
}

# 构建镜像
build_images() {
    log_info "Building Docker images..."

    cd "$PROJECT_ROOT"

    docker-compose build --no-cache

    log_info "Images built successfully"
}

# 运行数据库迁移
run_migrations() {
    log_info "Running database migrations..."

    cd "$PROJECT_ROOT"

    # 运行迁移脚本
    python scripts/migrate.py up

    log_info "Migrations completed"
}

# 部署服务
deploy_services() {
    log_info "Deploying services to $ENVIRONMENT..."

    cd "$PROJECT_ROOT"

    # 停止旧服务
    docker-compose down --remove-orphans

    # 启动新服务
    docker-compose up -d

    log_info "Services deployed"
}

# 健康检查
health_check() {
    log_info "Running health checks..."

    # 等待服务启动
    sleep 10

    # 检查各服务健康状态
    SERVICES=("shared-service" "document-service" "document-ui")

    for SERVICE in "${SERVICES[@]}"; do
        if docker-compose ps | grep -q "$SERVICE"; then
            log_info "$SERVICE is running"
        else
            log_error "$SERVICE is not running"
            return 1
        fi
    done

    log_info "Health checks passed"
}

# 清理旧镜像
cleanup() {
    log_info "Cleaning up old images..."

    docker image prune -f

    log_info "Cleanup completed"
}

# 主流程
main() {
    log_info "Starting deployment to $ENVIRONMENT..."
    echo "=============================================="

    get_env_config
    pre_check
    build_images
    run_migrations
    deploy_services
    health_check
    cleanup

    echo "=============================================="
    log_info "Deployment to $ENVIRONMENT completed successfully!"
}

# 运行
main "$@"
