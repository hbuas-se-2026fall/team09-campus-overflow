# F19 可观测性、生命周期与死信防噪 · 开发与测试台账

> 日期：2026-12-01 · 上下文：`platform` + `shared` + `reputation/infrastructure`（零业务领域模型改动，零数据库迁移） · 依赖：无前置迁移依赖
> 裁定：D1 依赖同步（`prometheus-client>=0.21,<1` 同步写入 `requirements.txt`，`loguru` 已存在） · D2 `/metrics` 独立安全守卫（配置 `METRICS_ACCESS_TOKEN` 时 `hmac.compare_digest` Bearer 常量时间校验、缺失/错误 401 且绝不回显令牌；未配置时 `prod` 一律 403，`dev`/`test` 仅放行回环客户端，外部 IP 403） · D3 `app/main.py` 接入 `lifespan` 优雅释放 Redis 与 AsyncEngine；`loguru` 统一结构化脱敏 JSON 日志（单源脱敏抽离至 `app/shared/log_sanitizer.py` 守 A6/A7）；Celery 保留 `NullPool` + `task_acks_late=True` + DB 幂等三件套，补有界 Redis 死信队列（`LPUSH` + `LTRIM`）防毒载荷刷屏与重试耗尽兜底，并挂接 worker 关闭引擎释放信号
> 分支/工作区：`feat/f19-observability`（基于 `main` `bb14326`，Auditor #3.1-R2 独立终审 PASS，待用户批准提交 PR）

## 一、交付范围

| 交付项 | 语义 |
|:--|:--|
| `GET /metrics`（`tags=["ops"]`） | 暴露 Prometheus 文本格式指标（独立 `CollectorRegistry` 单例，杜绝多 `create_app()` 重复注册冲突）；包含 HTTP RED 指标（`campus_http_requests_total`、`campus_http_request_duration_seconds`、`campus_http_requests_in_progress`）与 DB 连接池指标（`campus_db_pool_size`、`campus_db_pool_checked_in`、`campus_db_pool_checked_out`、`campus_db_pool_overflow`，`NullPool` 下安全上报 `0`）；受 D2 安全守卫保护（Bearer 令牌 401 / `prod` 未配 403 / 非回环 403） |
| `ObservabilityMiddleware`（纯 ASGI） | 透传或生成安全 `X-Request-ID` 写回响应头；从匹配后的路由模板提取 `route` 标签（未匹配回退 `"unmatched"`），杜绝含 UUID 的高基数路径爆炸；跳过记录 `/metrics` 自身抓取；输出脱敏结构化访问日志（`request_id`/`method`/`route`/`status_code`/`duration_ms`，绝不记请求体或 `Authorization`） |
| 结构化脱敏 JSON 日志 | `app/shared/log_sanitizer.py` 收口单源纯函数 `sanitize_log_message` / `sanitize_value`（脱敏 `Authorization: Bearer`、`Bearer`、`password`/`password_hash`/`secret`/`token`/`smtp_password`/`metrics_access_token` 及 6 位邮箱验证码）；`app/platform/logging.py` 提供幂等 `configure_logging()`，支持 JSON / 简洁文本输出并拦截 `app` 与 `uvicorn*` 标准库日志（`diagnose=False`） |
| 优雅停机与 `lifespan` | `app/shared/engine.py` 新增 `dispose_engine()`；`app/shared/redis.py` 新增 `close_redis()`；`app/main.py` 接入 `lifespan`（启动初始化日志，关闭在 `finally` 依次释放 Redis 与 AsyncEngine） |
| Celery 死信防噪与 Worker 清理 | `app/contexts/reputation/infrastructure/tasks.py` 与 `celery_app.py` 完整保留 `NullPool` + `task_acks_late=True` + `(source, event_id)` 幂等并启用 `task_reject_on_worker_lost=True`；新增有界脱敏死信写入 `record_dead_letter()`（`LPUSH` + `LTRIM 0 (max_entries-1)`，Redis 故障降级 warning）；`apply_vote_delta` / `apply_accept_bonus` 捕获 `_POISON_ERRORS = (ValueError, KeyError, TypeError)` 写死信 1 次并单条 error 日志后返回 `False` 正常 ack 丢弃；挂接 `task_failure`（重试耗尽兜底）与 `worker_process_shutdown`/`worker_shutdown` 释放独立引擎 |

明确不做（Non-Goals）：数据库 Alembic 迁移；改动 `qa`/`identity`/`course`/`discovery` 业务领域模型；Grafana Dashboard / Prometheus Server 编排与 CD 流水线（归 F20）；前端修改。

## 二、改动清单

| 步骤 | 文件 | 改动 |
|:--|:--|:--|
| 1 依赖与配置 | `requirements.txt`、`app/config/settings.py`、`.env.example` | 新增 `prometheus-client>=0.21,<1`；`Settings` 新增 `metrics_access_token`、`log_level`、`log_json`、`celery_dlq_key`、`celery_dlq_max_entries` 并在 `.env.example` 注释说明 |
| 2 日志与脱敏 | `app/shared/log_sanitizer.py`（新建）、`app/platform/logging.py`（新建） | 单源纯函数脱敏（守 A6/A7，供 `platform/logging` 与 Celery DLQ 复用）；幂等 `configure_logging()` 统一 `loguru` 脱敏 JSON 输出与 `app`/`uvicorn*` 拦截 |
| 3 指标与中间件 | `app/platform/http/metrics.py`（新建） | 独立 `METRICS_REGISTRY`、RED 指标、`ObservabilityMiddleware`（纯 ASGI + 高基数防爆 + `X-Request-ID`）、`collect_db_pool_metrics()`、`metrics_router`（D2 安全守卫） |
| 4 生命周期 | `app/shared/engine.py`、`app/shared/redis.py`、`app/main.py` | 新增 `dispose_engine()` / `close_redis()`；`main.py` 接入 `lifespan`、挂载 `ObservabilityMiddleware` 与 `metrics_router` |
| 5 Celery 防噪 | `app/contexts/reputation/infrastructure/tasks.py`、`app/contexts/reputation/infrastructure/celery_app.py` | 新增 `record_dead_letter()`、`_POISON_ERRORS` 捕获落死信并返回 `False`、`task_failure` 重试耗尽兜底、`worker_process_shutdown`/`worker_shutdown` 释放独立引擎、`task_reject_on_worker_lost=True` |
| 6 测试与契约 | `openapi.json`、`tests/test_contract.py`、`tests/platform/test_observability.py`（新建）、`tests/contexts/reputation/infrastructure/test_tasks_dlq.py`（新建）、`tests/platform/test_observability_integration.py`（新建） | 契约升至 **42 paths / 49 operations** 并新增 `test_metrics_tagged_ops`；补齐脱敏/日志/鉴权矩阵/高基数/连接池/lifespan/DLQ 单元与真库真 Redis 集成测试 |
| 7 文档收口 | 本台账、`docs/PROGRESS.md`、`docs/plan/f-engineering-standard.md`、`README.md`、`docs/api/api-contract-notes.md` | 同步 F19 交付范围、四级门禁证据与 `/metrics` 契约约定 |

### 关键设计说明
- **单源脱敏守 A6/A7**：`app/contexts/reputation/infrastructure/tasks.py` 属于基础设施层，按 A7 禁止导入 `app/platform/*`；将纯标准库脱敏函数 `sanitize_log_message` / `sanitize_value` 放在 `app/shared/log_sanitizer.py`（零 Web 框架依赖，守 A6）并在 `app/platform/logging.py` 重导出，实现零重复代码且 8 条 AST 护栏全绿。
- **独立 Registry 与高基数防爆**：`METRICS_REGISTRY = CollectorRegistry()` 避免单测多次 `create_app()` 报 `Duplicated timeseries`；`ObservabilityMiddleware` 置于 `BodyLimitMiddleware` 外层，待路由完成后读取 `scope["route"].path`（未匹配/413 归并 `"unmatched"`），实测 UUID 绝不进入指标标签。

## 三、四级门禁实测证据（2026-12-01）

| 门禁 | 命令 | 结果 |
|:--|:--|:--|
| 第 1 级：Lint | `.venv\Scripts\ruff.exe check .` | `All checks passed!`（0 违规） |
| 第 1 级：类型检查 | `.venv\Scripts\mypy.exe app` | `Success: no issues found in 185 source files` |
| 第 1 级：契约防漂移 | `.venv\Scripts\python.exe scripts/export_openapi.py --check` | `openapi.json 与当前代码一致`（**42 paths / 49 operations**） |
| 第 1 级：架构 + 契约 | `.venv\Scripts\pytest.exe tests/test_architecture.py tests/test_contract.py -q` | **21 passed**（4.52s，8 条 AST 护栏 0 违规） |
| 第 2 级：CI 单元 + 覆盖率 | `.venv\Scripts\pytest.exe -m "not integration" --cov=app --cov-report=term-missing --cov-fail-under=70 -q` | **505 passed**, 240 deselected（19.34s）；TOTAL **84.98%**（`main.py` 100%、`log_sanitizer.py` 100%、`metrics.py` 98%、`logging.py` 91%） |
| 第 2 级：核心聚合覆盖率 | `.venv\Scripts\python.exe -m coverage report --include="*/domain/*" --fail-under=90` | **94%**（≥ 90%） |
| 第 3 级：零迁移核验 | `.venv\Scripts\alembic.exe current` & `.venv\Scripts\alembic.exe check` | `78debaff54c7 (head)`；`No new upgrade operations detected.`（零迁移、零漂移） |
| 第 3 级：F19 集成（连续 2 轮） | `.venv\Scripts\pytest.exe tests/platform/test_observability_integration.py -v`（连跑 2 轮） | 第 1 轮 **2 passed**（3.23s）/ 第 2 轮 **2 passed**（2.92s） |
| 第 3 级：跨模块关联回归 | `.venv\Scripts\pytest.exe tests/contexts/reputation tests/test_health.py tests/test_validation_handlers.py tests/test_body_limit.py tests/test_domain_error_mapping.py tests/test_jwt_security.py tests/test_text_validation.py -v` | **103 passed**（27.10s） |
| 第 4 级：真实 Uvicorn + Celery Worker 冒烟 | 单脚本 `f19_smoke.py` 真启 `uvicorn app.main:app`（`127.0.0.1:18132`）+ `celery worker --pool=solo` 连真 PG(`15432`)+Redis(`16379`)，`finally` 彻底关闭两进程并清理数据 | **24 HTTP 请求全绿**：`/health` + `X-Request-ID`、`/metrics` 401/401/原始 TCP 非 ASCII `Bearer \xe9\xe9\xe9` 401/200（`text/plain; version=1.0.0; charset=utf-8`）鉴权与 RED+连接池指标、核心问答主干 + 真实 Celery 异步声誉结算（A=+5, B=+25）、真实毒载荷落 DLQ 恰 1 条（已脱敏、无重投刷屏）、参数化路由归并零 UUID；Uvicorn 47 条 JSON 日志、0 HTTP 500、0 Traceback、0 密钥泄露；清理后 PG 6 张表行数与基线完全一致（`users=9456, questions=7668, answers=2864, votes=1627, notifications=1955, reputation_ledgers=1604`），DLQ 与临时 broker db 已清空 |
| 第 4 级：独立复审真进程冒烟（R2） | 单脚本 `f19_auditor_r2_smoke.py` 真启 `uvicorn`（`127.0.0.1:18134`）+ `celery worker --pool=solo`（`redis://127.0.0.1:16379/4`）+ 真 PG（`15432`） | **`[ALL PASS]`**：**24 HTTP 请求全绿**、47 行 JSON 结构化日志、原始 TCP 非 ASCII `Bearer \xe9\xe9\xe9` 401、`/metrics` `text/plain; version=1.0.0; charset=utf-8`（RED+连接池指标、排除 UUID 高基数与 `/metrics` 自身）、Celery 异步声誉 settled `A=5, B=25`、毒载荷落 DLQ 恰 1 条（`ValueError`，密钥/验证码/`Bearer` 全脱敏、无重投刷屏）、0 HTTP 500、0 Traceback、0 密钥泄露；清理后 PG 8 张表行数与基线一致（`users=9481, questions=7671, answers=2866, votes=1630, notifications=1959, reputation_ledgers=1624, question_tags=2183, tags=737`），Redis db4/DLQ 清零，uvicorn 与 celery 进程均已退出 |

### 测试数据知识来源（遵循真实知识测试数据规范）
- Prometheus Metric Types（`https://prometheus.io/docs/concepts/metric_types/`）
- Prometheus Histograms and Summaries（`https://prometheus.io/docs/practices/histograms/`）
- Prometheus Exposition Formats（`https://github.com/prometheus/docs/blob/main/docs/instrumenting/exposition_formats.md`）

## 四、测试覆盖

| 文件 | 改动 | 覆盖点 |
|:--|:--|:--|
| `tests/platform/test_observability.py` | +15 单测（新建） | `sanitize_log_message`/`sanitize_value` 全类密钥、URL 查询参数（`&` 边界）与 6 位验证码脱敏；`configure_logging` 三次幂等调用、JSON/文本输出与标准库拦截；`/metrics` 6 场景鉴权矩阵（缺令牌 401、错令牌 401、非 ASCII `Bearer \xe9\xe9\xe9` 401、正令牌 200 精确断言 `CONTENT_TYPE_LATEST` 含 `version=1.0.0`、`prod` 无令牌 403、`dev` 回环 200 / 外部 IP 403）；高基数参数路由归并、`/metrics` 排除与 `X-Request-ID`；`NullPool`/`QueuePool` 连接池采集；`lifespan` 启停钩子与 `close_redis`/`dispose_engine` 幂等 |
| `tests/contexts/reputation/infrastructure/test_tasks_dlq.py` | +10 单测（新建） | `task_acks_late`/`task_reject_on_worker_lost` 配置断言；`record_dead_letter` 脱敏、`LPUSH`+`LTRIM` 有界裁剪、非正上限跳过与 Redis 故障降级；`apply_vote_delta` 3 类毒载荷（`KeyError`/`ValueError`/`TypeError`）与 `apply_accept_bonus` `DomainValidationError` 写死信 1 次并返回 `False`；`task_failure` 重试耗尽兜底按 `reputation.*` 过滤；`worker_shutdown` 引擎幂等释放 |
| `tests/platform/test_observability_integration.py` | +2 集成（新建） | 真实应用 `lifespan` 启停与 `/metrics` Bearer 抓取（RED + 连接池指标 + 排除 `/metrics`）；真实 Redis 写入 Celery 死信队列、脱敏、`LTRIM` 有界裁剪与键清理 |
| `tests/test_contract.py` | 同步契约断言 | 路径/操作数升至 `42 paths / 49 operations`，新增 `test_metrics_tagged_ops` 断言 `/metrics` 归 `["ops"]` 标签 |

## 五、DoD 勾选

- [x] F19 改动严格落在白名单内，`test_architecture.py` 8 条 AST 护栏全绿，零业务领域模型修改
- [x] 无需数据库迁移，`alembic current` 保持 `78debaff54c7 (head)` 且 `alembic check` 零漂移
- [x] 单元（+25）+ 真库真 Redis 集成（2 轮）+ 跨模块回归（103 passed）+ 真实 Uvicorn/Celery Worker 端到端冒烟（含原始 TCP 非 ASCII 头探针）实测通过且数据/进程零残留
- [x] `openapi.json` 与 `tests/test_contract.py` 已同步且过 `--check`（42 paths / 49 operations）
- [x] 5 份文档（本台账、`docs/PROGRESS.md`、`docs/plan/f-engineering-standard.md`、`README.md`、`docs/api/api-contract-notes.md`）口径一致
- [x] 独立评测子代理终审通过（Auditor #3.1-R2 复审 0 阻塞项 PASS：Level 1–3 全绿 + Level 4 真实进程冒烟 `[ALL PASS]`）
- [ ] 经用户批准提交推送 `feat/f19-observability`、提 PR 及远端 CI 全绿后合入 `main`
