<script setup lang="ts">
import type { Source } from '@/types/chat'
import { computed, ref } from 'vue'

const props = defineProps<{
  sources?: Source[]
}>()

const expanded = ref(false)
const hasSources = computed(() => (props.sources?.length ?? 0) > 0)
</script>

<template>
  <div v-if="hasSources" class="mt-4 border-t border-white/10 pt-3">
    <button
      type="button"
      class="flex items-center gap-2 text-sm text-zinc-300 hover:text-zinc-100"
      @click="expanded = !expanded"
    >
      <span class="font-medium">参考来源</span>
      <span class="text-xs text-zinc-500">({{ sources?.length }})</span>
      <span class="ml-1 text-xs text-zinc-500">{{ expanded ? '收起' : '展开' }}</span>
    </button>

    <div v-if="expanded" class="mt-3 space-y-2">
      <div
        v-for="(s, idx) in sources"
        :key="idx"
        class="rounded-lg border border-white/10 bg-white/5 p-3"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="text-sm font-semibold text-emerald-300">
            {{ s.doc_name }}
          </div>
          <div class="text-xs text-zinc-500">score: {{ s.score.toFixed(4) }}</div>
        </div>
        <div class="mt-2 max-h-28 overflow-hidden text-xs leading-relaxed text-zinc-300 whitespace-pre-wrap">
          {{ s.text }}
        </div>
      </div>
    </div>
  </div>
</template>


