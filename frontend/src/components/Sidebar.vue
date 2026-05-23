<script setup lang="ts">
import { Cpu, Database, MessageSquare, Plus, Shield, X } from 'lucide-vue-next'

defineProps<{
  showMobile: boolean
}>()

const emit = defineEmits<{
  (e: 'new-chat'): void
  (e: 'close-mobile'): void
}>()

const quickPanels = [
  { label: '检索链路', value: 'Hybrid', icon: Database },
  { label: '模型状态', value: 'Online', icon: Cpu },
  { label: '可信模式', value: 'Source', icon: Shield },
]

const sessionItems = [
  '解读最新财报里的现金流变化',
  '梳理行业竞争格局与风险信号',
  '提取公告中的核心事件与时间线',
]
</script>

<template>
  <div
    v-if="showMobile"
    class="fixed inset-0 z-40 bg-slate-950/70 backdrop-blur-sm md:hidden"
    @click="emit('close-mobile')"
  ></div>

  <aside
    class="fixed inset-y-0 left-0 z-50 flex w-[308px] flex-col border-r border-cyan-400/10 bg-slate-950/88 p-4 text-slate-100 backdrop-blur-2xl transition-transform duration-300 md:relative md:translate-x-0 md:bg-slate-950/46"
    :class="showMobile ? 'translate-x-0' : '-translate-x-full'"
  >
    <div class="tech-panel rounded-[28px] px-4 py-4">
      <div class="flex items-start justify-between gap-3">
        <div>
          <div class="tech-title text-[10px] text-cyan-300/80">Navigation Core</div>
          <h2 class="mt-2 font-['Space_Grotesk'] text-xl font-semibold text-white">Fin-RAG</h2>
          <p class="mt-2 text-sm leading-6 text-slate-400">面向金融知识检索与证据回答的科技感控制台。</p>
        </div>
        <button
          v-if="showMobile"
          class="tech-frame flex h-10 w-10 items-center justify-center rounded-2xl text-slate-300 md:hidden"
          aria-label="关闭侧边栏"
          @click="emit('close-mobile')"
        >
          <X class="h-5 w-5" />
        </button>
      </div>

      <div class="mt-4 flex items-center gap-2 text-xs text-slate-400">
        <span class="signal-dot"></span>
        实时会话通道已建立
      </div>
    </div>

    <button
      class="glass-button tech-frame mt-4 flex w-full items-center justify-between rounded-[22px] px-4 py-4 text-left shadow-xl hover:border-cyan-300/30 hover:bg-cyan-400/5"
      @click="emit('new-chat')"
    >
      <div class="flex items-center gap-3">
        <div class="flex h-11 w-11 items-center justify-center rounded-2xl bg-cyan-400/12 text-cyan-300">
          <Plus class="h-5 w-5" />
        </div>
        <div>
          <div class="font-medium text-white">新建会话</div>
          <div class="mt-1 text-xs text-slate-400">开启新的检索分析任务</div>
        </div>
      </div>
      <div class="tech-title text-[10px] text-cyan-300/80">New</div>
    </button>

    <div class="mt-5 grid grid-cols-1 gap-3">
      <div
        v-for="panel in quickPanels"
        :key="panel.label"
        class="tech-frame rounded-2xl px-4 py-3"
      >
        <div class="flex items-center gap-2 text-xs text-slate-500">
          <component :is="panel.icon" class="h-3.5 w-3.5 text-cyan-300" />
          {{ panel.label }}
        </div>
        <div class="mt-2 font-medium text-slate-100">{{ panel.value }}</div>
      </div>
    </div>

    <div class="mt-6 flex-1 overflow-y-auto pr-1">
      <div class="tech-title mb-3 text-[10px] text-slate-500">Preset Queries</div>
      <div class="space-y-2">
        <button
          v-for="item in sessionItems"
          :key="item"
          type="button"
          class="glass-button tech-frame flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left text-sm text-slate-300 hover:border-cyan-300/30 hover:text-white"
        >
          <MessageSquare class="h-4 w-4 shrink-0 text-cyan-300/80" />
          <span class="line-clamp-2">{{ item }}</span>
        </button>
      </div>
    </div>

    <div class="mt-4 border-t border-cyan-400/10 pt-4">
      <div class="tech-frame flex items-center gap-3 rounded-[24px] px-3 py-3.5">
        <div class="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-400/80 to-violet-500/80 font-['Space_Grotesk'] text-sm font-semibold text-slate-950">
          FR
        </div>
        <div class="min-w-0 flex-1">
          <div class="truncate text-sm font-medium text-white">Analyst Console</div>
          <div class="mt-1 truncate text-xs text-slate-500">Evidence Mode / Pro Session</div>
        </div>
      </div>
    </div>
  </aside>
</template>