import { expect, test, type Page } from '@playwright/test'

type Role = 'student' | 'teacher' | 'ta' | 'admin'

async function setup(page: Page, role?: Role) {
  const tags = [
    { id: 'tag-1', name: '软件工程', kind: 'course' },
    { id: 'tag-2', name: 'React', kind: 'tech' },
    { id: 'tag-3', name: '学习互助', kind: 'custom' },
  ]
  const state = { filter: '', failCreate: false, createdKind: '', reads: 0 }
  if (role)
    await page.addInitScript(
      (role) =>
        localStorage.setItem(
          'campus-overflow-auth',
          JSON.stringify({
            version: 0,
            state: {
              accessToken: 'test-access',
              refreshToken: 'test-refresh',
              user: { id: 'viewer', role, displayName: '测试用户', email: 'test@example.com' },
            },
          }),
        ),
      role,
    )
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url())
    const path = url.pathname.replace('/api/v1', '')
    const ok = (json: unknown, status = 200) => route.fulfill({ status, json })
    if (path === '/auth/me')
      return ok({
        id: 'viewer',
        role,
        nickname: '测试用户',
        email: 'test@example.com',
        student_id: '20260001',
        staff_id: null,
        created_at: '2026-12-07T00:00:00Z',
      })
    if (path === '/notifications/unread-count') return ok({ count: 1 })
    if (path === '/notifications')
      return ok({
        items: [
          {
            id: 'mention-1',
            type: 'mention',
            actor_id: 'teacher',
            actor_name: '课程老师',
            target_type: 'question',
            target_id: 'question-1',
            question_id: 'question-1',
            is_read: state.reads > 0,
            created_at: '2026-12-07T00:00:00Z',
          },
        ],
        total: 1,
        page: 1,
        page_size: 20,
        total_pages: 1,
      })
    if (path === '/notifications/mention-1/read') {
      state.reads++
      return route.fulfill({ status: 204 })
    }
    if (path === '/tags') {
      if (route.request().method() === 'POST') {
        const body = route.request().postDataJSON()
        state.createdKind = body.kind
        if (state.failCreate) return ok({ detail: '同名标签已属于其他分类' }, 409)
        const tag = { id: 'created', name: body.name, kind: body.kind }
        tags.push(tag)
        return ok(tag)
      }
      state.filter = url.searchParams.get('kind') ?? ''
      const items = tags.filter((tag) => !state.filter || tag.kind === state.filter)
      return ok({ tags: items.map((tag) => tag.name), items })
    }
    return ok({ detail: '此用例不需要该接口' }, 404)
  })
  return state
}

async function choose(page: Page, label: string, value: string) {
  await page
    .locator('.ant-select')
    .filter({ has: page.getByRole('combobox', { name: label, exact: true }) })
    .click()
  await page.locator('.ant-select-dropdown:visible').getByText(value, { exact: true }).click()
}

test('访客按后端分类浏览标签，创建入口要求登录', async ({ page }) => {
  const state = await setup(page)
  await page.goto('/tags')
  await expect(page.getByText('React', { exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: '登录后创建标签' })).toBeVisible()
  await choose(page, '标签分类筛选', '课程标签')
  await expect(page.getByText('软件工程', { exact: true })).toBeVisible()
  await expect(page.getByText('React', { exact: true })).toHaveCount(0)
  expect(state.filter).toBe('course')
})

test('学生创建技术标签，冲突保留表单并支持修正重试', async ({ page }) => {
  const state = await setup(page, 'student')
  await page.goto('/tags')
  await page.getByRole('button', { name: '创建标签', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await dialog
    .locator('.ant-select')
    .filter({ has: page.getByRole('combobox', { name: '标签分类', exact: true }) })
    .click()
  await expect(page.locator('.ant-select-dropdown:visible').getByText('课程标签', { exact: true })).toHaveCount(0)
  await page.locator('.ant-select-dropdown:visible').getByText('技术标签', { exact: true }).click()
  await dialog.getByRole('textbox', { name: '标签名称' }).fill('TypeScript')
  state.failCreate = true
  await dialog.getByRole('button', { name: '确认创建' }).click()
  await expect(dialog.getByText('同名标签已属于其他分类')).toBeVisible()
  state.failCreate = false
  await dialog.getByRole('button', { name: '确认创建' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(page.getByText('TypeScript', { exact: true })).toBeVisible()
  expect(state.createdKind).toBe('tech')
})

for (const role of ['teacher', 'ta', 'admin'] as const) {
  test(`${role} 可以创建课程标签`, async ({ page }) => {
    const state = await setup(page, role)
    await page.goto('/tags')
    await page.getByRole('button', { name: '创建标签', exact: true }).click()
    await page.getByRole('textbox', { name: '标签名称' }).fill('数据库课程')
    await choose(page, '标签分类', '课程标签')
    await page.getByRole('button', { name: '确认创建' }).click()
    await expect(page.getByText('数据库课程', { exact: true })).toBeVisible()
    expect(state.createdKind).toBe('course')
  })
}

test('@提醒显示专用文案、相关问题与已读操作', async ({ page }) => {
  const state = await setup(page, 'student')
  await page.goto('/notifications')
  await expect(page.getByText('在内容中 @提到了你')).toBeVisible()
  await expect(page.getByRole('link', { name: '查看相关问题' })).toHaveAttribute('href', '/questions/question-1')
  await page.getByRole('button', { name: '标为已读' }).click()
  await expect(page.getByRole('button', { name: '标为已读' })).toHaveCount(0)
  expect(state.reads).toBe(1)
})
