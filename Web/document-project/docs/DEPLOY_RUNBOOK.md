# 发布 Runbook

## 目标

本文档定义 Document 项目的标准发布流程、验收标准、失败处置和回滚判断。

适用范围：

- `scripts/deploy/deploy-linux.sh`
- `scripts/preflight_check.py`
- `scripts/migrate.py`
- `scripts/smoke_check.py`

---

## 1. 发布前准备

发布前必须满足以下条件：

- 已准备 `scripts/deploy/production.env`
- `SECRET_KEY` 为 32 位以上随机字符串
- 已配置数据库密码、磁盘路径、日志目录
- 若需要自动业务验收，已配置 `SMOKE_*` 账号
- 若需要自动建测试资源，已配置：
  - `SMOKE_AUTO_PROVISION=true`
  - `SMOKE_ADMIN_USERNAME`
  - `SMOKE_ADMIN_PASSWORD`
  - 且管理员账号具备 `root_super_admin`

建议额外确认：

- 目标服务器磁盘可写
- Docker / Docker Compose 可正常运行
- 8003 / 8011 / 3002 / 3308 / 6381 端口策略符合部署要求

---

## 2. 标准发布流程

Linux 标准发布命令：

```bash
bash scripts/deploy/deploy-linux.sh scripts/deploy/production.env
```

执行顺序：

1. 读取 `production.env`
2. 执行 `preflight_check.py`
3. 拉取基础镜像
4. 构建应用镜像
5. 启动 `mysql`、`redis`、`migrate`
6. 执行显式初始化：
   - `shared-service python -m app.init_data`
   - `document-service python -m app.init_data`
7. 启动应用服务：
   - `shared-service`
   - `document-service`
   - `document-ui`
8. 执行健康检查
9. 执行业务 smoke-check
10. 生成发布报告产物

---

## 3. 发布成功判定

发布成功必须同时满足：

- `deploy-linux.sh` 返回码为 `0`
- `preflight.json.status == "success"`
- `smoke.json.status == "success"`
- 三个服务健康检查通过：
  - `http://127.0.0.1:8011/health`
  - `http://127.0.0.1:8003/health`
  - `http://127.0.0.1:3002/health`

若配置了业务验收：

- 上传链路通过
- 关键后端接口返回 `X-Request-ID`
- 上传/审批/备份相关操作日志可在统计接口中查询到
- 如启用备份恢复验收：备份和恢复链路通过
- 如启用通知验收：待审批通知和审批结果通知链路通过

---

## 4. 发布报告

默认报告目录：

```text
.deploy-reports/YYYYMMDD_HHMMSS/
```

可通过环境变量覆盖：

```env
DEPLOY_REPORT_DIR=/path/to/reports
```

产物包括：

- `preflight.json`
- `smoke.json`
- `deploy_summary.json`
- `rollback_advice.json`

建议 CI/CD 平台：

- 永久保存三个 JSON 产物
- 优先将 `deploy_summary.json.gate_passed` 作为最终发布门禁
- 将 `deploy_summary.json.failure.stage` 作为失败阶段分类
- 在失败时展示 `rollback_advice.json.immediate_actions`

---

## 5. 常见失败阶段

### `preflight`

常见原因：

- `production.env` 缺项
- `SECRET_KEY` 仍为占位值
- 路径父目录不存在
- `SMOKE_*` 配置组合不合法

处置：

- 修正环境变量
- 重新执行发布

### `migrate`

常见原因：

- 数据库连接失败
- 迁移脚本执行失败
- 历史库结构与预期差异过大

处置：

- 查看容器日志
- 执行 `python scripts/migrate.py status`
- 在测试库验证迁移后再重试

### `init_data`

常见原因：

- bootstrap 账号配置不完整
- 存储盘挂载路径不可写
- 数据库权限不足

处置：

- 检查 `BOOTSTRAP_*`
- 检查磁盘路径权限
- 检查 MySQL 用户授权

### `health`

常见原因：

- 服务容器未启动完成
- 端口映射错误
- 依赖服务不可用

处置：

- `docker compose ps`
- `docker compose logs shared-service`
- `docker compose logs document-service`
- `docker compose logs document-ui`

### `smoke`

常见原因：

- 测试账号权限不足
- 项目/文件夹不存在
- 备份盘未配置
- 通知流依赖的管理员账号不正确

处置：

- 查看 `smoke.json.error.stage`
- 根据 stage 修复对应配置或权限

---

## 6. 回滚判断

以下情况建议立即回滚：

- 迁移执行成功，但核心业务 smoke-check 失败
- 上传、下载、恢复链路失败
- 通知持久化异常，且发布要求包含通知验收
- 前端可访问但后端 schema 版本不匹配

以下情况可修复后继续：

- 仅 `preflight` 失败
- 仅自动创建测试资源失败，且可改为手工指定 `SMOKE_PROJECT_ID/SMOKE_FOLDER_ID`
- 仅某个非关键 smoke 分支被关闭或配置缺失

---

## 7. 回滚步骤

注意：当前项目没有完整自动化回滚工具，回滚应谨慎执行。

建议步骤：

1. 停止当前应用服务
2. 切回上一版镜像或代码
3. 若本次迁移已变更数据库结构：
   - 先在测试环境确认回滚 SQL
   - 再执行人工回滚
4. 重新执行健康检查
5. 重新执行最小 smoke-check

不建议直接在生产环境盲目执行：

- 未验证的回滚 SQL
- 手工删除业务表
- 跳过烟雾测试直接恢复流量

---

## 8. 推荐流水线门禁

推荐门禁顺序：

1. 代码构建成功
2. `preflight_check.py` 返回 0
3. `migrate.py up` 成功
4. `init_data` 成功
5. 健康检查通过
6. `smoke_check.py` 返回 0
7. 归档 `preflight.json` 与 `smoke.json`
8. 归档 `deploy_summary.json`

任一步失败即阻断发布。

---

## 9. 发布后人工抽查

即使自动化通过，仍建议人工抽查：

- 登录
- 文档上传
- 文档审批
- 通知中心未读数
- 管理后台统计页
- 备份中心

---

## 10. 关联文档

- [部署指南](DEPLOYMENT.md)
- [部署报告约定](DEPLOY_REPORTS.md)
