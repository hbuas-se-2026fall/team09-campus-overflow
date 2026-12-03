# F21 `@` 展示名提醒 · 开发与测试台账

> 日期：2026-12-03 · 分支：`integration/backend-complete` · 迁移：无

## 一、范围与口径

- 触发：发布问题（标题 + 正文）、发布回答（正文）、发布评论/二级回复（正文）；编辑不重复触发。
- 解析：`@` + Unicode 词字符（1–50），空白/中英文标点截断；`@` 前紧邻 ASCII 字母/数字/下划线不解析（排除邮箱）。
- 去重：单条内容按 `casefold` 去重，最多 10 个候选；同一收件人只写一条。
- 收件人：昵称精确匹配；默认回退展示名 `学生/教师/助教/管理员/用户#8位hex` 按 ID 前缀 + 角色反查；未知、重名歧义、自提及静默跳过。
- 通知：`type="mention"`，复用 `notifications` 表与 `(type, source_event_id, recipient_id)` 唯一键，无需迁移。

## 二、改动文件

| 文件 | 内容 |
|:---|:---|
| `app/contexts/qa/domain/mentions.py` | 纯函数解析器 `extract_mention_names` |
| `app/contexts/qa/application/mention_notifier.py` | 解析 → 目录解析 → 同事务写通知 |
| `app/contexts/qa/application/ports.py` | `MentionDirectory` 窄端口 |
| `app/contexts/identity/application/ports.py` | `MentionDirectory` 已发布语言 |
| `app/contexts/identity/infrastructure/mention_directory.py` | 昵称/回退展示名只读解析（空输入 0 SQL，最多 2 条查询） |
| `app/contexts/identity/interfaces/api/deps.py` | `MentionDirectoryDep` |
| `app/contexts/qa/interfaces/api/deps.py` | 防腐层适配器与 `MentionNotifierDep` |
| `app/contexts/qa/application/{ask_question_use_case,answer_use_case,comment_use_case}.py` | 写入后触发提醒（可选依赖，向后兼容） |
| `app/contexts/qa/interfaces/api/{questions,answers,_common}.py` | 路由装配 |
| `app/contexts/discovery/domain/notification.py` | `NotificationType.MENTION` |
| `tests/contexts/qa/domain/test_mentions.py` | 7 条解析单测 |
| `tests/contexts/qa/application/test_mention_notifier.py` | 3 条服务单测 |
| `tests/contexts/qa/interfaces/test_mention_api.py` | 1 条端到端集成（昵称设置 → 提问 @ → 收件人通知） |

## 三、门禁结果（2026-12-03，本机）

| 检查项 | 命令 | 结果 |
|:--|:--|:--|
| Lint | `ruff check .` | `All checks passed!` |
| 类型 | `mypy app` | `Success: no issues found in 190 source files` |
| 新增单测 | `pytest tests/contexts/qa/domain/test_mentions.py tests/contexts/qa/application/test_mention_notifier.py -q` | **10 passed** |
| CI 单测 + 覆盖率 | `pytest -m "not integration" --cov=app --cov-report=term --cov-fail-under=70 -q` | **529 passed**，TOTAL **84.34%** |
| domain 覆盖率 | `coverage report --include="*/domain/*" --fail-under=90` | **94%** |
| 契约防漂移 | `python scripts/export_openapi.py --check` | 一致（42 paths / 50 ops；@提醒不新增路径） |
| 架构 + 契约 + 部署 | `pytest tests/test_contract.py tests/test_architecture.py tests/deploy -q` | **28 passed** |
| 定向集成 | `pytest tests/contexts/qa/interfaces/test_tag_api.py tests/contexts/qa/infrastructure/test_tag_repository.py tests/contexts/qa/interfaces/test_reports_api.py tests/contexts/qa/infrastructure/test_report_repository.py tests/contexts/qa/interfaces/test_mention_api.py -q` | **19 passed**（34.05s） |
| 全量真库集成 | `pytest -m integration -q` | **244 passed**（384.47s，0 failed） |

> 真库环境：PostgreSQL `localhost:15432` + Redis `localhost:16379`；`test_mention_api.py` 已覆盖昵称 → @ → 通知全链路。

## 四、DoD

- [x] domain/application/infrastructure/interfaces 四层落地
- [x] 无迁移（复用既有通知表）
- [x] 单测覆盖解析、自提及、未知/重名、去重
- [x] `openapi.json` 与 `--check` 一致
- [x] `PROGRESS.md`、`api-contract-notes.md`、`README.md`、F 总表同步
- [x] 真库定向集成 19 passed + 全量集成 244 passed
- [ ] 未执行 commit/push（按纪律留给用户）
