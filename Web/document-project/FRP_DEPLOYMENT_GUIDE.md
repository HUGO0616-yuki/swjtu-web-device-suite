# frp 内网穿透部署指南

## 📐 架构说明

```
┌─────────────────────────────────────────────────────────────────┐
│                        外网用户                                   │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│              云服务器 (123.56.231.35)                            │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  frps (服务端) - 端口 7000                                  │ │
│  │  - 监听端口: 3002, 8003, 8011                             │ │
│  │  - Dashboard: 7500                                        │ │
│  └────────────────────────────────────────────────────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │ frp 隧道
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│           内网服务器 (通过 cpolar 隧道访问)                       │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  frpc (客户端)                                             │ │
│  │  ┌──────────────────────────────────────────────────────┐ │ │
│  │  │  应用端口:                                           │ │ │
│  │  │  - 3002: 前端 (Vue)                                  │ │ │
│  │  │  - 8003: Document Service API                        │ │ │
│  │  │  - 8011: Shared Service API (认证)                   │ │ │
│  │  └──────────────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 快速部署

### 前置准备

1. **云服务器信息**
   - IP: `123.56.231.35`
   - SSH 用户: `root`
   - SSH 密码: (您的云服务器密码)

2. **内网服务器信息**
   - SSH 地址: `37.tcp.cpolar.top:11489`
   - SSH 密钥: `id_sra`
   - 应用端口: `3002`, `8003`, `8011`

3. **本地环境**
   - Windows: PowerShell 或 CMD
   - Git Bash / WSL（可选）

---

## 步骤 1: 配置云服务器 (frps)

### 方法 A: 自动脚本（推荐）

在本地 Windows 上，双击运行：

```
scripts\deploy-cloud-ssh.bat
```

或手动执行：

```powershell
cd E:\Project\SWJTuniversityProjects\Web前后端与设备端\Web\document-project\scripts
.\deploy-cloud-ssh.bat
```

### 方法 B: 手动 SSH 连接

```bash
# 连接到云服务器
ssh root@123.56.231.35

# 下载并执行配置脚本
wget https://raw.githubusercontent.com/.../setup-cloud-server.sh
bash setup-cloud-server.sh
```

### 执行结果

配置成功后，脚本会输出：

```
=====================================
云服务器 frp 配置信息
=====================================
Dashboard: http://123.56.231.35:7500
用户: admin
密码: a1b2c3d4e5f6...

FRP Token (配置内网服务器时使用):
xYz123...ABC456... (48字符)

外网访问地址:
  前端: http://123.56.231.35:3002
  API:  http://123.56.231.35:8003
  认证: http://123.56.231.35:8011
=====================================
```

**⚠️ 重要：** 保存 `FRP Token`，下一步配置内网服务器时需要使用！

---

## 步骤 2: 配置内网服务器 (frpc)

### 确认应用运行

在配置 frp 之前，确保内网服务器的应用已启动：

```bash
# 通过 cpolar 隧道连接内网服务器
ssh -i id_sra -p 11489 root@37.tcp.cpolar.top

# 检查应用端口
netstat -tuln | grep -E '3002|8003|8011'
```

### 执行配置脚本

在本地运行：

```bash
cd scripts

# 确保 id_sra 密钥文件在当前目录
bash deploy-internal-ssh.sh
```

按提示输入 **FRP Token**（从步骤 1 获取）。

### 手动配置（备选）

如果脚本执行失败，可以手动配置：

```bash
# 1. 连接内网服务器
ssh -i id_sra -p 11489 root@37.tcp.cpolar.top

# 2. 下载 frp
cd /tmp
wget https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
tar -xzf frp_0.53.2_linux_amd64.tar.gz
sudo mkdir -p /opt/frp /var/log/frp
sudo cp frp_0.53.2_linux_amd64/frpc /opt/frp/
sudo chmod +x /opt/frp/frpc

# 3. 创建配置文件（替换 YOUR_FRP_TOKEN）
sudo tee /opt/frp/frpc.ini > /dev/null << 'EOF'
[common]
server_addr = 123.56.231.35
server_port = 7000
token = YOUR_FRP_TOKEN

[web_front]
type = tcp
local_ip = 127.0.0.1
local_port = 3002
remote_port = 3002

[api_document]
type = tcp
local_ip = 127.0.0.1
local_port = 8003
remote_port = 8003

[api_shared]
type = tcp
local_ip = 127.0.0.1
local_port = 8011
remote_port = 8011
EOF

# 4. 创建系统服务
sudo tee /etc/systemd/system/frpc.service > /dev/null << 'EOF'
[Unit]
Description=frp client
After=network.target

[Service]
Type=simple
User=root
Restart=on-failure
ExecStart=/opt/frp/frpc -c /opt/frp/frpc.ini

[Install]
WantedBy=multi-user.target
EOF

# 5. 启动服务
sudo systemctl daemon-reload
sudo systemctl enable frpc
sudo systemctl start frpc

# 6. 检查状态
sudo systemctl status frpc
sudo journalctl -u frpc -f
```

---

## 步骤 3: 验证配置

### 1. 检查 frp Dashboard

在浏览器打开：

```
http://123.56.231.35:7500
```

用户: `admin`
密码: 步骤 1 中生成的密码

应该能看到 **frpc 客户端已连接**。

### 2. 测试外网访问

```
前端: http://123.56.231.35:3002
API:  http://123.56.231.35:8003
认证: http://123.56.231.35:8011
```

### 3. 检查服务器状态

```bash
# 云服务器
ssh root@123.56.231.35
systemctl status frps
tail -f /var/log/frp/frps.log

# 内网服务器
ssh -i id_sra -p 11489 root@37.tcp.cpolar.top
systemctl status frpc
journalctl -u frpc -f
```

---

## 🔧 故障排查

### 问题 1: 云服务器无法连接

```bash
# 检查 SSH
ssh -v root@123.56.231.35

# 检查防火墙（云服务器厂商控制台）
# 确保开放端口: 22, 7000, 7500, 3002, 8003, 8011
```

### 问题 2: frpc 无法连接到 frps

```bash
# 内网服务器检查日志
journalctl -u frpc -n 50

# 云服务器检查日志
tail -f /var/log/frp/frps.log

# 检查 token 是否一致
# 云服务器: cat /opt/frp/.token
# 内网服务器: cat /opt/frp/frpc.ini | grep token
```

### 问题 3: 端口被占用

```bash
# 云服务器检查
netstat -tuln | grep -E '7000|3002|8003|8011'

# 释放端口
systemctl stop frps
# 或修改配置使用其他端口
```

### 问题 4: 连接不稳定

```bash
# 检查网络质量
ping 123.56.231.35

# 调整心跳配置（两端）
# frps.ini: heartbeat_timeout = 90
# frpc.ini: heartbeat_interval = 30

# 重启服务
systemctl restart frpc
systemctl restart frps
```

---

## 🔒 安全加固

### 1. 修改默认密码

```bash
# 云服务器 - 修改 Dashboard 密码
ssh root@123.56.231.35
nano /opt/frp/frps.ini
# 修改 dashboard_pwd
systemctl restart frps
```

### 2. 限制 Dashboard 访问

```ini
# frps.ini 添加
dashboard_addr = 127.0.0.1  # 仅本地访问
# 或使用反向代理 + Basic Auth
```

### 3. 启用 TLS 加密

```bash
# 生成证书
openssl genrsa -out server.key 2048
openssl req -new -x509 -key server.key -out server.crt -days 365

# 修改配置
# frps.ini
tls_enable = true
tls_cert_file = /path/to/server.crt
tls_key_file = /path/to/server.key
```

---

## 📊 监控和维护

### 常用命令

```bash
# 云服务器
systemctl status frps          # 查看状态
systemctl restart frps         # 重启服务
journalctl -u frps -f          # 查看日志
tail -f /var/log/frp/frps.log  # 查看详细日志

# 内网服务器
systemctl status frpc          # 查看状态
systemctl restart frpc         # 重启服务
journalctl -u frpc -f          # 查看日志
```

### 开机自启

```bash
# 已通过 systemd 自动启用
systemctl is-enabled frps  # 云服务器
systemctl is-enabled frpc  # 内网服务器
```

### 更新 frp

```bash
# 下载新版本
FRP_VERSION="0.54.0"
wget https://github.com/fatedier/frp/releases/download/v${FRP_VERSION}/frp_${FRP_VERSION}_linux_amd64.tar.gz

# 停止服务
systemctl stop frps  # 或 frpc

# 替换二进制文件
tar -xzf frp_${FRP_VERSION}_linux_amd64.tar.gz
cp frp_${FRP_VERSION}_linux_amd64/frps /opt/frp/
chmod +x /opt/frp/frps

# 重启服务
systemctl start frps
```

---

## 📞 支持

如遇问题，请检查：

1. ✅ 云服务器防火墙（系统 + 云厂商控制台）
2. ✅ frps 和 frpc 的 token 是否一致
3. ✅ 内网服务器应用是否正常运行
4. ✅ 网络连接质量
5. ✅ 系统日志: `journalctl -u frps` / `journalctl -u frpc`

---

**配置完成后，您的应用即可通过公网 IP 访问！**
