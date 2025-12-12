<script setup lang="ts">
/**
 * vue-bits 风格的渐变动效按钮（本地 vendored 版本）
 *
 * 背景：npm 上的 `vue-bits@1.1.1` peer 依赖锁在 Vue2，无法与 Vue3 同装。
 * 这里采用“组件拷贝进项目”的方式（与 vue-bits 的推荐使用方式一致：按需引入/按需拷贝）。
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    colorFrom?: string
    colorTo?: string
    disabled?: boolean
  }>(),
  {
    colorFrom: '#10b981',
    colorTo: '#3b82f6',
    disabled: false,
  },
)

const styleVars = computed(() => ({
  '--vb-from': props.colorFrom,
  '--vb-to': props.colorTo,
}))

function onShineMouseMove(e: MouseEvent) {
  const el = e.currentTarget as HTMLElement | null
  if (!el) return
  const r = el.getBoundingClientRect()
  const x = ((e.clientX - r.left) / r.width) * 100
  const y = ((e.clientY - r.top) / r.height) * 100
  el.style.setProperty('--x', `${x}%`)
  el.style.setProperty('--y', `${y}%`)
}
</script>

<template>
  <button
    class="group relative inline-flex w-auto select-none items-center justify-center rounded-xl px-4 py-2 text-sm font-semibold text-zinc-950 transition disabled:cursor-not-allowed disabled:opacity-60"
    :style="styleVars"
    :disabled="disabled"
    type="button"
  >
    <!-- glow -->
    <span
      class="absolute inset-0 -z-10 rounded-xl opacity-80 blur-md transition group-hover:opacity-100"
      style="background: linear-gradient(90deg, var(--vb-from), var(--vb-to))"
    />

    <!-- surface -->
    <span
      class="absolute inset-[1px] -z-10 rounded-[11px] bg-zinc-950/10"
    />

    <!-- gradient fill -->
    <span
      class="absolute inset-0 -z-10 rounded-xl"
      style="background: linear-gradient(90deg, var(--vb-from), var(--vb-to))"
    />

    <!-- shine -->
    <span
      class="pointer-events-none absolute inset-0 rounded-xl opacity-0 transition duration-300 group-hover:opacity-100"
      style="background: radial-gradient(600px circle at var(--x, 50%) var(--y, 50%), rgba(255,255,255,0.35), transparent 40%)"
      @mousemove="onShineMouseMove"
    />

    <span class="relative flex items-center justify-center gap-2 text-zinc-950">
      <slot />
    </span>
  </button>
</template>


