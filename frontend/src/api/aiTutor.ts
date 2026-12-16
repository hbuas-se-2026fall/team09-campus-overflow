import { useAuthStore } from '../stores/authStore'
import { refreshAccessToken } from './client'

export type Mode = 'answer' | 'summary'
type Append = (text: string) => void

export async function readEvents(body: ReadableStream<Uint8Array>, append: Append) {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) throw new Error('连接中断，请重新生成')
      pending += value
      const lines = pending.split('\n')
      pending = lines.pop() ?? ''
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const event = JSON.parse(line.slice(5))
        if (event.error) throw new Error('模型响应不完整，请稍后重试')
        if (event.done === true) return
        if (typeof event.text === 'string') append(event.text)
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined)
  }
}

export async function askTutor(id: string, mode: Mode, signal: AbortSignal, append: Append) {
  return streamTutor('/api/v1/questions/' + encodeURIComponent(id) + '/ai-' + mode, signal, append)
}

export type Turn = { question: string; answer: string }
export function chatTutor(question: string, history: Turn[], signal: AbortSignal, append: Append) {
  return streamTutor(
    '/api/v1/ai/chat',
    signal,
    append,
    JSON.stringify({
      question,
      history: history
        .slice(-3)
        .map((t) => ({ question: t.question, answer: Array.from(t.answer).slice(0, 1800).join('') })),
    }),
  )
}

async function streamTutor(path: string, signal: AbortSignal, append: Append, body?: string) {
  const send = (token: string) =>
    fetch(path, {
      body,
      method: 'POST',
      signal,
      redirect: 'error',
      headers: {
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        Authorization: 'Bearer ' + token,
        Accept: 'text/event-stream',
      },
    })
  const auth = useAuthStore.getState()
  if (!auth.accessToken) throw new Error('请先登录')
  let response = await send(auth.accessToken)
  if (response.status === 401 && auth.refreshToken && !signal.aborted) {
    const token = await refreshAccessToken().catch(() => {
      throw new Error('登录已过期，请重新登录')
    })
    response = await send(token)
  }
  if (response.status === 429) {
    const seconds = Number(response.headers.get('Retry-After'))
    throw new Error(seconds > 0 ? '额度已用完，约 ' + Math.ceil(seconds / 60) + ' 分钟后重试' : '调用频繁，请稍后重试')
  }
  if (response.status === 409) throw new Error('暂无可总结的回答')
  if (response.status === 401) throw new Error('请重新登录')
  if (!response.ok || !response.body || !response.headers.get('content-type')?.startsWith('text/event-stream'))
    throw new Error('AI 服务暂不可用')
  await readEvents(response.body, append)
}
