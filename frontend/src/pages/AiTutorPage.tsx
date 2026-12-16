import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Input, Typography, type InputRef } from 'antd'
import {
  ArrowUpOutlined,
  BulbOutlined,
  CodeOutlined,
  ReadOutlined,
  PlusOutlined,
  RobotOutlined,
  StopOutlined,
  ArrowRightOutlined,
} from '@ant-design/icons'
import { chatTutor, type Turn } from '../api/aiTutor'
import { useTutorStatus } from '../hooks/useTutorStatus'
import { useAuthStore } from '../stores/authStore'
import './AiTutorPage.css'

const suggestions = [
  { label: '概念讲解', icon: <BulbOutlined />, text: '用选课的例子解释数据库事务的 ACID 特性。' },
  { label: '代码练习', icon: <CodeOutlined />, text: '用 Python 写一个二分查找，并解释边界条件。' },
  { label: '答辩模拟', icon: <ReadOutlined />, text: '请扮演答辩老师，围绕单元测试逐题提问，等我回答再点评。' },
]
type Message = Turn & { error?: string }
export default function AiTutorPage() {
  const userId = useAuthStore((s) => s.user?.id)
  return <Conversation key={userId ?? 'guest'} signedIn={Boolean(userId)} />
}
function Conversation({ signedIn }: { signedIn: boolean }) {
  const { data: enabled, isPending, refetch } = useTutorStatus()
  const [draft, setDraft] = useState('')
  const [turns, setTurns] = useState<Message[]>([])
  const [busy, setBusy] = useState(false)
  const controller = useRef<AbortController | null>(null)
  const input = useRef<InputRef>(null)
  const log = useRef<HTMLDivElement>(null)
  const follow = useRef(true)
  useEffect(() => () => controller.current?.abort(), [])
  useEffect(() => {
    const box = log.current
    if (box && follow.current) box.scrollTop = box.scrollHeight
  }, [turns])
  function fill(value: string) {
    setDraft(value)
    input.current?.focus()
  }
  async function submit() {
    const question = draft.trim()
    if (!enabled || !signedIn || !question || controller.current) return
    const request = new AbortController()
    controller.current = request
    setBusy(true)
    setDraft('')
    follow.current = true
    const previous = turns.slice(-29)
    let answer = ''
    const render = (error?: string) => setTurns([...previous, { question, answer, error }])
    render()
    const timer = setTimeout(() => request.abort('timeout'), 75000)
    try {
      await chatTutor(
        question,
        previous.filter((t) => !t.error && t.answer),
        request.signal,
        (text) => {
          answer += text
          render()
        },
      )
    } catch (err) {
      const message = request.signal.aborted
        ? request.signal.reason === 'timeout'
          ? '等待超时，请重新发送'
          : '已停止生成'
        : err instanceof Error && err.constructor === Error
          ? err.message
          : '连接中断，请稍后再试'
      render(message)
    } finally {
      clearTimeout(timer)
      controller.current = null
      setBusy(false)
    }
  }
  return (
    <section className="tutor-room">
      <header>
        <h1>
          <RobotOutlined /> AI 助教
        </h1>
        <Button
          icon={<PlusOutlined />}
          disabled={busy || (!turns.length && !draft)}
          onClick={() => {
            setTurns([])
            fill('')
          }}
        >
          新对话
        </Button>
      </header>
      {!turns.length ? (
        <div className="tutor-welcome">
          <div className="tutor-orbit">
            <RobotOutlined />
          </div>
          <h2>今天想弄懂什么？</h2>
          <p>从一道题开始，也可以让我陪你练习答辩。</p>
          <div className="tutor-options">
            {suggestions.map((item) => (
              <button type="button" key={item.label} onClick={() => fill(item.text)}>
                <strong>
                  {item.icon} {item.label} <ArrowRightOutlined />
                </strong>
                <span>{item.text}</span>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div
          className="tutor-log"
          ref={log}
          onScroll={(e) => {
            const box = e.currentTarget
            follow.current = box.scrollHeight - box.clientHeight - box.scrollTop < 72
          }}
        >
          {turns.map((t, i) => (
            <article key={i}>
              <div className="tutor-user">{t.question}</div>
              <div className="tutor-reply">
                <RobotOutlined />
                <div>
                  <b>AI 助教</b>
                  {t.answer ? (
                    <Typography.Paragraph copyable={!busy || i !== turns.length - 1}>{t.answer}</Typography.Paragraph>
                  ) : (
                    !t.error && <p role="status">正在思考…</p>
                  )}
                  {t.error && (
                    <div role="alert">
                      {t.error}{' '}
                      <Button type="link" size="small" disabled={busy} onClick={() => fill(t.question)}>
                        重新编辑
                      </Button>
                    </div>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
      <div className="tutor-compose">
        <Input.TextArea
          ref={input}
          value={draft}
          aria-label="输入学习问题"
          maxLength={2000}
          placeholder={turns.length ? '继续追问…' : '输入你的问题，Shift + Enter 换行'}
          autoSize={{ minRows: 2, maxRows: 5 }}
          variant="borderless"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === 'Enter' &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing &&
              window.matchMedia('(pointer:fine)').matches
            ) {
              e.preventDefault()
              void submit()
            }
          }}
        />
        <div>
          <span>{draft.length} / 2000</span>
          {busy ? (
            <Button onClick={() => controller.current?.abort()} icon={<StopOutlined />}>
              停止生成
            </Button>
          ) : isPending ? (
            <span>检查服务中…</span>
          ) : !enabled ? (
            <Button onClick={() => void refetch()}>助教暂不可用 · 重试</Button>
          ) : !signedIn ? (
            <Link className="tutor-signin" to="/login" state={{ from: '/ai-tutor' }}>
              登录后提问 →
            </Link>
          ) : (
            <Button type="primary" disabled={!draft.trim()} icon={<ArrowUpOutlined />} onClick={() => void submit()}>
              发送
            </Button>
          )}
        </div>
      </div>
      <small>发送时会将问题和最近 3 轮对话交给 DeepSeek。请勿输入敏感信息。离开页面后对话清空，答案仅供参考。</small>
    </section>
  )
}
