# 邮件通知配置指南

## 概述

Monitor系统支持通过邮件发送告警通知。本文档说明如何配置邮件服务。

## 配置步骤

### 1. 环境变量配置

在 `Backend-后端/.env` 文件中添加以下配置：

```bash
# 启用邮件服务
MAIL_ENABLED=true

# SMTP服务器配置
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true

# 邮件账户
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password

# 发件人信息
MAIL_FROM=noreply@monitor.com
MAIL_FROM_NAME=Monitor System
```

### 2. 常用邮箱服务商配置

#### Gmail
```bash
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
```
**注意**: 需要使用应用专用密码，不是普通账户密码。
获取应用密码: https://myaccount.google.com/apppasswords

#### QQ邮箱
```bash
MAIL_SERVER=smtp.qq.com
MAIL_PORT=587
MAIL_USE_TLS=true
```
**注意**: 需要开启SMTP服务并获取授权码。

#### 163邮箱
```bash
MAIL_SERVER=smtp.163.com
MAIL_PORT=465
MAIL_USE_TLS=false
```
**注意**: 需要开启SMTP服务并使用授权码。

#### 企业邮箱
```bash
MAIL_SERVER=smtp.exmail.qq.com
MAIL_PORT=465
MAIL_USE_TLS=true
```

### 3. 告警规则中配置收件人

在告警规则的 `notification_channels` 字段中配置收件人：

```json
{
  "name": "CPU使用率告警",
  "severity": "warning",
  "notification_channels": {
    "web": true,
    "email": true,
    "email_recipients": ["admin@example.com", "ops@example.com"]
  }
}
```

## 测试邮件功能

### 方法1: 使用API测试

```bash
curl -X POST http://localhost:8000/api/v1/ws/broadcast/test \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "测试邮件通知"}'
```

### 方法2: 触发真实告警

创建一个测试告警规则并触发条件，系统会自动发送邮件。

## 故障排查

### 邮件发送失败

1. **检查配置是否正确**
   ```bash
   # 在后端目录执行
   python -c "from app.config import settings; print('MAIL_ENABLED:', settings.MAIL_ENABLED)"
   ```

2. **查看日志**
   - 检查后端日志中的 `[Email]` 和 `[AlertEngine]` 相关信息

3. **常见问题**
   - **Gmail**: 需要开启两步验证并使用应用专用密码
   - **QQ邮箱**: 需要在设置中开启SMTP服务
   - **端口问题**: 检查防火墙是否阻止了SMTP端口

### 邮件未收到

1. 检查垃圾邮件文件夹
2. 确认收件人地址正确
3. 检查邮箱配额是否已满
4. 查看发件人邮箱的发送记录

## 安全建议

1. **不要在代码中硬编码密码**
   - 始终使用环境变量或密钥管理服务

2. **使用应用专用密码**
   - 不要使用账户主密码

3. **启用TLS加密**
   - `MAIL_USE_TLS=true`

4. **限制发件频率**
   - 避免被邮件服务商标记为垃圾邮件

## 邮件模板

系统提供了两种邮件格式：

1. **纯文本格式**: 适用于所有邮件客户端
2. **HTML格式**: 更美观的展示，包含样式和颜色标识

邮件模板包含以下信息：
- 告警级别
- 规则名称
- 来源设备
- 触发值和阈值
- 告警消息
- 触发时间

## 高级配置

### 自定义邮件模板

如需自定义邮件模板，修改 `app/services/email_service.py` 中的 `send_alert_email` 方法。

### 批量发送

系统支持向多个收件人同时发送告警邮件，在 `email_recipients` 数组中添加多个邮箱即可。

### 邮件优先级

可以根据告警严重程度设置邮件优先级（需要自定义模板）。

## 联系支持

如有问题，请查看：
- 项目文档: `05-开发规范/Monitor技术文档.md`
- 问题反馈: GitHub Issues
