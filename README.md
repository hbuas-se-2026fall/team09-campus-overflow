<div align="center">

# CampusOverflow

**面向高校教学场景的校园问答知识社区 —— 沉淀教学答疑，量化学习参与**

[![CI](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/ci.yml/badge.svg)](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/ci.yml)
[![CD](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/cd.yml/badge.svg)](https://github.com/hbuas-se-2026fall/team09-campus-overflow/actions/workflows/cd.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![React](https://img.shields.io/badge/React-18%20%2B%20TS%205-61DAFB?logo=react&logoColor=black)
![OpenAPI](https://img.shields.io/badge/OpenAPI%203.1-42%20paths%20%2F%2050%20ops-6BA539?logo=openapiinitiative&logoColor=white)
![Coverage](https://img.shields.io/badge/Coverage-84.34%25%20(domain%2094%25)-brightgreen)

[核心特性](#核心特性) · [架构设计](#架构设计) · [API 契约](#api-契约与端点一览) · [快速开始](#快速开始) · [质量门禁与 CI/CD](#质量门禁与-cicd) · [目录结构](#目录结构) · [文档索引](#文档索引)

</div>

---

## 项目简介

**CampusOverflow** 致力于解决高校课程答疑碎片化、历史解答难以检索沉淀、学生学习参与度难以量化评价的问题。学生与教师可以围绕课程标签提问、回答、多维检索与讨论沉淀；系统通过**声誉流水、教师悬赏、连续活跃徽章与周期排行榜**量化贡献，为课程过程性评价提供可靠依据。

> 本项目为《软件工程》课程实践项目，全程按 **DDD（领域驱动设计）** 方法论自主设计与实现，不参考或复制任何开源项目代码。

---

## 核心特性

| 模块 | 已交付能力 |
|:---|:---|
| **身份与认证（`identity`）** | 学生（学号 + 邮箱）/ 教师（工号）分流注册（bcrypt 哈希，严禁自助提权）；JWT 双令牌（Access 15min + Refresh 7d Redis `GETDEL` 原子轮换与吊销）+ 基于 DB 实时角色的 4 角色 RBAC（`student`/`teacher`/`ta`/`admin`）与管理员用户管理端点；登录失败锁定（5 次/15min → `423`）；校园资料局部更新（`UNSET` 哨兵 + 显式 `null` 清空）；HMAC + Redis Lua 邮箱验证码；公开个人名片最小披露与批量展示名供给面 |
| **课程与选课（`course`）** | 课程公开分页与学期筛选（单源大写归一 `CourseCode` + `teacher_name` 回填）；教师/管理员建课；学生自助选课（重复选课 409）；教职查看选课学生名录（最小披露）；暴露窄只读已发布语言 `CourseAccessReader` 供问答上下文消费 |
| **问答、审核与检索（`qa`）** | 提问（可选关联已选修课程、至多 5 个标签）、编辑（含课程绑定/解绑）与终态关闭（关闭后全互动冻结）；问题/回答软删除与全链路过滤；多维筛选（标签 AND、`course_id`、状态、时区闭区间、`latest`/`votes` 排序）与 `pg_trgm` GIN 全文模糊检索；标签目录支持 `course`/`tech`/`custom` 三分类与分类筛选；标签共现相关问题推荐与公开课程贡献榜单；回答（含编辑与教师/助教/管理员幂等认证）、一人一票防并发投票、一题一采纳（部分唯一索引兜底）；问题/回答评论与严格二级回复；内容举报与管理员审核后台（部分唯一判重、3×2 处置策略、联动退还悬赏） |
| **激励与成长（`qa` + `reputation`）** | 教师初始积分与悬赏生命周期（发起冻结 → 采纳结算 → 关贴/删题退款）；Celery 异步声誉记账（`(source, event_id)` 唯一索引幂等 + `acks_late`）；周/月/学期净得分排行榜（`Asia/Shanghai` 窗口 + `RANK()` 竞争排名 + 60s Redis 热榜缓存与故障降级）；实时用户徽章（回答数/采纳率/最长连续活跃） |
| **站内通知（`discovery`）** | 新回答、回答被采纳、回答被认证（`answer_verified`）、新评论、评论二级回复、`@展示名` 提醒（同人去重、跳过自操作、未知/重名静默忽略）同事务幂等写入；分页列表、未读筛选、单条/全部已读、未读计数，携带 `question_id` 与实时 `actor_name` |
| **可观测性与韧性（`platform` + `shared`）** | Prometheus `/metrics`（独立 `CollectorRegistry`、HTTP RED 与 DB 连接池指标、D2 Bearer/回环守卫、纯 ASGI `ObservabilityMiddleware` 透传 `X-Request-ID` 与高基数路由归并）；`loguru` 统一结构化脱敏 JSON 日志；FastAPI `lifespan` 优雅释放 Redis/AsyncEngine；Celery 有界 Redis 死信防噪与 worker 退出清理 |
| **契约与前端（`frontend`）** | React + TypeScript + Ant Design + React Query + Zustand；注册登录、资料/邮箱验证、公开主页、服务端搜索/筛选、课程/选课/课程榜、问答编辑/关闭/软删/二级回复/认证/举报、@通知、周期榜/徽章/悬赏积分、分类标签与真实管理员后台；路由懒加载与模块分块；Playwright 模拟回归及可选真库四角色测试 |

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

后端已交付 **42 条路径 / 50 个操作**，契约单源见根目录 [openapi.json](openapi.json)，完整参数与错误码语义见 [docs/api/api-contract-notes.md](docs/api/api-contract-notes.md)。

| 业务域 | 端点摘要 | 关键能力 |
|:---|:---|:---|
| **身份与名片** | 11 个端点 | 注册/登录/刷新/登出、`/auth/me`、局部更新资料、邮箱验证码、公开个人名片 `/users/{id}/profile`、管理员分页列表与角色调整 |
| **课程与榜单** | 5 个端点 | 课程公开分页与学期筛选、教师/管理员建课、学生自助选课、教职查看选课学生（最小披露）、课程贡献排行榜 |
| **问答与互动** | 17 个端点 | 提问/列表（多维筛选 + 课程筛选 + `pg_trgm` 搜索）/详情/相关推荐/编辑（含课程绑定解绑）/关闭/软删除（全链路过滤）、回答（含编辑、软删除与教师/助教认证）、投票、评论、采纳 |
| **举报与审核** | 3 个端点 | 内容举报提交（限 `question`/`answer`，部分唯一判重 409）、管理员分页查询（默认 `pending` / 支持 `status=all`）与 3×2 处置（`dismiss`/`close_question`/`soft_delete`） |
| **标签/徽章/悬赏/积分** | 6 个端点 | 标签目录（可按三分类过滤）、分类标签创建、公开用户徽章统计、教师悬赏发起与查询、个人积分余额与流水 |
| **声誉与榜单** | 2 个端点 | 本人声誉流水（他人 `403`）、公开周期排行榜（Redis 60s 缓存 + 实时展示名） |
| **通知与运维** | 6 个端点 | 通知列表/未读数/单条已读/全部已读、`/health` 存活探针、`/metrics` Prometheus 指标（受 Bearer/回环守卫保护） |

<details>
<summary><strong>点击展开全部 42 条路径 / 50 个操作明细</strong></summary>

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
| 标签 | `GET /api/v1/tags` | 标签目录（访客可用，码点序、同名唯一归并；`kind=course|tech|custom` 过滤，`items` 含分类） |
| | `POST /api/v1/tags` | 创建/确保分类标签（登录用户；`course` 仅 `teacher`/`ta`/`admin`，同名异类 409） |
| 徽章 | `GET /api/v1/users/{user_id}/badges` | 用户徽章与活跃统计（公开；回答数/采纳率/最长连续活跃） |
| 悬赏 | `POST /api/v1/questions/{question_id}/bounty` | 发起教师悬赏（仅教师 403；关闭/已采纳/余额不足/重复悬赏 409） |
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

#### 1. 安装后端依赖并拉起基础设施

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# 启动 PostgreSQL 16 + Redis 7（等待 healthcheck 通过）
docker compose up -d
```

#### 2. 配置环境变量（可选）

开发期各字段均带默认值；如需覆盖，可复制 [.env.example](.env.example) 为 `.env`（**严禁将个人 `.env` 提交入库**）：

- `APP_ENV`（`dev`/`test`/`prod`）：`prod` 使用默认 `EMAIL_VERIFY_HMAC_SECRET` 会启动 fail-fast；未完整配置 SMTP 时发送验证码返回 `503`。
- `DB_PORT` / `REDIS_PORT`：Windows 若 `5432` / `6379` 落入 Hyper-V 保留段，可改用 `15432` / `16379` 并同步修改 `DATABASE_URL`、`REDIS_URL`、`CELERY_BROKER_URL`。
- `DB_POOL_SIZE`：`0` 走 `NullPool`（默认），`>0` 启用连接池（见 [ADR-003](docs/adr/ADR-003-pool-and-capacity.md)）。

#### 3. 执行迁移并启动服务

```powershell
# 迁移脚本变更须先人工审核后再 upgrade
alembic upgrade head

# 终端 A：启动 FastAPI
uvicorn app.main:app --host 127.0.0.1 --port 8123

# 终端 B：启动声誉异步 Celery Worker（Windows 须使用 --pool=solo）
celery -A app.contexts.reputation.infrastructure.celery_app:celery_app worker --pool=solo -l info
```

启动后访问：
- Swagger UI：`http://127.0.0.1:8123/docs`
- OpenAPI 契约：`http://127.0.0.1:8123/openapi.json`
- 存活探针：`http://127.0.0.1:8123/health`

#### 4. 启动前端开发服务器

```powershell
cd frontend
pnpm install
pnpm dev          # Vite 默认代理 /api -> http://localhost:8123（可用 VITE_API_TARGET 覆盖）
```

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

仓库通过 [.github/workflows/ci.yml](.github/workflows/ci.yml) 在每次 `push(main)`、`pull_request` 与手动触发时执行 `ci`、`frontend`、`frontend-container`（及按变量启用的 `sonarqube`）自动化门禁，并通过 [.github/workflows/cd.yml](.github/workflows/cd.yml) 执行整栈 7+1 容器冒烟、GHCR 前后端配对镜像推送与受控 SSH 部署：

| 端 | 门禁项 | 命令 | 当前实测结果（`main @ 53a0c32`） |
|:--|:--|:--|:--|
| 后端 | Lint | `ruff check .` | **0 违规** |
| 后端 | 严格类型检查 | `mypy app` | `--strict` **0 错误**（190 文件） |
| 后端 | 单元测试 + 总覆盖率 | `pytest -m "not integration" --cov=app --cov-report=term-missing --cov-fail-under=70` | **534 passed**，总覆盖率 **84.34%**（≥ 70%） |
| 后端 | 核心聚合覆盖率 | `python -m coverage report --include="*/domain/*" --fail-under=90` | **94%**（≥ 90%） |
| 后端 | OpenAPI 防漂移 | `python scripts/export_openapi.py --check` | 与 [openapi.json](openapi.json) 一致（42 paths / 50 ops） |
| 后端 | 全量集成与容器冒烟 | `pytest -m integration` + 整栈容器冒烟 | 全量真库集成 **244 passed**（后端单测+集成合计 **778 passed**）；`CD #5` 整栈 7+1 容器冒烟与 GHCR 配对推包全绿（非 root UID 10001 + `migrate` + `smoke_frontend.py` + Prometheus/Grafana） |
| 前端 | 类型 / 单测 / 构建 / Lint / 格式 | `pnpm run typecheck` / `test:coverage` / `build` / `lint` / `format:check` | **56 tests / 15 files**；最大 JS 约 **289kB**；`strict` + `noUncheckedIndexedAccess` |
| 前端 | Playwright & 容器 | `pnpm run test:e2e` + `frontend-container` Job | `CI #38` 全绿：开发/生产 **61 passed / 5 环境性 skip**，隔离真库四角色链路 **1 passed**，Nginx 容器 `/healthz` 与 SPA 回退通过 |

最新范围与限制见 [本轮测试台账](docs/test/frontend-delivery-20261207.md)。CI 自动上传后端 XML/HTML 与前端 HTML/lcov/Playwright 报告留存 14 天；`sonarqube` Job 与 `cd.yml` 的 SSH `deploy` Job 需配置外部实例/服务器变量与 Secrets 启用（当前均处于 `skipped`）。前端 94.19% 覆盖率仅为所选 API/注册校验范围，不能代表所有页面。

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
├── alembic/                            # 数据库版本化迁移脚本（当前 head：2b7c9d1e4f60）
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

| 阶段 | 主题 | 状态 |
|:---|:---|:---|
| 阶段 0 | 工程重启（工具链 / DDD 骨架 / CI / Docker Compose） | **完成** |
| 阶段 1 | Sprint 1 文档（故事地图 / Backlog / Gherkin / 领域模型） | **完成** |
| 阶段 2 | Walking Skeleton（注册 → 登录 → 提问 → 列表 → 详情 + 契约交付） | **完成** |
| 阶段 3 | 核心特性（回答 / 投票 / 采纳 / 评论 / 标签 / 声誉 + Celery / 测试冲刺 / 迭代 5 治理） | **完成** |
| 增量特性 A/B | `F01–F15`（筛选 / 搜索 / 相关推荐 / 通知 / 榜单 / 徽章 / 悬赏 / 热榜缓存 / 读性能与 `pg_trgm` / 资料与邮箱验证 / 展示名供给与个人主页 / 编辑回答 / 软删除与全链路过滤 / 评论二级回复 / RBAC 扩展与教师认证回答） | **已合入 `main`**（Issue `#11` F15 实机与 PO 人工验收待关闭） |
| 增量特性 C | `F16–F18`（课程上下文与选课 / 问题关联课程与筛选榜单 / 内容举报与管理员后台） | **已合入 `main`**（前后端均已对接） |
| MVP 补齐 | `F21–F22`（`@展示名` 提醒 / 标签 `course`/`tech`/`custom` 三分类 + `POST /tags`） | **已合入 `main`**（PR `#13` 后端 + PR `#14` 前端，CI `#38` 全绿） |
| 阶段 4 上线 | `F19–F20` 与整栈交付（监控 / CD / 运维手册 / Wiki） | **进行中**：整栈容器编排、`CI #38`、`CD #5`（容器冒烟 + GHCR 推包）与 Wiki 首页已就位；待完成真实服务器上线 URL、真实流量监控截图、SonarQube 扫描、跨成员 PR 评审与正式 Release |

---

## 文档索引

| 文档 | 内容 |
|:---|:---|
| [docs/PROGRESS.md](docs/PROGRESS.md) | 里程碑状态与逐条工程变更记录 |
| [docs/plan/f-engineering-standard.md](docs/plan/f-engineering-standard.md) | F 系列工程标准、六步法 SOP 与 F01–F22 总表 |
| [docs/ops-manual.md](docs/ops-manual.md) | 整栈运维手册 v1.1（拓扑 / 启停 / 备份回滚 / 4 类故障 Runbook） |
| [docs/test/frontend-delivery-20261207.md](docs/test/frontend-delivery-20261207.md) | 本轮前端/真库联调与工程检查台账 |
| [docs/sprint/tech-debt-report.md](docs/sprint/tech-debt-report.md) | 全栈技术债、质量范围与 Sonar 启用说明 |
| [docs/delivery/closeout-checklist.md](docs/delivery/closeout-checklist.md) | 剩余课程证据与真实验收边界 |
| [docs/delivery/demo-defense.md](docs/delivery/demo-defense.md) | 8 分钟演示、7 分钟技术讲解与分角色问答准备稿 |
| [docs/delivery/diagrams.md](docs/delivery/diagrams.md) | 故事地图、上下文映射图与领域事件流图（含 PNG / PDF 导出） |
| [GitHub Wiki 首页](https://github.com/hbuas-se-2026fall/team09-campus-overflow/wiki) | 团队知识库导航、交付边界与协作指引 |
| [组织任务看板 #28](https://github.com/orgs/hbuas-se-2026fall/projects/28) · [Issue #11](https://github.com/hbuas-se-2026fall/team09-campus-overflow/issues/11) | 团队看板（需组织权限）与 F15 联调验收跟踪 |
| [docs/sprint/risk-register.md](docs/sprint/risk-register.md) | 12 项风险及建议责任角色 |
| [docs/adr/](docs/adr) | ADR-001 至 ADR-005，含索引专项说明 |
| [docs/api/CampusOverflow.postman_collection.json](docs/api/CampusOverflow.postman_collection.json) | 关键角色/标签/通知 Postman 联调集合，无真实凭证 |
| [docs/domain/](docs/domain) | 限界上下文图、聚合清单、统一语言术语表 |
| [docs/api/api-contract-notes.md](docs/api/api-contract-notes.md) | 前端消费指南、错误形态速查与接口语义口径 |
| [docs/sprint/](docs/sprint) | 故事地图、Product Backlog、Gherkin 验收标准、PR 评审与 Retro |
| [docs/test/](docs/test) | 各阶段与 F01–F22 开发测试台账（含并发竞态与容器冒烟实证） |
| [docs/plan/phase3-plan.md](docs/plan/phase3-plan.md) | 阶段 3 实施计划 v3 |

---

## 当前版本

当前主干基线为 **`main @ 53a0c32`**（截至 `2026-12-08`，尚未正式打 Tag 发布 Release）。全栈 `F01–F22` 代码、7+1 容器生产编排、双 Grafana 看板与 Wiki 首页均已合入 `main`，`CI #38` 与 `CD #5` 全绿：后端 **534 单测 + 244 真库集成（合计 778）**、覆盖率 **84.34%**（domain **94%**）、契约 **42 paths / 50 ops**；前端 **56 单测 + 61 浏览器回归 + 1 真库四角色链路**。待收口项：真实服务器部署与线上 URL、真实流量 Grafana 截图、SonarQube 真实扫描、Issue `#11` 人工/PO 验收、跨成员 PR Approve 与正式 Release。
