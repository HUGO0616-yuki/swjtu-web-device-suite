#!/bin/bash
# Document项目启动脚本

echo "🚀 启动Document项目..."

# 检查Docker
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker未运行"
    exit 1
fi

# 启动所有服务
docker-compose up -d --build

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 30

# 检查服务状态
echo "🔍 检查服务状态..."
curl -s http://localhost:8011/health && echo "✅ Shared Service" || echo "❌ Shared Service"
curl -s http://localhost:8003/health && echo "✅ Document Service" || echo "❌ Document Service"

echo "🎉 Document项目启动完成！"
echo "前端: http://localhost:3002"
echo "后端: http://localhost:8003/docs"
