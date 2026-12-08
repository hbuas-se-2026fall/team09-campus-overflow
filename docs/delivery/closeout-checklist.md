# 课程交付清单与证据边界

基线：2026-12-07。此表是当前工程状态及后续工作安排，不是教师/PO 签字的验收报告。

| 交付项 | 本轮可交付 | 尚需实际完成 |
|---|---|---|
| 全栈合流 | 最新 main + 前端管理/课程/搜索/通知/个人页，F21/F22，Playwright 与生产容器配置 | GitHub PR、CI、合并记录以真实页面为准 |
| F15 | 隔离 PG/Redis + 真 API + 浏览器四角色认证/取消/刷新/后台权限自动验证 | PO 与队友在约定测试环境人工验收，之后再关闭 #11 |
| Lab 5/7 | Husky/lint-staged、Prettier/EditorConfig、strict + unchecked index、覆盖率与浏览器报告 artifacts | Sonar 服务、真实质量门禁/截图，跨成员实质评审 |
| Lab 8 | frontend/migrate/api/worker/db/redis/prometheus/grafana 编排、配对镜像 CD、基础与业务吞吐面板、运维手册 | 用户确认无服务器；域名、HTTPS、SMTP、线上 URL、真实监控截图、CD 部署和友测未完成 |
| 领域与接口材料 | 更新 Context Map/聚合、领域事件流、Postman 关键路径、索引 ADR | 现场事件风暴照片不可补造；教师批准替代技术栈需本人确认 |
| 过程与答辩 | 风险登记册、演示和讲稿提纲、团队待办及证据索引 | 真实访谈至少 3 份、Planning/Retro、签字、个人日志/成长路线图、视频、排练及现场答辩 |

## 建议协作收口

已核实现有 [Projects #28](https://github.com/orgs/hbuas-se-2026fall/projects/28)：Backlog / Ready / In progress / In review / Done，Backlog/In progress/In review 可见列限制 5/3/5；#11 在 Backlog、#2 在 Done。看板为 Private，需组织权限。SM 继续把本表剩余项拆为真实 Issue，附负责人、截止时间和验收证据，不重复建板。维护者可配置 main 保护，要求 CI 和至少一人 Approve；不得绕过已有保护。

[Wiki 首页](https://github.com/hbuas-se-2026fall/team09-campus-overflow/wiki) 已于 2026-12-07 初始化项目、看板、验收、CI 和文档导航，明确待部署/人工材料边界。详细材料以仓库版本为准。

每名成员自行确认 Git 账号归属，撰写各 Sprint 300–500 字反思与期末 1500 字成长路线图。PO/SM 组织真实回顾，记录日期、参与者、事实、反馈和行动项；不把 AI 草稿标成已举行的会议。

第三方 OAuth 为可选，不作为本轮必做功能。助教认证回答已经支持；代题主采纳、学院字典和账号停用未获新契约与 PO 裁定，本轮不自行扩权。AI 辅助记录保留，不通过删除提示词文件掩盖使用过程。
## SM 状态更新（2026-12-08）

- 前端 PR #14 已合入 main，提交为 `53a0c32`。
- 本地候选环境于 2026-12-03 启动自检通过：当时记录为前端 `http://localhost:5173`、API `http://127.0.0.1:8123/health`，PostgreSQL、Redis、Worker 就绪，API 健康检查返回 200。
- 该环境记录早于 PR #14 合入，尚未确认它对应 `main@53a0c32`，因此不作为该版本的 F15 验收证据。
- Issue #11 已补充 SM 进展记录；F15 人工验收结果及 PO 确认仍待记录。补齐后由 PO 确认是否关闭 Issue #11。
