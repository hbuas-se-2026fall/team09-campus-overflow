<div align="center">

# CampusOverflow

**校园课程问答社区 · 软件工程第 09 组**

[![CI](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/ci.yml/badge.svg)](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/ci.yml)
[![CD](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/cd.yml/badge.svg)](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/cd.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![React](https://img.shields.io/badge/React-18%20%2B%20TS%205-61DAFB?logo=react&logoColor=black)
![OpenAPI](https://img.shields.io/badge/OpenAPI%203.1-45%20paths%20%2F%2053%20ops-6BA539?logo=openapiinitiative&logoColor=white)
![Coverage](https://img.shields.io/badge/Coverage-85.03%25%20(domain%2094%25)-brightgreen)

**[打开验收站](https://campus.cactisland.com:18443/) · [答辩材料](docs/defense/README.md) · [交付清单](docs/delivery/closeout-checklist.md) · [部署说明](docs/defense/D7-源代码与部署说明.md)**

[快速开始](#快速开始) · [核心特性](#核心特性) · [架构设计](#架构设计) · [API 契约](#api-契约与端点一览) · [质量门禁与 CI/CD](#质量门禁与-cicd) · [文档索引](#文档索引)

</div>

## 项目简介

CampusOverflow 将课堂问答按课程和标签归档。学生可以先搜索已有解答，再提问、追问和采纳答案。教师与助教可以认证回答，方便后来选课的同学识别可靠解答。

**访客体验** · 打开[问题列表](https://campus.cactisland.com:18443/questions)，选择一个问题查看回答，再通过标签查找相关讨论。答辩演示顺序见 [D6 演示脚本](docs/defense/D6-演示脚本.md)。

## 版本与验收

| 核对项 | 结果与证据 |
|---|---|
| 课程冻结版 | [v1.0-final](https://github.com/hbuas-se-2026fall/team09-campus-overflow/tree/v1.0-final) 指向 [ce110de](https://github.com/hbuas-se-2026fall/team09-campus-overflow/commit/ce110de)。后续归档的 D1 和监控证据见 [PR #28](https://github.com/hbuas-se-2026fall/team09-campus-overflow/pull/28)。 |
| 线上服务 | 2026-12-15 复测[首页](https://campus.cactisland.com:18443/)、[健康检查](https://campus.cactisland.com:18443/health)和[公开问题 API](https://campus.cactisland.com:18443/api/v1/questions) 均返回 HTTP 200。12 月 13 日核验的后端版本为 [53a0c32](https://github.com/hbuas-se-2026fall/team09-campus-overflow/commit/53a0c32)，本次 HTTP 复测未核对容器版本。 |
| 业务与监控 | 12 月 13 日 12:27:00–12:32:15（北京时间），测试学生注册、登录、浏览及退出共 9 次请求均成功。[请求记录](docs/delivery/student-20261213.json) · [Grafana 截图](docs/delivery/grafana-20261213.png) |
| 待验证 | SonarQube 质量门禁、SSH 自动部署及 SMTP 实际收信仍缺完整运行记录，详见[交付清单](docs/delivery/closeout-checklist.md)。 |

## 核心特性

以下功能按仓库代码列出，线上版本差异见上表。

| 模块 | 主要能力 |
|---|---|
| 身份与权限 | 学生、教师分流注册，管理员管理角色。支持个人资料、邮箱验证、JWT 会话轮换，后端另提供修改密码和邮件重置接口。 |
| 课程与检索 | 教师建课、学生选课，按学期、课程、标签、时间和状态筛选问题，支持模糊搜索和相关问题推荐。 |
| 问答与审核 | 提问、回答、二级评论、投票、采纳和教师认证。管理员可处理举报，关闭问题或软删除内容。 |
| 激励与成长 | 教师悬赏、积分流水、异步声誉记账、活跃徽章、课程贡献榜和周期排行榜。 |
| 站内通知 | 回答、采纳、认证、评论、回复和 @ 提醒，支持未读筛选与批量已读。 |
| 运维与监控 | 通过请求 ID 关联脱敏日志，使用 Prometheus 和 Grafana 追踪请求速率、延迟、错误率与连接池状态。 |

---

## 技术栈

| 层次 | 选型 | 说明 |
|:---|:---|:---|
| **后端框架** | Python 3.12+ / FastAPI + Uvicorn | 原生异步、自动生成 OpenAPI 3.1 契约、依赖注入 |
| **数据与迁移** | SQLAlchemy 2.0（async）+ Alembic + PostgreSQL 16 | 异步 ORM 映射、`pg_trgm` GIN 索引、部分唯一/覆盖索引 |
| **缓存与异步** | Redis 7 + Celery | db0 存 Refresh / 登录锁定 / 验证码 / 热榜缓存；db1 作 Celery Broker |
| **校验与可观测性** | Pydantic v2 + Loguru + `prometheus-client` | `extra="forbid"` 严格入参边界、统一异常分层映射、脱敏 JSON 日志、`/metrics` RED & 连接池指标 |
| **前端技术栈** | React 18 + TypeScript 5 + Vite 6 + Ant Design 5 | TanStack React Query 数据同步 + Zustand 状态管理 |
| **工程门禁** | pytest + pytest-cov + ruff + mypy (`--strict`) + Vitest + Playwright + oxlint + Prettier + Husky | GitHub Actions 多 Job 自动化门禁（`ci` / `frontend` / `frontend-container` / 条件 `sonarqube`）、CD 整栈冒烟与 GHCR 配对推包、8 条 AST 架构护栏 |

---

## 架构设计

### 限界上下文与分层依赖

系统采用**模块化单体 + 限界上下文纵切**架构，各上下文内部严格分为 `domain` / `application` / `infrastructure` / `interfaces` 四层：

```mermaid
flowchart LR
    FE["Frontend (React 18 + TS)"] -->|REST / OpenAPI 3.1| API["FastAPI Interfaces Layer"]

    subgraph Monolith["CampusOverflow 模块化单体（按上下文纵切）"]
        API --> ID["identity<br/>认证 / 资料 / 名片供给"]
        API --> QA["qa<br/>问答 / 标签 / 徽章 / 悬赏"]
        API --> REP["reputation<br/>声誉流水 / 排行榜"]
        API --> DISC["discovery<br/>站内通知中心"]
        API --> COURSE["course<br/>课程 / 选课 / 准入"]
        QA -.->|"CourseAccessReader"| COURSE
        QA -.->|"interfaces -> identity ports/deps"| ID
        REP -.->|"interfaces -> identity ports/deps"| ID
        DISC -.->|"interfaces -> identity ports/deps"| ID
        QA -.->|"异步事件载荷 (零 import)"| REP
        QA -.->|"NotificationWriter 端口"| DISC
    end

    ID & QA & REP & DISC & COURSE --> Shared["shared & platform<br/>Engine / Redis / 错误映射 / 中间件"]
    Shared --> PG[("PostgreSQL 16")]
    Shared --> RD[("Redis 7")]
    REP --> CW["Celery Worker<br/>(NullPool 异步记账)"]
    CW --> PG
    CW --> RD
```

### 关键架构决策与工程护栏

| 维度 | 核心机制 | 参考 |
|:---|:---|:---|
| **AST 架构护栏** | [tests/test_architecture.py](tests/test_architecture.py) 强制 8 条静态规则：`domain` 零框架且封闭；`application` 不依赖适配器；`infrastructure` 不入站；跨上下文仅限 `interfaces` 引用对方 `interfaces` 或 `application/ports.py`；`reputation` 对 `qa` 零 `import`；禁裸 `raise ValueError`（统一 `DomainValidationError`） | [ADR-002](docs/adr/ADR-002-context-partition.md) |
| **数据库与并发兜底** | 选用 PostgreSQL 16；投票复合唯一索引 `(user_id, target_type, target_id)`、部分唯一索引保证“一题一采纳”与“每题至多一条开放悬赏”、`for_update` 行锁 + 条件 `UPDATE`、账户余额 `CHECK (balance >= 0)` | [ADR-001](docs/adr/ADR-001-postgresql.md) |
| **连接池与容错分层** | 哨兵连接池 `db_pool_size=0` 走 `NullPool`（测试/CI 零干扰），`>0` 启用 `AsyncAdaptedQueuePool`；连接超时/不可达映射 `503` 可重试，约束冲突映射 `400/409` 且严禁回显驱动异常细节 | [ADR-003](docs/adr/ADR-003-pool-and-capacity.md) |
| **异步声誉与最终一致** | Celery 独立 `NullPool` 引擎 + `task_acks_late=True` + `(source, event_id)` `ON CONFLICT DO NOTHING` 幂等落账；提交先于响应发送（`Depends(get_session, scope="function")`），异步延迟约 0.5–2s | [ADR-004](docs/adr/ADR-004-reputation-celery.md) |
| **读性能与隐私边界** | 用户读路径 4 步 `outerjoin` 单 SQL；公开摘要 `UserSummaryReader` 仅投影非隐私列（绝不连接 `students`/`teachers` 或读出 `email`/`password_hash`） | [F09](docs/test/F09-read-perf-and-trgm.md) · [F11](docs/test/F11-display-name-and-profile.md) |

> 声誉记分规则：回答被赞 `+10`、回答被踩 `-2`、问题被赞 `+5`、问题被踩 `-2`、回答被采纳 `+15`（自投不计分）。

---

## API 契约与端点一览

后端已交付 **45 条路径 / 53 个操作**，契约单源见根目录 [openapi.json](openapi.json)，完整参数与错误码语义见 [docs/api/api-contract-notes.md](docs/api/api-contract-notes.md)。

| 业务域 | 操作数 | 关键能力 |
|:---|:---|:---|
| **身份与名片** | 14 个操作 | 修改密码、邮件重置、注册/登录/刷新/登出、`/auth/me`、局部更新资料、邮箱验证码、公开个人名片 `/users/{id}/profile`、管理员分页列表与角色调整 |
| **课程与榜单** | 5 个操作 | 课程公开分页与学期筛选、教师/管理员建课、学生自助选课、教职查看选课学生（最小披露）、课程贡献排行榜 |
| **问答与互动** | 17 个操作 | 提问/列表（多维筛选 + 课程筛选 + `pg_trgm` 搜索）/详情/相关推荐/编辑（含课程绑定解绑）/关闭/软删除（全链路过滤）、回答（含编辑、软删除与教师/助教认证）、投票、评论、采纳 |
| **举报与审核** | 3 个操作 | 内容举报提交（限 `question`/`answer`，部分唯一判重 409）、管理员分页查询（默认 `pending` / 支持 `status=all`）与 3×2 处置（`dismiss`/`close_question`/`soft_delete`） |
| **标签/徽章/悬赏/积分** | 6 个操作 | 标签目录（可按三分类过滤）、分类标签创建、公开用户徽章统计、教师悬赏发起与查询、个人积分余额与流水 |
| **声誉与榜单** | 2 个操作 | 本人声誉流水（他人 `403`）、公开周期排行榜（Redis 60s 缓存 + 实时展示名） |
| **通知与运维** | 6 个操作 | 通知列表/未读数/单条已读/全部已读、`/health` 存活探针、`/metrics` Prometheus 指标（受 Bearer/回环守卫保护） |

<details>
<summary><strong>点击展开全部 45 条路径 / 53 个操作明细</strong></summary>

| 域 | 端点 | 说明 |
|:---|:---|:---|
| 身份 | `POST /api/v1/auth/register` | 学生（学号+邮箱）/ 教师（工号）分流，bcrypt 哈希，禁止注册 `ta`/`admin`（422），重复注册 409 |
| | `POST /api/v1/auth/login` | 学号/工号 + 密码 → JWT 双令牌（失败超限 **423** 临时锁定：5 次/15 分钟窗口，防枚举统一计数） |
| | `POST /api/v1/auth/refresh` | 轮换：旧 Refresh 原子消耗后签发新对 |
| | `POST /api/v1/auth/logout` | 吊销 Refresh，幂等 204 |
| | `GET /api/v1/auth/me` | 当前用户信息（需 Bearer Access，含实时角色、校园资料与邮箱验证状态） |
| | `PATCH /api/v1/auth/me/profile` | 局部更新 `nickname`/`college`/`class_name`（显式 `null` 清空，200 返回更新后资料） |
| | `POST /api/v1/auth/me/verify-email/send` | 发送 6 位邮箱验证码（60s 冷却 429，已验证 409） |
| | `POST /api/v1/auth/me/verify-email/confirm` | 确认邮箱验证码（幂等 204，错码/过期/5 次作废 400） |
| | `POST /api/v1/auth/me/password` | 登录后校验当前密码并修改密码，吊销全部刷新令牌 |
| | `POST /api/v1/auth/password-reset/send` | 请求重置验证码，统一返回 204 以避免暴露邮箱是否注册。实际投递依赖 SMTP |
| | `POST /api/v1/auth/password-reset/confirm` | 用一次性验证码重置密码，吊销全部刷新令牌 |
| | `GET /api/v1/users/{user_id}/profile` | 公开个人主页（访客可用，最小披露，不含邮箱与学工号） |
| | `GET /api/v1/admin/users` | 管理员分页查看用户列表（需 `admin`；支持 `role` 筛选；绝不含 `password_hash`） |
| | `PATCH /api/v1/admin/users/{user_id}/role` | 管理员修改用户角色（需 `admin`；保留原学工号，禁改本人 409，用户不存在 404，同角色幂等 200） |
| 课程 | `GET /api/v1/courses` | 课程公开分页列表（支持 `semester` 筛选，批量回填 `teacher_name`） |
| | `POST /api/v1/courses` | 开设课程（需 `teacher`/`admin`，课程码去空白转大写，重复码 409） |
| | `POST /api/v1/courses/{course_id}/enroll` | 学生自助选课（需 `student`，缺课 404，重复选课 409） |
| | `GET /api/v1/courses/{course_id}/students` | 查看选课学生（需 `teacher`/`ta`/`admin`，最小披露不含邮箱/学号） |
| | `GET /api/v1/courses/{course_id}/leaderboard` | 课程贡献榜单（公开，按采纳数/净赞数 `RANK()` 排序，零写声誉账本） |
| 问答 | `POST /api/v1/questions` | 发布问题（登录用户，可带至多 5 个标签与可选 `course_id`，返回 `author_name`/`course_id`/`course_name`） |
| | `GET /api/v1/questions` | 列表（访客可用，分页；含 `author_name`/`course_id`/`course_name`，支持 `q`/`tag`/`status`/`course_id`/创建时间筛选与 `latest`/`votes` 排序） |
| | `GET /api/v1/questions/{question_id}` | 详情（访客可用，答案按采纳优先排序，含标签、`author_name`、`course_id`/`course_name`、教师认证信息与平铺有序一/二级评论） |
| | `GET /api/v1/questions/{question_id}/related` | 相关问题推荐（按标签共现，访客可用，含 `author_name`、`course_id`/`course_name`） |
| | `PATCH /api/v1/questions/{question_id}` | 编辑问题（仅提问者；标题/正文/课程绑定与 `null` 解绑；已关闭 409） |
| | `DELETE /api/v1/questions/{question_id}` | 软删除问题（仅提问者；作者重复删幂等 204；已有采纳答案 409；联动退还开放悬赏） |
| | `PATCH /api/v1/answers/{answer_id}` | 编辑回答（仅回答者本人；已关闭 409；返回新正文、净票数、`author_name`、认证状态与完整评论） |
| | `DELETE /api/v1/answers/{answer_id}` | 软删除回答（仅回答者本人；父问题活跃时重复删幂等 204；已采纳 409） |
| | `POST /api/v1/answers/{answer_id}/verify` | 认证回答（需 `teacher`/`ta`/`admin`，学生 403；幂等 200 返回 `AnswerResponse`，首次触发 `answer_verified` 通知） |
| | `DELETE /api/v1/answers/{answer_id}/verify` | 取消认证回答（需 `teacher`/`ta`/`admin`，学生 403；幂等 204，已关闭 409） |
| | `POST /api/v1/questions/{question_id}/close` | 关闭问题（仅提问者，终态；重复关闭/已采纳 409；未采纳悬赏全额退款） |
| | `POST /api/v1/questions/{question_id}/answers` | 发布回答（返回 `author_name`） |
| | `POST /api/v1/questions/{question_id}/vote` | 问题投票（顶/踩） |
| | `POST /api/v1/questions/{question_id}/answers/{answer_id}/vote` | 回答投票（重复票/改票一律 409） |
| | `POST /api/v1/questions/{question_id}/comments` | 问题评论与二级回复（可选 `parent_id`，返回 `author_name` 与 `parent_id`） |
| | `POST /api/v1/answers/{answer_id}/comments` | 回答评论与二级回复（可选 `parent_id`，返回 `author_name` 与 `parent_id`） |
| | `POST /api/v1/answers/{answer_id}/accept` | 采纳最佳答案（仅提问者，非作者 403 / 重复采纳 409；联动结算悬赏） |
| 举报 | `POST /api/v1/reports` | 提交内容举报（登录用户；仅限 `question`/`answer`，已删 404，待处理重复 409） |
| | `GET /api/v1/admin/reports` | 管理员分页查看举报列表（需 `admin`；`status` 默认 `pending`，支持 `all`/`resolved`/`dismissed` 与 `target_type` 筛选，回填展示名） |
| | `POST /api/v1/admin/reports/{report_id}/resolve` | 管理员处置举报（需 `admin`；支持 `dismiss`/`close_question`/`soft_delete`，已处理 409，回答禁关贴 422） |
| 标签 | `GET /api/v1/tags` | 标签目录（访客可用，码点序、同名唯一归并；`kind=course\|tech\|custom` 过滤，`items` 含分类） |
| | `POST /api/v1/tags` | 创建/确保分类标签（登录用户；`course` 仅 `teacher`/`ta`/`admin`，同名异类 409） |
| 徽章 | `GET /api/v1/users/{user_id}/badges` | 用户徽章与活跃统计（公开；回答数/采纳率/最长连续活跃） |
| 悬赏 | `POST /api/v1/questions/{question_id}/bounty` | 发起教师悬赏（仅限教师，其他角色 403；关闭/已采纳/余额不足/重复悬赏 409） |
| | `GET /api/v1/questions/{question_id}/bounty` | 查询进行中的悬赏（公开；无则 `null`） |
| 积分 | `GET /api/v1/users/me/points` | 查询本人可消费积分余额与流水（需登录；教师首次访问惰性发放 100 分） |
| 声誉 | `GET /api/v1/users/{user_id}/reputation` | 本人声誉总值与变动流水（他人 403） |
| 榜单 | `GET /api/v1/leaderboard` | 声誉排行榜（公开；`week`/`month`/`semester`；含 `display_name`，60s 热榜缓存，Redis 故障降级直查库） |
| 通知 | `GET /api/v1/notifications` | 本人通知列表（分页 + 未读筛选，含 `actor_name` 与可选 `question_id`） |
| | `GET /api/v1/notifications/unread-count` | 未读通知数 |
| | `POST /api/v1/notifications/{notification_id}/read` | 单条标记已读（幂等 204） |
| | `POST /api/v1/notifications/read-all` | 全部标记已读 |
| 运维 | `GET /health` | 存活探针（无 DB 依赖） |
| | `GET /metrics` | Prometheus 指标端点（HTTP RED + DB 连接池；Bearer 令牌 / 本机回环守卫，`prod` 未配 403） |

</details>

---

## 快速开始

### 环境要求

- **Python** `3.12+`
- **Docker**（用于拉起 PostgreSQL 16 + Redis 7）
- **Node.js** `22+` 与 **pnpm** `10+`（CI 与前端容器构建锁定 `11.25.0`；仅前端需要）

### 方式一：Windows 一键启动器（推荐本地体验）

双击仓库根目录 `CampusOverflow-Launcher.exe`（或运行 [scripts/launcher/campus_launcher.ps1](scripts/launcher/campus_launcher.ps1)），自动执行：拉起 `db`/`redis` → `alembic upgrade head` → 分窗启动 API / Celery Worker / 前端 → 打开浏览器（自动避让 Windows Hyper-V 动态保留端口）。

仅做环境与端口自检：

```powershell
.\scripts\launcher\campus_launcher.ps1 -Check
```

### 方式二：手动启动前后端

#### 1. 安装后端依赖

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

#### 2. 配置环境变量（可选）

开发期各字段均带默认值；如需覆盖，可复制 [.env.example](.env.example) 为 `.env`（**严禁将个人 `.env` 提交入库**）：

- `APP_ENV`（`dev`/`test`/`prod`）：`prod` 使用默认 `EMAIL_VERIFY_HMAC_SECRET` 会启动 fail-fast；未完整配置 SMTP 时发送验证码返回 `503`。
- `DB_PORT` / `REDIS_PORT`：Windows 若 `5432` / `6379` 落入 Hyper-V 保留段，可改用 `15432` / `16379` 并同步修改 `DATABASE_URL`、`REDIS_URL`、`CELERY_BROKER_URL`。
- `DB_POOL_SIZE`：`0` 走 `NullPool`（默认），`>0` 启用连接池（见 [ADR-003](docs/adr/ADR-003-pool-and-capacity.md)）。

#### 3. 执行迁移并启动服务

```powershell
docker compose up -d --wait db redis
alembic upgrade head

# 终端 A：启动 FastAPI
uvicorn app.main:app --host 127.0.0.1 --port 8123

# 终端 B 从仓库根目录启动 Celery Worker
.\.venv\Scripts\Activate.ps1
celery -A app.contexts.reputation.infrastructure.celery_app:celery_app worker --pool=solo -l info
```

启动后访问：
- Swagger UI：`http://127.0.0.1:8123/docs`
- OpenAPI 契约：`http://127.0.0.1:8123/openapi.json`
- 存活探针：`http://127.0.0.1:8123/health`

#### 4. 启动前端开发服务器

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm dev          # Vite 默认代理 /api -> http://localhost:8123（可用 VITE_API_TARGET 覆盖）
```

前端默认访问 [http://localhost:5173](http://localhost:5173)，端口被占用时以 Vite 输出为准。

### 方式三：生产容器化部署与 Grafana 监控（F20 + 整栈编排）

完整运维与故障排查指引见 [docs/ops-manual.md](docs/ops-manual.md)：

```bash
cp deploy/.env.prod.example deploy/.env.prod
# 替换全部 CHANGE_ME_* 强随机密钥后执行：
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml up -d --build --wait --wait-timeout 120
python scripts/smoke_frontend.py http://127.0.0.1:8080

# 幂等初始化管理员账号（口令经临时环境变量传入，不写入仓库或日志）
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml exec \
  -e ADMIN_EMAIL -e ADMIN_STAFF_ID -e ADMIN_PASSWORD \
  api python scripts/seed_admin.py
```

- 包含 **7 个常驻服务 + 1 个一次性迁移服务**：`frontend`（Nginx）+ `db` + `redis` + 非 root `api` + `worker` + `prometheus` + `grafana` + 一次性 `migrate`（API / Worker 自动等待 `migrate` 成功后启动）。
- **网络与安全边界**：默认前端绑定宿主机 `127.0.0.1:8080`（公网建议经宿主机 Caddy / Nginx 终结 HTTPS 后反代 `127.0.0.1:8080`）；Nginx 仅接入 `campus_edge` 反代 `/api/*` 与 `/health`，明确对 `/metrics` 返回 `404`。Prometheus（`19090`）与 Grafana（`13000`，自动挂载基础总览与业务吞吐两套看板）默认仅绑定 `127.0.0.1`，运维通过 SSH 隧道访问。详见 [前端部署](docs/frontend-deployment.md) 与 [整栈运维手册](docs/ops-manual.md)。

---

## 质量门禁与 CI/CD

下表引用 [main 提交 3ff55bd](https://github.com/hbuas-se-2026fall/team09-campus-overflow/commit/3ff55bd) 的 [CI 运行记录](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449362) 和 [CD 运行记录](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449326)。可在工作流中查看[检查命令](.github/workflows/ci.yml)和[部署条件](.github/workflows/cd.yml)。

| 检查项 | 实际结果 |
|---|---|
| [后端](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449362/job/150936187958) | Ruff、mypy 与 OpenAPI 漂移检查通过。非集成测试 564 通过，246 条集成测试未选入。总覆盖率 85.03%（门槛 70%），领域层 94%（门槛 90%）。 |
| [前端](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449362/job/150936187753) | Vitest 56 通过，Playwright 61 通过。94.19% 的行覆盖率仅统计选定的 API 与注册校验模块。 |
| [前端容器](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449362/job/150936924484) | 镜像构建与容器冒烟通过。 |
| [整栈冒烟](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449326/job/150936187473) | Compose 整栈冒烟通过，前后端镜像已发布到 GHCR。 |
| [SonarQube](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449362/job/150936434780) | 跳过。仅在 main 且 `SONAR_ENABLED=true` 时扫描，需配置服务地址和令牌。 |
| [SSH 部署](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/runs/49068449326/job/150936874961) | 跳过。普通 main 推送不部署。需启用 `DEPLOY_ENABLED`、配置主机凭据，并手动运行 main CD 或推送版本标签。 |

完整测试范围见 [D4 测试报告](docs/defense/D4-测试报告.pdf)。历史报告与本次 CI 的执行环境和跳过项可能不同。

---

## 目录结构

```text
CampusOverflow/
├── .github/
│   ├── workflows/                      # CI（ci/frontend/frontend-container/sonarqube）与 CD（整栈冒烟/GHCR 推包/SSH 部署）
│   ├── ISSUE_TEMPLATE/                 # feature / bug / acceptance 标准化 Issue 模板
│   └── pull_request_template.md        # PR 描述与自检模板
├── app/
│   ├── main.py                         # FastAPI 组装、lifespan 优雅停机、中间件与全局异常处理器注册
│   ├── config/settings.py              # Pydantic Settings（.env 覆盖）
│   ├── platform/                       # 结构化脱敏 JSON 日志（logging.py）与 HTTP 中间件/指标/错误映射（http/）
│   ├── shared/                         # Engine / Redis / 文本校验 / 日志脱敏 / 异常基类 / UNSET 哨兵
│   └── contexts/                       # DDD 限界上下文（每上下文含 domain/application/infrastructure/interfaces）
│       ├── identity/                   # 注册 / 登录 / JWT / RBAC 管理 / 校园资料 / 邮箱验证 / 公开名片（F09–F11/F15）
│       ├── course/                     # 课程目录 / 学生自助选课 / 选课名录 / 只读准入端口（F16）
│       ├── qa/                         # 问题（关联课程/pg_trgm 检索）/ 回答（编辑/认证）/ 投票 / 采纳 / 评论 / 标签 / 徽章 / 悬赏 / 积分 / 课程榜单 / 内容举报与后台审核（F17–F18）
│       ├── reputation/                 # 声誉流水 + 排行榜（Redis 缓存 + 展示名）+ Celery 记账与 DLQ 防噪（F05/F08/F11/F19）
│       └── discovery/                  # 站内通知中心（F04/F11/F14–F15/F21）
├── alembic/                            # 数据库版本化迁移脚本
├── deploy/                             # 后端镜像、整栈 7+1 生产 Compose、Prometheus 告警与 Grafana 基础+业务双看板（F20）
├── frontend/                           # React 18 + TypeScript 5 + Vite 6 前端工程（含 Dockerfile、Nginx、Husky、e2e 与 e2e-live）
├── tests/                              # 架构护栏 / 契约防漂移 / 单元 / 集成 / 部署与整栈冒烟校验测试
├── scripts/                            # OpenAPI 导出校验、seed_admin.py、smoke_frontend.py、图表渲染与一键启动器
├── docs/                               # 进度表、ADR-001~005、领域模型、交付图表与答辩稿（delivery/）、运维手册、技术债与台账
├── openapi.json                        # OpenAPI 3.1 单源接口契约
├── sonar-project.properties            # Lab 7 SonarQube 扫描配置（F20）
├── CONTRIBUTING.md                     # 仓库协作规范
├── .editorconfig                       # 统一编辑器格式约束
├── docker-compose.yml                  # 本地开发 PostgreSQL 16 + Redis 7 + 可选前端容器编排
└── CampusOverflow-Launcher.exe         # Windows 一键启动器
```

---

## 里程碑与特性进展

- **基础问答** · 完成注册、登录、提问、回答、投票、采纳与评论，使用 Celery 异步记录声誉。
- **课程与协作** · F01–F18、F21–F22 已合入主干，覆盖课程检索、角色权限、回答认证、举报审核、提醒与标签分类。[Issue #11](https://github.com/hbuas-se-2026fall/team09-campus-overflow/issues/11) 已关闭。
- **上线与交付** · F19–F20 提供监控、镜像发布与部署编排。线上验证和未完成项见[版本与验收](#版本与验收)，开发过程见[进度记录](docs/PROGRESS.md)。

## 文档索引

| 文档 | 内容 |
|:---|:---|
| [答辩材料索引](docs/defense/README.md) | D1–D9 提交状态、材料位置和时间安排 |
| [docs/PROGRESS.md](docs/PROGRESS.md) | 里程碑状态与逐条工程变更记录 |
| [docs/plan/f-engineering-standard.md](docs/plan/f-engineering-standard.md) | F 系列工程标准、六步法 SOP 与 F01–F22 总表 |
| [docs/ops-manual.md](docs/ops-manual.md) | 整栈运维手册 v1.1（拓扑 / 启停 / 备份回滚 / 4 类故障 Runbook） |
| [docs/test/frontend-delivery-20261207.md](docs/test/frontend-delivery-20261207.md) | 2026-12-07 前端/真库联调与工程检查台账 |
| [docs/sprint/tech-debt-report.md](docs/sprint/tech-debt-report.md) | 全栈技术债、质量范围与 Sonar 启用说明 |
| [docs/delivery/closeout-checklist.md](docs/delivery/closeout-checklist.md) | 剩余课程证据与真实验收边界 |
| [docs/delivery/demo-defense.md](docs/delivery/demo-defense.md) | 8 分钟演示、7 分钟技术讲解与分角色问答准备稿 |
| [docs/delivery/diagrams.md](docs/delivery/diagrams.md) | 故事地图、上下文映射图与领域事件流图（含 PNG / PDF 导出） |
| [GitHub Wiki 首页](https://github.com/hbuas-se-2026fall/team09-campus-overflow/wiki) | 团队知识库导航、交付边界与协作指引 |
| [组织任务看板 #28](https://github.com/orgs/hbuas-se-2026fall/projects/28) · [Issue #11](https://github.com/hbuas-se-2026fall/team09-campus-overflow/issues/11) | 团队看板（需组织权限）与 F15 验收记录（已关闭） |
| [docs/sprint/risk-register.md](docs/sprint/risk-register.md) | 12 项风险及建议责任角色 |
| [docs/adr/](docs/adr) | ADR-001 至 ADR-005，含索引专项说明 |
| [docs/api/CampusOverflow.postman_collection.json](docs/api/CampusOverflow.postman_collection.json) | 关键角色/标签/通知 Postman 联调集合，无真实凭证 |
| [docs/domain/](docs/domain) | 限界上下文图、聚合清单、统一语言术语表 |
| [docs/api/api-contract-notes.md](docs/api/api-contract-notes.md) | 前端消费指南、错误形态速查与接口语义口径 |
| [docs/sprint/](docs/sprint) | 故事地图、Product Backlog、Gherkin 验收标准、PR 评审与 Retro |
| [docs/test/](docs/test) | 各阶段与 F01–F22 开发测试台账（含并发竞态与容器冒烟实证） |
| [docs/plan/phase3-plan.md](docs/plan/phase3-plan.md) | 阶段 3 实施计划 v3 |
