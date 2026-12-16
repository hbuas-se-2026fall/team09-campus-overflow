import { useQuery } from '@tanstack/react-query'
export function useTutorStatus() {
  return useQuery({
    queryKey: ['ai-tutor-available'],
    staleTime: 30000,
    refetchInterval: 60000,
    retry: false,
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/v1/ai/status', { credentials: 'omit', signal })
      return response.ok && (await response.json()).enabled === true
    },
  })
}
