# CampusOverflow 技术债评估与质量报告（候选交付）

> 更新日期：2026-12-07 · 范围：F01–F22 后端、frontend、部署自动化；尚未正式发布整栈版本。
> 本轮实测：后端 534 单测 / 244 真库集成；42 HTTP 路径 / 50 操作，整体覆盖率 84.34%、domain 94%。

---

## 一、质量门禁与架构合规实测总览

> 说明：以下本地数据全部来自仓库静态分析与测试工具实测；外部 SonarQube Server 扫描配置已随 [sonar-project.properties](../../sonar-project.properties) 准备就绪，实际 Server 端仪表板截图需在接入课程/团队 SonarQube 实例并配置 `SONAR_TOKEN` 后采集，本文严禁虚构外部服务器截图或数值。

| 维度 | 检测工具 / 门禁 | 实测基线口径 | 达标状态 |
| :--- | :--- | :--- | :--- |
| 代码规范 | `ruff check .`（规则 `E/F/I/UP/B`） | **0 违规**（仅路由器默认 `Depends` 在 `pyproject.toml` 定向豁免 `B008`） | 达标 |
| 类型安全 | `mypy app`（`strict = true`） | **0 错误**（全量 `app/` 启用严格模式；仅对无 stub 的 `celery.*` 与 `@task` 装饰器做定向局部豁免） | 达标 |
| 架构边界 | `tests/test_architecture.py` | **8 条 AST 护栏全绿**（A1–A8 零违规，涵盖 `domain` 纯净、`application` 依赖倒置、跨上下文仅经端口、`reputation` 零耦合 `qa`、`platform` 边界收敛） | 达标 |
| 接口契约 | `scripts/export_openapi.py --check` & `test_contract.py` | **42 paths / 50 operations** 与代码一致，零漂移 | 达标 |
| 单元与领域覆盖率 | `pytest -m "not integration" --cov=app --cov-fail-under=70` | 总覆盖率 **≥ 84%**（远超 70% 门禁线），`*/domain/*` 核心聚合覆盖率 **94%**（超 90% 门禁线） | 达标 |
| 数据一致性 | 全量 `pytest -m integration` + 并发 `asyncio.gather` | 数据库部分唯一索引、行锁顺序、`rowcount=0` 转译、双线性化顺序并发实证全部通过 | 达标 |

---

## 二、Lab 7 SonarQube 本地/CI 扫描准备

项目根目录的 [sonar-project.properties](../../sonar-project.properties) 仅扫描后端。CI 已接入条件扫描：维护者配置 Variables `SONAR_ENABLED=true`、`SONAR_HOST_URL` 及 Secret `SONAR_TOKEN` 后，仅 main 运行扫描并等待服务端 Quality Gate（300 秒超时）。PR/fork 不使用令牌；条件跳过不算扫描通过。用户确认无现成服务，因此目前没有真实 Sonar Bug/Coverage 或截图。需在服务端设置课程门禁（如 Coverage >80%、0 Bug）并实扫留证。

CI 保存后端 XML/HTML 与前端 HTML/lcov/浏览器报告 artifacts 14 天，需在到期前下载到课程交付包。手工扫描示例：

```bash
# 1. 生成覆盖率 XML 供 SonarQube 导入
pytest -m "not integration" --cov=app --cov-report=xml:coverage.xml

# 2. 执行扫描（从环境变量注入令牌，禁止写入配置文件）
sonar-scanner -Dsonar.host.url="<SONARQUBE_URL>" -Dsonar.token="$SONAR_TOKEN"
```

---

## 三、现存技术债分级清单（写实留档，零隐藏）

| 编号 | 级别 | 位置 / 出处 | 现状描述与成因 | 影响评估 | 建议偿还时机 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TD-01** | 中 | `docs/adr/ADR-003-pool-and-capacity.md`（遗留 1） | 本机 Windows + Docker Desktop 宿主机端口转发环境下，`uvicorn --workers 4` 在高并发下曾出现 30s 级偶发请求挂起（同期直连 PG 探针健康，未复现于单 worker）；Linux 生产容器直连拓扑虽消除了宿主 NAT，但仍需以上线压测复验多 worker 表现。 | 单 worker + 哨兵池实测已稳定支撑 1w 在途连接；生产若开启多 worker 需先复压确认。 | 生产预发压测阶段 |
| **TD-02** | 低 | `app/contexts/identity/infrastructure/email_sender.py` & `deploy/.env.prod.example` | 生产环境 `SMTP_*` 参数当前留空时，注册/资料修改正常，但发送邮箱验证码接口会快速失败返回 `503`；待接入真实校园/企业 SMTP 凭证。 | 已有清晰 `503` 语义与启动守卫（HMAC 默认密钥在 `prod` 直接阻断启动），不影响其他主干。 | 正式域名与邮件账号就位后 |
| **TD-03** | 已偿还 | F21/F22 | 后端已交付 `@展示名` 提醒与三分类标签；本轮前端补齐通知文案、写作提示、分类筛选/创建及回归。 | 仍需 PO 在合并版本签收；不再记为未排期。 | PO 联调验收 |
| **TD-04** | 低 | `app/contexts/qa/infrastructure/models.py`（F09 搜索） | 当前全文检索基于 PostgreSQL `pg_trgm` 双 GIN 索引 + `ILIKE`，对于超短词（< 3 字符中文子串）无法命中 trigram 索引而退化为顺序扫描或过滤，并发体量继续放大后需评估中文分词扩展（如 `zhparser`）或专用搜索引擎。 | 当前校园体量下查询延迟在毫秒级，完全满足要求。 | 用户/帖子量级突破 10 万级时 |
| **TD-05** | 低 | `pyproject.toml`（`mypy` 与 `ruff` 局部豁免） | `celery.*` 无 `py.typed` 导致 `mypy` 对 `celery.*` 跳过缺失导入检查，且 `tasks.py` 关闭了 `disallow_untyped_decorators`；4 个路由目录下 `B008` 豁免用于支持 FastAPI `Depends` 默认值。 | 仅限薄壳入口与第三方无类型库，核心业务逻辑 `domain`/`application` 100% 受 `--strict` 约束。 | 跟随 `celery` / `fastapi` 生态升级逐步收敛 |
| **TD-06** | 低 | 启动器与生产 Compose | 双配置分立维护，生产为 7 常驻服务 + 1 次性 migrate。 | 环境变量变更需同步核对开发/生产示例。 | 持续核对 |
| **TD-07** | 中 | frontend 覆盖率 | 56 单测/15 文件通过，所选 API 与注册校验 lines/statements 94.19%、branches 90%。include 不覆盖全部页面和客户端。 | 不得称为全前端覆盖率 94%；需逐步扩大统计与场景。 | 后续质量迭代 |
| **TD-08** | 高 | 部署/Sonar/SMTP | 无现成服务器、域名、Sonar 和真实邮件凭证。 | 配置和本地冒烟不能证明课程上线。 | 真实部署、邮件实收、扫描和截图 |
| **TD-09** | 中 | E2E | 常规浏览器 61 passed / 5 环境性 skip 使用 API 模拟；另 1 条四角色真库浏览器链路通过。 | live suite 只证明角色认证、刷新、后台、mention 和标签，不覆盖 SMTP/worker/完整生产编排。 | 定期隔离库回归，PO 人工验收 |
| **TD-10** | 中 | API 客户端 | 手写类型/调用，OpenAPI 防漂移与契约/角色回归共同约束。 | 仍有人工同步成本，不宣称 codegen。 | 后续评估生成客户端 |
| **TD-11** | 中 | 协作证据 | 真实跨成员评审、访谈、会议、个人反思未齐。 | AI 检查不能替代队友 Review 或历史事实。 | 成员真实参与与链接 |

---

## 四、整体结论

本轮工程检查证明对应测试范围通过。尚无生产环境与真实课程过程证据，不能判定课程全部交付或无生产风险。剩余工作见 [课程交付清单](../delivery/closeout-checklist.md) 与 [风险登记册](risk-register.md)。
