import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'

vi.mock('../api/notifications', () => ({
  notificationsApi: {
    list: async () => ({
      items: [
        {
          id: 'mention-1',
          type: 'mention',
          actor_id: 'actor',
          actor_name: '课程老师',
          target_type: 'question',
          target_id: 'question-1',
          question_id: 'question-1',
          is_read: false,
          created_at: '2026-12-07T00:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    }),
  },
}))

import { NotificationsPage } from './NotificationsPage'

it('renders an F21 mention as a reminder and links to its question', async () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <NotificationsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  expect(await screen.findByText('在内容中 @提到了你')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: '查看相关问题' })).toHaveAttribute('href', '/questions/question-1')
})
