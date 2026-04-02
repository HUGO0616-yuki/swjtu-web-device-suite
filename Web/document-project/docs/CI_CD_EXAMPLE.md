# CI/CD 示例

## 目标

本文档说明如何把当前项目的校验脚本和发布脚本接入 CI/CD。

---

## 1. 持续集成

仓库已提供 GitHub Actions 示例：

- [validate.yml](../.github/workflows/validate.yml)
- [deploy-self-hosted.yml](../.github/workflows/deploy-self-hosted.yml)

该工作流会执行：

- Python 脚本语法校验
- 迁移发现顺序校验
- `shared-service` 编译检查
- `document-service` 编译检查
- 前端 `typecheck`
- 前端 `build`

适合作为：

- PR 门禁
- 主干分支基础校验

---

## 2. 持续交付

推荐在自托管 Linux Runner 上执行发布脚本：

```bash
bash scripts/deploy/deploy-linux.sh scripts/deploy/production.env
```

发布产物：

- `preflight.json`
- `smoke.json`
- `deploy_summary.json`
- `rollback_advice.json`

推荐门禁：

- `deploy_summary.json.gate_passed == true`

推荐归档：

- 整个报告目录

---

## 3. GitHub Actions 部署思路

如果使用 GitHub Actions，建议：

1. `validate` 工作流跑基础构建校验
2. 单独建立 `deploy` 工作流
3. `deploy` 只在：
   - 手动触发
   - 或打 tag
   - 或受保护分支合并后
4. `deploy` 使用 self-hosted runner
5. `deploy` 上传报告目录作为 artifact

关键点：

- 不建议在 GitHub Hosted Runner 上直接跑生产部署
- 生产 `production.env` 不应提交到仓库
- 建议通过 Runner 本地文件或密钥管理系统注入

---

## 4. 自带部署工作流

仓库已提供一个手动触发的自托管部署工作流：

- [deploy-self-hosted.yml](../.github/workflows/deploy-self-hosted.yml)

它会执行：

- 在自托管 Linux Runner 上运行 `deploy-linux.sh`
- 固定 `DEPLOY_REPORT_DIR`
- 渲染 `deploy_summary.json` 到 GitHub Step Summary
- 生成 `rollback_advice.json` 并追加到 GitHub Step Summary
- 上传整份部署报告目录为 artifact
- 依据 `gate_passed` 自动阻断失败发布

前提：

- Runner 本机存在生产环境文件，默认路径为 `scripts/deploy/production.env`
- Runner 具备 Docker / docker compose / curl / Python 3.10+

## 5. 最小部署工作流模板

如果你不想直接使用仓库自带工作流，也可以参考下面的最小模板：

```yaml
name: Deploy

on:
  workflow_dispatch:
    inputs:
      env_file:
        required: true
        default: scripts/deploy/production.env

jobs:
  deploy:
    runs-on: [self-hosted, linux]
    env:
      DEPLOY_REPORT_DIR: .deploy-reports/github-${{ github.run_id }}-${{ github.run_attempt }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.10"
      - run: bash scripts/deploy/deploy-linux.sh "${{ inputs.env_file }}"
      - if: always()
        run: python scripts/render_deploy_summary.py --report-dir "${DEPLOY_REPORT_DIR}" --write-step-summary "${GITHUB_STEP_SUMMARY}"
      - if: always()
        uses: actions/upload-artifact@v4
        with:
          name: deploy-reports
          path: ${{ env.DEPLOY_REPORT_DIR }}/**
      - if: always()
        run: python scripts/render_deploy_summary.py --report-dir "${DEPLOY_REPORT_DIR}" --fail-on-gate
```

## 6. 推荐流水线展示字段

建议在平台摘要中展示：

- `deploy_summary.json.status`
- `deploy_summary.json.gate_passed`
- `deploy_summary.json.rollback_recommended`
- `deploy_summary.json.failure.stage`
- `deploy_summary.json.failure.message`
- `rollback_advice.json.status`

可选展示：

- `smoke.json.steps`
- `smoke.json.warnings`
- `rollback_advice.json.immediate_actions`

---

## 7. 失败后处理

如果 `validate` 失败：

- 阻止合并

如果 `deploy` 失败：

- 查看 `deploy_summary.json.failure.stage`
- 若 `rollback_recommended == true`，进入回滚判断
- 若 `rollback_recommended == false`，优先修正配置或重试

---

## 8. 关联文档

- [发布 Runbook](DEPLOY_RUNBOOK.md)
- [部署报告约定](DEPLOY_REPORTS.md)
- [部署指南](DEPLOYMENT.md)
