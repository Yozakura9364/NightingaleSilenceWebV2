<script setup lang="ts">
import { computed, ref } from 'vue'
import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'
import type { GearCofferContentItem } from '@/lib/gear-coffer/types'

const props = defineProps<{
  item: GearCofferContentItem
  size: 'strip' | 'card' | 'detail'
}>()

const failed = ref(false)
const primaryUrl = computed(() => getFfxivItemIconUrl(props.item.iconId))
const fallbackUrl = computed(() => getFfxivItemIconHr1Url(props.item.iconId))
</script>

<template>
  <img
    v-if="!failed"
    class="gear-coffer-item-icon"
    :class="[`gear-coffer-item-icon--${size}`]"
    :src="primaryUrl"
    :alt="item.names.zh"
    loading="lazy"
    @error="failed = true"
  >
  <img
    v-else
    class="gear-coffer-item-icon"
    :class="[`gear-coffer-item-icon--${size}`]"
    :src="fallbackUrl"
    :alt="item.names.zh"
    loading="lazy"
  >
</template>

<style scoped>
.gear-coffer-item-icon {
  display: block;
  width: 26px;
  height: 26px;
}

.gear-coffer-item-icon--card {
  width: 40px;
  height: 40px;
}

.gear-coffer-item-icon--detail {
  width: 48px;
  height: 48px;
}
</style>
