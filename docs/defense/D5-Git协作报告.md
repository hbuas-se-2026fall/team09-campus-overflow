# D5 Git / GitHub 协作报告

> 维护人：PO / SM　最后更新：2026-12-09
> 统计数据须在提交前重新跑一遍命令并替换，不要沿用旧数字。

## 一、仓库基本信息

| 项 | 内容 |
|---|---|
| 仓库地址 | https://github.com/hbuas-se-2026fall/team09-campus-overflow |
| 最终标签 | `v1.0-final`（待打；当前为 `v1.0-rc.1`） |
| 总提交数（不含合并提交） | 91（含合并提交共 127，统计区间 2026-09-02 ～ 2026-12-09） |
| 合并的 PR 数 / 关闭的 Issue 数 | 16 / 2（Issue #2、#11） |
| main 分支保护规则 | 附截图：禁止直接推送、合并须经批准、CI 须通过 |

## 二、仓库迁移说明（必读）

本仓库于课程中后期由团队自建仓库整体迁入课程大库（`hbuas-se-2026fall`）。迁移导致：

1. Issue 与 PR 的编号从 1 重新开始，早期迭代的 Issue 记录未同步，现存 Issue 仅 #2、#11；
2. 提交时间分布集中在 11 月下旬至 12 月上旬，**不代表实际开发起点**；
3. 追溯链以 PR 描述中的功能编号（F13–F22）、`docs/PROGRESS.md` 的逐条变更记录、以及根目录 `团队证据索引表.md` 为准。

评审核验过程真实性时，请以上述三处材料交叉比对，而非仅看 `git log` 的时间跨度。本文档不对缺失的 Issue 编号做补造。

## 三、分支策略

采用 GitHub Flow：`main` 常驻可发布版本，功能开发在短生命周期分支完成，命名规则：

- `feat/<功能编号>-<简述>`，例：`feat/f15-rbac-and-verify`
- `fix/<Issue 号>-<简述>`、`docs/<简述>`、`test/<简述>`

合并方式：Squash and merge；合并后删除源分支。

## 四、提交规范

约定式提交（Conventional Commits），关联功能编号或 Issue：

```
feat(identity,qa,discovery): 新增 RBAC 角色扩展（ta/admin）与教师认证回答（F15） (#7)
feat(qa): 新增内容举报与管理员审核后台及阶段 C 收口（F18） (#10)
docs: 更新 SM 收尾状态与验收证据说明 (#15)
```

## 五、成员贡献统计

| 成员 | GitHub 账号 | 提交数（不含合并） | 合并的 PR 数 | 参与 Review 的 PR 数 | 有实质意见的 Review 数 | 关闭的 Issue 数 | 主要负责模块 / 目录 |
|---|---|---|---|---|---|---|---|
| 吴才卓 | CactusIsland（历史提交另有 Kumiko-Tamako，同一邮箱） | 62 | 10（#3、#5、#7、#8、#9、#10、#12、#13、#16、#17） | 0 | 0 | 0 | 后端 `identity` / `qa` / `discovery` / `course` 领域层与应用层、Alembic 迁移、Celery、CI |
| 郭子仪 | dog6696（早期提交为 doge6696，拼写不一致） | 17 | 1（#14） | 3（#6、#15、#18） | 0 | 1（#11，12-08 无验收证据关单，同日被 SM 重开） | `frontend/`（React 18 页面、路由、API 客户端、Playwright 用例） |
| 孔梦园 | yuan-0010 | 6 | 1（#18） | 1（#4） | 0 | 0 | `docs/defense/` 答辩材料、D3 敏捷证据包、验收与关单口径、PO 裁定记录 |
| 候文琰 | HWY0619 | 5 | 4（#1、#4、#6、#15） | 0 | 0 | 1（#11，12-08 二次关闭） | 团队章程与证据索引、SM 收尾状态、验收证据说明 |

统计口径与局限（必须与数字一并阅读）：

1. 提交数按 author email 归并。仓库中存在同一人多个身份：吴才卓的 `Kumiko-Tamako` 与 `CactusIsland` 邮箱相同，郭子仪的 `doge6696` 与 `dog6696` 为拼写差异，均已合并计算；另有 1 条提交使用 git 默认占位身份「你的 GitHub 用户名」，未计入任何人。
2. 本仓库 16 个 PR 的 Review 全部是**无文字的 Approve**，「有实质意见的 Review 数」如实记为 0；实质性评审意见沉淀在 Issue #11 的验收讨论里（见第七节）。
3. Review 覆盖集中在一人身上，是本项目明确的过程短板，已在第九节复盘和答辩改进措施中记录，不做美化。

## 六、统计命令

```bash
git shortlog -sne --no-merges main

gh pr list --state merged --limit 500 --json author --jq '.[].author.login' | sort | uniq -c

gh pr list --state merged --limit 500 --json number --jq '.[].number' \
  | xargs -I % gh api repos/hbuas-se-2026fall/team09-campus-overflow/pulls/%/reviews \
      --jq '.[].user.login' | sort | uniq -c

git log --no-merges --date=short --pretty=format:'%ad' main | sort | uniq -c
```

## 七、Code Review 示例（≥2 个，须有实质修改）

| PR / Issue | 作者 | 评审人 | 评审意见摘要 | 作者的修改 | 修改提交 / 时间 |
|---|---|---|---|---|---|
| Issue #11 | 郭子仪（dog6696） | 候文琰（HWY0619，SM） | 前端在无真实验收证据的情况下把 #11 关闭为 completed，关单依据未留档 | 同日被 SM 重开；随后补真实环境 API 验证截图，并把结论改为「开发验证通过、待 PO 验收」，不再把模拟通知测试写成验收通过 | 12-08 10:04 关闭 → 10:47 `reopened` → 13:08 附证据后关闭 |
| PR #18 | 孔梦园（yuan-0010） | 郭子仪（dog6696） | 初版 PR 正文直接沿用仓库模板，全是 `<!-- -->` 占位符，未说明变更范围、验证方式与风险 | 作者补写「背景 / 变更内容 / 验证 / 风险与影响」四段并勾选自检清单；正文修改后重新送审，取得 Approve | 12-09 00:17 因新提交变 stale 被 dismissed → 01:02 重新 Approve |

**评审形式的如实说明**：本仓库 16 个 PR 的 Review 均以 Approve 一键通过，没有留下行内评论；真正带批评性的评审发生在 Issue 讨论中（如上表第一行）。这是协作流程的短板，不是统计口径问题，故不虚构「有实质意见的 Review 数」。改进措施：后续每个 PR 至少要求 1 条针对具体文件/行的评论，并把「无评论的 Approve 视为无效评审」写进团队约定。

## 八、提交时间分布

【插入 GitHub Insights → Contributors 与 Commit activity 截图，并说明各 Sprint 期间是否均衡】
截图日期：______

## 九、协作问题复盘（选 1 次冲突或集成失败）

- 事件：F15 前端功能长期停留在 `feat/frontend-admin` 分支未合 main，导致验收基线缺失（见 Issue #11 的 12-03、12-07 记录）
- 原因：前端分支未及时提 PR；验收方默认“开发完成”等于“已合入”
- 解决：12-07 由前端提 PR #14 合入 main，SM 更新阻塞状态，PO 重新安排验收
- 预防：功能完成以“已合入 main + CI 绿”为准，分支存活不超过一个 Sprint
