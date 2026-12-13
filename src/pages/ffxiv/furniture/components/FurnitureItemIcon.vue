<template>
  <span class="furniture-item-icon" :class="`furniture-item-icon--${size}`">
    <HousingIcon v-if="!loaded" name="image" class="furniture-item-icon__fallback" />
    <img
      v-if="!failed && source"
      :key="iconId"
      :src="source"
      alt=""
      :loading="size === 'detail' ? 'eager' : 'lazy'"
      :fetchpriority="size === 'detail' ? 'high' : 'auto'"
      decoding="async"
      @load="loaded = true"
      @error="handleError"
    />
  </span>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'
import HousingIcon from '../../housing/components/HousingIcon.vue'

const props = withDefaults(
  defineProps<{
    iconId: number
    size?: 'small' | 'card' | 'detail'
  }>(),
  { size: 'card' }
)

const useFallback = ref(false)
const failed = ref(false)
const loaded = ref(false)
const source = computed(() =>
  useFallback.value ? getFfxivItemIconHr1Url(props.iconId) : getFfxivItemIconUrl(props.iconId)
)

watch(
  () => props.iconId,
  () => {
    useFallback.value = false
    failed.value = false
    loaded.value = false
  }
)

function handleError() {
  if (useFallback.value || source.value === getFfxivItemIconHr1Url(props.iconId)) {
    failed.value = true
    return
  }
  useFallback.value = true
}
</script>

<style scoped>
.furniture-item-icon {
  position: relative;
  display: inline-grid;
  flex: 0 0 auto;
  place-items: center;
  overflow: hidden;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface-tint);
}

.furniture-item-icon--small {
  width: 30px;
  height: 30px;
}

.furniture-item-icon--card,
.furniture-item-icon--detail {
  width: min(72%, 128px);
  aspect-ratio: 1;
  border: 0;
  border-radius: var(--ns-radius-md);
  box-shadow:
    0 6px 12px rgb(45 49 66 / 10%),
    var(--ns-shadow-soft);
}

.furniture-item-icon img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.furniture-item-icon__fallback {
  position: absolute;
  width: 34%;
  height: 34%;
  color: var(--ns-color-text-muted);
  stroke-width: 1.3;
  opacity: 0.55;
}
</style>
