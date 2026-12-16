export const checks = [
  ['网站首页', '/', '检查网页标题和应用入口'],
  ['后端健康', '/health', '确认服务返回 ok'],
  ['问题广场', '/api/v1/questions', '检查分页和问题标题'],
  ['问题详情', '/api/v1/questions/{id}', '对照首条问题的标题、回答和评论'],
  ['课程中心', '/api/v1/courses', '检查课程名称和分页'],
  ['标签目录', '/api/v1/tags', '检查标签名称与分类'],
  ['声誉排行', '/api/v1/leaderboard', '检查统计周期和榜单结构'],
] as const
export type Result = { state: '通过' | '失败' | '跳过' | '检查中'; note: string; ms?: number; code?: number }
function requireData(ok: unknown, reason = '响应内容与接口约定不符'): asserts ok {
  if (!ok) throw new Error(reason)
}
function text(value: unknown) {
  return typeof value === 'string' && value.trim().length > 0
}
function list(value: unknown): asserts value is Record<string, unknown>[] {
  requireData(Array.isArray(value) && value.every((item) => item && typeof item === 'object'))
}

export async function runChecks(signal: AbortSignal, update: (index: number, result: Result) => void) {
  let first: { id: string; title: string } | undefined
  for (const [i, [, route]] of checks.entries()) {
    if (signal.aborted) return
    if (i === 3 && !first) {
      update(i, { state: '跳过', note: '列表中没有可核对的问题' })
      continue
    }
    const url = route.replace('{id}', first?.id ?? '')
    update(i, { state: '检查中', note: '正在读取并校验响应…' })
    const start = performance.now()
    const controller = new AbortController()
    const abort = () => controller.abort()
    signal.addEventListener('abort', abort, { once: true })
    const timeout = setTimeout(abort, 6000)
    let code: number | undefined
    let result: Result
    try {
      const response = await fetch(url, {
        signal: controller.signal,
        credentials: 'omit',
        cache: 'no-store',
        redirect: 'error',
      })
      code = response.status
      requireData(code === 200, '服务未返回 HTTP 200')
      let note = ''
      if (i === 0) {
        const html = await response.text()
        requireData(
          html.includes('CampusOverflow') && html.includes('id="root"') && html.includes('type="module"'),
          '未找到网站应用入口',
        )
        note = '首页标题与应用入口正常'
      } else {
        const data = await response.json()
        requireData(data && typeof data === 'object')
        if (i === 1) {
          requireData(data.status === 'ok', '服务健康状态异常')
          note = '服务状态正常 · ok'
        } else if (i === 2 || i === 4) {
          const items: unknown = data.items
          list(items)
          requireData(
            Number.isInteger(data.total) && data.total >= items.length && (items.length > 0 || data.total === 0),
          )
          requireData(items.every((row) => text(row.id) && text(i === 2 ? row.title : row.name)))
          if (i === 2 && items[0]) {
            const { id, title } = items[0]
            requireData(typeof id === 'string' && /^[a-f0-9-]{36}$/i.test(id) && typeof title === 'string')
            first = { id, title }
          }
          note = i === 2 ? '共 ' + data.total + ' 个公开问题' : '共 ' + data.total + ' 门课程'
        } else if (i === 3) {
          requireData(first && data.id === first.id && data.title === first.title, '详情与列表不一致，请重新检查')
          list(data.answers)
          list(data.comments)
          note = '标题一致 · ' + data.answers.length + ' 条回答 · ' + data.comments.length + ' 条问题评论'
        } else if (i === 5) {
          const items: unknown = data.items
          list(items)
          requireData(items.every((row) => text(row.name) && ['course', 'tech', 'custom'].includes(String(row.kind))))
          note = '本次返回 ' + items.length + ' 个标签'
        } else {
          list(data.entries)
          requireData(text(data.period) && text(data.period_start) && text(data.period_end))
          note = '周期有效 · 返回 ' + data.entries.length + ' 条排名'
        }
      }
      result = { state: '通过', note }
    } catch (error) {
      const note = controller.signal.aborted
        ? '请求超过 6 秒'
        : error instanceof SyntaxError
          ? '响应不是有效 JSON'
          : error instanceof TypeError
            ? '无法读取响应，请检查网络'
            : error instanceof Error
              ? error.message
              : '检查失败'
      result = { state: '失败', note }
    } finally {
      clearTimeout(timeout)
      signal.removeEventListener('abort', abort)
    }
    if (signal.aborted) return
    update(i, { ...result, code, ms: Math.round(performance.now() - start) })
  }
}
