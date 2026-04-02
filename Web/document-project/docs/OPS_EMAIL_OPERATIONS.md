# 邮件告警运维指南（Windows）

## 1. 目标

通过 SMTP 邮件实现自动巡检与失败告警，覆盖：

- `health`（服务健康）
- `audit`（不跨盘与容量策略）
- `backup`（数据库+磁盘备份）

## 2. 新增脚本入口

- 统一入口（推荐）：`Start-Deploy.bat`
- 巡检入口：`Start-Deploy.bat monitor`
- 定时任务安装：`Start-Deploy.bat install-tasks`
- 主脚本：
  - `scripts\deploy\ops-monitor.ps1`
  - `scripts\deploy\install-ops-tasks.ps1`

## 3. 配置邮件（必须）

1. 复制模板：

```cmd
copy scripts\deploy\ops-mail.env.example scripts\deploy\ops-mail.env
```

2. 编辑 `scripts\deploy\ops-mail.env`，至少修改以下字段：

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USE_SSL`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`（建议使用邮箱 SMTP 授权码，而不是登录密码）
- `MAIL_FROM`
- `MAIL_TO`

示例（以 465+SSL 为例）：

```env
ALERT_ENABLED=true
SMTP_HOST=smtp.example.com
SMTP_PORT=465
SMTP_USE_SSL=true
SMTP_USERNAME=ops@example.com
SMTP_PASSWORD=your_smtp_app_password
MAIL_FROM=ops@example.com
MAIL_TO=admin1@example.com,admin2@example.com
MAIL_SUBJECT_PREFIX=[DocumentServer]
MAIL_SEND_ON_SUCCESS=false
SERVER_NAME=document-server
```

## 4. 手工测试

1. 先做巡检但不发邮件：

```cmd
Start-Deploy.bat monitor-local -SkipConfigPage
```

2. 强制发送一封测试邮件：

```cmd
Start-Deploy.bat mail-test -SkipConfigPage
```

## 5. 安装计划任务（每天自动执行）

建议使用管理员 PowerShell/命令行执行：

```cmd
Start-Deploy.bat install-tasks -SkipConfigPage
```

默认会创建两个任务：

- `DocumentServer-DailyHealthAudit`：每天 `08:30`
- `DocumentServer-DailyBackup`：每天 `02:30`

可自定义时间：

```cmd
Start-Deploy.bat install-tasks -DailyCheckAt 09:00 -DailyBackupAt 02:00 -SkipConfigPage
```

## 6. 查看执行结果

- 运维总日志：`logs\ops-monitor-YYYYMMDD_HHMMSS.log`
- 单动作日志：`logs\deploy-YYYYMMDD_HHMMSS.log`

## 7. 常见问题

### 7.1 邮件发送失败（认证/连接错误）

- 检查 SMTP 主机、端口、SSL 组合是否正确。
- 检查是否使用了 SMTP 授权码。
- 检查服务器网络是否允许访问 SMTP 端口（465/587）。

### 7.2 计划任务已创建但未执行

- 在“任务计划程序”中检查任务历史。
- 检查任务账户是否有 Docker 执行权限。
- 手工执行一次：

```cmd
schtasks /Run /TN "DocumentServer-DailyHealthAudit"
```
