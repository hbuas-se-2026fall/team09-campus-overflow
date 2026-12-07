# 2026-12-07 前端合流与交付验证

基线 `team/main 8844fcf`，前端分支已通过合流提交 `c66d2cd` 同步 F21/F22；本轮工作基于该版本。不是生产上线报告或 PO 签收。

## 功能与检查

| 项目 | 命令/方法 | 本轮实测 |
|---|---|---|
| 后端规范/类型 | ruff check / mypy app | 0 违规、190 文件 0 错误 |
| 后端非集成 | pytest -m "not integration" + cov | 534 passed；app 84.34%、domain 94% |
| 后端集成 | 随机命名隔离 PostgreSQL16/Redis7 容器 | 244 passed，534 deselected，280.87 秒；迁移到 2b7c9d1e4f60 |
| 契约 | export_openapi.py --check | 42 paths / 50 operations |
| 前端单测 | pnpm run test:coverage | 56 passed / 15 files |
| 前端类型/格式/lint | typecheck / format:check / lint | 通过，包含 unchecked index |
| 前端构建 | pnpm run build | 最大 JS 约 289 kB，无 500kB 警告 |
| 常规 E2E | pnpm run test:e2e | 61 passed / 5 skipped；开发与生产，各环境演示功能按配置跳过 |
| 真库浏览器 | playwright.live.config.ts | 1 passed，见下文角色矩阵 |
| 前端容器 | docker build -f frontend/Dockerfile + 本机 HTTP 探针 | 多阶段构建、`/healthz`、`/questions` SPA 回退、`/metrics` 返回 404 均通过；后端反代需整栈验证 |
| 完整 Compose | 隔离项目 campuscloseout20261207，随机密钥/独立端口 | 拉取外部镜像途中 unexpected EOF，未完成整栈启动；已清理本次测试项目，不能记为冒烟通过 |

覆盖率范围严格按 vitest.config.ts 的 include：所选 API 与注册校验，lines/statements 94.19%、branches 90%，不是全 src。AntD/React Router 与 jsdom 有已知兼容/弃用告警，不影响本轮断言；不因此宣称全部第三方零告警。

## 真 API + 浏览器矩阵

临时隔离库迁移后，`scripts/seed_admin.py` 创建随机密码测试管理员。真实 HTTP 注册题主、回答者、教师，通过真实管理员接口把测试学生提升为 TA，然后从浏览器实际登录。未 mock API。

| 场景 | 结果 |
|---|---|
| 学生无认证按钮，直接 verify 返回 403 | 通过 |
| 教师认证回答，刷新仍显示教职认证 | 通过 |
| 助教取消认证 | 通过 |
| 管理员进入真实 `/admin` 举报审核标签页 | 通过 |
| 新回答 @题主，通知页显示专用提醒 | 通过 |
| 教师创建课程标签，学生课程标签请求 403 | 通过 |
| 题主从标签页创建自定义标签并回显 | 通过 |

live 测试为显式启用：先启动独立 DB/Redis/API，设置 `LIVE_API_URL`、`VITE_API_TARGET`、`LIVE_ADMIN_IDENTIFIER` 和 `LIVE_ADMIN_PASSWORD`，再运行 `pnpm --dir frontend exec playwright test --config playwright.live.config.ts`。仅可指向隔离测试库；它会创建账号和内容。凭证只在进程内，trace/video 关闭，日志不记录密码。临时 PG/Redis 测试完成后清理；不是可复用演示账号。

## F21/F22 回归

新增 API/页面测试先观察失败再实现。浏览器覆盖访客分类筛选、学生仅 custom/tech、三种教职角色课程标签创建、409 保留输入重试、mention 导航与标已读。修正表单 aria-label 与 AntD Select 点击容器后完整浏览器回归通过。旧 tags-only 响应兼容为“未分类”，不伪造 category。

## 交付材料与限制

CI 上传 backend-coverage 和 frontend-quality-evidence，保留 14 天。Sonar 条件 Job 已准备，但用户确认无服务，尚未扫描。风险登记册、Issue 模板、更新领域模型/图示、Postman、索引 ADR 与演示问答准备稿可审阅；视频、PPTX、真实访谈/回顾/个人反思和跨成员评审不能以准备稿替代。

F15 自动验证通过不自动关闭 Issue #11。需队友/PO 在约定环境人工验收并记录人员、日期和实际结果；服务器/SMTP/线上监控/友测尚未具备。

GitHub 登录实况另外核实：团队 Private Projects #28 已存在并有五列及列限制；本轮已初始化 Wiki Home。这纠正组长审计中“无看板”的过时信息，不制造历史看板截图。
