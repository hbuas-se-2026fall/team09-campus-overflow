# 课程交付清单与证据边界

## 2026-12-13 验收复核

第 09 组 · [验收站](https://campus.cactisland.com:18443/) · 北京时间。以下结果更新了下方历史记录，不代替教师或 PO 签字。

| 项目 | 核验结果 | 证据与待办 |
|---|---|---|
| D1 | [PR #28](https://github.com/hbuas-se-2026fall/team09-campus-overflow/pull/28) 在 3206eac 时为非草稿，0 条评审。14 页均可打开、渲染，封面日期 12 月 17 日。 | [PDF](../defense/D1-答辩演示文稿.pdf) · [原检查](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/48506472845) · [最新检查](https://github.com/hbuas-se-2026fall/team09-campus-overflow/pull/28/checks)。待队友批准并确认最新三项检查通过后合并。 |
| SonarQube | [main](https://github.com/hbuas-se-2026fall/team09-campus-overflow/commit/02980ca953c5decec0042338604b25da9f67ab21) 的 [扫描 Job](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/48503049069/job/149002423767) 为 skipped。无扫描 SHA、门禁结论或 Dashboard 截图。 | 仓库及可用组织 Actions 变量、密钥均为 0。需授权实例、SONAR_HOST_URL、SONAR_TOKEN 和 SONAR_ENABLED=true，再手动运行 main CI。 |
| SSH CD | [main CD](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/48503049096) 整栈冒烟和镜像发布通过。[main SSH](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/48503049096/job/149003155035) 和 [最终标签 SSH](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/48334109025/job/148412213821) 均 skipped。本轮仅 SSH 只读核验。 | 实机 [53a0c32](https://github.com/hbuas-se-2026fall/team09-campus-overflow/commit/53a0c32dec93b3a0ff97f369786955380bf7a2f4)，[与 main 的差异](https://github.com/hbuas-se-2026fall/team09-campus-overflow/compare/53a0c32...02980ca) 含密码管理。缺专用部署授权及主机编排适配，详见 [D7 第九节](../defense/D7-源代码与部署说明.md)。 |
| Grafana | 12:31:33–12:31:38 测试学生注册、登录、查询本人、列表、三条详情、课程、退出共 9 次，全部 2xx。 | [请求记录](student-20261213.json) · [Grafana 原图](grafana-20261213.png)。独立测试账号使用保留域名，已退出，未发帖。 |
| 邮箱验证码 | 服务器配置与 API 容器中 SMTP_HOST、SMTP_USERNAME、SMTP_PASSWORD、SMTP_FROM_EMAIL 均为空。 | 需授权 SMTP 和可实际收信的团队测试邮箱。发送、收信、提交、成功确认均未执行。未使用模拟邮件或测试账号的占位地址发信。 |

### 站点与监控证据

- [浏览器与 API 记录](acceptance-20261213.json)（两份 JSON 时间均为 UTC）。12:28:52–12:28:54 首页 200，浏览器进入 /questions，渲染出与接口首条一致的标题。[健康检查](https://campus.cactisland.com:18443/health) 200、ok，[公开列表](https://campus.cactisland.com:18443/api/v1/questions) 200、9 条。此为现网基线，未做新版部署后回归。
- 验收环境 Grafana 11.3.1，campus-backend-overview，12:27:00–12:32:15（UTC+8）。Prometheus 同期按 15 秒步长复查 22 点，末点总请求速率 0.267 次/秒（1 分钟窗口），5 分钟直方图估算 P95 300 ms、P99 460 ms。4xx 与 5xx 合计速率在所有采样点均为零。原面板错误率纵轴上限显示 10000%，故另查原始计数器速率确认。以上包含健康检查和其他流量，不能单独归因于测试学生。

![验收站 2026-12-13 12:27:00–12:32:15 UTC+8](grafana-20261213.png)

### 文件与版本

- [冻结标签](https://github.com/hbuas-se-2026fall/team09-campus-overflow/tree/v1.0-final) 解引用为 ce110de03b1769fe60f78115df416f8f9590ea59。核验时 main 为 02980ca953c5decec0042338604b25da9f67ab21。标签未移动。
- D1 文件 SHA-256 为 f99e9dc964e430e67abc245738ef5c4f9213b8ad9a2f1285eab8dcb84bf6b0b9。D2、D4 PDF 及覆盖率入口、D3/D5/D6/D7 和四份 D8 PDF 已核对路径。平台 PPTX、视频提交及 D9 未核验。
- [Issue #11](https://github.com/hbuas-se-2026fall/team09-campus-overflow/issues/11) 已关闭。下列 12 月 7–8 日记录保留当时进度。

## 历史基线（2026-12-07）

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


## 后端准备情况与待办（2026-12-08）

依据后端成员反馈及已合并代码整理：

| 事项 | 当前记录 |
|---|---|
| 后端功能与测试 | 后端反馈 F15 单元、集成、并发测试及真实进程冒烟通过，记录见 docs/test/F15-rbac-and-verify.md |
| 版本口径 | 后端反馈的验证基线为 8844fcf；前端 PR #14 已合入，合并提交为 53a0c32。联合验收须记录实际运行版本 |
| 联调环境 | 无常驻线上地址，后端可按约定时间启动本地环境；实际地址和可访问方式待确认 |
| 账号与测试数据 | 初始化及角色管理机制已具备，本次专用账号、问题和回答尚未准备交接，由后端按验收安排准备 |
| 容器与监控 | 后端反馈六服务容器冒烟通过；当前生产编排已包含前端，整栈实际运行结果另行核实 |
| 待补证据 | 线上部署及 SSH 部署记录、真实流量监控截图、SonarQube 扫描报告、Release/Tag、生产 SMTP 配置 |
| F15 人工验收 | 待前后端完成实测并记录结果，由 PO 确认，证据统一归档至 Issue #11 |

后续由 PO 确认验收时间，后端准备环境、账号与测试数据，前端配合实测，SM 整理结果及证据。
