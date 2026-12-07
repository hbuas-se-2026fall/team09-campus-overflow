# Frontend Closeout Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline, then a fresh whole-branch review.

**Goal:** 补齐举报预览和前端生产交付，在现有功能分支验证。
**Architecture:** 兼容增量 ReportResponse；复用 F20 网络与安全边界；匹配前后端镜像。
**Tech Stack:** React/TypeScript/Ant Design/Playwright/Docker Compose/GitHub Actions.
**Spec:** `docs/superpowers/specs/2026-12-03-frontend-closeout-design.md`

## Global Constraints

- 不新增 npm 依赖；不改 main；保留未跟踪用户文件；不发布密码。
- 不执行真实服务器部署；不把模拟测试描述为真库验收。

## Review Focus

- 旧接口字段缺失/全部 null：不编造回答所属问题或已删除状态。
- 举报正文含 HTML：显示原文，不能执行脚本。
- 软删后仍可回溯正文：提示页面可能不可访问，不把删除等同于正文丢失。
- 首次部署迁移必须先于业务启动；监控不能经前端暴露。
- 前后端发布相同 SHA，手动发布分支不能部署生产。

### Task 1: Report target preview

**Files:** `frontend/src/api/types.ts`, `frontend/src/admin/ReportTargetPreview.tsx`, `frontend/src/admin/AdminConsole.tsx`, `frontend/e2e/backend-updates.spec.ts`, unit test next to preview.
**Interfaces:** consumes ReportResponse `target_question_id/target_title/target_body/target_is_deleted`; produces pure-text preview and safe question/answer link.

- [x] Add failing unit/E2E tests for answer preview/link, deleted content, missing fields, HTML text.
- [x] Run tests RED; add optional nullable fields, reuse preview in table and modal; add answer anchors.
- [x] Run frontend unit suite and browser tests GREEN.

### Task 2: Full-stack production frontend

**Files:** `deploy/docker-compose.prod.yml`, `frontend/nginx.conf`, `frontend/Dockerfile`, `.dockerignore`, backend-specific ignore, `deploy/.env.prod.example`, `.github/workflows/cd.yml`, deployment docs.
**Interfaces:** frontend upstream `http://api:8000` on campus_edge; frontend HTTP port defaults 8080; migration one-shot completed before api/worker.

- [x] Add semantic compose test (docker compose config JSON) for frontend/network/migration dependency. Run RED.
- [x] Add frontend/migrate, proxy boundaries, matching image publication, full-stack HTTP smoke; run config test GREEN.
- [x] Update startup/rollback and honest remaining acceptance evidence; no fake URL/screenshots.

### Task 3: Regression and handoff

- [x] Run frontend typecheck/lint/unit coverage/build/full Playwright; backend ruff/mypy/nonintegration/contract checks after merges.
- [x] Review whole diff, address important issues with regression tests.
- [ ] Update evidence/progress, preserve unrelated files, commit only scoped changes and push only feature branch if prior user instruction remains applicable.
