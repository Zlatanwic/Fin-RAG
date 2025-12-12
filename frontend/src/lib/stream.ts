export function sleep(ms: number) {
  return new Promise<void>((resolve) => setTimeout(resolve, ms))
}

/**
 * 用“短小 chunk + 微抖动 delay”模拟 AI 逐字生成。
 * 注意：真实流式（SSE/WebSocket）也可以复用同一套“追加 content”逻辑。
 */
export async function simulateStreamAppend(opts: {
  fullText: string
  onChunk: (chunk: string) => void
  chunkSize?: number
  minDelayMs?: number
  maxDelayMs?: number
  abortSignal?: AbortSignal
}) {
  const {
    fullText,
    onChunk,
    chunkSize = 10,
    minDelayMs = 12,
    maxDelayMs = 28,
    abortSignal,
  } = opts

  for (let i = 0; i < fullText.length; i += chunkSize) {
    if (abortSignal?.aborted) return
    const chunk = fullText.slice(i, i + chunkSize)
    onChunk(chunk)
    const delay = Math.floor(minDelayMs + Math.random() * (maxDelayMs - minDelayMs + 1))
    await sleep(delay)
  }
}


