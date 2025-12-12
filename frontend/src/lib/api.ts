import type { Source } from '@/types/chat'

export type ChatResponse = {
  response: string
  sources: Source[]
}

export async function chat(message: string, signal?: AbortSignal): Promise<ChatResponse> {
  const resp = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
    signal,
  })

  const data = (await resp.json()) as any

  if (!resp.ok) {
    const detail = typeof data?.detail === 'string' ? data.detail : '请求失败'
    throw new Error(detail)
  }

  return data as ChatResponse
}


