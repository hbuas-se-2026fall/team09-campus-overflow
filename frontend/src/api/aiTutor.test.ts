import { it, expect, vi } from 'vitest'
import { readEvents } from './aiTutor'
function stream(text: string) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const byte of new TextEncoder().encode(text)) controller.enqueue(Uint8Array.of(byte))
      controller.close()
    },
  })
}
it('decodes fragmented Unicode SSE and preserves line breaks', async () => {
  const append = vi.fn()
  await readEvents(stream('data: {"text":"答案\\n"}\r\n\r\ndata: {"done":true}\n\n'), append)
  expect(append).toHaveBeenCalledWith('答案\n')
})
it('rejects interrupted output', async () => {
  await expect(readEvents(stream('data: {"text":"半句"}\n\n'), vi.fn())).rejects.toThrow('中断')
  await expect(readEvents(stream('data: {"error":true}\n\n'), vi.fn())).rejects.toThrow('不完整')
})
