<script setup lang="ts">
import ChatMessage from '@/components/ChatMessage.vue'
import Sidebar from '@/components/Sidebar.vue'
import ChatInput from '@/components/ChatInput.vue'
import { chat } from '@/lib/api'
import { simulateStreamAppend } from '@/lib/stream'
import type { ChatMessage as Msg } from '@/types/chat'
import { nextTick, onMounted, reactive, ref } from 'vue'
import { Sparkles, Menu } from 'lucide-vue-next'

const messages = ref<Msg[]>([
  {
    id: crypto.randomUUID(),
    role: 'assistant',
    content:
      '你好！我是你的 Fin-RAG 智能助手。\n\n我已准备好为你分析财报、解释术语或提供市场洞察。',
  },
])

const isSending = ref(false)
const showMobileSidebar = ref(false)
const abortCtl = ref<AbortController | null>(null)
const bottomEl = ref<HTMLElement | null>(null)

async function scrollToBottom() {
  await nextTick()
  bottomEl.value?.scrollIntoView({ block: 'end' })
}

function newChat() {
  abortCtl.value?.abort()
  abortCtl.value = null
  isSending.value = false
  messages.value = [
    {
      id: crypto.randomUUID(),
      role: 'assistant',
      content:
        '新的对话已开始。\n\n我准备好了。请问有什么可以帮你？',
    },
  ]
  showMobileSidebar.value = false
  void scrollToBottom()
}

async function send(text: string) {
  if (isSending.value) return

  abortCtl.value?.abort()
  abortCtl.value = new AbortController()

  const userMsg: Msg = { id: crypto.randomUUID(), role: 'user', content: text }
  const assistantMsg = reactive<Msg>({
    id: crypto.randomUUID(),
    role: 'assistant',
    content: '（检索中...）',
    streaming: true,
  })

  messages.value.push(userMsg, assistantMsg)
  isSending.value = true
  void scrollToBottom()

  try {
    const data = await chat(text, abortCtl.value.signal)
    assistantMsg.sources = data.sources
    assistantMsg.content = ''

    await simulateStreamAppend({
      fullText: data.response,
      onChunk: (chunk) => {
        assistantMsg.content += chunk
        void scrollToBottom()
      },
      chunkSize: 8,
      minDelayMs: 10,
      maxDelayMs: 24,
      abortSignal: abortCtl.value.signal,
    })
  } catch (e: any) {
    assistantMsg.content =
      `❌ 请求失败：${typeof e?.message === 'string' ? e.message : '未知错误'}\n\n` +
      '请确认后端已启动：`python api_server.py`（默认端口 8000）。'
  } finally {
    assistantMsg.streaming = false
    isSending.value = false
    void scrollToBottom()
  }
}

onMounted(() => {
  void scrollToBottom()
})
</script>

<template>
  <div class="flex h-dvh w-full overflow-hidden text-zinc-100 selection:bg-emerald-500/30">
    <Sidebar 
      :show-mobile="showMobileSidebar" 
      @new-chat="newChat"
      @close-mobile="showMobileSidebar = false"
    />

    <main class="relative flex h-full max-w-full flex-1 flex-col overflow-hidden">
      <!-- Mobile Header (Glass) -->
      <div class="sticky top-0 z-10 flex min-h-[60px] items-center border-b border-white/5 bg-zinc-950/80 backdrop-blur-md px-4 text-center md:hidden">
        <button 
          class="-ml-2 mr-2 h-10 w-10 items-center justify-center rounded-xl active:bg-white/10"
          @click="showMobileSidebar = true"
        >
          <Menu class="h-5 w-5" />
        </button>
        <h1 class="flex-1 text-sm font-semibold flex items-center justify-center gap-2">
           <Sparkles class="h-4 w-4 text-emerald-400" />
           Fin-RAG
        </h1>
        <button class="h-10 w-10 opacity-0"></button> <!-- Spacer -->
      </div>

      <!-- Desktop Header (Floating Tag) -->
      <div class="hidden md:flex absolute top-4 left-0 w-full justify-center pointer-events-none z-10">
        <div class="glass-panel px-4 py-1.5 rounded-full flex items-center gap-2 text-xs font-medium text-zinc-300 shadow-xl border-white/10">
          <Sparkles class="h-3.5 w-3.5 text-emerald-400 fill-emerald-400/20" />
          <span>Fin-RAG 2.0</span>
          <span class="w-1 h-1 rounded-full bg-zinc-500"></span>
          <span class="text-zinc-500">Financial Intelligence</span>
        </div>
      </div>

      <!-- Chat History -->
      <div class="flex-1 overflow-y-auto scroll-smooth">
        <div class="flex flex-col text-sm">
           <!-- Padding Top for header space -->
           <div class="h-14 md:h-24 shrink-0" /> 
           <ChatMessage v-for="m in messages" :key="m.id" :msg="m" />
           <div class="h-32 md:h-48 shrink-0" />
           <div ref="bottomEl" />
        </div>
      </div>

      <!-- Input Area (Gradient Fade) -->
      <div class="absolute bottom-0 left-0 w-full bg-gradient-to-t from-zinc-950 via-zinc-950/90 to-transparent pt-20 pb-6 md:pb-10 font-sans">
        <div class="mx-auto flex max-w-3xl flex-col gap-3 px-4 md:max-w-4xl lg:max-w-[42rem] xl:max-w-[48rem]">
           <ChatInput :is-sending="isSending" @send="send" />
        </div>
      </div>
    </main>
  </div>
</template>
