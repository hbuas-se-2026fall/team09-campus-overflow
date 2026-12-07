# 限界上下文图（Context Map，2026-12-07）

> 事件风暴产出（Lab 3 评分点：上下文划分合理性）。
> 划分依据：`GOALS.md` 业务子域 + `story-map.md` 6 主干；物理分包策略见 `docs/adr/ADR-002-context-partition.md`。

## 一、上下文总览

| 上下文 | 类型 | 职责 | 包含聚合 | 对应故事主干 |
|:---|:---|:---|:---|:---|
| **identity** | 核心域 | 注册登录、校园身份、RBAC 认证授权 | User | E1 注册与身份 |
| **qa** | 核心域 | 问答 / 筛选搜索 / 认证 / 举报 / 标签 / 悬赏积分 | Question、Answer、TagCatalog、Report、Bounty / PointsEntry | E2–E5、F01–F03/F06–F07/F12–F15/F17–F18/F22 |
| **course** | 支撑域 | 课程目录、学生选课、教职名录 | Course、Enrollment | F16–F17 |
| **reputation** | 核心域 | 声誉流水、量化学习参与 | ReputationLedger | E6 声誉成长 |
| **discovery** | 支撑域 | 本人通知、未读统计、已读状态、@提醒 | Notification | F04/F14/F15/F21 |

## 二、上下文关系图

> 图例：箭头 = 依赖 / 数据流方向（谁消费谁的端口、谁持有谁的 ID）；编号对应第三节关系清单。

```mermaid
flowchart LR
  FE[React 前端] --> API[FastAPI 接口组合]
  API --> ID[identity 身份与公开名片]
  API --> QA[qa 问答/搜索/举报/悬赏]
  API --> CO[course 课程与选课]
  API --> RE[reputation 声誉与排行榜]
  API --> DI[discovery 通知与已读状态]
  QA -. 身份/展示名/mention 接口适配 .-> ID
  QA -. CourseAccessReader .-> CO
  QA -->|同事务 NotificationWriter| DI
  QA -->|事件载荷经 Celery| RE
  CO & RE & DI -. 认证与展示名供给 .-> ID
  ID & QA & CO & RE & DI --> DB[(PostgreSQL)]
  ID & RE --> RD[(Redis)]
```

本图按当前代码整理，不是事件风暴现场照片。图片导出与业务事件流见 [delivery 图示](../delivery/diagrams.md)。

## 三、关系清单（Context Map 关系类型）

| # | 上游 → 下游 | 关系模式 | 协作方式 | 说明 |
|:--|:---|:---|:---|:---|
| 1 | identity → qa | 客户-供应商（上游供身份） | qa 在自己的 interfaces/api 层依赖 identity **公开供给面**的认证依赖（`deps.get_current_user` / `require_roles`；JWT 校验与用户加载由 identity 内部完成），并以 `author_id` 引用用户（不持有 User 聚合对象）；qa 不重复实现认证。认证依赖的实现归 identity（依赖其用户仓储，无法上收 shared） | qa 是认证与身份引用的消费方；identity 的 interfaces/api 为公开供给面，接口变更需与 qa 协商 |
| 2 | qa → reputation | 发布语言 / 领域事件（发布-订阅） | qa 发布 `AnswerAccepted`、`VoteCast` 等事件；reputation 订阅消费并记账，不反向依赖 qa | 声誉计算解耦：投票/采纳不等待声誉落账（事件最终一致） |
| 3 | course → qa | 客户-供应商 | qa 中的问题以 `course_id`（ID 引用）关联课程；qa 不 import course 的聚合对象 | 弱关联：MVP 阶段问题可不挂课程 |
| 4 | discovery → qa | 已发布端口 / 适配器 | qa 的接口组合层把 NotificationWriter/mention 解析供给注入用例，同一业务事务写通知 | discovery 拥有 Notification 与已读状态；全文搜索和相关推荐仍在 qa |
| 5 | identity / qa / course → shared | 共享内核（技术内核） | 仅共享技术设施：DeclarativeBase、领域事件基类、engine/redis 连接、HTTP 中间件等；**认证依赖不入 shared**（归 identity interfaces/api 公开供给，见关系 1） | 共享内容必须稳定且小；业务规则与上下文能力禁止放入 shared |

## 四、边界规则（评审要点）

1. **domain 层零框架依赖** —— 各上下文 domain 包不 import FastAPI / SQLAlchemy（ADR-002）
2. **跨上下文只经应用层** —— 不直连他域仓储；跨聚合协作 = 应用层编排 + 领域事件
3. **聚合间只以 ID 引用** —— Question 引用 `author_id`（identity）与 `course_id`（course），不持有对方聚合对象
4. **公共技术设施上收 `shared/`** —— 上下文的 domain/application 层禁止跨域 import 他上下文私有实现；**例外**：identity 的 interfaces/api（`deps.get_current_user` / `require_roles`）是认证能力的**公开供给面**，下游上下文（如 qa）可在自己的 interfaces 层消费——domain/application 层仍不得跨域 import
5. **reputation 是事件消费方** —— 声誉流水以 `event_id` 唯一索引保证幂等，事件重复投递不重复计分

## 五、上下文 ↔ 故事 ↔ 迭代对照

| 上下文 | 承载故事（ID） | 首次交付迭代 |
|:---|:---|:---|
| identity | R01–R04、L01–L04 | 迭代 1 起（L03/L04 迭代 5） |
| qa | Q01–Q04/Q06–Q08、A01–A02/A05、C01、V01–V04、T01–T02 | 迭代 1（WS）起，逐迭代扩展 |
| course | F16–F17，课程/选课/名录/问题准入 | 已交付 |
| reputation | REP01–REP02 | 迭代 4 |
| discovery | F04/F14/F15/F21 通知与提醒 | 已交付 |

> **2026-11-05 复核裁定（D0=A）**：原「Q07 归属 discovery（筛选=读模型雏形）」修订为 **Q07 筛选落 qa**——列表筛选是 qa 列表查询的自然扩展，已按 F01 六步法落地；discovery 承载站内通知中心（F04）。
> **2026-11-18 演进补充（F11）**：`identity` 公开供给面除 `CurrentUser` / `require_roles` 外，新增 `identity/application/ports.py` 中的只读已发布语言 `UserSummary` / `UserSummaryReader`（由 `identity/interfaces/api/deps.py` 暴露 `UserSummaryReaderDep`），供 `qa`、`reputation`、`discovery` 在各自 `interfaces/api` 层批量回填公开展示名，下游 `domain`/`application` 层继续保持对 `identity` 零依赖。
