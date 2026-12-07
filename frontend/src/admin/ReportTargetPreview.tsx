import { Alert, Space, Tag, Typography } from 'antd'
import { Link } from 'react-router-dom'
import type { ReportResponse } from '../api/types'

export function ReportTargetPreview({ report, compact = false }: { report: ReportResponse; compact?: boolean }) {
  const questionId = report.target_question_id ?? (report.target_type === 'question' ? report.target_id : null)
  const href = questionId
    ? `/questions/${encodeURIComponent(questionId)}${report.target_type === 'answer' ? `#answer-${encodeURIComponent(report.target_id)}` : ''}`
    : null

  return (
    <Space direction="vertical" size="small" style={{ width: '100%', minWidth: 180, overflowWrap: 'anywhere' }}>
      <Space wrap>
        <Tag>{report.target_type === 'question' ? '问题' : '回答'}</Tag>
        {report.target_is_deleted === true ? <Tag color="warning">内容已删除</Tag> : null}
      </Space>
      {report.target_title ? <Typography.Text strong>{report.target_title}</Typography.Text> : null}
      {report.target_body != null ? (
        <Typography.Paragraph
          style={{ whiteSpace: 'pre-wrap', marginBottom: 0 }}
          ellipsis={compact ? { rows: 2 } : false}
        >
          {report.target_body}
        </Typography.Paragraph>
      ) : (
        <Typography.Text type="secondary">暂无正文预览（目标不存在或接口未提供）</Typography.Text>
      )}
      {!compact && report.target_is_deleted === true ? (
        <Alert type="warning" showIcon message="此内容已软删除，公开页面可能不可访问；以上为后台可读取的原文。" />
      ) : null}
      <Typography.Text type="secondary" copyable>
        {report.target_id}
      </Typography.Text>
      {href ? <Link to={href}>{report.target_type === 'question' ? '查看问题' : '查看所属问题'}</Link> : null}
    </Space>
  )
}
