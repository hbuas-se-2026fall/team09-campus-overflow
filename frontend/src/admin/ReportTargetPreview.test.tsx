import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { ReportResponse } from '../api/types'
import { ReportTargetPreview } from './ReportTargetPreview'

const report = {
  id: 'report-1',
  reporter_id: 'student-1',
  reporter_name: '学生',
  target_type: 'answer',
  target_id: 'answer-1',
  reason: '请审核',
  status: 'pending',
  resolution_action: null,
  resolution_note: null,
  resolved_by: null,
  resolved_by_name: null,
  created_at: '2026-12-03T00:00:00Z',
  resolved_at: null,
} satisfies ReportResponse

function show(extra: Record<string, unknown> = {}, compact = false) {
  return render(
    <MemoryRouter>
      <ReportTargetPreview report={{ ...report, ...extra }} compact={compact} />
    </MemoryRouter>,
  )
}

describe('report target preview', () => {
  it('shows answer text and links to its parent question answer anchor', () => {
    show({
      target_question_id: 'question-1',
      target_title: '软件工程提问',
      target_body: '回答原文',
      target_is_deleted: false,
    })
    expect(screen.getByText('回答原文')).toBeVisible()
    expect(screen.getByText('软件工程提问')).toBeVisible()
    expect(screen.getByRole('link', { name: '查看所属问题' })).toHaveAttribute(
      'href',
      '/questions/question-1#answer-answer-1',
    )
    expect(screen.queryByText('内容已删除')).not.toBeInTheDocument()
  })

  it('keeps deleted target text available and explains the public link may be unavailable', () => {
    show({ target_question_id: 'question-1', target_body: '删除前原文', target_is_deleted: true })
    expect(screen.getByText('删除前原文')).toBeVisible()
    expect(screen.getByText('内容已删除')).toBeVisible()
    expect(screen.getByText(/公开页面可能不可访问/)).toBeVisible()
  })

  it('does not invent a question link or deleted status for missing legacy fields', () => {
    show()
    expect(screen.getByText(/暂无正文预览/)).toBeVisible()
    expect(screen.getByText('answer-1')).toBeVisible()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    expect(screen.queryByText('内容已删除')).not.toBeInTheDocument()
  })

  it('handles all-null fields and keeps a legacy question link', () => {
    show({
      target_type: 'question',
      target_id: 'question-2',
      target_question_id: null,
      target_title: null,
      target_body: null,
      target_is_deleted: null,
    })
    expect(screen.getByText(/暂无正文预览/)).toBeVisible()
    expect(screen.getByRole('link', { name: '查看问题' })).toHaveAttribute('href', '/questions/question-2')
  })

  it('renders HTML as text, including in a compact preview', () => {
    const { container } = show(
      { target_body: '<img src=x onerror=alert(1)>', target_title: '<script>alert(1)</script>' },
      true,
    )
    expect(screen.getByText('<img src=x onerror=alert(1)>')).toBeVisible()
    expect(container.querySelector('img, script')).toBeNull()
  })
})
