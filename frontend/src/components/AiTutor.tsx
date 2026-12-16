import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button, Typography, Space, Tag } from 'antd'
import { BulbOutlined, ReadOutlined, RobotOutlined, StopOutlined } from '@ant-design/icons'
import { Link } from 'react-router-dom'
import { askTutor, type Mode } from '../api/aiTutor'
import './AiTutor.css'

export function AiTutor({ id, answers, signedIn }: { id: string; answers: number; signedIn: boolean }) {
  const { data: enabled } = useQuery({
    queryKey: ['ai-tutor-available'],
    staleTime: 60000,
    retry: false,
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/v1/ai/status', { credentials: 'omit', signal })
      return response.ok && (await response.json()).enabled === true
    },
  })
  const [mode, setMode] = useState<Mode>()
  const [content, setContent] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])
  if (!enabled) return null

  const start = async (selected: Mode) => {
    if (active.current) return
    const request = new AbortController()
    active.current = request
    setBusy(true)
    setMode(selected)
    setError('')
    setContent('')
    const timer = setTimeout(() => request.abort('timeout'), 75000)
    const append = (value: string) => {
      if (!request.signal.aborted) setContent((old) => old + value)
    }
    try {
      await askTutor(id, selected, request.signal, append)
    } catch (e) {
      if (!request.signal.aborted)
        setError(e instanceof Error && e.constructor === Error ? e.message : '连接失败，请稍后重试')
    } finally {
      clearTimeout(timer)
      if (request.signal.aborted) setError(request.signal.reason === 'timeout' ? '请求超时' : '已停止，当前内容不完整')
      setBusy(false)
      active.current = null
    }
  }
  return (
    <section className="ai-tutor" aria-label="AI 助教">
      <div className="ai-heading">
        <RobotOutlined /> AI 助教 <Tag color="blue">仅供参考</Tag>
      </div>
      <div className="ai-info">
        点击后，系统会将题目发给 DeepSeek。总结还会发送前 8 条回答。请勿提交敏感内容，生成结果仅在当前页面显示。
      </div>
      {signedIn ? (
        <Space wrap>
          <Button type="primary" icon={<BulbOutlined />} disabled={busy} onClick={() => start('answer')}>
            讲解问题
          </Button>
          <Button icon={<ReadOutlined />} disabled={busy || !answers} onClick={() => start('summary')}>
            {!answers ? '暂无回答可总结' : '总结回答'}
          </Button>
          {busy && (
            <Button type="text" icon={<StopOutlined />} onClick={() => active.current?.abort()}>
              停止
            </Button>
          )}
        </Space>
      ) : (
        <Link to="/login">登录后使用 AI 助教 →</Link>
      )}
      {mode && (
        <div className="ai-result">
          <strong>{mode === 'answer' ? '解题思路' : '回答摘要'}</strong>
          {content && (
            <Typography.Paragraph copyable={!busy} className="ai-text">
              {content}
            </Typography.Paragraph>
          )}
          <div role="status">
            {error ? (
              <span className="ai-warning">{error}</span>
            ) : busy ? (
              '正在生成…'
            ) : (
              '请结合课程资料和教师认证回答核对。'
            )}
          </div>
        </div>
      )}
    </section>
  )
}
