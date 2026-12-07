import { PlusOutlined, TagOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Empty, Form, Input, Modal, Select, Skeleton, Space, Tag, Typography } from 'antd'
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { getApiErrorMessage } from '../api/errors'
import { questionsApi } from '../api/questions'
import type { TagKind } from '../api/types'
import { useTagCatalog } from '../hooks/useQuestions'
import { useAuthStore } from '../stores/authStore'

const kinds = [
  { value: 'course', label: '课程标签', color: 'green' },
  { value: 'tech', label: '技术标签', color: 'blue' },
  { value: 'custom', label: '自定义标签', color: 'purple' },
] satisfies { value: TagKind; label: string; color: string }[]

type CreateTagValues = { name: string; kind: TagKind }

export function TagsPage() {
  const client = useQueryClient()
  const user = useAuthStore((state) => state.user)
  const [kind, setKind] = useState<TagKind>()
  const [isOpen, setIsOpen] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [form] = Form.useForm<CreateTagValues>()
  const { data, isLoading, isError } = useTagCatalog(kind)
  const canCreateCourse = user?.role === 'teacher' || user?.role === 'ta' || user?.role === 'admin'

  const create = async (values: CreateTagValues) => {
    setErrorMessage(null)
    setIsSaving(true)
    try {
      const tag = await questionsApi.createTag({ name: values.name.trim(), kind: values.kind })
      await client.invalidateQueries({ queryKey: ['tags'] })
      setKind(undefined)
      setSuccessMessage(`标签「${tag.name}」已保存`)
      setIsOpen(false)
      form.resetFields()
    } catch (error) {
      setErrorMessage(getApiErrorMessage(error, '创建标签失败，请稍后重试'))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="page-stack">
      <section className="page-intro">
        <div>
          <Typography.Text className="eyebrow">COMMUNITY TAGS</Typography.Text>
          <Typography.Title level={1}>标签目录</Typography.Title>
          <Typography.Paragraph type="secondary">
            按课程、技术与自定义分类浏览社区标签。课程关联请在提问时单独选择。
          </Typography.Paragraph>
        </div>
        {user ? (
          <Button
            aria-label="创建标签"
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              setErrorMessage(null)
              setSuccessMessage(null)
              setIsOpen(true)
            }}
          >
            创建标签
          </Button>
        ) : (
          <Link to="/login">登录后创建标签</Link>
        )}
      </section>
      {successMessage ? <Alert type="success" showIcon message={successMessage} /> : null}
      <Card variant="borderless">
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
          <Select
            aria-label="标签分类筛选"
            style={{ minWidth: 160 }}
            value={kind ?? 'all'}
            options={[{ value: 'all', label: '全部分类' }, ...kinds]}
            onChange={(value: TagKind | 'all') => setKind(value === 'all' ? undefined : value)}
          />
          {isLoading ? (
            <Skeleton active paragraph={{ rows: 3 }} />
          ) : isError ? (
            <Empty description="暂时无法加载标签" />
          ) : data?.items.length ? (
            <Space wrap size={[12, 12]}>
              {data.items.map((tag) => {
                const category = kinds.find((item) => item.value === tag.kind)
                return (
                  <Space key={tag.id} size={4}>
                    <Tag icon={<TagOutlined />} color={category?.color}>
                      {tag.name}
                    </Tag>
                    <Typography.Text type="secondary">{category?.label ?? '未分类'}</Typography.Text>
                  </Space>
                )
              })}
            </Space>
          ) : (
            <Empty description="还没有标签" />
          )}
        </Space>
      </Card>
      <Modal
        title="创建标签"
        open={isOpen}
        footer={null}
        onCancel={() => {
          if (!isSaving) setIsOpen(false)
        }}
        closable={!isSaving}
        maskClosable={!isSaving}
      >
        {errorMessage ? <Alert type="error" showIcon message={errorMessage} /> : null}
        <Form
          form={form}
          layout="vertical"
          initialValues={{ kind: 'custom' }}
          onFinish={(values: CreateTagValues) => void create(values)}
        >
          <Form.Item
            name="name"
            label="标签名称"
            normalize={(value: string) => value.trimStart()}
            rules={[
              { required: true, whitespace: true, message: '请输入标签名称' },
              { pattern: /^[\p{L}\p{N} _-]+$/u, message: '只允许中文、英文、数字、空格、短横线和下划线' },
            ]}
          >
            <Input aria-label="标签名称" maxLength={50} showCount placeholder="例如：软件工程、React" />
          </Form.Item>
          <Form.Item
            name="kind"
            label="标签分类"
            extra="课程标签由教师、助教或管理员创建。"
            rules={[{ required: true }]}
          >
            <Select
              aria-label="标签分类"
              options={kinds.filter((item) => canCreateCourse || item.value !== 'course')}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={isSaving}>
            确认创建
          </Button>
        </Form>
      </Modal>
    </div>
  )
}
