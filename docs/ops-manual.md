# CampusOverflow 整栈运维手册 v1.1

> 适用范围：`deploy/Dockerfile.backend`、`deploy/docker-compose.prod.yml`、`deploy/prometheus.yml`、`deploy/alert_rules.yml`、`deploy/grafana/` 与后端服务排障 SOP。

---

## 一、生产部署拓扑与网络边界

1. **7 个常驻服务 + 1 个一次性迁移服务**：
   - `frontend`（Nginx，默认仅 `127.0.0.1:8080`；静态页、SPA 回退及 `/api/` 反代）
   - `migrate`（与 API 同版本镜像；数据库健康后执行迁移，API/worker 等待成功退出）
   - `db`（`postgres:16-alpine`，`max_connections=400`、`shared_buffers=256MB`）
   - `redis`（`redis:7-alpine`，AOF 持久化、`maxmemory=256mb`、`noeviction`）
   - `api`（非 root UID `10001`、`read_only: true` + `tmpfs: /tmp`、`no-new-privileges:true`）
   - `worker`（复用后端镜像执行 Celery `--concurrency=2`，`NullPool` + `acks_late` + 死信防噪）
   - `prometheus`（`v2.55.1`，通过 `/tmp/metrics_token` Bearer 凭证抓取 `api:8000/metrics`，加载 4 条告警规则）
   - `grafana`（`11.3.1`，自动挂载 `CampusOverflow Backend Overview` 看板，关闭匿名访问与自助注册）
2. **网络隔离与 Nginx 接入契约**：
   - `campus_internal`：承接数据库、Redis、Worker 与监控抓取内部通信。
   - `campus_edge`：仅连接 `api` 与 `frontend`，Nginx 反代 `http://api:8000`。
   - **安全红线**：前端 Nginx 仅应反代 `/api/*` 与 `/health`，**严禁向公网反代 `/metrics`**；Prometheus 与 Grafana 端口默认仅绑定宿主机 `127.0.0.1`（`19090` / `13000`），运维通过 SSH 隧道或内网 VPN 访问。

---

## 二、首次上线与标准启停

### 1. 准备环境变量（严禁提交 `.env.prod` 入库）

```bash
cp deploy/.env.prod.example deploy/.env.prod
# 替换全部 CHANGE_ME_* 占位符（建议 openssl rand -hex 32 生成强随机密钥）
chmod 600 deploy/.env.prod
```

### 2. 构建并启动整栈

```bash
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml build
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml up -d --wait --wait-timeout 120
python scripts/smoke_frontend.py http://127.0.0.1:8080
```

### 3. 执行数据库迁移与初始化管理员

```bash
# 启动时 migrate 已升级数据库；此处只核对状态
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec api alembic current

# 幂等初始化或提权管理员账号（口令通过临时环境变量传入，不写入文件）
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec \
  -e ADMIN_EMAIL -e ADMIN_STAFF_ID -e ADMIN_PASSWORD \
  api python scripts/seed_admin.py
```

### 4. 日常启停与状态检查

```bash
# 查看常驻服务与已退出迁移服务的状态
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml ps

# 查看结构化 JSON 访问与业务日志
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml logs -f --tail=100 api worker

# 安全停服（保留持久化数据卷）
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml down
```

---

## 三、版本升级、备份与回滚 SOP

### 1. 升级前强制备份（PostgreSQL）

```bash
mkdir -p /var/backups/campusoverflow
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec -T db \
  pg_dump -U campus -Fc campus > /var/backups/campusoverflow/campus_$(date +%Y%m%d_%H%M%S).dump
```

> Windows 本地开发备份必须保存至 `D:\a_work\_archive\db_backups\`，禁止放系统盘目录或提交进仓库。

### 2. 零停机/低风险版本升级

```bash
# 1. 拉取/构建新版本镜像
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml build api worker migrate frontend
# 2. 先升级数据库迁移（如本版本无迁移会安全跳过）
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml run --rm --no-deps migrate
# 3. 滚动重建 api 与 worker
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml up -d --wait --wait-timeout 120
# 4. 探活确认（仅使用 GET /health，框架不支持 HEAD）
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec -T api \
  python -c "import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).status == 200"
```

### 3. 回滚步骤

1. **停写服务**：先停止 `api` 与 `worker`（`docker compose ... stop api worker`），避免旧表/新表混写。
2. **恢复数据库快照**（若新版含破坏性结构迁移；**禁止直接对共享生产库盲目执行 `alembic downgrade`**）：
   ```bash
   docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec -T db \
     pg_restore -U campus -d campus --clean --if-exists < /var/backups/campusoverflow/<目标备份>.dump
   ```
3. **切回上一版本成对镜像标签和对应代码版本**：`BACKEND_IMAGE` 与 `FRONTEND_IMAGE` 必须属于同一稳定提交；先确认数据库迁移兼容，不能让旧镜像自动改动新数据库。切回后执行整栈启动及 `scripts/smoke_frontend.py`。
4. **复验**：确认 `/health` 返回 `200`，Grafana 看板 `CampusBackendDown` 恢复 `UP`。

---

## 四、可观测性与告警规则说明

- **Prometheus**：默认内网采集 `api:8000/metrics`（`15s` 周期），规则文件 [deploy/alert_rules.yml](../deploy/alert_rules.yml) 包含 4 条核心告警：
  1. `CampusBackendDown`（Critical）：`up{job="campus-backend"} == 0` 持续 `1m`。
  2. `CampusHigh5xxErrorRate`（Critical）：5 分钟窗口 `5xx` 占比 `> 1%` 持续 `2m`。
  3. `CampusHighLatencyP95`（Warning）：全站 `P95` 延迟 `> 500ms` 持续 `5m`。
  4. `CampusDbPoolNearExhaustion`（Warning）：`campus_db_pool_checked_out / campus_db_pool_size > 0.85` 持续 `3m`。
- **Grafana**：访问 `http://127.0.0.1:${GRAFANA_PORT:-13000}`，默认打开 `CampusOverflow Backend Overview` 看板，查看 7 个核心视图（实例状态、分状态码吞吐、在途请求、P50/P95/P99 延迟、4xx/5xx 错误率、连接池 4 指标、路由模板 Top 10）。

- **业务吞吐**：新增 `CampusOverflow - Business Throughput` 看板，显示成功提问/回答每分钟数量（5 分钟 `rate` 平滑），来源为 `campus_http_requests_total` 的 POST 路由模板与 201 状态。不是数据库累计数、独立用户数或最终学习成效；首次匹配请求前可能无数据，应同时看基础看板的 UP/抓取状态。真实环境产生流量并保存带时间范围的截图后，才能当上线证据。

### 前端异常与交付边界

前端健康探针为 `/healthz`，后端反代探针 `/health`，API 为同域 `/api/v1`；`/questions/...` 刷新依赖 SPA fallback，`/metrics` 经前端必须为 404。使用 `python scripts/smoke_frontend.py <前端地址>` 同时验证静态入口、刷新回退、API JSON 与指标隔离。502 先检查 API 健康及 `API_UPSTREAM`；旧页面资源 404 检查配对镜像版本、浏览器缓存及 Nginx 配置。详见 [前端部署](frontend-deployment.md)。

截至 2026-12-07 用户没有现成服务器/SonarQube。生产 URL、HTTPS、SMTP 实收、部署 Job、友测、扫描截图仍待真实环境验证，不能从 Compose 文件或本地冒烟推定已上线。Sonar 启用方式见 [技术债报告](sprint/tech-debt-report.md)。

---

## 五、故障应急处置 Runbook（4 类场景）

### 场景 1：数据库连接池耗尽或大量 HTTP 503（`CampusDbPoolNearExhaustion` / `CampusHigh5xxErrorRate`）

- **现象**：接口返回 `503`（`database unavailable`），Grafana 连接池 `Checked Out` 持续贴近 `DB_POOL_SIZE`（默认 20）或出现 `Overflow`。
- **排查**：
  1. 检查 `api` 日志中 `statement_timeout`（SQLSTATE `57014`）或 `lock_timeout`（`55P03`）记录；
  2. 连入 PG 查看长事务与锁等待：
     ```bash
     docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec db \
       psql -U campus -d campus -c "SELECT pid, state, now() - query_start AS duration, left(query, 80) FROM pg_stat_activity WHERE state != 'idle' ORDER BY duration DESC;"
     ```
- **处置**：
  1. 确认未违反 ADR-003 连接预算公式：`API workers × (DB_POOL_SIZE + DB_MAX_OVERFLOW) ≤ max_connections(400) - 余量`；
  2. 若存在异常僵尸长锁，按 `pid` 执行 `SELECT pg_terminate_backend(<pid>);` 解除锁阻塞；
  3. 检查是否有慢查询绕过 `pg_trgm` / 覆盖索引，必要时临时调低慢端点分页上限。

### 场景 2：Celery 异步声誉任务延迟或 Redis 死信队列增长

- **现象**：投票/采纳后个人声誉长时间未更新，或 `worker` 日志出现 `进入 Celery 死信队列` 错误。
- **排查**：
  1. 检查 Redis broker（db1）积压长度与死信列表（默认 key `campus:celery:dlq`）：
     ```bash
     docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec redis \
       redis-cli -n 1 LLEN celery
     docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec redis \
       redis-cli -n 0 LRANGE campus:celery:dlq 0 9
     ```
  2. 核对死信 JSON 中的 `task_name`、`error_type`（已自动脱敏，无明文口令/验证码/令牌）。
- **处置**：
  - 若 `error_type` 为瞬时连接故障导致重试耗尽，修复 DB/网络后通过幂等事件补跑修复；
  - 若为 `ValueError`/`KeyError`/`TypeError` 毒载荷，系统已确认丢弃防止刷屏，确认后保留审计记录或使用 `DEL campus:celery:dlq` 清理。

### 场景 3：Prometheus 无法抓取 `/metrics`（401 / 403 / target down）

- **现象**：`CampusBackendDown` 告警触发，Prometheus Targets 页显示 `401 Unauthorized` 或 `403 Forbidden`。
- **排查**：
  1. 检查 `api` 与 `prometheus` 的 `METRICS_ACCESS_TOKEN` 是否完全一致：
     ```bash
     docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec prometheus cat /tmp/metrics_token | wc -c
     ```
  2. 若返回 `403`，确认 `deploy/.env.prod` 未遗漏配置非空 `METRICS_ACCESS_TOKEN`（`APP_ENV=prod` 下空令牌一律拒收 `403`）。
- **处置**：修正 `deploy/.env.prod` 后执行 `docker compose ... up -d api prometheus` 使新凭证文件生效。

### 场景 4：`api` 容器启动 fail-fast 退出（生产密钥守卫拦截）

- **现象**：`api` 启动即退出，日志报错 `生产环境禁止使用默认 email_verify_hmac_secret` 或 Compose 报错缺失必填变量。
- **排查与处置**：
  1. 核对 `deploy/.env.prod` 中 `EMAIL_VERIFY_HMAC_SECRET` 不得保留 `dev-email-verify-secret-change-me`、`JWT_SECRET` 与 `METRICS_ACCESS_TOKEN` 为强随机串；
  2. 如需确认配置替换结果，运行 `docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml config --quiet`；
  3. 补齐后重新 `up -d api`。
