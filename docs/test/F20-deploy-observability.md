# F20 容器化编排、Grafana 与 CD 上线（+ 阶段 D `v2.0.0` 封版回归）· 开发与测试台账

> 日期：2026-12-01 · 范围：`deploy/` + `.dockerignore` + `.github/workflows/cd.yml` + `requirements.txt`（补齐运行时 `packaging`）+ `sonar-project.properties` + `docs/ops-manual.md` + `docs/sprint/tech-debt-report.md` + `tests/deploy/`（零业务领域模型改动，零数据库迁移） · 依赖：F19（`d0f5066`）
> 裁定：D1 归属边界清晰（后端负责多阶段非 root `Dockerfile.backend`、6 服务生产 `docker-compose.prod.yml`、`prometheus.yml` + `alert_rules.yml`、Grafana provisioning & Dashboard JSON，预留 `campus_edge` 网络契约供前端 Nginx 反代 `/api/* -> http://api:8000` 并严禁公网暴露 `/metrics`；不修改 `frontend/` 且不越权创建 `deploy/nginx.conf`） · D2 完整交付 CD 工作流、运维手册 v1.0、技术债报告、SonarQube 扫描配置与阶段 D（`v2.0.0`）全量真库集成封版回归
> 分支/工作区：`feat/f20-deploy-observability`（基于 `main` `d0f5066`，Auditor #3.2 独立终审 PASS，待用户批准提交 PR）

## 一、交付范围

| 交付项 | 语义与安全基线 |
|:--|:--|
| `deploy/Dockerfile.backend` & `.dockerignore` | 多阶段构建（`python:3.12-slim` `builder` + `runtime`）；创建并切换非 root 系统用户 `campus`（UID `10001`）；内置 `HEALTHCHECK` 使用 Python `urllib` 发起 `GET /health`；`APP_ENV=prod`，镜像内零硬编码密钥；`.dockerignore` 排除 `.git`/`.venv`/`.env*`/`frontend`/`tests`/`docs`/`.agents` |
| `deploy/docker-compose.prod.yml` & `.env.prod.example` | 编排 6 服务：`db`（PG 16，`max_connections=400`、`shared_buffers=256MB`）、`redis`（Redis 7，AOF + `256mb` + `noeviction`）、`api`（`read_only: true` + `tmpfs: /tmp` + `no-new-privileges:true`）、`worker`（Celery `--concurrency=2` + 同等只读安全基线）、`prometheus`（`v2.55.1` 写 `/tmp/metrics_token` `600` 权限抓 `/metrics`）、`grafana`（`11.3.1`，禁用注册与匿名）；`campus_internal` 与 `campus_edge` 双网隔离，`api` 不直接暴露宿主机端口，监控端口仅绑 `127.0.0.1` |
| Prometheus & Grafana 监控栈 | [prometheus.yml](../../deploy/prometheus.yml) 凭 Bearer 文件抓取 `api:8000/metrics`；[alert_rules.yml](../../deploy/alert_rules.yml) 配置 4 条核心告警（`CampusBackendDown`、`CampusHigh5xxErrorRate`、`CampusHighLatencyP95`、`CampusDbPoolNearExhaustion`）；Grafana 自动挂载 `campus-prometheus` 数据源与 [campus-backend-overview.json](../../deploy/grafana/dashboards/campus-backend-overview.json)（7 面板覆盖全部 7 个 F19 指标） |
| `requirements.txt` 运行时修补 | 6 容器实测捕获 `worker` 在干净镜像缺少 `packaging.version`（`kombu/transport/redis.py` 运行时依赖，开发环境因 `pytest` 间接安装而掩盖），同步锁定 `packaging>=24,<27` |
| `.github/workflows/cd.yml` & `sonar-project.properties` | 新增独立 CD 流水线（`build-and-smoke`：Compose/Promtool 校验 + 非 root 镜像构建 + 6 服务容器栈与 `/health`+`/metrics` 冒烟；`publish-image`：推送 GHCR；`deploy`：Tag/手动且启用变量时经 SSH 备份并部署），不修改既有 `ci.yml`；新增 [sonar-project.properties](../../sonar-project.properties) 供 Lab 7 扫描接入 |
| 运维与技术债文档 | 新建 [ops-manual.md](../ops-manual.md)（拓扑与网络边界、首次初始化/日常启停、备份/升级/回滚 SOP、4 类故障 Runbook）；新建 [tech-debt-report.md](../sprint/tech-debt-report.md)（写实汇总静态/覆盖率/架构指标与 TD-01~TD-06 技术债清单，零虚构外部数值） |
| 静态配置与指标一致性单测 | 新建 [test_deploy_config.py](../../tests/deploy/test_deploy_config.py)（7 项零外部依赖单测，校验 Dockerfile 安全、Compose 隔离、PromQL 与 Grafana 引用指标名全部真实存在于 F19 `METRICS_REGISTRY`） |

明确不做（Non-Goals）：修改 `frontend/` 或创建 `deploy/nginx.conf`（归前端线）；修改任何业务领域模型或数据库 Alembic 迁移；编造未实网运行的 SonarQube Server 截图/数字。

## 二、改动清单

| 类别 | 文件 | 改动 |
|:--|:--|:--|
| 根配置与依赖 | `.dockerignore`（新建）、`requirements.txt`、`sonar-project.properties`（新建） | 镜像上下文裁剪；补齐 `packaging>=24,<27`；配置 SonarQube 工程属性 |
| 容器化编排 | `deploy/Dockerfile.backend`（新建）、`deploy/.env.prod.example`（新建）、`deploy/docker-compose.prod.yml`（新建） | 多阶段非 root 镜像、生产环境变量模板与 6 服务双网编排 |
| 监控与看板 | `deploy/prometheus.yml`（新建）、`deploy/alert_rules.yml`（新建）、`deploy/grafana/provisioning/datasources/prometheus.yml`（新建）、`deploy/grafana/provisioning/dashboards/dashboards.yml`（新建）、`deploy/grafana/dashboards/campus-backend-overview.json`（新建） | Prometheus 抓取与 4 条告警规则、Grafana 自动数据源与 7 面板看板 |
| CD 与运维报告 | `.github/workflows/cd.yml`（新建）、`docs/ops-manual.md`（新建）、`docs/sprint/tech-debt-report.md`（新建） | CD 容器校验/推包/部署工作流、运维手册 v1.0 与技术债报告 |
| 测试 | `tests/deploy/__init__.py`（新建）、`tests/deploy/test_deploy_config.py`（新建） | +7 项配置与 F19 指标一致性静态单测 |
| 5 文档收口 | 本台账、`docs/PROGRESS.md`、`docs/plan/f-engineering-standard.md`、`README.md`、`docs/api/api-contract-notes.md` | 同步 F20 交付清单、Stage D `v2.0.0` 全量门禁实证与前端 Nginx 接入契约 |

## 三、四级门禁与阶段 D（`v2.0.0`）全量封版实测证据（2026-12-01）

| 门禁 | 命令 | 结果 |
|:--|:--|:--|
| 第 1 级：Lint | `.venv\Scripts\ruff.exe check .` | `All checks passed!`（0 违规） |
| 第 1 级：类型检查 | `.venv\Scripts\mypy.exe app` | `Success: no issues found in 185 source files` |
| 第 1 级：契约防漂移 | `.venv\Scripts\python.exe scripts/export_openapi.py --check` | `openapi.json 与当前代码一致`（**42 paths / 49 operations**） |
| 第 1 级：架构 + 契约 | `.venv\Scripts\pytest.exe tests/test_architecture.py tests/test_contract.py -q` | **21 passed**（6.01s，8 条 AST 护栏 0 违规） |
| 第 2 级：CI 单元 + 覆盖率 | `.venv\Scripts\pytest.exe -m "not integration" --cov=app --cov-report=term-missing --cov-fail-under=70 -q` | **512 passed**, 240 deselected（19.82s）；TOTAL **84.98%**（含新增 7 项 `tests/deploy/` 单测） |
| 第 2 级：核心聚合覆盖率 | `.venv\Scripts\python.exe -m coverage report --include="*/domain/*" --fail-under=90` | **94%**（1022 stmts / 61 miss，≥ 90%） |
| 第 3 级：零迁移核验 | `.venv\Scripts\alembic.exe current` & `.venv\Scripts\alembic.exe check` | `78debaff54c7 (head)`；`No new upgrade operations detected.`（零迁移、零漂移） |
| 第 3 级：Stage D（`v2.0.0`）全量真库集成 | `.venv\Scripts\pytest.exe -m integration -q` | **240 passed**, 512 deselected（586.31s；F01–F20 合计 **752 passed**，零失败） |
| 第 4 级：6 容器端到端真实冒烟 | `f20_container_smoke.py`（独立项目 `-p campus_f20_smoke`） | **`[ALL PASS]`**：`docker compose config` 校验通过；`promtool check rules`（4 rules）与 `check config` 通过；`Dockerfile.backend` 多阶段构建且非 root `UID=10001`；6 容器（`db`/`redis`/`api`/`worker`/`prometheus`/`grafana`）全部 `healthy`；容器内 `alembic upgrade head -> 78debaff54c7 (head)`；`/health` 200、`/metrics` 401/401/200（`campus_db_pool_size 20.0`）；容器全链路（注册登录→提问→回答→投票→采纳→Celery 容器异步声誉 `A=5, B=25`）全绿；Prometheus `campus-backend` target `UP`、4 条规则加载、`campus_http_requests_total` 序列非空（`series_count=1`）；Grafana `/api/health=ok`、数据源 `campus-prometheus` 与看板 `campus-backend-overview` 就绪；日志 0 HTTP 500 / 0 Traceback / 0 密钥泄露；`down -v` 彻底清理无残留且开发期容器零受影响 |

## 四、DoD 勾选

- [x] 严格遵循 D1 归属边界：零修改 `frontend/`，零创建 `deploy/nginx.conf`，零改动业务模型与数据库迁移，8 条 AST 护栏全绿
- [x] `Dockerfile.backend` 非 root（UID `10001`）、零硬编码密钥；Compose 6 服务双网隔离、监控端口仅绑回环、配置与 Promtool 校验实测通过
- [x] 第 1 级 + 第 2 级（**512 passed**, **84.98%** / `domain` **94%**）+ Stage D 全量真库集成（**240 passed**, 合计 **752 passed**）+ 第 4 级 6 容器端到端真实冒烟 **`[ALL PASS]`**
- [x] 5 份文档（本台账、`docs/PROGRESS.md`、`docs/plan/f-engineering-standard.md`、`README.md`、`docs/api/api-contract-notes.md`）口径一致
- [x] 独立评测子代理（Auditor #3.2）终审通过（0 阻塞项 PASS；已采纳 3 项非阻塞 CD 稳定性优化：Prometheus target 轮询等待、`pg_dump -Fc` 备份格式对齐与清理冗余环境变量）
- [ ] 经用户批准提交推送 `feat/f20-deploy-observability`、提 PR 及远端 CI/CD 全绿后合入 `main` 并打 Tag `v2.0.0`
