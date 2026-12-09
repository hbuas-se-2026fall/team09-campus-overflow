# 迁移前仓库 PR 归档表

> 用途：仓库于 2026-10-22 整体迁入课程大库后，Issue/PR 编号被重置。本表把迁移前 15 个 PR 逐条留档，供 D5、D8 与答辩现场回溯。
> 事实来源：GitHub API 实时读取 `CactusIsland/campus-todo-team-9`（public），读取时间 2026-12-09。

## 一、为什么不能"搬"过来

GitHub 不支持跨仓库转移 Pull Request（Issue 可 transfer，PR 不行）。PR 与分支、提交、评审讨论绑定在原仓库，唯一可行的做法是：

1. **原仓库保持 public**，PR 永久可点开验证（本表每条都给了直达链接）；
2. **在新仓库建立只读归档表**（即本文件），把编号、标题、分支、作者、合并时间固化下来；
3. 报告与答辩材料里引用 PR 时**带仓库限定**（如"迁移前仓库 #14"），避免与新仓库的 #14 混淆。

## 二、归档表

| 原编号 | 标题 | 分支 | 作者 | 合并时间 | 新库对应 |
|---|---|---|---|---|---|
| #1 | feat(identity): 注册功能（User 聚合 + POST /auth/register + 请求体上限） | `feat/register` | CactusIsland | 2026-09-09 | 迁移前，无对应 |
| #2 | feat(identity): 登录 + JWT 双令牌 + 认证依赖（login/refresh/logout/me + RBAC） | `feat/login` | CactusIsland | 2026-09-10 | 迁移前，无对应 |
| #3 | feat(qa): 提问功能（Question 聚合 + POST /api/v1/questions）+ 协议层输入校验 | `feat/questions` | CactusIsland | 2026-09-11 | 迁移前，无对应 |
| #5 | docs(frontend): 前端基础设计落定（路由/状态/组件分层） | `feat/frontend-walking-skeleton` | dog6696 | 2026-09-11 | 迁移前，无对应 |
| #9 | Add pull request template for contributions | `feature/3-pr-template` | yuan-0010 | 2026-09-11 | 迁移前，无对应 |
| #10 | feat(question): 列表与详情（分页 + 404 不泄露信息） | `feat/listing` | CactusIsland | 2026-09-12 | 迁移前，无对应 |
| #11 | chore(api): 2.8 契约交付（openapi.json 导出 + CI 防漂移门禁 + 前端契约说明） | `chore/openapi-export` | CactusIsland | 2026-09-13 | 迁移前，无对应 |
| #12 | feat: add some images | `feat/add-image` | GnaibA | **未合并（已关闭）** | 迁移前，无对应 |
| #13 | fix: 暴力测试缺陷收口（登录锁定/投票唯一性等） | `fix/bruteforce-closure` | CactusIsland | 2026-09-27 | 迁移前，无对应 |
| #14 | feat(qa): 3.5 标签目录——提问打标 / 同名唯一归并（US-Q03/T01/T02） | `feat/tags` | CactusIsland | 2026-09-27 | 迁移前，无对应 |
| #15 | feat(reputation): 3.6 声誉 + Celery——投票/采纳异步记账 + GET /users/{id}/reputation | `feat/reputation` | CactusIsland | 2026-09-28 | 迁移前，无对应 |
| #16 | chore(block5): 3.7 测试冲刺 + 3.8 Sprint Review 收口（契约测试进 CI） | `chore/block5` | CactusIsland | 2026-09-28 | 迁移前，无对应 |
| #17 | chore/block5 第二阶段收口（迭代 5 四故事合入 main） | `chore/block5` | CactusIsland | 2026-10-08 | 迁移前，无对应 |
| #18 | feat(frontend): 前端阶段 3 交付（回答/投票/采纳/评论/标签/声誉页面） | `feat/frontend-stage3` | dog6696 | 2026-10-22 | 迁移前，无对应 |
| #19 | feat(frontend): 前端阶段 3（重复分支，内容并入 #18 后关闭） | `feat/frontend-stage3` | dog6696 | **未合并（已关闭）** | 迁移前，无对应 |

统计：15 个 PR，13 合并、2 关闭未合并；4 位成员中 3 人发起（吴才卓 10 个、郭子仪 3 个、孔梦园 1 个，另 1 个来自外部账号 GnaibA 的图片 PR，未合并）。

## 三、与答辩材料的关系

- **D5 第二节**：迁移说明与"迁移前的工作去这里核验"表，指向本文件与原仓库；
- **D8 个人贡献声明**：每位成员的代表性 PR 里，迁移前的编号一律写"（迁移前仓库）#N"，避免与迁移后混淆；
- **答辩现场**：被问"这些 PR 在哪"时，直接打开 `https://github.com/CactusIsland/campus-todo-team-9/pulls?q=is%3Apr` 逐条点开，标题、分支、评审记录、合并时间都在。

## 四、未做的部分（如实说明）

- PR 的文件数与增删行数未逐条归档（GitHub 列表接口不返回，逐条查询会触发未认证速率限制），需要时点开单条 PR 即可看到 `Files changed`；
- 原仓库的 Issue 讨论未逐条搬运，只在 D5 中引用了结论（4 个 Issue 全部关闭）。
