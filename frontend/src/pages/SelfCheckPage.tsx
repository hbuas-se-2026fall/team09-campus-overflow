import { useEffect, useRef, useState } from 'react'
import { Button } from 'antd'
import {
  PlayCircleOutlined,
  DownloadOutlined,
  CheckCircleFilled,
  CloseCircleFilled,
  LoadingOutlined,
  MinusCircleOutlined,
} from '@ant-design/icons'
import { checks, runChecks, type Result } from './selfCheck'
import './SelfCheckPage.css'

const icons = {
  通过: <CheckCircleFilled />,
  失败: <CloseCircleFilled />,
  跳过: <MinusCircleOutlined />,
  检查中: <LoadingOutlined />,
}
export default function SelfCheckPage() {
  const [results, setResults] = useState<Result[]>([])
  const [running, setRunning] = useState(false)
  const [report, setReport] = useState<{ time: string; duration: number }>()
  const current = useRef<AbortController | null>(null)
  useEffect(() => () => current.current?.abort(), [])
  const count = (state: Result['state']) => results.filter((r) => r.state === state).length
  const passed = count('通过')
  const failed = count('失败')
  const skipped = count('跳过')
  const total = checks.length
  const summary = running
    ? '正在检查'
    : !report
      ? '准备就绪'
      : passed === total
        ? '全部通过'
        : failed
          ? '发现异常'
          : '部分跳过'
  async function start() {
    if (current.current) return
    const controller = new AbortController()
    current.current = controller
    setReport(undefined)
    setRunning(true)
    setResults([])
    const begin = performance.now()
    await runChecks(controller.signal, (i, result) =>
      setResults((prev) => {
        const next = [...prev]
        next[i] = result
        return next
      }),
    )
    if (controller.signal.aborted) return
    setReport({ time: new Date().toISOString(), duration: Math.round(performance.now() - begin) })
    setRunning(false)
    current.current = null
  }
  function download() {
    if (!report) return
    const file = {
      site: location.origin,
      completedAt: report.time,
      durationMs: report.duration,
      passed,
      failed,
      skipped,
      checks: checks.map(([name, path], i) => ({ name, path, ...results[i] })),
    }
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' }))
    link.download = 'CampusOverflow-self-check-' + Date.now() + '.json'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }
  return (
    <section className="demo-check">
      <div className="dc-title">
        <div>
          <h1>答辩自检</h1>
          <span>{location.host} · 仅访问公开数据，不写入业务记录</span>
        </div>
        <div className="dc-actions">
          <Button onClick={download} icon={<DownloadOutlined />} disabled={!report}>
            下载报告
          </Button>
          <Button type="primary" loading={running} icon={<PlayCircleOutlined />} onClick={start}>
            {running ? '检查中' : report ? '重新自检' : '一键自检'}
          </Button>
        </div>
      </div>
      <div className="dc-summary" role="status">
        <div>
          <strong>{summary}</strong>
          <small>
            {report
              ? '完成于 ' + new Date(report.time).toLocaleString('zh-CN', { hour12: false })
              : '依次检查网站、接口和业务数据'}
          </small>
        </div>
        <div className="dc-stats">
          <div>
            通过
            <b>
              {passed} / {total}
            </b>
          </div>
          <div>
            失败<b>{failed}</b>
          </div>
          <div>
            跳过<b>{skipped}</b>
          </div>
          <div>
            总耗时<b>{report ? report.duration + ' ms' : '—'}</b>
          </div>
        </div>
      </div>
      <div className="dc-list">
        <div className="dc-row dc-head">
          <span>检查项</span>
          <span>校验内容</span>
          <span>HTTP</span>
          <span>耗时</span>
          <span>结果</span>
        </div>
        {checks.map(([name, path, hint], i) => {
          const r = results[i]
          return (
            <div key={path} className="dc-row">
              <div className="dc-name">
                {name}
                <code>GET {path}</code>
              </div>
              <span className="dc-note">{r?.note ?? hint}</span>
              <span className="dc-http">{r?.code ?? '—'}</span>
              <span>{r?.ms !== undefined ? r.ms + ' ms' : '—'}</span>
              <span className="dc-state" data-state={r?.state}>
                {r ? icons[r.state] : null} {r?.state ?? '待检查'}
              </span>
            </div>
          )
        })}
      </div>
      <p>耗时包含浏览器请求与响应校验，单项超时为 6 秒。结果仅反映本次访问，不包含登录、写入或压力测试。</p>
    </section>
  )
}
