# Frontend delivery implementation plan

> Execution: implement in this session, verify each deliverable, then integrate the authorized frontend branch into main. User request on 2026-12-07 supersedes the previous wait-for-backend merge instruction.

**Goal:** Close the actionable frontend, quality automation and delivery-document gaps in the team lead's 2026-12-06 audit, then merge `feat/frontend-admin` through GitHub.

**Architecture:** Preserve the existing React/Ant Design application, FastAPI contracts and full-stack production Compose. Consume F21/F22 from the current backend without inventing endpoints. Automate evidence collection and keep externally supplied evidence explicitly pending.

**Spec:** Team lead audit supplied in this conversation; latest team main `8844fcf`.

## Constraints and decisions

- Preserve the user's untracked documents and scratch files. Merge latest main into the existing feature branch; no rebase or force push.
- F22 uses GET `/api/v1/tags?kind=course|tech|custom` returning `{tags,items}` and POST `{name,kind}`. Only teacher/ta/admin may create course tags. Retain string tags for question selection.
- F21 mentions are plain text `@展示名`; support notification wording and writing guidance in new questions, answers and comments, without a user-directory API.
- Complete authentic code/configuration/document work. Do not fabricate interviews, teammate reviews, live URLs, screenshots, signatures or personal reflection histories.
- User explicitly authorizes merging. Use PR and normal platform permissions; do not disable branch protection or bypass failed checks.

## Tasks

- [x] 1. Resolve main integration conflicts preserving F18 previews, F21 notifier and full-stack deployment.
- [x] 2. Add typed classified-tag API, browse/filter/create UI with role restrictions, mention text/guidance, unit and browser tests (observe failures before implementing).
- [x] 3. Add unchecked-index type checks, local formatting/staged hooks, HTML/XML/lcov CI artifacts and an opt-in authenticated SonarQube quality gate; validate commands/configuration.
- [x] 4. Update README, debt/evidence/acceptance records and add actionable course delivery materials (risk register, diagrams, demo/defense scripts, Postman collection, Issue templates) supported by repository facts.
- [x] 5. Run frontend static/unit/build/browser checks and backend static/contract/unit checks. Tested against isolated PostgreSQL/Redis and the frontend image. Full Compose smoke was attempted and stopped at an external image pull EOF; see the test record.
- [ ] 6. Review diff, commit/push, create PR, wait for checks, merge if permitted, verify remote main contains frontend changes. Report any platform/human-review block accurately.

## Review focus

Check old tag responses, guest/student/privileged roles, failed create requests, UTF-8 mentions and plain-text rendering, notification navigation, CI secret absence/fork safety, paired image deployment, actual versus historical test evidence. Real four-role acceptance and production deployment need available infrastructure and accounts.
