// Derived documentation artifacts. Run after pnpm --dir frontend install:
// node scripts/render_delivery_diagrams.mjs
import { chromium } from '../frontend/node_modules/@playwright/test/index.mjs'
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const output = new URL('../docs/delivery/figures/', import.meta.url)
await mkdir(output, { recursive: true })
const escape = (value) => value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const box = (x, y, title, subtitle, width = 310) =>
  `<rect x="${x}" y="${y}" width="${width}" height="90" rx="12" fill="#eff6ff" stroke="#2563eb"/><text x="${x + 18}" y="${y + 34}" font-size="21" font-weight="600">${escape(title)}</text><text x="${x + 18}" y="${y + 64}" font-size="16" fill="#475569">${escape(subtitle)}</text>`
const line = (x1, y1, x2, y2, label = '') =>
  `<path d="M${x1},${y1} L${x2},${y2}" fill="none" stroke="#64748b" stroke-width="2" marker-end="url(#arrow)"/><text x="${(x1 + x2) / 2 + 8}" y="${(y1 + y2) / 2 - 10}" font-size="15" fill="#475569">${escape(label)}</text>`
const svg = (title, content) => `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="720" viewBox="0 0 1200 720"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#64748b"/></marker></defs><rect width="1200" height="720" fill="white"/><g font-family="Microsoft YaHei,Arial,sans-serif" fill="#0f172a"><text x="48" y="56" font-size="30" font-weight="600">${title}</text>${content}<text x="48" y="690" font-size="15" fill="#64748b">2026-12-07 · 按当前实现整理；非历史会议/事件风暴现场证据</text></g></svg>`

const diagrams = [
  ['context-map', 'CampusOverflow 限界上下文与接口协作',
    box(445, 100, 'qa', '问答 / 搜索 / 举报 / 悬赏') +
    box(55, 300, 'identity', '认证 / 公开名片 / 展示名') +
    box(445, 300, 'course', '课程 / 选课 / 准入供给') +
    box(835, 300, 'discovery', '通知写入 / 已读状态') +
    box(445, 520, 'reputation', '声誉流水 / 排行榜') +
    line(445, 145, 210, 300, '身份与 mention 解析') +
    line(600, 190, 600, 300, 'CourseAccessReader') +
    line(755, 145, 990, 300, '同事务 NotificationWriter') +
    line(755, 190, 805, 565) + line(805, 565, 755, 565) + '<text x="815" y="490" font-size="16" fill="#475569">Celery 事件载荷</text>' +
    '<text x="55" y="450" font-size="17">五上下文共享 PostgreSQL/Redis 技术设施，</text><text x="55" y="480" font-size="17">跨域不直接引用对方私有仓储或聚合。</text>'],
  ['story-map', 'CampusOverflow 用户故事切片',
    ['E1 身份', 'E2 发现', 'E3 提问', 'E4 回答', 'E5 共建', 'E6 成长'].map((title, index) => {
      const x = 45 + index * 190
      const skeleton = ['注册 / 登录', '列表 / 详情', '发布问题', '发布回答', '投票 / 采纳', '声誉流水'][index]
      const current = ['四角色 / 资料', '搜索 / 多维筛选', '编辑 / 关闭 / 软删', '认证 / 二级回复', '举报 / @ / 悬赏', '徽章 / 周期榜'][index]
      return box(x, 130, title, skeleton, 165) + box(x, 330, '当前增量', current, 165) + line(x + 82, 220, x + 82, 330)
    }).join('') + '<text x="48" y="550" font-size="21">骨架：未注册 → 浏览 → 生产内容 → 协作 → 量化贡献</text><text x="48" y="600" font-size="18">故事 ID 以 docs/sprint/story-map.md 为准；真实访谈校准仍待团队完成。</text>'],
  ['event-flow', '业务写入、通知与异步声誉',
    box(55, 130, '用户请求', '回答 / 评论 / 认证 / 投票 / 采纳') +
    box(445, 130, 'qa 用例', '权限 / 状态 / 业务不变式') +
    box(835, 130, 'PostgreSQL 事务', '业务变化 + discovery 通知') +
    box(835, 370, 'HTTP 成功 / 后台发布', '提交先于响应与实际事件投递') +
    box(445, 370, 'Celery', '投票 / 采纳事件，至少一次消费') +
    box(55, 370, 'reputation', 'source + event_id 幂等记账') +
    line(365, 175, 445, 175) + line(755, 175, 835, 175) + line(990, 220, 990, 370) +
    line(835, 415, 755, 415) + line(445, 415, 365, 415) +
    '<text x="48" y="570" font-size="20">通知与业务同事务；声誉最终一致，重复投递不重复计分。</text><text x="48" y="610" font-size="18">mention 仅在新内容触发；未知、重名、自身跳过；编辑不重发。</text>'],
]
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 720 }, deviceScaleFactor: 1 })
  for (const [name, title, content] of diagrams) {
    const source = svg(title, content)
    await writeFile(new URL(`${name}.svg`, output), source)
    await page.setContent(`<html><body style="margin:0">${source}</body></html>`)
    await page.screenshot({ path: fileURLToPath(new URL(`${name}.png`, output)) })
    await page.pdf({ path: fileURLToPath(new URL(`${name}.pdf`, output)), width: '1200px', height: '720px', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } })
  }
} finally {
  await browser.close()
}
console.log('Rendered 3 diagrams as editable SVG, PNG and PDF')
