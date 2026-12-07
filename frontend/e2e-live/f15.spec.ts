import { randomUUID } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'

// Opt-in only: run against a disposable DB. Never point this suite at production.
test('真实后端：四角色认证、刷新、管理员入口及 F21/F22', async ({ page, playwright }) => {
  test.skip(!process.env.LIVE_ADMIN_PASSWORD || !process.env.LIVE_ADMIN_IDENTIFIER, '需私密环境变量和隔离测试库')
  const api = await playwright.request.newContext({ baseURL: process.env.LIVE_API_URL ?? 'http://127.0.0.1:28123' })
  const suffix = randomUUID().replaceAll('-', '').slice(0, 10)
  const password = `Test9-${randomUUID()}`
  const login = async (identifier: string, secret = password) => {
    const response = await api.post('/api/v1/auth/login', { data: { identifier, password: secret } })
    expect(response.status()).toBe(200)
    return response.json() as Promise<{ access_token: string }>
  }
  const adminIdentifier = process.env.LIVE_ADMIN_IDENTIFIER!
  const adminPassword = process.env.LIVE_ADMIN_PASSWORD!
  const admin = await login(adminIdentifier, adminPassword)
  const headers = (token: string) => ({ Authorization: `Bearer ${token}` })
  const createUser = async (index: number, role: 'student' | 'teacher') => {
    const identifier =
      role === 'teacher' ? `T${String(Date.now()).slice(-6)}${index}` : `2026${String(Date.now()).slice(-7)}${index}`
    const response = await api.post('/api/v1/auth/register', {
      data: {
        role,
        email: `live-${suffix}-${index}@example.edu.cn`,
        password,
        ...(role === 'teacher' ? { staff_id: identifier } : { student_id: identifier }),
      },
    })
    expect(response.status()).toBe(201)
    const token = await login(identifier)
    const me = await api.get('/api/v1/auth/me', { headers: headers(token.access_token) })
    const user = (await me.json()) as { id: string }
    return { identifier, token: token.access_token, id: user.id }
  }
  const owner = await createUser(1, 'student')
  const author = await createUser(2, 'student')
  const teacher = await createUser(3, 'teacher')
  const ta = await createUser(4, 'student')
  expect(
    (
      await api.patch(`/api/v1/admin/users/${ta.id}/role`, {
        headers: headers(admin.access_token),
        data: { role: 'ta' },
      })
    ).status(),
  ).toBe(200)
  const nickname = `同学${suffix}`
  expect(
    (await api.patch('/api/v1/auth/me/profile', { headers: headers(owner.token), data: { nickname } })).status(),
  ).toBe(200)
  const questionResponse = await api.post('/api/v1/questions', {
    headers: headers(owner.token),
    data: { title: `真实联调验证问题 ${suffix}`, body: '用于四角色权限、认证持久化与站内提醒的隔离测试内容。' },
  })
  expect(questionResponse.status()).toBe(201)
  const question = (await questionResponse.json()) as { id: string }
  const answerResponse = await api.post(`/api/v1/questions/${question.id}/answers`, {
    headers: headers(author.token),
    data: { body: `这是参与联调的回答。 @${nickname} 请查看。` },
  })
  expect(answerResponse.status()).toBe(201)
  const answer = (await answerResponse.json()) as { id: string }
  const signIn = async (target: Page, identifier: string, secret = password) => {
    await target.goto('/login')
    await target.getByRole('textbox', { name: '学号 / 工号' }).fill(identifier)
    await target.getByLabel('密码', { exact: true }).fill(secret)
    await target.getByRole('button', { name: /登录$/ }).click()
    await expect(target).toHaveURL(/\/questions$/)
    await target.goto(`/questions/${question.id}`)
    await expect(target.getByRole('heading', { name: `真实联调验证问题 ${suffix}` })).toBeVisible()
  }
  const cleanSignIn = async (identifier: string, secret = password) => {
    await page.goto('/login')
    await page.evaluate(() => localStorage.clear())
    await page.reload()
    await signIn(page, identifier, secret)
  }
  try {
    await signIn(page, owner.identifier)
    await expect(page.getByRole('button', { name: /认证回答$/ })).toHaveCount(0)
    expect((await api.post(`/api/v1/answers/${answer.id}/verify`, { headers: headers(owner.token) })).status()).toBe(
      403,
    )
    await cleanSignIn(teacher.identifier)
    await page.getByRole('button', { name: /认证回答$/ }).click()
    await page.getByRole('button', { name: /^确\s*认$/ }).click()
    await expect(page.getByText('教职认证', { exact: true })).toBeVisible()
    await page.reload()
    await expect(page.getByText('教职认证', { exact: true })).toBeVisible()
    await cleanSignIn(ta.identifier)
    await page.getByRole('button', { name: /取消认证$/ }).click()
    await page.getByRole('button', { name: /^确\s*认$/ }).click()
    await expect(page.getByText('教职认证', { exact: true })).toHaveCount(0)
    await cleanSignIn(adminIdentifier, adminPassword)
    await page.goto('/admin')
    await expect(page.getByRole('tab', { name: '举报审核' })).toBeVisible()
    await cleanSignIn(owner.identifier)
    await page.goto('/notifications')
    await expect(page.getByText('在内容中 @提到了你')).toBeVisible()
    const courseTag = await api.post('/api/v1/tags', {
      headers: headers(teacher.token),
      data: { name: `联调课程${suffix}`, kind: 'course' },
    })
    expect(courseTag.status()).toBe(200)
    expect(
      (
        await api.post('/api/v1/tags', {
          headers: headers(owner.token),
          data: { name: `学生课程${suffix}`, kind: 'course' },
        })
      ).status(),
    ).toBe(403)
    await page.goto('/tags')
    await expect(page.getByText(`联调课程${suffix}`, { exact: true })).toBeVisible()
    await page.getByRole('button', { name: '创建标签', exact: true }).click()
    await page.getByRole('textbox', { name: '标签名称' }).fill(`联调自定义${suffix}`)
    await page.getByRole('button', { name: '确认创建' }).click()
    await expect(page.getByText(`联调自定义${suffix}`, { exact: true })).toBeVisible()
  } finally {
    await api.dispose()
  }
})
