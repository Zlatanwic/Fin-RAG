<script setup lang="ts">
import type { Source } from '@/types/chat'
import { computed, ref } from 'vue'
import { ChevronDown, FileText } from 'lucide-vue-next'

const props = defineProps<{
  sources?: Source[]
}>()

const expanded = ref(false)
const hasSources = computed(() => (props.sources?.length ?? 0) > 0)
</script>

<template>
  <div v-if="hasSources" class="mt-4">
    <button
      type="button"
      class="tech-frame flex w-full items-center justify-between rounded-[22px] px-4 py-3 text-left text-sm text-slate-300 hover:border-cyan-300/30 hover:text-white"
      @click="expanded = !expanded"
    >
      <div class="flex items-center gap-3">
        <div class="flex h-9 w-9 items-center justify-center rounded-2xl bg-cyan-300/10 text-cyan-200">
          <FileText class="h-4 w-4" />
        </div>
        <div>
          <div class="font-medium text-white">参考来源</div>
          <div class="mt-1 text-xs text-slate-500">{{ sources?.length }} 条检索片段可追溯</div>
        </div>
      </div>
      <ChevronDown class="h-4 w-4 transition-transform duration-300" :class="expanded ? 'rotate-180' : ''" />
    </button>

    <div v-if="expanded" class="mt-3 space-y-3">
      <div
        v-for="(s, idx) in sources"
        :key="s.chunk_id || idx"
        class="tech-panel rounded-[24px] px-4 py-4"
      >
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0 flex-1">
            <div class="font-medium text-cyan-200">{{ s.doc_name }}</div>
            <div class="mt-1 break-all text-[11px] text-slate-500">{{ s.chunk_id }}</div>
          </div>
          <div class="rounded-full border border-cyan-400/10 bg-cyan-400/5 px-2.5 py-1 text-xs text-slate-400">
            score {{ s.score.toFixed(4) }}
          </div>
        </div>
        <div class="mt-3 rounded-2xl border border-white/6 bg-slate-950/40 px-3 py-3 text-xs leading-6 text-slate-300 whitespace-pre-wrap">
          {{ s.text }}
        </div>
      </div>
    </div>
  </div>
</template>