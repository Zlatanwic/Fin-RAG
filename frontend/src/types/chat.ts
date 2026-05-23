export type ChatRole = 'user' | 'assistant'

export type Source = {
  chunk_id: string
  doc_name: string
  text: string
  score: number
}

export type ChatMessage = {
  id: string
  role: ChatRole
  content: string
  sources?: Source[]
  streaming?: boolean
}
