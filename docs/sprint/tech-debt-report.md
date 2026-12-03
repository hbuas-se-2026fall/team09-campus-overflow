# CampusOverflow 后端技术债评估与质量报告（v2.0.0）

> 评估日期：2026-12-01 · 评估范围：后端 `app/`、`alembic/`、`tests/`、`deploy/`（不包含 `frontend/`）
> 基线版本：`F01–F20` 全部后端工程就绪（42 HTTP 路径 / 49 操作）

---

## 一、质量门禁与架构合规实测总览

> 说明：以下本地数据全部来自仓库静态分析与测试工具实测；外部 SonarQube Server 扫描配置已随 [sonar-project.properties](../../sonar-project.properties) 准备就绪，实际 Server 端仪表板截图需在接入课程/团队 SonarQube 实例并配置 `SONAR_TOKEN` 后采集，本文严禁虚构外部服务器截图或数值。

| 维度 | 检测工具 / 门禁 | 实测基线口径 | 达标状态 |
| :--- | :--- | :--- | :--- |
| 代码规范 | `ruff check .`（规则 `E/F/I/UP/B`） | **0 违规**（仅路由器默认 `Depends` 在 `pyproject.toml` 定向豁免 `B008`） | 达标 |
| 类型安全 | `mypy app`（`strict = true`） | **0 错误**（全量 `app/` 启用严格模式；仅对无 stub 的 `celery.*` 与 `@task` 装饰器做定向局部豁免） | 达标 |
| 架构边界 | `tests/test_architecture.py` | **8 条 AST 护栏全绿**（A1–A8 零违规，涵盖 `domain` 纯净、`application` 依赖倒置、跨上下文仅经端口、`reputation` 零耦合 `qa`、`platform` 边界收敛） | 达标 |
| 接口契约 | `scripts/export_openapi.py --check` & `test_contract.py` | **42 paths / 49 operations** 与代码 100% 一致，零漂移 | 达标 |
| 单元与领域覆盖率 | `pytest -m "not integration" --cov=app --cov-fail-under=70` | 总覆盖率 **≥ 84%**（远超 70% 门禁线），`*/domain/*` 核心聚合覆盖率 **94%**（超 90% 门禁线） | 达标 |
| 数据一致性 | 全量 `pytest -m integration` + 并发 `asyncio.gather` | 数据库部分唯一索引、行锁顺序、`rowcount=0` 转译、双线性化顺序并发实证全部通过 | 达标 |

---

## 二、Lab 7 SonarQube 本地/CI 扫描准备

项目根目录已新增 [sonar-project.properties](../../sonar-project.properties)，配置源码目录 `app`、测试目录 `tests` 与忽略项（`.venv`、`frontend`、`docs`）。接入课程 SonarQube 服务执行扫描命令示例：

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
| **TD-03** | 低 | `app/contexts/discovery/domain/notification.py` | 已预留 `NotificationModel.payload` 与通用通知接口，但课程加分项 **F21（`@学号/工号` 提醒）** 暂未排期启用。 | 零破坏当前功能；后续增量启用无需改动既有表结构。 | 后续迭代按需排期（F21） |
| **TD-04** | 低 | `app/contexts/qa/infrastructure/models.py`（F09 搜索） | 当前全文检索基于 PostgreSQL `pg_trgm` 双 GIN 索引 + `ILIKE`，对于超短词（< 3 字符中文子串）无法命中 trigram 索引而退化为顺序扫描或过滤，并发体量继续放大后需评估中文分词扩展（如 `zhparser`）或专用搜索引擎。 | 当前校园体量下查询延迟在毫秒级，完全满足要求。 | 用户/帖子量级突破 10 万级时 |
| **TD-05** | 低 | `pyproject.toml`（`mypy` 与 `ruff` 局部豁免） | `celery.*` 无 `py.typed` 导致 `mypy` 对 `celery.*` 跳过缺失导入检查，且 `tasks.py` 关闭了 `disallow_untyped_decorators`；4 个路由目录下 `B008` 豁免用于支持 FastAPI `Depends` 默认值。 | 仅限薄壳入口与第三方无类型库，核心业务逻辑 `domain`/`application` 100% 受 `--strict` 约束。 | 跟随 `celery` / `fastapi` 生态升级逐步收敛 |
| **TD-06** | 低 | `scripts/launcher/campus_launcher.ps1` & `docker-compose.yml` | 开发期本机一键启动器与 `deploy/docker-compose.prod.yml` 分立维护（前者面向 Windows 本地无容器化 API 开发，后者面向 Linux 生产 6 容器编排）。 | 职责边界清晰，但增减全局配置环境变量时需同步核对 `.env.example` 与 `deploy/.env.prod.example`。 | 保持双文件变更核对清单 |

---

## 四、整体结论

CampusOverflow 后端已构建了完整的静态门禁（`ruff` / `mypy --strict` / AST 8 条架构护栏 / OpenAPI 契约防漂移）、高核心覆盖率（`domain` 层 94%）、端到端容器化编排与 Prometheus/Grafana 可观测闭环，**不存在阻碍生产上线的 P0/P1 高危架构债或安全缺陷**。
