# 云服务器部署 - 快速参考

## 🎯 3 步完成部署

### 1️⃣ 服务器准备（5 分钟）

```bash
# SSH 连接服务器
ssh root@YOUR_SERVER_IP

# 上传并运行部署脚本
scp deploy-cloud.sh root@YOUR_SERVER_IP:/tmp/
ssh root@YOUR_SERVER_IP "bash /tmp/deploy-cloud.sh"
```

### 2️⃣ 上传配置（10 分钟）

```bash
# 本地打包（在项目目录）
tar -czf document.tar.gz --exclude=node_modules --exclude=.git .

# 上传到服务器
scp document.tar.gz root@YOUR_SERVER_IP:/tmp/

# 服务器解压
ssh root@YOUR_SERVER_IP
cd /opt && tar -xzf /tmp/document.tar.gz && cd document-system

# 配置环境变量
cp .env.cloud.example .env
nano .env  # 填入脚本生成的密码
```

### 3️⃣ 启动服务（5 分钟）

```bash
# 构建前端
cd frontend/document-ui && npm install && npm run build && cd ../..

# 启动所有服务
docker compose -f docker-compose-cloud.yml up -d

# 等待 2-3 分钟后访问
# http://YOUR_SERVER_IP
# 用户: admin
# 密码: 见 .env 中 BOOTSTRAP_ADMIN_PASSWORD
```

## 🔑 常用命令

```bash
# 查看服务状态
docker compose -f docker-compose-cloud.yml ps

# 查看日志
docker compose -f docker-compose-cloud.yml logs -f

# 重启服务
docker compose -f docker-compose-cloud.yml restart

# 停止服务
docker compose -f docker-compose-cloud.yml down

# 更新服务
git pull && cd frontend/document-ui && npm run build && cd ../..
docker compose -f docker-compose-cloud.yml up -d --build
```

## ⚡ 性能优化建议

| 用户数 | CPU | 内存 | Worker 配置 |
|--------|-----|------|-------------|
| < 20 | 2核 | 4GB | SHARED=1, DOCUMENT=1 |
| 20-50 | 2核 | 4GB | SHARED=1, DOCUMENT=2 (当前) |
| 50-100 | 4核 | 8GB | SHARED=2, DOCUMENT=4 |
| 100+ | 4核+ | 8GB+ | 考虑负载均衡 |

## 🛡️ 安全检查清单

- [ ] 修改默认管理员密码
- [ ] 配置防火墙（ufw）
- [ ] 启用 Fail2Ban
- [ ] 配置 SSL 证书（如果有域名）
- [ ] 定期备份数据库
- [ ] 监控磁盘空间

## 📞 故障排查

| 问题 | 解决方案 |
|------|----------|
| 无法访问 | 检查防火墙: `ufw status` |
| 502 错误 | 检查后端: `docker logs document-service` |
| 数据库错误 | 检查 MySQL: `docker logs document-mysql` |
| 内存不足 | 降低限制或升级配置 |

---

**完整文档:** `CLOUD_DEPLOYMENT.md`
