# Linux 服务器部署指南

## 1. 推荐环境

- Ubuntu 24.04 LTS
- Docker Engine + docker compose plugin
- 宿主机 Nginx 做 80/443 反代

## 2. 目录规划

建议宿主机目录：

```text
/opt/document-project
/srv/document/mysql
/srv/document/redis
/srv/document/logs/shared
/srv/document/logs/document
/srv/document/tmp-uploads
/srv/document/disks/disk1
/srv/document/disks/disk2
/srv/document/disks/disk3
/srv/document/disks/disk4
/srv/document/disks/disk5
/srv/document/disks/disk6
```

## 3. 配置文件

复制：

```bash
cp scripts/deploy/production.env.example scripts/deploy/production.env
```

修改以下关键项：

- `SECRET_KEY`
- `MYSQL_ROOT_PASSWORD`
- `MYSQL_PASSWORD`
- `DOCUMENT_DB_PASSWORD`
- `CORS_ORIGINS`
- `DISK1_HOST_PATH` 到 `DISK6_HOST_PATH`

## 4. 启动部署

```bash
chmod +x scripts/deploy/deploy-linux.sh
./scripts/deploy/deploy-linux.sh
```

## 5. 健康检查

```bash
curl http://127.0.0.1:8011/health
curl http://127.0.0.1:8003/health
curl http://127.0.0.1:3002/health
docker compose -p document-project --env-file scripts/deploy/production.env -f docker-compose.yml -f compose.production.yml ps
```

## 6. 宿主机 Nginx

将 `scripts/deploy/nginx.server.conf` 放到宿主机：

```bash
sudo cp scripts/deploy/nginx.server.conf /etc/nginx/sites-available/document-project.conf
sudo ln -s /etc/nginx/sites-available/document-project.conf /etc/nginx/sites-enabled/document-project.conf
sudo nginx -t
sudo systemctl reload nginx
```

然后再用 Certbot 配 HTTPS。

## 7. 公网暴露建议

生产环境建议仅暴露：

- 80
- 443
- 22

不建议直接暴露：

- 3308
- 6381
- 8003
- 8011
- 3002
