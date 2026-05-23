<script setup lang="ts">
import ChatMessage from '@/components/ChatMessage.vue'
import Sidebar from '@/components/Sidebar.vue'
import ChatInput from '@/components/ChatInput.vue'
import { chat } from '@/lib/api'
import { simulateStreamAppend } from '@/lib/stream'
import type { ChatMessage as Msg } from '@/types/chat'
import { nextTick, onMounted, reactive, ref } from 'vue'
import { Activity, Database, Menu, Shield, Sparkles } from 'lucide-vue-next'

const messages = ref<Msg[]>([
  {
    id: crypto.randomUUID(),
    role: 'assistant',
    content:
      '已连接 Fin-RAG 智能终端。\n\n我可以帮助你解读财报、定位关键风险、归纳行业信号，并基于检索结果给出更可靠的回答。',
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
      content: '新会话已就绪。\n\n输入你的问题，我会先检索证据，再生成回答。',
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
    content: '检索中，请稍候...',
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
      `请求失败：${typeof e?.message === 'string' ? e.message : '未知错误'}\n\n` +
      '请确认后端已启动，并检查索引文件、数据库和 LLM 配置是否可用。默认启动命令：`uv run python api_server.py`。'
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
  <div class="relative flex h-dvh w-full overflow-hidden text-slate-100">
    <div class="pointer-events-none absolute inset-0 overflow-hidden">
      <div class="absolute left-[-8rem] top-[-8rem] h-72 w-72 rounded-full bg-cyan-400/12 blur-3xl" />
      <div class="absolute right-[-10rem] top-10 h-96 w-96 rounded-full bg-violet-500/10 blur-3xl" />
      <div class="absolute bottom-[-12rem] left-1/3 h-[26rem] w-[26rem] rounded-full bg-emerald-400/8 blur-3xl" />
      <div class="absolute inset-x-0 top-24 mx-auto hidden h-px max-w-5xl signal-line opacity-70 md:block" />
    </div>

    <Sidebar
      :show-mobile="showMobileSidebar"
      @new-chat="newChat"
      @close-mobile="showMobileSidebar = false"
    />

    <main class="relative flex h-full max-w-full flex-1 flex-col overflow-hidden">
      <div class="sticky top-0 z-20 flex min-h-[68px] items-center border-b border-cyan-400/10 bg-slate-950/75 px-4 backdrop-blur-xl md:hidden">
        <button
          class="tech-frame -ml-1 mr-3 flex h-11 w-11 items-center justify-center rounded-2xl text-slate-200"
          aria-label="打开侧边栏"
          @click="showMobileSidebar = true"
        >
          <Menu class="h-5 w-5" />
        </button>
        <div class="min-w-0 flex-1">
          <div class="tech-title text-[10px] text-cyan-300/80">Fin-RAG Console</div>
          <div class="mt-1 flex items-center gap-2 text-sm font-medium text-slate-100">
            <span class="signal-dot"></span>
            检索增强会话
          </div>
        </div>
      </div>

      <div class="pointer-events-none absolute left-0 top-0 z-10 hidden w-full justify-between px-6 pt-5 md:flex lg:px-8">
        <div class="tech-frame rounded-full px-4 py-2 text-xs text-slate-300 shadow-2xl">
          <div class="flex items-center gap-3">
            <Sparkles class="h-4 w-4 text-cyan-300" />
            <span class="tech-title text-[10px] text-cyan-300/80">Fin-RAG Command Center</span>
            <span class="h-1 w-1 rounded-full bg-slate-600"></span>
            <span class="text-slate-400">Evidence-grounded financial intelligence</span>
          </div>
        </div>

        <div class="grid grid-cols-3 gap-3 text-xs text-slate-300">
          <div class="tech-frame rounded-2xl px-3 py-2">
            <div class="flex items-center gap-2 text-slate-400">
              <Activity class="h-3.5 w-3.5 text-cyan-300" />
              状态
            </div>
            <div class="mt-1 font-medium text-slate-100">Streaming</div>
          </div>
          <div class="tech-frame rounded-2xl px-3 py-2">
            <div class="flex items-center gap-2 text-slate-400">
              <Database class="h-3.5 w-3.5 text-emerald-300" />
              检索层
            </div>
            <div class="mt-1 font-medium text-slate-100">Hybrid Search</div>
          </div>
          <div class="tech-frame rounded-2xl px-3 py-2">
            <div class="flex items-center gap-2 text-slate-400">
              <Shield class="h-3.5 w-3.5 text-violet-300" />
              模式
            </div>
            <div class="mt-1 font-medium text-slate-100">Source First</div>
          </div>
        </div>
      </div>

      <div class="flex-1 overflow-y-auto scroll-smooth">
        <div class="mx-auto flex max-w-[92rem] flex-col text-sm">
          <div class="h-24 shrink-0 md:h-28" />
          <div class="mx-auto w-full max-w-5xl px-4 md:px-6 lg:px-8">
            <div class="tech-panel rounded-[30px] px-4 py-4 md:px-6 md:py-5">
              <div class="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
                <div>
                  <div class="tech-title text-[11px] text-cyan-300/80">Analyst Interface</div>
                  <h1 class="mt-2 font-['Space_Grotesk'] text-2xl font-semibold tracking-wide text-white md:text-3xl">
                    金融检索增强工作台
                  </h1>
                  <p class="mt-2 max-w-2xl text-sm leading-6 text-slate-400 md:text-[15px]">
                    面向财报解读、行业跟踪与证据回溯的对话界面。所有回答优先基于召回片段与来源面板展开。
                  </p>
                </div>
                <div class="grid grid-cols-2 gap-3 text-xs text-slate-300 md:min-w-[16rem]">
                  <div class="rounded-2xl border border-cyan-400/10 bg-cyan-400/5 px-3 py-3">
                    <div class="text-slate-500">检索策略</div>
                    <div class="mt-1 font-medium text-slate-100">BM25 + Vector</div>
                  </div>
                  <div class="rounded-2xl border border-cyan-400/10 bg-cyan-400/5 px-3 py-3">
                    <div class="text-slate-500">输出模式</div>
                    <div class="mt-1 font-medium text-slate-100">Stream Render</div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <ChatMessage v-for="m in messages" :key="m.id" :msg="m" />
          <div class="h-36 shrink-0 md:h-44" />
          <div ref="bottomEl" />
        </div>
      </div>

      <div class="absolute bottom-0 left-0 w-full bg-gradient-to-t from-slate-950 via-slate-950/92 to-transparent pt-24 pb-5 md:pb-8">
        <div class="mx-auto flex max-w-5xl flex-col gap-3 px-4 md:px-6 lg:px-8">
          <ChatInput :is-sending="isSending" @send="send" />
        </div>
      </div>
    </main>
  </div>
</template>