<script setup lang="ts">
import { computed, ref } from 'vue'
import { CornerDownLeft, Loader2, Radar, Send } from 'lucide-vue-next'

const props = defineProps<{
  isSending: boolean
}>()

const emit = defineEmits<{
  (e: 'send', text: string): void
}>()

const input = ref('')
const textareaRef = ref<HTMLTextAreaElement | null>(null)

const canSend = computed(() => input.value.trim().length > 0 && !props.isSending)
const charCount = computed(() => input.value.trim().length)

function handleInput() {
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'
    textareaRef.value.style.height = `${Math.min(textareaRef.value.scrollHeight, 220)}px`
  }
}

function handleSend() {
  if (!canSend.value) return
  emit('send', input.value)
  input.value = ''
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}
</script>

<template>
  <div class="w-full">
    <div class="tech-panel rounded-[32px] p-3 md:p-4">
      <div class="mb-3 flex flex-wrap items-center justify-between gap-3 px-2 pt-1">
        <div>
          <div class="tech-title text-[10px] text-cyan-300/80">Query Composer</div>
          <div class="mt-1 flex items-center gap-2 text-sm text-slate-300">
            <Radar class="h-4 w-4 text-cyan-300" />
            检索增强输入通道
          </div>
        </div>
        <div class="flex items-center gap-3 text-xs text-slate-500">
          <span>Enter 发送</span>
          <span>Shift + Enter 换行</span>
          <span class="rounded-full border border-cyan-400/10 bg-cyan-400/5 px-2.5 py-1 text-cyan-200">
            {{ charCount }} chars
          </span>
        </div>
      </div>

      <div class="tech-frame relative rounded-[28px] px-4 pb-16 pt-4">
        <textarea
          ref="textareaRef"
          v-model="input"
          class="m-0 max-h-[220px] w-full resize-none overflow-y-auto border-0 bg-transparent p-0 text-[15px] leading-7 text-slate-100 placeholder:text-slate-500 focus:ring-0 focus-visible:ring-0"
          placeholder="输入你的问题，例如：总结这份年报的盈利质量变化，并标出关键证据。"
          rows="1"
          @input="handleInput"
          @keydown="onKeydown"
        ></textarea>

        <div class="pointer-events-none absolute inset-x-4 bottom-14 h-px signal-line opacity-50"></div>

        <div class="absolute bottom-3 left-4 right-3 flex items-center justify-between gap-3">
          <div class="flex items-center gap-2 text-xs text-slate-500">
            <span class="signal-dot"></span>
            输出将优先引用检索证据与来源片段
          </div>

          <button
            class="glass-button flex h-12 min-w-[124px] items-center justify-center gap-2 rounded-2xl border px-4 text-sm font-medium transition-all duration-300"
            :class="canSend ? 'border-cyan-300/40 bg-cyan-300 text-slate-950 shadow-[0_0_30px_rgba(95,226,255,0.32)] hover:bg-cyan-200' : 'border-white/10 bg-white/5 text-slate-500'"
            :disabled="!canSend && !isSending"
            @click="handleSend"
          >
            <Loader2 v-if="isSending" class="h-4.5 w-4.5 animate-spin" />
            <Send v-else class="h-4.5 w-4.5" />
            <span>{{ isSending ? '生成中' : '发送问题' }}</span>
          </button>
        </div>
      </div>
    </div>

    <div class="mt-3 flex items-center justify-center gap-2 text-xs text-slate-500">
      <CornerDownLeft class="h-3.5 w-3.5" />
      Fin-RAG 会先检索，再组织回答。
    </div>
  </div>
</template>