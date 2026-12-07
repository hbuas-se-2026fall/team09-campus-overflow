# 当前系统图示

2026-12-07，依据当前实现整理；不是事件风暴现场产物。上下文说明见 [Context Map](../domain/context-map.md)。

| 图 | PNG | PDF | 可编辑源 |
|---|---|---|---|
| Context Map | [PNG](figures/context-map.png) | [PDF](figures/context-map.pdf) | [SVG](figures/context-map.svg) |
| 故事地图 | [PNG](figures/story-map.png) | [PDF](figures/story-map.pdf) | [SVG](figures/story-map.svg) |
| 领域事件流 | [PNG](figures/event-flow.png) | [PDF](figures/event-flow.pdf) | [SVG](figures/event-flow.svg) |

安装前端依赖后运行 `node scripts/render_delivery_diagrams.mjs` 可重建导出图。

## 领域事件流

```mermaid
sequenceDiagram
  actor U as 登录用户
  participant Q as qa 用例/事务
  participant N as discovery 通知写入端口
  participant DB as PostgreSQL
  participant W as Celery
  participant R as reputation
  U->>Q: 回答 / 评论 / 采纳 / 投票
  Q->>Q: 实时权限、关闭态与业务规则
  Q->>DB: 保存业务变化
  Q->>N: 回答/采纳/认证/评论/mention 通知
  N->>DB: 同事务幂等写入
  Q->>DB: 提交
  Q-->>U: HTTP 成功
  Q-->>W: 投票/采纳声誉事件载荷
  W->>R: 至少一次消费
  R->>DB: source + event_id 幂等追加流水
```

## 用户故事切片

| 主干 | 骨架 | 当前完整能力 |
|---|---|---|
| E1 身份 | 注册→登录 | 四角色、资料/邮箱验证、公开名片 |
| E2 发现 | 列表→详情 | 服务端搜索/课程标签时间筛选、推荐 |
| E3 提问 | 发布问题 | 编辑/关闭/软删、课程准入、标签分类 |
| E4 回答 | 发布回答 | 编辑/删除、教职认证、评论二级回复 |
| E5 共建 | 投票→题主采纳 | 举报/审核、@提醒、教师悬赏 |
| E6 成长 | 声誉流水 | 徽章、周期榜、课程贡献榜 |

细粒度故事 ID 与历史切片保留在 [story-map.md](../sprint/story-map.md)；真实访谈校准仍由团队完成。
