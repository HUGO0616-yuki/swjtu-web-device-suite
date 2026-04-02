# Windows 服务器一键部署指南（6 硬盘，不跨盘）

## 1. 你要用的入口

- 双击启动：`Start-Deploy.bat`
- 命令行启动：`Start-Deploy.bat <action>`
- 统一主控脚本：`Start-Deploy.ps1`（先弹配置页，再进入流程菜单）
- 底层执行脚本（由 Start-Deploy 调用）：`scripts\deploy\deploy-oneclick.ps1`

## 2. 第一次部署前只做一件事

编辑配置文件：

`scripts\deploy\6disk.env`

如果该文件不存在，第一次运行入口脚本会自动从模板生成并打开记事本。

## 3. 必改项（最重要）

把下面这些模板值改成你的真实 Windows 路径：

- `DISK1_HOST_PATH` 到 `DISK6_HOST_PATH`
- `BACKUP_DIR`
- `MYSQL_ROOT_PASSWORD`

示例：

```env
DISK1_HOST_PATH=E:/document/disks/disk1
DISK2_HOST_PATH=F:/document/disks/disk2
DISK3_HOST_PATH=G:/document/disks/disk3
DISK4_HOST_PATH=H:/document/disks/disk4
DISK5_HOST_PATH=I:/document/disks/disk5
DISK6_HOST_PATH=J:/document/disks/disk6
BACKUP_DIR=D:/document/backups
MYSQL_ROOT_PASSWORD=请改成强密码
```

## 4. 一键部署

### 方式 A：双击（推荐）

双击项目根目录：

`Start-Deploy.bat`

### 方式 B：命令行

```cmd
Start-Deploy.bat deploy
```

## 5. 常用运维命令

```cmd
Start-Deploy.bat health
Start-Deploy.bat audit
Start-Deploy.bat backup
Start-Deploy.bat monitor
Start-Deploy.bat monitor-local
Start-Deploy.bat mail-test
Start-Deploy.bat install-tasks
```

如果你不想每次都弹配置页（例如自动化场景），可加：

```cmd
Start-Deploy.bat health -SkipConfigPage
```

## 6. 日志位置

每次执行会自动写日志到项目根目录：

`logs/deploy-YYYYMMDD_HHMMSS.log`

## 7. 常见错误与修复

### 错误：`mkdir: cannot create directory '/srv': Permission denied`

原因：`6disk.env` 仍是 Linux 模板路径（`/srv/...`）或未改占位值（`CHANGE_ME`）。

修复：把 `DISK1_HOST_PATH ... DISK6_HOST_PATH` 改成真实 Windows 路径后重试。

### 错误：`Docker daemon is unavailable`

修复：

1. 启动 Docker Desktop
2. 若仍失败，用“管理员权限”打开终端再执行

## 8. 参数说明（和部署稳定性相关）

- `REQUIRE_MOUNTPOINT=true`：要求磁盘路径必须已存在（推荐生产）
- `SKIP_PULL=true`：跳过拉镜像（仅在镜像已在本地时使用）
- `UPLOAD_DIR=/__fallback_disabled__`：禁用回退目录，避免跨盘存储

## 9. 约束建议（你的场景）

1. 每盘最多 4 个项目团队（通过 `audit` 定期检查）
2. 严禁跨盘：上传路径固定到项目绑定盘
3. 每天至少执行一次：
   - `health`
   - `audit`
   - `backup`

## 10. 邮件告警（推荐启用）

如果你希望健康巡检/策略审计/备份自动发邮件通知，参考：

- `docs/OPS_EMAIL_OPERATIONS.md`

核心入口：

- `Start-Deploy.bat monitor`
- `Start-Deploy.bat install-tasks`
