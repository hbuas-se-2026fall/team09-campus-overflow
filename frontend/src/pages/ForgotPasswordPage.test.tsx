import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, type AxiosAdapter } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { apiClient } from '../api/client'
import { useAuthStore } from '../stores/authStore'

const email = 'student@campus.edu.cn'
const password = 'NewPassword123'
const adapter = vi.fn<AxiosAdapter>()
const originalAdapter = apiClient.defaults.adapter
const routeWait = { timeout: 10_000 }

function respond(status: number, data?: { detail: string }) {
  adapter.mockImplementationOnce(async (config) => {
    const response = { status, data, statusText: '', headers: {}, config }
    if (status >= 400) throw new AxiosError('Request failed', AxiosError.ERR_BAD_REQUEST, config, undefined, response)
    return response
  })
}

async function renderResetPage(path = '/forgot-password') {
  window.history.replaceState(null, '', path)
  const user = userEvent.setup()
  render(<App />)
  if (path === '/login') await user.click(await screen.findByRole('link', { name: /忘记密码/ }, routeWait))
  await screen.findByRole('heading', { name: '重置密码' }, routeWait)
  return user
}

function fillResetForm(code: string, confirmation = password) {
  fireEvent.change(screen.getByLabelText('邮箱'), { target: { value: email } })
  fireEvent.change(screen.getByLabelText('邮箱验证码'), { target: { value: code } })
  fireEvent.change(screen.getByLabelText('新密码', { exact: true }), { target: { value: password } })
  fireEvent.change(screen.getByLabelText('确认新密码'), { target: { value: confirmation } })
}

describe('忘记密码', () => {
  beforeEach(() => {
    useAuthStore.getState().logout()
    adapter.mockReset()
    apiClient.defaults.adapter = adapter
  })

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter
    useAuthStore.getState().logout()
  })

  it('从登录入口匿名发码，提交正确字段并在重置后返回登录', async () => {
    respond(204)
    respond(204)
    useAuthStore.getState().setTokens({
      access_token: 'previous-access',
      refresh_token: 'previous-refresh',
      token_type: 'bearer',
      expires_in: 900,
    })

    const user = await renderResetPage('/login')
    fireEvent.change(screen.getByLabelText('邮箱'), { target: { value: email } })
    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByText(/若该邮箱已绑定账号.*15 分钟/)).toBeVisible()
    expect(screen.getByRole('button', { name: /秒后可重发/ })).toBeDisabled()

    fillResetForm('012345')
    await user.click(screen.getByRole('button', { name: '重置密码' }))
    expect(await screen.findByText('密码已重置，请使用新密码登录', {}, routeWait)).toBeVisible()
    expect(window.location.pathname).toBe('/login')
    expect(useAuthStore.getState().accessToken).toBeNull()
    expect(
      adapter.mock.calls.map(([config]) => ({
        url: config.url,
        method: config.method,
        body: JSON.parse(config.data as string),
        authorization: config.headers.has('Authorization'),
      })),
    ).toEqual([
      { url: '/v1/auth/password-reset/send', method: 'post', body: { email }, authorization: false },
      {
        url: '/v1/auth/password-reset/confirm',
        method: 'post',
        body: { email, code: '012345', new_password: password },
        authorization: false,
      },
    ])
  })

  it('更正邮箱时清除旧验证码和提示，两个邮箱分别计算重发时间', async () => {
    respond(204)
    respond(204)
    const user = await renderResetPage()
    const address = screen.getByLabelText('邮箱')
    const code = screen.getByLabelText('邮箱验证码')
    fireEvent.change(address, { target: { value: email } })
    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByRole('button', { name: /秒后可重发/ })).toBeDisabled()
    fireEvent.change(code, { target: { value: '012345' } })

    fireEvent.change(address, { target: { value: 'other@campus.edu.cn' } })
    expect(code).toHaveValue('')
    expect(screen.queryByText(/若该邮箱已绑定账号/)).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByRole('button', { name: /秒后可重发/ })).toBeDisabled()
    fireEvent.change(address, { target: { value: email } })
    expect(screen.getByRole('button', { name: /秒后可重发/ })).toBeDisabled()
  })

  it('仅在成功发出新验证码后清空原先填入的验证码', async () => {
    respond(404, { detail: 'Not Found' })
    respond(204)
    const user = await renderResetPage()
    fillResetForm('012345')
    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByText(/密码重置服务暂不可用/)).toBeVisible()
    expect(screen.getByLabelText('邮箱验证码')).toHaveValue('012345')

    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByRole('button', { name: /秒后可重发/ })).toBeDisabled()
    expect(screen.getByLabelText('邮箱验证码')).toHaveValue('')
    expect(screen.getByLabelText('新密码', { exact: true })).toHaveValue(password)
  })

  it('在验证码或确认密码无效时不发送重置请求', async () => {
    const user = await renderResetPage()
    fillResetForm('A12345', 'WrongPassword123')
    await user.click(screen.getByRole('button', { name: '重置密码' }))

    expect(await screen.findByText('请输入 6 位数字验证码')).toBeVisible()
    expect(await screen.findByText('两次输入的新密码不一致')).toBeVisible()
    expect(adapter).not.toHaveBeenCalled()
  })

  it('可以用已收到的验证码重置，验证码被拒绝时保留输入', async () => {
    respond(400, { detail: '验证码无效或已过期' })
    const user = await renderResetPage()
    fillResetForm('012345')
    await user.click(screen.getByRole('button', { name: '重置密码' }))

    expect(await screen.findByText('验证码无效或已过期')).toBeVisible()
    expect(screen.getByLabelText('邮箱验证码')).toHaveValue('012345')
    expect(screen.getByRole('button', { name: '重置密码' })).toBeEnabled()
    expect(window.location.pathname).toBe('/forgot-password')
    expect(adapter).toHaveBeenCalledTimes(1)
  })

  it('发码服务不可用时允许重试，遇到限流后限制重复发送', async () => {
    respond(503, { detail: 'SMTP not configured' })
    respond(429, { detail: '发送过于频繁，请 60 秒后再试' })
    const user = await renderResetPage()
    fireEvent.change(screen.getByLabelText('邮箱'), { target: { value: email } })
    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByText('密码重置服务暂不可用，请稍后再试')).toBeVisible()

    await user.click(screen.getByRole('button', { name: '发送验证码' }))
    expect(await screen.findByText('发送过于频繁，请 60 秒后再试')).toBeVisible()
    expect(screen.getByRole('button', { name: /秒后可重发/ })).toBeDisabled()
  })
})
