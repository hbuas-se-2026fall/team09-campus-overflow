# 前端部署与验证

本文覆盖 CampusOverflow 前端静态包的本地构建、容器运行和 CI 验证。前端服务只负责 React 静态资源与 `/api/` 反向代理；后端仍由团队的 FastAPI 服务提供。

## 本地质量门禁

在仓库根目录执行：

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm run typecheck
pnpm run lint
pnpm run test:coverage
pnpm run build
pnpm exec playwright install chromium
pnpm run test:e2e
```

浏览器 E2E 使用 Playwright mock API，不依赖 PostgreSQL、Redis 或外部网络。本机若无法下载 Playwright Chromium，但已安装 Google Chrome，可设置 `PLAYWRIGHT_CHANNEL=chrome` 运行浏览器测试；CI 仍使用其安装的 Chromium。覆盖率门禁针对 API 客户端和注册校验模块执行，其他页面、hooks 和 store 不计入当前覆盖率数字，低于配置阈值时命令失败。

## Docker 运行

直接构建并启动前端：

```powershell
docker build -f frontend/Dockerfile -t campusoverflow-frontend .
docker run --rm -p 8080:80 `
  --add-host host.docker.internal:host-gateway `
  -e API_UPSTREAM=http://host.docker.internal:8123 `
  campusoverflow-frontend
```

验证静态服务和 SPA 回退：

```powershell
curl http://127.0.0.1:8080/healthz
curl http://127.0.0.1:8080/questions
```

第一个请求应返回 `ok`，第二个请求应返回包含前端根节点的 `index.html`。`API_UPSTREAM` 是 **Nginx 容器访问后端**的地址，不是浏览器地址；浏览器统一请求同源 `/api/`。生产 Compose 中它是 `http://api:8000`，独立容器模式才使用宿主机地址。

Compose 会保留现有 PostgreSQL、Redis 服务并额外启动前端：

```powershell
$env:API_UPSTREAM = 'http://host.docker.internal:8123'
docker compose up --build frontend
```

前端暴露在 `http://127.0.0.1:8080`。Compose 的健康检查只检查 `/healthz`，不会因为后端尚未启动而误报静态服务故障。

## CI 检查

GitHub Actions 的前端作业依次执行严格 TypeScript、Oxlint、Vitest 覆盖率、Playwright Chromium E2E 和生产构建；独立容器作业构建镜像并检查 `/healthz` 与 `/questions` 的 SPA 回退。

以下内容必须使用真实团队或部署平台证据补充，不能由本地前端提交伪造：线上访问地址、每位成员的代码评审次数、SonarQube/JaCoCo/Checkstyle 报告、生产监控结果，以及依赖真实后端的联调截图。

## 整栈生产启动（F20 + 前端）

根 `docker-compose.yml` 是本地开发配置；生产使用 `deploy/docker-compose.prod.yml`，包含 7 个常驻服务和一次性迁移服务：frontend、api、worker、db、redis、prometheus、grafana、migrate。

1. 从 `deploy/.env.prod.example` 复制本地私有 `deploy/.env.prod`，替换所有占位密钥；它已加入 gitignore。不要将密码贴到 Issue。
2. 在仓库根目录执行：

```powershell
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml config --quiet
docker compose --env-file deploy/.env.prod -f deploy/docker-compose.prod.yml up -d --build --wait --wait-timeout 120
.venv/Scripts/python.exe scripts/smoke_frontend.py http://127.0.0.1:8080
```

`migrate` 在数据库健康后执行 `alembic upgrade head`；API/worker 等待成功退出后启动。默认前端仅绑定 `127.0.0.1:8080`，正式公网访问由环境负责人设置 HTTPS 网关和域名；不能把本地地址当线上 URL。Nginx `/healthz` 为静态探活，`/health` 检查后端，`/metrics` 返回 404，只有 `/api/` 反代业务接口。监控端口保持回环，不直接公开。

CD 的 PR 阶段构建前后端镜像并执行真实整栈 HTTP 冒烟；推送 main/版本 tag 或在 main 手动运行时发布两套 GHCR 镜像，标签使用同一完整提交 SHA。真正 SSH 部署仍需仓库负责人配置 `DEPLOY_ENABLED`、`DEPLOY_APP_DIR`、`DEPLOY_HOST/USER/SSH_KEY`，为 `production` environment 设置审批。功能分支手动触发只做构建检查，不部署。服务器首次安装、仓库 remote origin 指向团队库、GHCR 私有镜像读权限和 HTTPS 证书需先人工准备；自动升级只适用于已有运行环境。升级成功后把成对镜像版本写回服务器私有配置，回滚也必须成对选择并审查数据库兼容性。

本轮只完成本地代码/配置校验，Docker Engine 不可用时不声称容器或线上部署通过；真实账号走查、线上 URL、CI/CD 运行记录及监控截图仍需补齐。
