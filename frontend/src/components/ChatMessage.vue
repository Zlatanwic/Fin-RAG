<script setup lang="ts">
import type { ChatMessage } from '@/types/chat'
import SourcesPanel from './SourcesPanel.vue'
import { Bot, User } from 'lucide-vue-next'

// markstream-vue：用于“流式友好”的 Markdown 渲染（适合 AI 逐步输出）
// 兼容：不同版本可能是 default 或命名导出；同时兼容 `content`/`text` prop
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
  <div
    class="w-full text-zinc-100 py-6 md:py-8 transition-colors duration-500"
    :class="msg.role === 'assistant' ? 'bg-transparent' : 'bg-transparent'"
  >
    <div 
      class="mx-auto flex gap-4 px-4 md:gap-6 md:px-6 md:max-w-3xl lg:max-w-[42rem] xl:max-w-[48rem]"
      :class="{ 'flex-row-reverse': msg.role === 'user' }"
    >
      <!-- Avatar -->
      <div 
        class="relative flex h-9 w-9 shrink-0 flex-col items-center justify-center rounded-xl shadow-lg border border-white/5"
        :class="msg.role === 'assistant' ? 'bg-gradient-to-br from-emerald-500 to-teal-500 text-white' : 'bg-zinc-800 text-zinc-400'"
      >
        <Bot v-if="msg.role === 'assistant'" class="h-5 w-5" />
        <User v-else class="h-5 w-5" />
      </div>

      <!-- Content -->
      <div 
        class="relative flex-1 overflow-hidden min-w-0 flex flex-col"
        :class="msg.role === 'user' ? 'items-end' : 'items-start'"
      >
        <!-- Name -->
        <div class="font-medium text-sm mb-2 opacity-60 flex items-center gap-2">
          {{ msg.role === 'assistant' ? 'Fin-RAG' : 'You' }}
          <span v-if="msg.role === 'assistant'" class="text-[10px] px-1.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">AI</span>
        </div>

        <!-- Bubble for User vs Plain for Assistant -->
        <div 
           class="prose prose-invert max-w-none prose-p:leading-relaxed prose-headings:text-zinc-100 prose-strong:text-emerald-400"
           :class="msg.role === 'user' ? 'bg-zinc-800/50 backdrop-blur-sm rounded-2xl px-5 py-3.5 inline-block border border-white/5' : ''"
        >
           <component 
             :is="MarkdownRenderer" 
             v-if="!msg.streaming && msg.role==='assistant'" 
             :content="msg.content" 
             :text="msg.content" 
           />
           <!-- Streaming or User -->
           <div v-else class="whitespace-pre-wrap font-light text-[15px]">{{ msg.content }}</div>
        </div>

        <SourcesPanel v-if="msg.role === 'assistant'" :sources="msg.sources" class="mt-4" />
      </div>
    </div>
  </div>
</template>
