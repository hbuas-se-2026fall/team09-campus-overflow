import { useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Card, Form, Input, Space, Typography } from 'antd'
import { isAxiosError } from 'axios'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { authApi } from '../api/auth'
import { getApiErrorMessage } from '../api/errors'
import { useAuthStore } from '../stores/authStore'
import { isStrongPassword } from './registerValidation'

const RESEND_COOLDOWN_SECONDS = 60

type ResetValues = {
  email: string
  code: string
  newPassword: string
  confirmPassword: string
}

function getResetError(error: unknown, fallback: string) {
  const status = isAxiosError(error) ? error.response?.status : undefined
  return status === 404 || status === 503 ? '密码重置服务暂不可用，请稍后再试' : getApiErrorMessage(error, fallback)
}

export function ForgotPasswordPage() {
  const [form] = Form.useForm<ResetValues>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [pending, setPending] = useState<'send' | 'reset' | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'info' | 'error'; message: string } | null>(null)
  const currentEmail = Form.useWatch('email', form)?.trim() ?? ''
  const [deadlines, setDeadlines] = useState<Record<string, number>>({})
  const [now, setNow] = useState(Date.now)
  const secondsLeft = Math.max(0, Math.ceil(((deadlines[currentEmail] ?? 0) - now) / 1000))
  const isCoolingDown = secondsLeft > 0

  useEffect(() => {
    if (!isCoolingDown) return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [isCoolingDown])

  const startCooldown = () => {
    const sentAt = Date.now()
    setNow(sentAt)
    setDeadlines((current) => ({ ...current, [currentEmail]: sentAt + RESEND_COOLDOWN_SECONDS * 1000 }))
  }

  const sendCode = async () => {
    if (pending || isCoolingDown) return
    setPending('send')
    try {
      const values = await form.validateFields(['email']).catch(() => null)
      if (!values) return
      setFeedback(null)
      await authApi.sendPasswordReset(values.email.trim())
      startCooldown()
      form.setFieldsValue({ code: '' })
      setFeedback({ type: 'info', message: '若该邮箱已绑定账号，你将收到一封重置邮件。验证码 15 分钟内有效。' })
    } catch (error) {
      if (isAxiosError(error) && error.response?.status === 429) startCooldown()
      setFeedback({ type: 'error', message: getResetError(error, '暂时无法发送验证码，请稍后再试') })
    } finally {
      setPending(null)
    }
  }

  const resetPassword = async ({ email, code, newPassword }: ResetValues) => {
    if (pending) return
    setPending('reset')
    setFeedback(null)
    try {
      await authApi.confirmPasswordReset({ email: email.trim(), code, new_password: newPassword })
      useAuthStore.getState().logout()
      queryClient.clear()
      navigate('/login', { replace: true, state: { passwordReset: true } })
    } catch (error) {
      setFeedback({ type: 'error', message: getResetError(error, '密码重置失败，请稍后再试') })
    } finally {
      setPending(null)
    }
  }

  return (
    <main className="auth-page password-reset-page">
      <Card className="auth-card" variant="borderless">
        <div className="auth-heading">
          <span className="brand-mark brand-mark-large">C</span>
          <Typography.Title level={2}>重置密码</Typography.Title>
        </div>
        {feedback ? <Alert className="demo-alert" message={feedback.message} type={feedback.type} showIcon /> : null}
        <Form<ResetValues>
          name="password-reset"
          form={form}
          layout="vertical"
          size="large"
          requiredMark={false}
          disabled={pending !== null}
          onValuesChange={(changed: Partial<ResetValues>) => {
            if (changed.email === undefined || changed.email.trim() === currentEmail) return
            setNow(Date.now())
            setFeedback(null)
            if (form.getFieldValue('code')) form.setFieldsValue({ code: '' })
          }}
          onFinish={resetPassword}
        >
          <Form.Item
            label="邮箱"
            name="email"
            rules={[
              {
                required: true,
                type: 'email',
                transform: (value?: string) => value?.trim(),
                message: '请输入有效的注册邮箱',
              },
            ]}
          >
            <Input type="email" autoComplete="email" placeholder="注册时使用的邮箱" maxLength={255} />
          </Form.Item>
          <Form.Item label="邮箱验证码" htmlFor="password-reset_code">
            <Space.Compact block>
              <Form.Item
                name="code"
                noStyle
                rules={[{ required: true, pattern: /^[0-9]{6}$/, message: '请输入 6 位数字验证码' }]}
              >
                <Input inputMode="numeric" autoComplete="one-time-code" placeholder="6 位数字" maxLength={6} />
              </Form.Item>
              <Button
                className="auth-code-button"
                loading={pending === 'send'}
                disabled={isCoolingDown || pending === 'reset'}
                onClick={() => void sendCode()}
              >
                {isCoolingDown ? `${secondsLeft} 秒后可重发` : '发送验证码'}
              </Button>
            </Space.Compact>
          </Form.Item>
          <Form.Item
            label="新密码"
            name="newPassword"
            rules={[
              { required: true, message: '请输入新密码' },
              {
                validator: (_, value?: string) =>
                  !value || isStrongPassword(value)
                    ? Promise.resolve()
                    : Promise.reject(new Error('密码至少 8 位且需同时包含字母和数字')),
              },
            ]}
          >
            <Input.Password autoComplete="new-password" maxLength={128} placeholder="至少 8 位，包含字母和数字" />
          </Form.Item>
          <Form.Item
            label="确认新密码"
            name="confirmPassword"
            dependencies={['newPassword']}
            rules={[
              { required: true, message: '请再次输入新密码' },
              ({ getFieldValue }) => ({
                validator: (_, value?: string) =>
                  !value || value === getFieldValue('newPassword')
                    ? Promise.resolve()
                    : Promise.reject(new Error('两次输入的新密码不一致')),
              }),
            ]}
          >
            <Input.Password autoComplete="new-password" maxLength={128} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={pending === 'reset'}>
            重置密码
          </Button>
        </Form>
        <Typography.Paragraph className="auth-switch" type="secondary">
          <Link to="/login">返回登录</Link>
        </Typography.Paragraph>
      </Card>
    </main>
  )
}
