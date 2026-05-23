<script setup lang="ts">
import type { ChatMessage } from '@/types/chat'
import SourcesPanel from './SourcesPanel.vue'
import { Bot, User } from 'lucide-vue-next'
import * as Markstream from 'markstream-vue'

const MarkdownRenderer =
  (Markstream as any).default ??
  (Markstream as any).MarkStream ??
  (Markstream as any).MarkStreamVue ??
  (Markstream as any).MarkstreamVue

defineProps<{
  msg: ChatMessage
}>()
</script>

<template>
  <div class="w-full py-5 text-slate-100 md:py-6">
    <div
      class="mx-auto flex max-w-5xl gap-4 px-4 md:gap-5 md:px-6 lg:px-8"
      :class="{ 'flex-row-reverse': msg.role === 'user' }"
    >
      <div
        class="mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border shadow-lg"
        :class="msg.role === 'assistant'
          ? 'border-cyan-300/20 bg-cyan-300/10 text-cyan-200 shadow-cyan-400/10'
          : 'border-white/10 bg-white/5 text-slate-300'"
      >
        <Bot v-if="msg.role === 'assistant'" class="h-5 w-5" />
        <User v-else class="h-5 w-5" />
      </div>

      <div class="min-w-0 flex-1" :class="msg.role === 'user' ? 'text-right' : ''">
        <div class="mb-2 flex items-center gap-2 text-xs tracking-[0.18em] text-slate-500" :class="msg.role === 'user' ? 'justify-end' : ''">
          <span class="tech-title">{{ msg.role === 'assistant' ? 'AI ANALYST' : 'OPERATOR' }}</span>
          <span
            v-if="msg.role === 'assistant'"
            class="rounded-full border border-cyan-300/20 bg-cyan-300/10 px-2 py-0.5 text-[10px] text-cyan-200"
          >
            SOURCE MODE
          </span>
        </div>

        <div
          :class="msg.role === 'assistant' ? 'tech-panel rounded-[28px] p-5 md:p-6' : 'inline-flex max-w-[85%] rounded-[26px] border border-white/10 bg-white/6 px-5 py-4 text-left shadow-xl backdrop-blur-xl md:max-w-[70%]'"
        >
          <div v-if="msg.role === 'assistant'" class="w-full">
            <div class="mb-4 flex items-center justify-between gap-3 border-b border-cyan-400/10 pb-3">
              <div>
                <div class="font-['Space_Grotesk'] text-base font-semibold text-white">Response Stream</div>
                <div class="mt-1 text-xs text-slate-500">检索结果驱动的回答输出</div>
              </div>
              <div class="flex items-center gap-2 text-xs text-slate-400">
                <span class="signal-dot"></span>
                {{ msg.streaming ? 'Streaming' : 'Complete' }}
              </div>
            </div>

            <div class="prose prose-invert max-w-none prose-headings:text-white prose-p:leading-7 prose-strong:text-cyan-200 prose-li:marker:text-cyan-300 prose-code:text-cyan-100 prose-pre:border prose-pre:border-cyan-400/10 prose-pre:bg-slate-950/60">
              <component
                :is="MarkdownRenderer"
                v-if="!msg.streaming"
                :content="msg.content"
                :text="msg.content"
              />
              <div v-else class="whitespace-pre-wrap text-[15px] leading-7 text-slate-100">{{ msg.content }}</div>
            </div>
          </div>

          <div v-else class="whitespace-pre-wrap text-[15px] leading-7 text-slate-100">{{ msg.content }}</div>
        </div>

        <SourcesPanel v-if="msg.role === 'assistant'" :sources="msg.sources" class="mt-4" />
      </div>
    </div>
  </div>
</template>