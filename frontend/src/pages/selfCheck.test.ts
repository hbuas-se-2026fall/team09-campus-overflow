import { afterEach, expect, it, vi } from 'vitest'
import { runChecks, type Result } from './selfCheck'
const first = { id: '12345678-1234-1234-1234-123456789000', title: 'example' }
const fixtures: Record<string, unknown> = {
  '/health': { status: 'ok' },
  '/api/v1/questions': { items: [first], total: 1 },
  ['/api/v1/questions/' + first.id]: { ...first, answers: [], comments: [] },
  '/api/v1/courses': { items: [], total: 0 },
  '/api/v1/tags': { items: [{ name: 'demo', kind: 'tech' }] },
  '/api/v1/leaderboard': { period: 'week', period_start: '2026-12-14', period_end: '2026-12-21', entries: [] },
}
afterEach(() => vi.unstubAllGlobals())
async function execute(overrides: Record<string, unknown> = {}) {
  const data = { ...fixtures, ...overrides }
  const fetcher = vi.fn(async (url: string, options: RequestInit) => {
    expect(options.credentials).toBe('omit')
    expect(options.method ?? 'GET').toBe('GET')
    if (url === '/')
      return new Response('<title>CampusOverflow</title><div id="root"></div><script type="module"></script>')
    return data[url] === null ? new Response('unavailable', { status: 503 }) : Response.json(data[url])
  })
  vi.stubGlobal('fetch', fetcher)
  const results: Result[] = []
  await runChecks(new AbortController().signal, (i, r) => {
    results[i] = r
  })
  return { results, fetcher }
}
it('checks seven public resources without credentials', async () => {
  const { results } = await execute()
  expect(results).toHaveLength(7)
  expect(results.every((r) => r.state === '通过' && r.code === 200)).toBe(true)
})
it('skips detail on an empty page and continues after an HTTP error', async () => {
  const { results, fetcher } = await execute({ '/health': null, '/api/v1/questions': { items: [], total: 0 } })
  expect(results[1]).toMatchObject({ state: '失败', code: 503 })
  expect(results[3]?.state).toBe('跳过')
  expect(results[6]?.state).toBe('通过')
  expect(fetcher).toHaveBeenCalledTimes(6)
})
it('rejects a mismatched detail and malformed tags despite HTTP 200', async () => {
  const { results } = await execute({
    ['/api/v1/questions/' + first.id]: { ...first, title: 'changed', answers: [], comments: [] },
    '/api/v1/tags': { items: [{}] },
  })
  expect(results.filter((r) => r.state === '失败')).toHaveLength(2)
})
