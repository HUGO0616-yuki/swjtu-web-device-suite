# 免费FRP内网穿透方案对比

## 🇨🇳 国内方案 (推荐)

### 1. cpolar (您正在使用)

**优点:**
- 已安装，无需额外配置
- 提供免费隧道
- 稳定性好
- 有Web管理界面

**配置:**
```bash
# 前端
cpolar http 3002

# API 隧道
cpolar tcp 8003
cpolar tcp 8011
```

**免费限制:**
- 每个连接数限制
- 随机域名
- 带宽限制

---

### 2. frp.run (推荐)

**优点:**
- 专门做FRP服务
- 固定域名可选
- 国内速度快
- 配置简单

**官网:** https://www.frp.run/

**配置:**
```bash
# 下载 frpc
wget https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
tar -xzf frp_0.53.2_linux_amd64.tar.gz

# 配置文件
cat > frpc.ini << EOF
[common]
server_addr = free.frp.run
server_port = 7000
token = free

[web_front]
type = http
local_ip = 127.0.0.1
local_port = 3002
subdomain = your-name

[api_document]
type = tcp
local_ip = 127.0.0.1
local_port = 8003
remote_port = 0

[api_shared]
type = tcp
local_ip = 127.0.0.1
local_port = 8011
remote_port = 0
EOF

# 启动
./frpc -c frpc.ini
```

---

### 3. 快解析 (kuaimai)

**优点:**
- 长期免费
- 固定域名
- 支持HTTPS

**官网:** https://www.kuaimai.cn/

---

### 4. natapp

**优点:**
- 国内老牌
- 速度快
- 有免费版

**官网:** https://natapp.cn/

**免费版限制:**
- 每次重启域名变化
- 带宽限制

---

## 🌍 国际方案

### 5. ngrok

**优点:**
- 全球知名
- 稳定可靠
- 配置极简

**缺点:**
- 国内访问慢
- 免费版限制多

**官网:** https://ngrok.com/

**配置:**
```bash
# 下载并安装
curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null
echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | sudo tee /etc/apt/sources.list.d/ngrok.list
sudo apt update && sudo apt install ngrok

# 认证
ngrok config add-authtoken <your-token>

# 启动隧道
ngrok http 3002
```

---

### 6. Cloudflare Tunnel (推荐长期使用)

**优点:**
- 完全免费
- 无限带宽
- 支持自定义域名
- HTTPS自动配置
- 非常稳定

**缺点:**
- 配置稍复杂

**官网:** https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/

**配置:**
```bash
# 下载 cloudflared
wget https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i cloudflared-linux-amd64.deb

# 认证
cloudflared tunnel login

# 创建隧道
cloudflared tunnel create document-system

# 配置文件
mkdir -p ~/.cloudflared
cat > ~/.cloudflared/config.yml << EOF
tunnel: <tunnel-id>
credentials-file: /root/.cloudflared/<tunnel-id>.json

ingress:
  - hostname: your-domain.com
    service: http://localhost:3002
  - hostname: api.your-domain.com
    service: http://localhost:8003
  - hostname: auth.your-domain.com
    service: http://localhost:8011
  - service: http_status:404
EOF

# 启动
cloudflared tunnel run document-system
```

---

## 📊 方案对比

| 方案 | 免费带宽 | 稳定性 | 国内速度 | 配置难度 | 推荐度 |
|------|----------|--------|----------|----------|--------|
| cpolar | 有限 | 好 | 快 | 简单 | ⭐⭐⭐⭐ |
| frp.run | 有限 | 好 | 快 | 简单 | ⭐⭐⭐⭐⭐ |
| 快解析 | 有限 | 中 | 快 | 简单 | ⭐⭐⭐ |
| natapp | 有限 | 中 | 快 | 简单 | ⭐⭐⭐ |
| ngrok | 有限 | 好 | 慢 | 极简 | ⭐⭐⭐ |
| Cloudflare | 无限 | 优秀 | 中 | 中等 | ⭐⭐⭐⭐⭐ |

---

## 🎯 推荐方案

### 短期测试 (您当前需求)
**使用 cpolar** - 已安装，快速配置

### 中期使用 (1-6个月)
**使用 frp.run** - 免费、稳定、国内快

### 长期使用 (6个月+)
**使用 Cloudflare Tunnel** - 完全免费、无限流量、支持HTTPS

---

## 🚀 快速开始

您希望使用哪个方案？我可以为您生成对应的配置脚本。
