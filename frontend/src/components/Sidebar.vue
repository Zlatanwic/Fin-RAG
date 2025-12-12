<script setup lang="ts">
import { Plus, MessageSquare, User, X } from 'lucide-vue-next'

defineProps<{
  showMobile: boolean
}>()

const emit = defineEmits<{
  (e: 'new-chat'): void
  (e: 'close-mobile'): void
}>()
</script>

<template>
  <!-- Overlay for mobile -->
  <div 
    v-if="showMobile" 
    class="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm md:hidden"
    @click="emit('close-mobile')"
  ></div>

  <!-- Sidebar -->
  <aside 
    class="fixed inset-y-0 left-0 z-50 w-[280px] flex-col bg-zinc-950/80 backdrop-blur-md border-r border-white/5 p-4 text-zinc-100 transition-transform duration-300 md:relative md:flex md:translate-x-0 md:bg-transparent md:border-r-0"
    :class="showMobile ? 'translate-x-0' : '-translate-x-full'"
  >
    <!-- New Chat Button -->
    <button
      class="glass-button flex w-full items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-4 py-3.5 text-sm font-medium shadow-lg backdrop-blur-sm hover:border-emerald-500/30 hover:shadow-emerald-500/5 group"
      @click="emit('new-chat')"
    >
      <div class="flex h-5 w-5 items-center justify-center rounded-full bg-white text-black transition-transform group-hover:scale-110">
        <Plus class="h-3.5 w-3.5" stroke-width="3" />
      </div>
      <span>新建对话</span>
    </button>

    <!-- History List (Placeholder) -->
    <div class="mt-8 flex-1 overflow-y-auto px-1">
      <div class="mb-3 text-xs font-semibold text-zinc-500 uppercase tracking-wider pl-2">今天</div>
      <div class="glass-button cursor-pointer truncate rounded-lg px-3 py-2.5 text-sm text-zinc-200 flex items-center gap-2 group">
        <MessageSquare class="h-4 w-4 text-zinc-500 group-hover:text-emerald-400 transition-colors" />
        <span>关于金融市场的分析</span>
      </div>
      <div class="glass-button cursor-pointer truncate rounded-lg px-3 py-2.5 text-sm text-zinc-400 flex items-center gap-2 mt-1 group">
         <MessageSquare class="h-4 w-4 text-zinc-600 group-hover:text-emerald-400 transition-colors" />
        <span>解释这篇财报</span>
      </div>
    </div>

    <!-- User Profile / Footer -->
    <div class="mt-auto border-t border-white/5 pt-4">
      <div class="glass-button flex items-center gap-3 rounded-xl px-3 py-3 cursor-pointer">
        <div class="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-emerald-500 to-blue-600 text-white font-bold text-xs shadow-lg">
          LI
        </div>
        <div class="flex-1 min-w-0">
          <div class="text-sm font-medium truncate">LiKuo</div>
          <div class="text-xs text-zinc-500 truncate">Pro Plan</div>
        </div>
      </div>
    </div>

    <!-- Close Mobile -->
     <button 
      v-if="showMobile"
      class="absolute top-4 right-4 md:hidden text-zinc-400"
      @click="emit('close-mobile')"
    >
      <X class="h-6 w-6" />
    </button>
  </aside>
</template>
