# 部署报告约定

## 目标

本文档描述部署阶段生成的 JSON 报告格式，供：

- CI/CD 平台采集
- 发布审批留档
- 故障阶段定位

当前产物：

- `preflight.json`
- `smoke.json`
- `deploy_summary.json`
- `rollback_advice.json`

---

## 1. `preflight.json`

用途：

- 检查发布环境配置是否合法
- 在真正启动容器前尽早失败

关键字段：

```json
{
  "script": "preflight_check",
  "timestamp": "2026-01-01T00:00:00+00:00",
  "status": "success|failure",
  "exit_code": 0,
  "env_file": "scripts/deploy/production.env",
  "checks": {
    "required_keys": 16,
    "optional_pairs": 4
  },
  "errors": [],
  "summary": {
    "app_env": "production",
    "auto_provision": "false"
  }
}
```

判定规则：

- `status == "success"` 才允许进入下一阶段
- `errors` 非空表示配置不满足上线要求

典型失败：

- `exit_code = 11`: 环境文件缺失
- `exit_code = 12`: 配置校验失败
- `exit_code = 19`: 脚本内部异常

---

## 2. `smoke.json`

用途：

- 检查部署后的真实业务链路
- 给流水线提供明确的失败阶段

顶层结构：

```json
{
  "script": "smoke_check",
  "timestamp": "2026-01-01T00:00:00+00:00",
  "status": "success|failure",
  "exit_code": 0,
  "config": {
    "shared_base_url": "http://127.0.0.1:8011",
    "document_base_url": "http://127.0.0.1:8003",
    "ui_base_url": "http://127.0.0.1:3002",
    "has_primary_user": true,
    "has_admin_user": true,
    "smoke_project_id": null,
    "smoke_folder_id": null,
    "run_backup_restore": true,
    "run_notification_flow": true,
    "auto_provision": true
  },
  "steps": [],
  "warnings": [],
  "error": {
    "stage": "upload",
    "message": "..."
  }
}
```

---

## 3. `smoke.json.steps`

每个步骤包含：

```json
{
  "stage": "health",
  "status": "success|failure|skipped",
  "message": "all service health checks passed",
  "details": {},
  "timestamp": "2026-01-01T00:00:00+00:00"
}
```

推荐阶段：

- `health`
- `auth`
- `baseline`
- `scope`
- `upload`
- `backup_restore`
- `notification_flow`
- `cleanup`
- `unexpected`

---

## 4. 退出码约定

### `preflight_check.py`

| 退出码 | 含义 |
|---|---|
| `0` | 成功 |
| `11` | 环境文件缺失 |
| `12` | 环境校验失败 |
| `19` | 未预期异常 |

### `smoke_check.py`

| 退出码 | 含义 |
|---|---|
| `0` | 成功 |
| `21` | 健康检查失败 |
| `22` | 鉴权失败 |
| `23` | 基线接口失败 |
| `24` | 项目/文件夹作用域解析失败 |
| `25` | 上传链路失败 |
| `26` | 备份恢复链路失败 |
| `27` | 通知链路失败 |
| `28` | 清理阶段失败 |
| `29` | 未预期异常 |

---

## 5. 流水线使用建议

推荐规则：

- `preflight.json.status != "success"` 直接阻断
- `smoke.json.status != "success"` 直接阻断
- `deploy_summary.json.gate_passed != true` 直接阻断
- 归档 `preflight.json`、`smoke.json`、`deploy_summary.json`
- 展示：
  - `deploy_summary.json.failure.stage`
  - `deploy_summary.json.failure.message`
  - `smoke.json.warnings`

推荐将以下字段写入构建摘要：

- `status`
- `exit_code`
- `error.stage`
- `error.message`
- `steps`

---

## 6. `deploy_summary.json`

用途：

- 汇总 shell 阶段、`preflight.json` 与 `smoke.json`
- 作为流水线最终门禁文件

结构示例：

```json
{
  "script": "report_summary",
  "timestamp": "2026-01-01T00:00:00+00:00",
  "status": "success|failure",
  "gate_passed": true,
  "rollback_recommended": false,
  "shell": {
    "stage": "smoke",
    "exit_code": 0
  },
  "reports": {
    "report_dir": "/path/to/report-dir",
    "preflight": {
      "path": "/path/to/preflight.json",
      "status": "success",
      "exit_code": 0
    },
    "smoke": {
      "path": "/path/to/smoke.json",
      "status": "success",
      "exit_code": 0
    }
  },
  "failure": {
    "stage": null,
    "message": null
  }
}
```

字段说明：

- `status`: 最终发布结果
- `gate_passed`: 是否通过发布门禁
- `rollback_recommended`: 是否建议进入回滚判断
- `shell.stage`: shell 最后所在阶段
- `reports.preflight.status`: 预检查结果
- `reports.smoke.status`: 业务 smoke 验收结果
- `failure.stage`: 建议展示给流水线的失败阶段
- `failure.message`: 建议展示给流水线的失败摘要

---

## 7. `rollback_advice.json`

用途：

- 根据 `deploy_summary.json` 的失败阶段自动生成修复/回滚建议
- 供 CI/CD 平台在失败时直接展示下一步动作

结构示例：

```json
{
  "script": "generate_recovery_advice",
  "timestamp": "2026-01-01T00:00:00+00:00",
  "status": "retry_recommended|rollback_recommended|no_action_required",
  "report_dir": "/path/to/report-dir",
  "failure_stage": "notification_flow",
  "failure_message": "notification failed",
  "rollback_recommended": true,
  "gate_passed": false,
  "immediate_actions": ["..."],
  "verification_commands": ["..."],
  "notes": ["..."],
  "references": ["docs/DEPLOY_RUNBOOK.md", "docs/DEPLOY_REPORTS.md"]
}
```

字段说明：

- `status`: 当前建议类型
- `failure_stage`: 失败阶段
- `rollback_recommended`: 是否建议进入回滚判断
- `immediate_actions`: 建议立刻执行的动作
- `verification_commands`: 建议执行的校验命令
- `notes`: 人工判断时需要注意的事项

---

## 8. 阶段解释

### `health`

验证：

- shared-service
- document-service
- document-ui

### `auth`

验证：

- 主测试账号登录
- 管理员账号登录
- `/auth/me`

### `baseline`

验证：

- 项目列表
- 备份可用性

### `scope`

验证：

- 能否找到现有测试项目/文件夹
- 若启用自动创建，能否创建临时项目/文件夹并加成员

### `upload`

验证：

- 上传文档
- 上传接口返回 `X-Request-ID`
- 查看文档
- 查看接口返回 `X-Request-ID`
- 下载文档
- 下载接口返回 `X-Request-ID`
- 操作日志中存在 `document_upload` / `document_view` / `document_download`

### `backup_restore`

验证：

- 触发备份
- 备份接口返回 `X-Request-ID`
- 人工破坏文件
- 恢复
- 恢复接口返回 `X-Request-ID`
- 校验恢复后内容一致
- 操作日志中存在 `document_backup` / `document_restore`

### `notification_flow`

验证：

- 提交审批通知
- 提交审批接口返回 `X-Request-ID`
- 审批结果通知
- 审批接口返回 `X-Request-ID`
- 两端已读标记
- 操作日志中存在 `document_submit` / `document_approve`

### `cleanup`

验证：

- 测试文档删除
- 自动创建项目/文件夹清理

---

## 9. 兼容性说明

当前 JSON 报告字段设计目标：

- 对人类可读
- 对流水线可解析
- 对后续扩展兼容

后续如新增字段，应遵循：

- 不删除已有核心字段
- 新字段优先追加，不破坏旧解析逻辑

---

## 10. 关联文档

- [发布 Runbook](DEPLOY_RUNBOOK.md)
- [部署指南](DEPLOYMENT.md)
