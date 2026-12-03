# F22 标签三分类（课程/技术/自定义）· 开发与测试台账

> 日期：2026-12-03 · 分支：`integration/backend-complete` · 迁移：`2b7c9d1e4f60`

## 一、范围与口径

- `tags.kind`：`course` / `tech` / `custom`，非空，默认 `custom`；库级 `CHECK` 兜底。
- 同名标签保持全局唯一（`tags.key` 唯一键不变）；同名异分类返回 **409**。
- `GET /api/v1/tags`：保留 `tags: string[]`，增量 `items: [{id,name,kind}]`，支持 `kind` 过滤。
- `POST /api/v1/tags`：登录用户幂等创建/确保；`course` 仅教师/助教/管理员；学生 **403**；非法 kind **422**。
- 提问/编辑问题的 `tags` 仍为字符串数组；命中目录既有分类时复用，新标签默认 `custom`。

## 二、改动文件

| 文件 | 内容 |
|:---|:---|
| `app/contexts/qa/domain/tag.py` | `TagKind` 枚举；`Tag.kind` 字段与校验 |
| `app/contexts/qa/domain/repository.py` | `list_all(kind)` |
| `app/contexts/qa/infrastructure/models.py` | `tags.kind` + `ck_tags_kind` |
| `app/contexts/qa/infrastructure/tag_repository.py` | 读写 kind、分类过滤 |
| `app/contexts/qa/application/create_tag_use_case.py` | 创建/确保、权限、冲突 |
| `app/contexts/qa/application/list_tags_use_case.py` | 分类过滤 |
| `app/contexts/qa/application/commands.py` | `CreateTagCommand` |
| `app/contexts/qa/domain/errors.py` + `interfaces/api/error_mapping.py` | 409/403 映射 |
| `app/contexts/qa/interfaces/api/schemas.py` | `TagItem`、`TagListResponse.items`、`CreateTagRequest` |
| `app/contexts/qa/interfaces/api/tags.py` | `GET ?kind=`、`POST /tags` |
| `alembic/versions/2b7c9d1e4f60_add_tag_kind_f21.py` | 加列 + CHECK + downgrade |
| `tests/contexts/qa/domain/test_tag_kind.py` | 3 条值对象单测 |
| `tests/contexts/qa/application/test_create_tag_use_case.py` | 4 条用例单测 |
| `tests/contexts/qa/interfaces/test_tag_api.py` | 2 条集成测试（分类创建/过滤、403/422/409） |
| `tests/contexts/qa/infrastructure/test_tag_repository.py` | 既有仓储集成同步覆盖 `kind` 读写 |

## 三、门禁结果（2026-12-03，本机）

| 检查项 | 命令 | 结果 |
|:--|:--|:--|
| Lint | `ruff check .` | `All checks passed!` |
| 类型 | `mypy app` | `Success: no issues found in 190 source files` |
| 标签单测 | `pytest tests/contexts/qa/domain/test_tag_kind.py tests/contexts/qa/application/test_create_tag_use_case.py tests/contexts/qa/domain/test_tag.py -q` | **10 passed** |
| CI 单测 + 覆盖率 | `pytest -m "not integration" --cov=app --cov-report=term --cov-fail-under=70 -q` | **529 passed**，TOTAL **84.34%** |
| domain 覆盖率 | `coverage report --include="*/domain/*" --fail-under=90` | **94%** |
| 契约防漂移 | `python scripts/export_openapi.py --check` | 一致（42 paths / 50 ops） |
| 迁移往返（临时库） | `campus_mig_test`：`upgrade head → downgrade -1 → upgrade head → check` | 全通过；`kind varchar(16) NOT NULL DEFAULT 'custom'` + `ck_tags_kind` 断言通过；临时库已销毁 |
| 共享库备份与升级 | `pg_dump -Fc` → `D:\a_work\_archive\db_backups\campus_pre_f21_20261203.dump`；`alembic upgrade head` | 备份 **2,826,639 B**；共享库升至 `2b7c9d1e4f60 (head)`，`alembic check` 零漂移；存量 **761** 个标签全部回填 `custom` |
| 全量真库集成 | `pytest -m integration -q` | **244 passed**（384.47s，0 failed） |

> 真库环境：PostgreSQL `localhost:15432` + Redis `localhost:16379`。迁移已按纪律先备份、再临时库往返、最后升级共享库。

## 四、DoD

- [x] domain/application/infrastructure/interfaces 四层落地
- [x] 迁移脚本已编写（`2b7c9d1e4f60`，加列 + CHECK）
- [x] 单测覆盖默认值/非法 kind/权限/冲突/幂等
- [x] `openapi.json` 与 `--check` 一致
- [x] `PROGRESS.md`、`api-contract-notes.md`、`README.md`、F 总表同步
- [x] 迁移人工审核 + `up → down → up` 往返（临时库通过）
- [x] 共享库备份 + 升级 head + `alembic check` 零漂移
- [x] 真库定向集成 19 passed + 全量集成 244 passed
- [ ] 未执行 commit/push（按纪律留给用户）
