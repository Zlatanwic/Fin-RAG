<script setup lang="ts">
import { ref, computed } from 'vue'
import { Send, Loader2, StopCircle } from 'lucide-vue-next'

const props = defineProps<{
  isSending: boolean
}>()

const emit = defineEmits<{
  (e: 'send', text: string): void
}>()

const input = ref('')
const textareaRef = ref<HTMLTextAreaElement | null>(null)

const canSend = computed(() => input.value.trim().length > 0 && !props.isSending)

function handleInput() {
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'
    textareaRef.value.style.height = `${Math.min(textareaRef.value.scrollHeight, 200)}px`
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
  <div class="w-full relative group">
    <!-- Glow effect behind input -->
    <div class="absolute -inset-0.5 bg-gradient-to-r from-emerald-500/20 to-blue-500/20 rounded-3xl blur opacity-30 group-hover:opacity-75 transition duration-500"></div>
    
    <div class="relative flex w-full flex-col bg-zinc-900/80 backdrop-blur-xl rounded-3xl border border-white/10 shadow-2xl transition-colors hover:border-white/20">
        <textarea
          ref="textareaRef"
          v-model="input"
          class="m-0 w-full resize-none border-0 bg-transparent py-[14px] pr-12 pl-5 focus:ring-0 focus-visible:ring-0 placeholder-zinc-500 text-zinc-100 max-h-[200px] overflow-y-auto leading-relaxed"
          placeholder="Ask anything..."
          rows="1"
          @input="handleInput"
          @keydown="onKeydown"
        ></textarea>
        
        <button
          class="absolute bottom-2 right-2 rounded-xl p-2 transition-all duration-300 disabled:opacity-0 disabled:scale-95"
          :class="canSend ? 'bg-emerald-500 text-white shadow-lg shadow-emerald-500/20 hover:bg-emerald-400' : 'bg-transparent text-zinc-500'"
          :disabled="!canSend && !isSending"
          @click="handleSend"
        >
          <div v-if="isSending" class="animate-spin">
            <Loader2 class="h-5 w-5" />
          </div>
          <Send v-else class="h-5 w-5" :class="{'ml-0.5': true}" />
        </button>
    </div>
    
    <div class="mt-3 text-center text-xs text-zinc-500 font-medium tracking-wide opacity-60">
      Fin-RAG Pro
    </div>
  </div>
</template>
