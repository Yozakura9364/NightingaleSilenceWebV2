<template>
  <span class="furniture-item-icon" :class="`furniture-item-icon--${size}`">
    <img
      v-if="!failed && source"
      :src="source"
      alt=""
      loading="lazy"
      decoding="async"
      @error="handleError"
    />
    <span v-else class="furniture-item-icon__fallback" aria-hidden="true" />
  </span>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'

const props = withDefaults(
  defineProps<{
    iconId: number
    size?: 'small' | 'card' | 'detail'
  }>(),
  { size: 'card' }
)

const useFallback = ref(false)
const failed = ref(false)
const source = computed(() =>
  useFallback.value ? getFfxivItemIconHr1Url(props.iconId) : getFfxivItemIconUrl(props.iconId)
)

watch(
  () => props.iconId,
  () => {
    useFallback.value = false
    failed.value = false
  }
)

function handleError() {
  if (useFallback.value) {
    failed.value = true
    return
  }
  useFallback.value = true
}
</script>

<style scoped>
.furniture-item-icon {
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

.furniture-item-icon--card {
  width: 72px;
  height: 72px;
}

.furniture-item-icon--detail {
  width: 112px;
  height: 112px;
}

.furniture-item-icon img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.furniture-item-icon__fallback {
  width: 45%;
  height: 45%;
  border: 1px dashed var(--ns-color-border-strong);
  border-radius: 50%;
  opacity: 0.55;
}
</style>
