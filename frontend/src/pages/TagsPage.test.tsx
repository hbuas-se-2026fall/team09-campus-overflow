import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../stores/authStore'

const hookMocks = vi.hoisted(() => ({ useTags: vi.fn(), useTagCatalog: vi.fn() }))
vi.mock('../hooks/useQuestions', () => hookMocks)
const apiMocks = vi.hoisted(() => ({ createTag: vi.fn() }))
vi.mock('../api/questions', () => ({ questionsApi: apiMocks }))

import { TagsPage } from './TagsPage'

function showPage() {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <TagsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('TagsPage 组件', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useAuthStore.getState().logout()
    hookMocks.useTags.mockReturnValue({ data: ['React'], isLoading: false, isError: false })
    hookMocks.useTagCatalog.mockReturnValue({
      data: { tags: ['React'], items: [{ id: 'react', name: 'React', kind: 'tech' }] },
      isLoading: false,
      isError: false,
    })
  })

  it('渲染标签目录与全部标签', () => {
    hookMocks.useTags.mockReturnValue({ data: ['React', 'TypeScript', 'PostgreSQL'], isLoading: false, isError: false })
    hookMocks.useTagCatalog.mockReturnValue({
      data: {
        tags: ['React', 'TypeScript', 'PostgreSQL'],
        items: ['React', 'TypeScript', 'PostgreSQL'].map((name) => ({ id: name, name, kind: 'tech' })),
      },
      isLoading: false,
      isError: false,
    })

    showPage()

    expect(screen.getByText('标签目录')).toBeInTheDocument()
    expect(screen.getByText('React')).toBeInTheDocument()
    expect(screen.getByText('TypeScript')).toBeInTheDocument()
    expect(screen.getByText('PostgreSQL')).toBeInTheDocument()
  })

  it('无标签时展示空状态', () => {
    hookMocks.useTags.mockReturnValue({ data: [], isLoading: false, isError: false })
    hookMocks.useTagCatalog.mockReturnValue({ data: { tags: [], items: [] }, isLoading: false, isError: false })

    showPage()

    expect(screen.getByText('还没有标签')).toBeInTheDocument()
  })

  it('加载失败时展示错误空状态', () => {
    hookMocks.useTags.mockReturnValue({ data: undefined, isLoading: false, isError: true })
    hookMocks.useTagCatalog.mockReturnValue({ data: undefined, isLoading: false, isError: true })

    showPage()

    expect(screen.getByText('暂时无法加载标签')).toBeInTheDocument()
  })

  it('shows a tag category and offers guests login instead of creation', () => {
    showPage()
    expect(screen.getByText('技术标签')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '登录后创建标签' })).toHaveAttribute('href', '/login')
    expect(screen.queryByRole('button', { name: '创建标签' })).not.toBeInTheDocument()
  })

  it('students can create custom/tech tags but cannot choose course tags', async () => {
    useAuthStore.getState().setUser({
      id: 'student',
      email: 'student@example.com',
      displayName: '学生',
      studentId: '1',
      staffId: null,
      createdAt: '',
      role: 'student',
    })
    apiMocks.createTag.mockRejectedValue({
      isAxiosError: true,
      response: { status: 409, data: { detail: '同名标签已属于其他分类' } },
    })
    const user = userEvent.setup()
    showPage()
    await user.click(screen.getByRole('button', { name: '创建标签' }))
    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('combobox', { name: '标签分类' }))
    expect(screen.queryByRole('option', { name: '课程标签' })).not.toBeInTheDocument()
    await user.keyboard('{Escape}')
    await user.type(within(dialog).getByRole('textbox', { name: '标签名称' }), 'React')
    await user.click(within(dialog).getByRole('button', { name: '确认创建' }))
    expect(await screen.findByText('同名标签已属于其他分类')).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })
})
