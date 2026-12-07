# 参与开发

课程交付仓库为 `hbuas-se-2026fall/team09-campus-overflow`。本地若同时存在 `origin`（旧开发仓库）和 `team`，先用 `git remote -v` 核对目标，再同步 `team/main`。已有功能分支可合并最新 main，避免改写队友历史。

提交使用 `feat`、`fix`、`test`、`docs`、`ci` 或 `chore` 前缀。通过 PR 合入 main；描述问题、最终行为、验证结果与限制。仅已完成的开发 Issue 使用 `Closes`；仍待 PO 验收的任务使用 `Refs`。团队规范要求至少一名队友实质评审及 Approve，AI 检查不替代跨成员评审。分支保护是否启用，以 GitHub Settings 实际配置为准。

后端执行 `ruff check .`、`mypy app`、`pytest -m "not integration" --cov=app --cov-fail-under=70`、domain 覆盖率门禁及 `python scripts/export_openapi.py --check`。真库测试仅在隔离 PostgreSQL/Redis 上执行 `pytest -m integration`。

前端在 `frontend/` 安装依赖后执行 `pnpm run format:check`、`pnpm run typecheck`、`pnpm run test:coverage`、`pnpm run build`、`pnpm run test:e2e`、`pnpm run lint`。安装时 Husky 设置仓库提交钩子，lint-staged 仅格式化和检查已暂存的前端文件。格式化选项见 `.prettierrc.json`；严格类型包含 `noUncheckedIndexedAccess`。

CI 保存后端 XML/HTML 和前端 HTML/lcov/浏览器报告 14 天，需归档的报告在到期前下载到课程交付包。不得将本机凭证、真实密码、生产数据或带登录凭证的浏览器 trace 提交。

发布前必须补真实部署、SMTP、监控、友测及 PO 验收证据；代码合并不等于课程上线验收。AI 辅助生成的代码和文档由提交者审核，保留来源说明，不以生成内容替代真实访谈、会议、个人反思或队友评审。
