# 大流量批量上传 - FRP方案对比

## 📊 针对您的场景：偶发式批量上传（文档系统）

| 服务商 | 流量限制 | 带宽 | 价格 | 稳定性 | 配置脚本 |
|--------|----------|------|------|--------|----------|
| **[Fnat](https://www.fnat.cc)** | **无限** | 大 | 低价/免费 | 99.9% | `setup-fnat.sh` |
| **[PassNAT](https://www.passnat.com)** | 充值制 | BGP | 低价 | 高 | `setup-passnat.sh` |
| **[ChmlFrp](https://www.chmlfrp.net)** | 不限 | 高速 | 免费 | 中 | `setup-chmlfrp.sh` |
| **[贝锐花生壳](https://hsk.oray.com/)** | 付费 | **60Mbps** | 高 | 企业级 | 官网下载 |

---

## 🥇 首选推荐：Fnat

**为什么选 Fnat？**
- ✅ **无限流量** - 正好满足偶发式批量上传
- ✅ **大带宽** - 支持大文件快速传输
- ✅ **低价/免费** - 成本可控
- ✅ **8个BGP节点** - 全国访问快
- ✅ **99.9%可用率** - 稳定可靠

---

## 🚀 快速开始

### 步骤 1: 注册账号

访问 **https://www.fnat.cc** 注册账号

### 步骤 2: 获取 Token

进入控制台，创建隧道，复制 Token

### 步骤 3: 运行配置脚本

在内网服务器上执行：

```bash
# 通过 cpolar 隧道连接内网服务器
ssh -i id_sra -p 11489 root@37.tcp.cpolar.top

# 运行配置脚本
bash setup-fnat.sh
```

或复制以下内容直接执行：

```bash
# 下载 frp
cd /tmp
wget https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_linux_amd64.tar.gz
mkdir -p /opt/frp /var/log/frp
tar -xzf frp_0.53.2_linux_amd64.tar.gz
cp frp_0.53.2_linux_amd64/frpc /opt/frp/
chmod +x /opt/frp/frpc

# 创建配置 (替换 YOUR_TOKEN)
cat > /opt/frp/frpc.ini << 'EOF'
[common]
server_addr = free.frp.run
server_port = 7000
token = YOUR_TOKEN
log_file = /var/log/frp/frpc.log

[web_front]
type = http
local_ip = 127.0.0.1
local_port = 3002
subdomain = mydoc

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

# 创建服务
cat > /etc/systemd/system/frpc.service << 'EOFSVC'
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
EOFSVC

# 启动
systemctl daemon-reload
systemctl enable frpc
systemctl start frpc
```

---

## 📋 配置文件位置

| 文件 | 位置 |
|------|------|
| Fnat 配置 | `scripts/setup-fnat.sh` |
| PassNAT 配置 | `scripts/setup-passnat.sh` |
| ChmlFrp 配置 | `scripts/setup-chmlfrp.sh` |
| 通用 frp 配置 | `config/frpc.ini` |

---

## 🔧 常用命令

```bash
# 查看状态
systemctl status frpc

# 查看日志
journalctl -u frpc -f

# 重启服务
systemctl restart frpc

# 停止服务
systemctl stop frpc
```

---

## ⚠️ 注意事项

1. **流量限制**：免费服务可能有隐藏限制，建议先测试
2. **稳定性**：生产环境建议使用付费版
3. **备案要求**：国内服务可能需要域名备案
4. **安全**：不要在配置中暴露敏感信息

---

## 📞 下一步

**您希望：**
1. 使用 Fnat（推荐）- 我可以帮您配置
2. 使用其他服务商 - 告诉我选择
3. 了解贝锐花生壳企业版 - 更稳定但需要付费

---

**Sources:**
- [9款免费内网穿透frp服务整理](https://zhuanlan.zhihu.com/p/1999767958155699060)
- [Fnat内网穿透](https://www.fnat.cc)
- [PassNAT帕斯内网穿透](https://www.passnat.com)
- [贝锐花生壳](https://hsk.oray.com)
- [ChmlFrp](https://www.chmlfrp.net)
