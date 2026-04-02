# Vibe Coding 下的 Git 仓库实践

适用于 AI 辅助开发、多人协作、快速试错的仓库管理建议。

## 1. 用 `git worktree` 并行开发

- 适合同时跑 feature / hotfix / review 分支
- 避免频繁切分支污染当前工作目录
- 官方文档：<https://git-scm.com/docs/git-worktree>

## 2. 给仓库加 `CODEOWNERS`

- 让关键目录自动请求指定评审人
- 适合 AI 一次改很多文件时快速路由 review
- 官方文档：<https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners>

## 3. 固定 Pull Request 模板

- 统一要求写清变更范围、风险、验证方式、回滚方式
- AI 改动尤其需要强制记录“怎么验证”
- 官方文档：<https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository>

## 4. 保护主分支

- 要求 PR、评审、状态检查通过后才能合并
- 禁止直接推送 main / master
- 官方文档：<https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches>

## 5. 把测试和构建接入 GitHub Actions

- 至少自动跑 build / test / lint
- 让 AI 改动先过机器门禁，再进人工 review
- 官方文档：<https://docs.github.com/en/actions/tutorials/build-and-test-code/building-and-testing-nodejs>

## 6. 让必需状态检查唯一命名

- 不同 workflow 的 job 名不要重复
- 否则 required status checks 会出现歧义
- 官方文档：<https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches>

## 7. 固定 GitHub Actions 依赖来源

- 第三方 action 尽量 pin 到完整 commit SHA
- 减少供应链风险
- 官方文档：<https://docs.github.com/actions/security-guides/security-hardening-for-github-actions>

## 8. 把“本地命令”和“CI 命令”统一

- 本地跑什么，CI 就跑什么
- 避免 AI 在本地能过、CI 却用另一套命令失败
- 官方文档：<https://docs.github.com/en/actions/tutorials/build-and-test-code/building-and-testing-nodejs>

## 9. PR 尽量小而可验证

- 一次只改一个问题域
- 每个 PR 都能单独回滚
- 这不是 Git 的硬规则，但对 AI 改动尤其重要

## 10. 把部署文件当正式代码管理

- `compose.production.yml`
- 反向代理配置
- 初始化脚本
- 备份脚本
- 环境变量模板

这些都要跟业务代码一起评审、测试、追踪版本。
