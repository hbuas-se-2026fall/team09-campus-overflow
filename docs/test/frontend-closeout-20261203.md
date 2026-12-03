# 前端收口验证记录 — 2026-12-03

## 范围及基线

仅在 `feat/frontend-admin` 工作，不更改 main，不执行生产部署。合入 `main d0f5066`、F18 举报预览 `c2917da`、F20 `e197baf`，保留提交历史。旧前端页面、代码分割和 E2E 均保留。

本次完成：

- 举报列表摘要/审核弹窗完整正文、所属问题链接与回答锚点、软删除状态；缺失/null 字段兼容旧接口，HTML 只作文本。
- 详情异步加载后的回答锚点滚动，包含链接进入与带 hash 刷新。
- 生产 Compose 增前端和一次性迁移；API/worker 依赖迁移成功，前端仅在 edge 网络反代 api:8000。
- 独立前后端 Docker ignore；Nginx 正确替换 API_UPSTREAM，并屏蔽公网 `/metrics`。
- CD 构建/发布同 SHA 的前后端镜像，整栈 HTTP 冒烟，生产环境审批；功能分支手动触发不部署。
- 更新部署/管理员/验收/进度文档，不把配置实现标记为课程上线完成。

## 本地验证

环境：Windows，现有 Python 3.13 虚拟环境，Chrome；生产镜像仍按 Python 3.12 构建。Python 依赖按仓库 requirements-dev.txt 补齐，不修改版本约束。

| 检查 | 本轮实际结果 |
| --- | --- |
| 后端 ruff | 通过 |
| `mypy app` | 186 文件，0 错误 |
| `export_openapi.py --check` | 一致，42 paths / 49 operations |
| `pytest -m "not integration" --cov=app` | 517 passed，241 deselected；覆盖率 84.64%，达到 70% 门禁 |
| domain 覆盖率门禁 | 94%，达到 90% 门禁 |
| `tests/deploy` | 12 passed；包含实际解析 Compose 和临时 HTTP 服务下运行冒烟脚本，未启动 Docker 容器 |
| 前端 typecheck / lint | 通过 |
| 前端 Vitest 覆盖率 | 50 tests / 14 files；既有 API/注册校验覆盖范围内语句/行 93.29%、分支 86.74%、函数 87.87%，并非全前端覆盖率 |
| 前端生产构建 | 通过；最大 JS 分块 289.07 kB，无 500 kB 警告 |
| 首轮全量 Playwright | 47 passed / 5 环境隔离预期 skipped |
| 回答定位回归 | 先复现视口比例 0，再修复；点击链接和带 hash 刷新均通过 |
| 最终全量 Playwright | 49 passed / 5 环境隔离预期 skipped（54 total，45.8s），开发和生产两项目均覆盖异步回答锚点进入/刷新 |
| CD YAML / Bash | YAML 解析通过，6 段 Bash 脚本 `bash -n` 通过；未执行生产 SSH |

既有警告：Ant Design 废弃属性、React Router future flags、jsdom 未实现伪元素样式、Starlette/httpx 弃用提示，不构成本轮失败。浏览器测试使用模拟 API，不能证明实际数据库权限、通知去重或真实邮件发送。

## 独立审查与裁定

独立只读审查发现 1 个 Important：React Router hash 链接未在异步数据加载后滚动。已用长问题页面复现并修复，测试覆盖进入和刷新。未发现其他具体 Critical/Important 问题。

裁定：复用现有功能分支和框架，避免重写已推送历史；加入先于 API 的迁移服务，正式升级前必须备份，迁移行为仍须在真实容器验证。没有执行生产 SSH 或修改 GitHub 设置。更全面嵌套密钥格式排除、部署并发控制、自动回滚属于后续加固，本轮没有把这些描述为已实现。

## 尚未完成的交付

1. Docker Engine 本轮不可连接，前后端镜像构建、7 个常驻容器 + migrate 的首次启动及容器网络未在本机实跑。CD 配置尚无本轮 GitHub Actions 成功运行证据。
2. 真库四角色联调和 PO 验收尚未执行，未创建或公开测试账号密码。
3. 线上 URL、TLS、SMTP、GHCR 拉取权限、production environment 审批、监控/告警截图、备份恢复演练需环境负责人补齐。
4. `@提醒` 与课程/技术/自定义标签分类仍需团队约定后端契约，未通过前端假数据伪装完成。
5. Sonar 扫描 Job/实际质量门禁及其证据、Sprint 4 回顾、阶段 4 验收和答辩材料仍待团队完成。
6. 功能分支需后端/组长评审后才可合入 main；本轮不打发布标签、不关闭 Issue #11。
