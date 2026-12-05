<template>
  <Teleport to="body">
    <div
      v-if="facts.length"
      :id="id"
      ref="panel"
      class="furniture-facts"
      role="tooltip"
      :style="{ left: `${position.x}px`, top: `${position.y}px` }"
    >
      <dl class="furniture-facts__list">
        <div v-for="fact in facts" :key="fact.label" class="furniture-facts__row">
          <dt>{{ fact.label }}</dt>
          <dd>{{ fact.value }}</dd>
        </div>
      </dl>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import type { FurnitureCardFact } from '@/lib/furniture/cardFacts'

// 卡片悬停提示层：Teleport 到 body，参照装备箱页面的轻提示视觉。
// 只负责定位与展示；何时显示由父组件决定。
const props = defineProps<{
  facts: FurnitureCardFact[]
  /** 提示锚点（卡片）元素；为空时隐藏。 */
  anchor: HTMLElement | null
  id: string
}>()

const TOOLTIP_WIDTH = 260
const GAP = 10
const VIEWPORT_MARGIN = 8

const position = ref({ x: 0, y: 0 })
const panel = ref<HTMLElement | null>(null)
// 每次触发递增；await nextTick() 之后只允许最新那次继续，避免快速「收起→再显示」时
// 旧回调用过期状态覆盖新位置。
let positionRequest = 0
// 卡片 hover 有约 140ms 的上浮过渡，定位只在锚点变化瞬间算一次会差 1px；
// 显示后的短时间内逐帧跟随，过渡结束后自动停止，不留下常驻监听。
const FOLLOW_FRAMES = 14
let followHandle = 0

function stopFollowing() {
  cancelAnimationFrame(followHandle)
  followHandle = 0
}

watch(
  () => [props.facts, props.anchor] as const,
  async () => {
    const request = ++positionRequest
    stopFollowing()
    const anchor = props.anchor
    if (!props.facts.length || !anchor) return
    await nextTick()
    if (request !== positionRequest || props.anchor !== anchor) return
    position.value = computePosition(anchor, panel.value)
    let frames = FOLLOW_FRAMES
    const follow = () => {
      if (request !== positionRequest || !panel.value) return stopFollowing()
      position.value = computePosition(anchor, panel.value)
      if (--frames > 0) followHandle = requestAnimationFrame(follow)
      else followHandle = 0
    }
    followHandle = requestAnimationFrame(follow)
  },
  { immediate: true, flush: 'post' }
)

onBeforeUnmount(stopFollowing)

/** 优先显示在卡片下方；下方放不下就翻到上方，左右夹在视口内。 */
function computePosition(anchor: HTMLElement, element: HTMLElement | null) {
  const rect = anchor.getBoundingClientRect()
  const height = element?.offsetHeight ?? 0
  const below = rect.bottom + GAP
  const above = rect.top - GAP - height
  const y =
    below + height <= window.innerHeight - VIEWPORT_MARGIN
      ? below
      : Math.max(above, VIEWPORT_MARGIN)
  const maxLeft = Math.max(window.innerWidth - TOOLTIP_WIDTH - VIEWPORT_MARGIN, VIEWPORT_MARGIN)
  const centered = rect.left + rect.width / 2 - TOOLTIP_WIDTH / 2
  return { x: Math.min(Math.max(centered, VIEWPORT_MARGIN), maxLeft), y }
}
</script>

<style scoped>
.furniture-facts {
  position: fixed;
  z-index: 900;
  width: 260px;
  padding: 10px 12px;
  border: 1px solid var(--ns-color-border-strong);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  box-shadow: 0 6px 18px rgb(0 0 0 / 25%);
  font-size: 12px;
  line-height: 1.5;
  pointer-events: none;
}

.furniture-facts__list {
  display: grid;
  gap: 4px;
  margin: 0;
}

.furniture-facts__row {
  display: grid;
  grid-template-columns: 5.5em minmax(0, 1fr);
  gap: 8px;
}

.furniture-facts dt {
  color: var(--ns-color-text-muted);
}

.furniture-facts dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
