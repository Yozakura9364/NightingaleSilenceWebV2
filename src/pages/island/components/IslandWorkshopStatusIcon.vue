<template>
  <span
    class="island-workshop-status"
    :role="decorative ? undefined : 'img'"
    :aria-label="decorative ? undefined : label"
    :aria-hidden="decorative ? 'true' : undefined"
  >
    <span
      v-if="type === 'popularity' || value === 0"
      class="island-workshop-status__sprite"
      :style="spriteStyle(type === 'popularity' ? popularityIndex : 5)"
    />
    <span
      v-for="boxIndex in supplyBoxCount"
      v-else
      :key="boxIndex"
      class="island-workshop-status__sprite"
      :style="spriteStyle(4, boxIndex > 1)"
    />
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  type: 'popularity' | 'supply'
  value: number
  label?: string
  size?: number
  decorative?: boolean
}>(), {
  label: '',
  size: 20,
  decorative: false
})

const popularityIndex = computed(() => Math.min(3, Math.max(0, props.value - 1)))
const supplyBoxCount = computed(() => props.type === 'supply' ? Math.min(4, Math.max(0, props.value)) : 0)

/** 小图集顺序：人气 1/2/3/4、箱子、0 箱；仅包含已获公开授权的客户端 UI 图案。 */
function spriteStyle(index: number, overlap = false) {
  const scale = props.size / 40
  return {
    width: `${props.size}px`,
    height: `${props.size}px`,
    marginLeft: overlap ? `${-props.size / 2}px` : undefined,
    backgroundSize: `${240 * scale}px ${40 * scale}px`,
    backgroundPosition: `${-index * props.size}px 0`
  }
}
</script>

<style scoped>
.island-workshop-status {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  vertical-align: bottom;
}
.island-workshop-status__sprite {
  display: inline-block;
  flex-shrink: 0;
  background-image: url('/data/ffxiv/island/workshop-status-icons.png');
  background-repeat: no-repeat;
}
</style>
