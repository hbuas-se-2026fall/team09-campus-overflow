# SDD ledger — plan: docs/superpowers/plans/2026-12-03-frontend-closeout.md

- Execution: inline; scope and execution authorized by user “继续啊”. Keep existing feature checkout rather than create a new worktree, preserving prior user branch choice.
- Pre-flight: Task 1 consumes F18 preview fields; Task 2 consumes F20 api:8000/campus_edge. No shared application interfaces; regression task consumes both.
- Synchronization: main d0f5066, F18 c2917da, F20 e197baf merged only into feat/frontend-admin. Preserved both progress entries; resolved root dockerignore to permit frontend sources.
- Task 1 RED: new preview component missing; GREEN: five unit tests pass. Full suite/E2E pending.
- Task 2 RED: Compose semantic tests fail on missing frontend and migrate. GREEN: both pass after implementation. Container engine unavailable; HTTP and config tests are not container evidence.
- Ruling: Add a one-shot migrate service so api/worker cannot start before migrations — fresh deployment otherwise exposes unmigrated routes; verify against resolved Compose dependencies.
- Ruling: No production deployment or main merge; only feature branch changes. Mention/taxonomy remain backend/team work pending an agreed contract.
- Independent review: one Important issue, report hash links did not scroll after async detail loading. Browser regression reproduced viewport ratio 0; added hash effect keyed to loaded question ID. No other Important/Critical issue identified.
- Task 2: semantic Compose checks and local HTTP smoke tests pass (12 deployment tests including inherited tests). YAML parses; live Docker image build/stack remains unavailable.
- Initial full regression: frontend 50 unit tests pass, max JS chunk 289.07 kB; backend 517 nonintegration tests pass, coverage 84.64%, domain 94%, ruff/mypy/OpenAPI pass. Final browser/scroll regression pending.
- Final review: independent read-only reviewer found only hash scrolling; fixed with observed RED (viewport ratio 0) to GREEN, both navigation and reload.
- Task 1: complete — final frontend 50/50 unit tests; Playwright 49 passed / 5 expected environment skips, 54 total, includes answer scroll in both projects.
- Task 2: complete within local code scope — 12 deployment tests, YAML parse and six Bash syntax checks pass; Docker live validation remains explicitly not done.
- Task 3: complete verification — lint/typecheck/build green; max JS 289.07 kB; backend 517 passed, 84.64% total, 94% domain. Docs aligned; commit/push feature branch only per user's existing direction.
- Deferred hardening: wider nested-secret patterns, deployment concurrency and automated rollback; no concrete new failure found by review. They remain production readiness checks for the environment owner.
