<template>
  <span class="furniture-badge" :class="`furniture-badge--${kind}`" :title="label">
    <svg
      viewBox="0 0 24 24"
      width="13"
      height="13"
      fill="currentColor"
      shape-rendering="crispEdges"
      aria-hidden="true"
    >
      <path :d="glyph" />
    </svg>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

// 自绘的 2px 网格像素图标，风格对齐项目现有 pixelarticons；不引用参考站素材。
const GLYPHS = {
  dye: 'M10 2h4v4h-4zM8 6h8v2H8zM6 8h12v6H6zM8 14h8v2H8zM10 16h4v2h-4z',
  market: 'M6 4h12v2H6zM4 6h2v12H4zM18 6h2v12h-2zM6 18h12v2H6zM10 10h4v4h-4z',
  craft: 'M4 4h16v6H4zM10 10h4v10h-4z',
  shop: 'M2 4h20v4H2zM4 8h2v10H4zM18 8h2v10h-2zM4 16h16v2H4zM10 10h4v6h-4z'
} as const

export type FurnitureBadgeKind = keyof typeof GLYPHS

const props = defineProps<{
  kind: FurnitureBadgeKind
  label: string
}>()

const glyph = computed(() => GLYPHS[props.kind])
</script>

<style scoped>
.furniture-badge {
  display: inline-grid;
  width: 18px;
  height: 18px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 3px;
  background: color-mix(in srgb, currentColor 18%, var(--ns-color-surface-solid));
  color: var(--ns-color-accent);
  transform: rotate(45deg);
}

.furniture-badge--market {
  color: var(--ns-color-cyan);
}

.furniture-badge--craft {
  color: var(--ns-color-warning);
}

.furniture-badge--shop {
  color: var(--ns-color-success);
}

.furniture-badge svg {
  transform: rotate(-45deg);
}
</style>
